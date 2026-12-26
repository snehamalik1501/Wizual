"""Frozen Week 13 retrieval evaluation. Never calls a generation API."""
from time import perf_counter
START = perf_counter()
import csv
import hashlib
import json
import os
import random
import sqlite3
from contextlib import closing
from pathlib import Path

import psutil
import torch
from backend.database import save_document
from backend.services import ranking, settings
from backend.services.pdf_processor import extract_pages
from backend.services.retriever import prepare_index, compare_search, get_model
from .evaluate_retrieval import grade_hits

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
DB = ROOT / "indexes" / "final.sqlite"


def fingerprint():
    files = ["real_benchmark.json","real_inventory.json","frozen.json","week10_settings.json",
             "../backend/services/ranking.py","../backend/services/retriever.py",
             "../backend/services/embeddings.py","../backend/services/chunker.py",
             "../backend/services/vector_store.py","../backend/services/settings.py"]
    return {p:hashlib.sha256((ROOT/p).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in files}


def main():
    lock = json.loads((ROOT/"final_lock.json").read_text())
    if lock["hashes"] != fingerprint():
        raise ValueError("Frozen files changed. Preserve the original final run.")
    profile = json.loads((ROOT/"week10_settings.json").read_text())
    torch.set_num_threads(4)
    stats = {"imports_s":perf_counter()-START,"books":{},"threads":4}
    get_model()
    stats["dense_ready_s"] = perf_counter()-START
    ranking.rerank("warmup",[{"text":"a circuit"}])
    stats["both_models_ready_s"] = perf_counter()-START
    DB.parent.mkdir(parents=True, exist_ok=True)
    books = {}
    for book in json.loads((ROOT/"real_inventory.json").read_text()):
        if book["split"]!="test":
            continue
        data = (ROOT/book["pdf"]).read_bytes()
        version = hashlib.sha256(data).hexdigest()
        assert version==book["sha256"]
        start = perf_counter()
        row = None
        if DB.exists():
            with closing(sqlite3.connect(DB)) as con:
                row = con.execute("SELECT id FROM documents WHERE name=?",(version,)).fetchone()
        doc = row[0] if row else save_document(DB,version,extract_pages(data))
        with closing(sqlite3.connect(DB)) as con:
            index = prepare_index(con,doc)
            build = perf_counter()-start
            before = con.total_changes
            t = perf_counter()
            assert prepare_index(con,doc).ntotal==index.ntotal and con.total_changes==before
            reuse = (perf_counter()-t)*1000
        books[book["book"]] = (doc,ranking.Keywords(DB,doc))
        stats["books"][book["book"]] = dict(passages=index.ntotal,initial_index_s=build,
            existing_document=bool(row),reload_ms=reuse,reload_writes=0)
        print(book["book"],stats["books"][book["book"]],flush=True)
    assert set(books)=={"DIGI","REF"}
    qlist=[q for q in json.loads((ROOT/"real_benchmark.json").read_text()) if q["split"]=="test"]
    assert len(qlist)==40
    jobs=[(m,q) for m in ranking.METHODS for q in qlist]
    random.Random(13).shuffle(jobs)
    OUT.mkdir(exist_ok=True)
    with (OUT/"final.csv").open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames="id book category method expected pages scores passages threshold accepted recall rr ms rerank_ms failure cost_usd".split())
        writer.writeheader()
        for i,(m,q) in enumerate(jobs,1):
            doc,kw=books[q["book"]]
            cut=profile["thresholds"][m]
            t=perf_counter()
            failure=""
            try:
                hits,extra=compare_search(DB,doc,q["question"],m,kw,q["history"])
                assert all(h["document_id"]==doc for h in hits)
            except Exception as exc:
                failure=type(exc).__name__
                hits,extra=[],None
            elapsed=(perf_counter()-t)*1000
            pages=[h["page_number"] for h in hits]
            scores=[h["score"] for h in hits]
            recall,rr=grade_hits(pages,q["pages"])
            writer.writerow(dict(id=q["id"],book=q["book"],category=q["category"],method=m,
                expected=json.dumps(q["pages"]),pages=json.dumps(pages),scores=json.dumps(scores),
                passages=json.dumps([int(h["chunk_id"].split(":")[-1]) for h in hits]),
                threshold=cut,accepted=bool(scores and scores[0]>=cut),recall=recall,rr=rr,
                ms=elapsed,rerank_ms=extra,failure=failure,cost_usd=0))
            f.flush()
            if i%50==0:
                print(i,"of",len(jobs),flush=True)
    stats["peak_working_set_mib"]=psutil.Process().memory_info().peak_wset/1048576
    stats["elapsed_s"]=perf_counter()-START
    (OUT/"final_runtime.json").write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__=="__main__":
    main()
