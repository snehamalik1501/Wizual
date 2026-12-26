"""Build an isolated cache exclusively from the three public development volumes."""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.database import save_document
from backend.services.pdf_processor import extract_pages
from backend.services.retriever import prepare_index, search_document

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "indexes" / "week9.sqlite"
BOOKS = {"DC", "AC", "SEMI"}
PILOT = ("DC-01", "AC-09", "SEMI-13", "DC-16", "AC-18")


def questions():
    rows = json.loads((ROOT/"real_benchmark.json").read_text())
    dev = {r["id"]:r for r in rows if r["split"] == "dev"}
    assert len(dev) == 60 and {q["book"] for q in dev.values()} == BOOKS
    return dev


def prepare():
    import torch
    torch.set_num_threads(4)
    ids = {}
    for b in json.loads((ROOT/"real_inventory.json").read_text()):
        k = b["book"]
        if k not in BOOKS or b["split"] != "dev":
            continue
        data = (ROOT/"real"/"books"/(k+".pdf")).read_bytes()
        name = hashlib.sha256(data).hexdigest()
        if name != b["sha256"]:
            raise ValueError("Unexpected source PDF")
        doc = None
        if CACHE.exists():
            with closing(sqlite3.connect(CACHE)) as db:
                row = db.execute("SELECT id FROM documents WHERE name=?", (name,)).fetchone()
                if row:
                    doc = row[0]
        ids[k] = doc or save_document(CACHE,name,extract_pages(data))
        with closing(sqlite3.connect(CACHE)) as db:
            ix = prepare_index(db,ids[k])
            print(k,ix.ntotal,"passages",flush=True)
    return ids


if __name__ == "__main__":
    ids = prepare()
    for key in PILOT:
        q = questions()[key]
        r = search_document(CACHE,ids[q["book"]],q["question"])
        print(key,r["accepted"],[p["page_number"] for p in r["passages"]])
