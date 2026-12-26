import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4


def save_document(path: Path, name: str, pages: list[str]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc_id = uuid4().hex
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pages (
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL CHECK(page_number >= 1),
                text TEXT NOT NULL, needs_ocr INTEGER NOT NULL,
                PRIMARY KEY(document_id, page_number)
            );
        """)
        db.execute("INSERT INTO documents VALUES (?, ?)", (doc_id, name))
        db.executemany("INSERT INTO pages VALUES (?, ?, ?, ?)",
                       ((doc_id, n, text, not text)
                        for n, text in enumerate(pages, 1)))
    return doc_id
