"""Per-book BM25, reciprocal rank fusion and optional local cross-encoder."""
import re
import sqlite3
import unicodedata
from contextlib import closing
from functools import lru_cache

from .settings import TOP_K

CANDIDATES = 20
DEPTH = 60
MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
METHODS = ("dense","bm25","hybrid","reranked","rewritten")
STOP = set("a an the and or in on is are it with at which this that of to for how what do does from by as be its have if".split())


def tokens(text):
    words = re.findall(r"[^\W_]+(?:\.\d+)?", unicodedata.normalize("NFKC",text).casefold())
    return [w for w in words if w not in STOP]


def rewrite(question, history):
    if not history:
        return question
    last = history[-1]
    return f"{question} Context: {last['question']} {last['answer']}"[:2000]


def unique(rows, limit):
    found, seen = [], set()
    for row in rows:
        key = " ".join(row["text"].split())
        if key and key not in seen:
            seen.add(key)
            found.append(row)
        if len(found) == limit:
            break
    return found


class Keywords:
    def __init__(self, path, doc_id):
        from rank_bm25 import BM25Okapi
        self.doc_id = doc_id
        with closing(sqlite3.connect(path)) as db:
            self.rows = list(db.execute(
                "SELECT position,page_number,text FROM passages WHERE document_id=? ORDER BY position",
                (doc_id,)))
        if not self.rows:
            raise LookupError("No indexed passages")
        self.index = BM25Okapi([tokens(t) or ["<empty>"] for _,_,t in self.rows])

    def search(self, question, limit):
        scores = self.index.get_scores(tokens(question))
        def ranked():
            for i in (-scores).argsort(kind="stable"):
                if scores[i] <= 0:
                    break
                pos,page,text = self.rows[i]
                yield dict(document_id=self.doc_id,chunk_id=f"{self.doc_id}:{pos}",
                           page_number=page,text=text,score=float(scores[i]))
        return unique(ranked(),limit)


def fuse(*lists, limit=CANDIDATES):
    scores = {}
    for ranking in lists:
        for rank,row in enumerate(ranking,1):
            item = scores.setdefault(row["chunk_id"],dict(row,score=0.0))
            item["score"] += 1.0/(60+rank)
    return unique(sorted(scores.values(),key=lambda r:-r["score"]),limit)


@lru_cache(maxsize=1)
def cross_encoder():
    from huggingface_hub import snapshot_download
    from sentence_transformers import CrossEncoder
    from torch.nn import Sigmoid
    folder = snapshot_download(MODEL,revision=REVISION,max_workers=1,
                               allow_patterns=["*.json","model.safetensors","vocab.txt"])
    return CrossEncoder(folder,device="cpu",local_files_only=True,activation_fn=Sigmoid())


def rerank(query, candidates):
    if not candidates:
        return []
    scores = cross_encoder().predict([(query,r["text"]) for r in candidates],
                                      batch_size=20,show_progress_bar=False)
    return sorted([dict(r,score=float(s)) for r,s in zip(candidates,scores,strict=True)],
                  key=lambda r:-r["score"])[:TOP_K]
