"""Offline paired experiment. No Gemini calls, model grading or token estimates."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pymupdf
import torch

from backend.database import save_document
from backend.services.embeddings import get_model
from backend.services.vector_store import load_or_build
from backend.services.pdf_processor import extract_pages
from backend.services.retriever import search_document

ROOT = Path(__file__).parent
OUT = ROOT / "results"
REFUSE = "Insufficient evidence"


def clean(text):
    return " ".join(text.lower().split())


def reader(question, labels, evidence):
    """Parse the fictional manual's fixed vocabulary. Never receives the answer key."""
    q = clean(question)
    left, middle, right = labels
    if q.startswith(("what comes directly", "which stage connects", "name the transfer")):
        return middle, []
    if q.startswith("where does"):
        return right, []
    if q.startswith("which box"):
        return left, []
    if "why should" in q:
        pattern = r"because ([^.]+)\."
    elif "colour" in q:
        pattern = r"identification: use the (.*?) card for"
    elif "which check" in q:
        pattern = r"before passing anything on, ([^.]+)\."
    else:
        return REFUSE, []
    for row in evidence:
        match = re.search(pattern, clean(row["text"]))
        if match:
            fact = match.group(1)
            second = right if "last box" in q else middle if "transfer point" in q else left if "which check" in q else ""
            return fact + ("; " + second if second else ""), [(row["page_number"], fact)]
    return REFUSE, []


def run(folder):
    import pandas as pd
    items = [x for x in json.loads((ROOT/"benchmark.json").read_text()) if x["split"] == "test"]
    assert len(items) == 40
    torch.set_num_threads(2)
    model = get_model()
    db_path = folder / "experiment.sqlite"
    output = []
    for name in sorted({x["pdf"] for x in items}):
        path = ROOT/"books"/name
        pages = extract_pages(path.read_bytes())
        doc = save_document(db_path, name, pages)
        with closing(sqlite3.connect(db_path)) as db:
            load_or_build(db, doc, model)
        with pymupdf.open(path) as pdf:
            for item in (x for x in items if x["pdf"] == name):
                number = int(item["id"].split("-")[1])*2
                page = pdf[number-1]
                labels = [clean(page.get_textbox(pymupdf.Rect(x,585,x+142,646))) for x in (46,226,406)]
                assert all(labels)
                for mode in ("diagram_text","diagram_text_plus_search"):
                    start = perf_counter()
                    result = (search_document(db_path, doc, item["question"])
                              if mode.endswith("search") else {"passages": [], "accepted": False})
                    rows = result["passages"]
                    score = rows[0]["score"] if rows else None
                    accepted = result["accepted"]
                    answer, cites = reader(item["question"],labels,rows if accepted else [])
                    elapsed = (perf_counter()-start)*1000
                    gold = item["pages"]
                    supported = sum(p in gold and fact in clean(pages[p-1]) and
                                    fact in clean(item["reference"]).split("; ") for p,fact in cites)
                    output.append(dict(id=item["id"],mode=mode,engine="offline_rules_v1",
                        category=item["category"],diagram_page=number,answer=answer,
                        correct=int(clean(answer)==clean(item["reference"])) if gold else None,
                        correct_refusal=int(answer==REFUSE) if not gold else None,
                        citations=len(cites),supported=supported,cited_pages=json.dumps([p for p,_ in cites]),
                        retrieved_pages=json.dumps([r["page_number"] for r in rows]),
                        top_score=score,accepted=accepted,elapsed_ms=elapsed,gemini_tokens=None))
    df = pd.DataFrame(output)
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/"test.csv",index=False)
    summary = df.groupby("mode").agg(correct=("correct","sum"),answerable=("correct","count"),
        refusals=("correct_refusal","sum"),unsupported=("correct_refusal","count"),
        supported=("supported","sum"),citations=("citations","sum"),
        p95_ms=("elapsed_ms",lambda x:x.quantile(.95)))
    summary.to_csv(OUT/"offline_summary.csv")
    print(summary.to_string())
    print(df[(df.correct==0)&df.accepted].id.tolist())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
