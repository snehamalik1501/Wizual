import sqlite3
from contextlib import closing
from threading import RLock
from functools import lru_cache

from .settings import SIZE, TOP_K, THRESHOLD
from .embeddings import encode, get_model
from .vector_store import load_or_build

search_lock = RLock()


class ModelUnavailable(RuntimeError):
    pass


def decision(rows, cutoff=THRESHOLD):
    return {"passages": rows, "accepted": bool(rows and rows[0]["score"] >= cutoff),
            "threshold": cutoff}


def search_document(path, doc_id, question):
    return decision(retrieve(path, doc_id, question.strip()))


@lru_cache(maxsize=1)
def keyword_index(path, doc_id):
    from .ranking import Keywords
    return Keywords(path, doc_id)


def advanced_search(path, doc_id, question, history=()):
    """Use the calibrated Week 10 profile without changing the frozen baseline."""
    from .settings import ADVANCED_METHOD, ADVANCED_THRESHOLD
    with search_lock:
        if not path.exists():
            raise LookupError("Document not found.")
        with closing(sqlite3.connect(path)) as db:
            if not db.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone():
                raise LookupError("Document not found.")
            prepare_index(db,doc_id)
        try:
            rows, elapsed = compare_search(path, doc_id, question.strip(), ADVANCED_METHOD,
                                           keyword_index(path,doc_id), history)
        except (ImportError, OSError) as exc:
            raise ModelUnavailable("Local reranker unavailable.") from exc
        return dict(decision(rows, ADVANCED_THRESHOLD),method=ADVANCED_METHOD,rerank_ms=elapsed)


def prepare_index(db, doc_id):
    return load_or_build(db, doc_id, get_model())


def retrieve(path, doc_id, question, *, size=SIZE, top_k=TOP_K):
    if not path.exists():
        raise LookupError("Document not found.")
    with search_lock, closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone():
            raise LookupError("Document not found.")
        try:
            model = get_model()
        except (OSError, RuntimeError, ValueError, ImportError) as exc:
            raise ModelUnavailable("MiniLM unavailable. Check the model download.") from exc
        index = load_or_build(db, doc_id, model, size)
        # FlatIP already scores every vector. Fetch more candidates only on duplicates.
        vector = encode(model, [question])
        results, seen = [], set()
        limit = min(top_k, index.ntotal)
        while limit:
            scores, positions = index.search(vector, limit)
            results.clear()
            seen.clear()
            for score, pos in zip(scores[0], positions[0]):
                page, text = db.execute(
                    "SELECT page_number,text FROM passages WHERE document_id=? AND position=?",
                    (doc_id, int(pos))).fetchone()
                key = " ".join(text.split())
                if key in seen:
                    continue
                seen.add(key)
                results.append(dict(document_id=doc_id, chunk_id=f"{doc_id}:{pos}",
                                    page_number=page, text=text, score=float(score)))
                if len(results) == top_k:
                    return results
            if limit == index.ntotal:
                break
            limit = min(limit * 2, index.ntotal)
        return results


def compare_search(path, doc_id, question, method, keywords=None, history=()):
    """Return ranked passages and separate rerank time in ms. Caller owns the book index."""
    from time import perf_counter
    from .ranking import METHODS, DEPTH, fuse, rerank, rewrite
    if method not in METHODS:
        raise ValueError("Unknown retrieval method")
    query = rewrite(question, history) if method == "rewritten" else question
    if method == "dense":
        return retrieve(path, doc_id, query), 0.0
    if keywords is None or keywords.doc_id != doc_id:
        raise ValueError("Wrong keyword index for this document")
    if method == "bm25":
        return keywords.search(query,TOP_K), 0.0
    dense = retrieve(path,doc_id,query,top_k=DEPTH)
    candidates = fuse(dense, keywords.search(query,DEPTH))
    if method == "hybrid":
        return candidates[:TOP_K], 0.0
    start = perf_counter()
    hits = rerank(query,candidates)
    return hits, (perf_counter()-start)*1000

