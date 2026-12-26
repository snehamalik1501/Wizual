import faiss
import numpy as np

from .chunker import OVERLAP, SIZE, chunks
from .embeddings import MODEL, REVISION, encode


def load_or_build(db, doc_id, model, size=SIZE):
    db.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS vector_indexes (
            document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
            model TEXT, revision TEXT, size INTEGER, overlap INTEGER, vectors BLOB
        );
        CREATE TABLE IF NOT EXISTS passages (
            document_id TEXT REFERENCES vector_indexes(document_id) ON DELETE CASCADE,
            position INTEGER, page_number INTEGER, text TEXT,
            PRIMARY KEY(document_id, position)
        );
    """)
    settings = (doc_id, MODEL, REVISION, size, OVERLAP)
    row = db.execute("""
        SELECT vectors FROM vector_indexes WHERE document_id=? AND model=?
        AND revision=? AND size=? AND overlap=?
    """, settings).fetchone()
    if row:
        return faiss.deserialize_index(np.frombuffer(row[0], dtype=np.uint8))

    pages = db.execute("SELECT page_number,text FROM pages WHERE document_id=? ORDER BY page_number",
                       (doc_id,))
    passages = list(chunks(pages, model.tokenizer, size))
    if not passages:
        raise ValueError("No searchable passages in this document.")
    index = faiss.IndexFlatIP(model.get_embedding_dimension())
    for start in range(0, len(passages), 128):
        index.add(encode(model, [text for _, text in passages[start:start + 128]]))
    with db:
        db.execute("DELETE FROM vector_indexes WHERE document_id=?", (doc_id,))
        db.execute("INSERT INTO vector_indexes VALUES (?,?,?,?,?,?)",
                   (*settings, faiss.serialize_index(index).tobytes()))
        db.executemany("INSERT INTO passages VALUES (?,?,?,?)",
                       ((doc_id, i, page, text) for i, (page, text) in enumerate(passages)))
    return index

