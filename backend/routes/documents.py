import sqlite3
from contextlib import closing

from fastapi import APIRouter, HTTPException

from ..services.retriever import search_lock, prepare_index, keyword_index
from ..services.embeddings import MODEL, REVISION
from ..services.chunker import SIZE, OVERLAP


def documents_router(get_path):
    router = APIRouter(prefix="/documents")

    @router.get("")
    def documents():
        path = get_path()
        if not path.exists():
            return []
        with closing(sqlite3.connect(path)) as db:
            db.row_factory = sqlite3.Row
            ready = set()
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='vector_indexes'").fetchone():
                ready = {r[0] for r in db.execute(
                    "SELECT document_id FROM vector_indexes WHERE model=? AND revision=? AND size=? AND overlap=?",
                    (MODEL, REVISION, SIZE, OVERLAP))}
            rows = db.execute("""
                SELECT d.id AS document_id, d.name, count(*) AS page_count
                FROM documents d JOIN pages p ON d.id=p.document_id
                GROUP BY d.id ORDER BY d.rowid DESC
            """)
            return [dict(row, status="ready" if row[0] in ready else "extracted") for row in rows]

    @router.get("/{doc_id}/status")
    def status(doc_id: str):
        for doc in documents():
            if doc["document_id"] == doc_id:
                return doc
        raise HTTPException(404, "Document not found.")

    @router.post("/{doc_id}/index")
    def index(doc_id: str):
        with search_lock:
            status(doc_id)
            with closing(sqlite3.connect(get_path())) as db:
                try:
                    prepare_index(db, doc_id)
                except (RuntimeError, ValueError) as exc:
                    raise HTTPException(503, "Indexing failed. Check MiniLM and retry.") from exc
            return status(doc_id)

    @router.delete("/{doc_id}", status_code=204)
    def delete(doc_id: str):
        with search_lock:
            status(doc_id)
            with closing(sqlite3.connect(get_path())) as db, db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            keyword_index.cache_clear()

    return router
