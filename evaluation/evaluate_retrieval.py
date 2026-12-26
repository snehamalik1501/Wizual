"""Run from the repo root with python -m evaluation.evaluate_retrieval."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import json
import random
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pandas as pd
import torch

from backend.database import save_document
from backend.services.settings import OVERLAP, SIZE, TOP_K

from backend.services.embeddings import get_model, MODEL, REVISION
from backend.services.pdf_processor import extract_pages
from backend.services.retriever import retrieve
from backend.services.vector_store import load_or_build

SIZES = (100, 150, SIZE)
DEPTHS = (3, TOP_K)
ROOT = Path(__file__).parent
OUT = ROOT / "results"


def development():
    items = json.loads((ROOT/"benchmark.json").read_text())
    assert len(set(q["id"] for q in items)) == len(items) == 100
    assert Counter(q["category"] for q in items) == {
        "factual":30,"conceptual":20,"diagram":20,"multi-page":15,"unanswerable":15}
    assert Counter(q["split"] for q in items) == {"dev":60,"test":40}
    dev = [q for q in items if q["split"] == "dev"]
    assert not {q["pdf"] for q in dev} & {q["pdf"] for q in items if q["split"] == "test"}
    return dev


def tune(scores, positive):
    # Maximise balanced accuracy, preferring fewer false refusals on ties.
    candidates = np.r_[-1., np.unique(scores), 1.01]
    def quality(t):
        keep = scores >= t
        return (keep[positive].mean() + (~keep[~positive]).mean()) / 2
    unrestricted = max(candidates, key=quality)
    allowed = [t for t in candidates if (scores[positive] < t).mean() <= 0.05]
    t = max(allowed, key=quality)
    return float(t), float(quality(t)), float(unrestricted)


def run(tmp):
    torch.set_num_threads(2)
    dev = development()
    model = get_model()
    books = {name: extract_pages((ROOT/"books"/name).read_bytes())
             for name in sorted({q["pdf"] for q in dev})}
    for q in dev:
        pages = [books[q["pdf"]][n-1].lower() for n in q["pages"]]
        if pages:
            assert all(x.lower() in " ".join(" ".join(pages).split()) for x in q["reference"].split("; ")), q
    indexes = {}
    for size in SIZES:
        path = tmp / f"{size}.sqlite"
        for name, pages in books.items():
            doc = save_document(path, name, pages)
            with closing(sqlite3.connect(path)) as db:
                load_or_build(db, doc, model, size)
            indexes[size,name] = path,doc
        retrieve(path, doc, "warmup", size=size)
    jobs = [(rep,s,k,q) for rep in range(3) for s in SIZES for k in DEPTHS for q in dev]
    random.Random(51).shuffle(jobs)
    details = []
    for rep,size,k,q in jobs:
        path,doc = indexes[size,q["pdf"]]
        start = perf_counter()
        rows = retrieve(path,doc,q["question"],size=size,top_k=k)
        ms = (perf_counter()-start)*1000
        found = [r["page_number"] for r in rows]
        gold = set(q["pages"])
        details.append(dict(repeat=rep,size=size,k=k,id=q["id"],category=q["category"],
            expected=json.dumps(q["pages"]),found=json.dumps(found),ms=ms,
            score=rows[0]["score"],recall=len(gold.intersection(found))/len(gold) if gold else np.nan))
    df = pd.DataFrame(details)
    summary = []
    for (size,k), group in df.groupby(["size","k"]):
        latency = np.percentile(group.ms,95)
        group = group[group.repeat == 0]
        pos = group.recall.notna()
        threshold, balanced, unrestricted = tune(group.score.to_numpy(),pos.to_numpy())
        keep = group.score >= threshold
        mask = (df["size"] == size) & (df.k == k)
        df.loc[mask,"accepted"] = df.loc[mask,"score"] >= threshold
        summary.append(dict(size=int(size),k=int(k),overlap=OVERLAP,
            recall=group.recall.mean(),p95_ms=latency,
            unrestricted_threshold=unrestricted,unrestricted_false_refusals=int((group.score[pos]<unrestricted).sum()),
            threshold=threshold,balanced_accuracy=balanced,
            correct_refusals=int((~keep & ~pos).sum()),false_refusals=int((~keep & pos).sum()),
            gated_recall=group.recall[pos].where(keep,0).mean()))
    results = pd.DataFrame(summary).sort_values(["recall","p95_ms"],ascending=[False,True])
    OUT.mkdir(exist_ok=True)
    df.sort_values(["size","k","id"]).to_csv(OUT/"dev_queries.csv",index=False)
    results.to_csv(OUT/"dev.csv",index=False)
    print(results.to_string(index=False))
    best = results.iloc[0]
    settings = dict(model=MODEL,revision=REVISION,size=int(best["size"]),overlap=OVERLAP,
                    top_k=int(best.k),threshold=float(best.threshold))
    (OUT/"candidate.json").write_text(json.dumps(settings,indent=2),encoding="utf8")
    print(json.dumps(settings,indent=2))


def grade_hits(pages, expected):
    if not expected:
        return np.nan, np.nan
    rank = next((i for i,n in enumerate(pages,1) if n in expected),None)
    return len(set(pages).intersection(expected))/len(set(expected)), (1/rank if rank else 0.)


def summarize_week10(frame):
    results = []
    for method, group in frame.groupby("method",sort=False):
        positive = group.recall.notna()
        scores = group.score.to_numpy()
        # Sweep all decision boundaries, on each method's own score scale.
        cuts = np.unique(scores)
        cuts = np.append(cuts, np.nextafter(cuts[-1],np.inf))
        def quality(cut):
            keep = scores >= cut
            return (keep[positive].mean() + (~keep[~positive]).mean())/2
        allowed = [x for x in cuts if (scores[positive]<x).mean() <= .05]
        threshold = max(allowed,key=quality)
        keep = group.score >= threshold
        frame.loc[group.index,"accepted"] = keep
        frame.loc[group.index,"cutoff"] = threshold
        results.append(dict(method=method,n=len(group),answerable=int(positive.sum()),
            recall_at_5=group.recall.mean(),mrr_at_5=group.rr.mean(),
            followup_recall=group.loc[group.category=="follow-up","recall"].mean(),
            threshold=threshold,false_refusals=int((~keep & positive).sum()),
            correct_refusals=int((~keep & ~positive).sum()),
            gated_recall=group.recall[positive].where(keep,0).mean(),
            median_ms=group.ms.median(),p95_ms=group.ms.quantile(.95),
            rerank_median_ms=group.rerank_ms.median(),rerank_p95_ms=group.rerank_ms.quantile(.95)))
    return pd.DataFrame(results)


def week10():
    from .live_inputs import CACHE, questions, prepare
    from backend.services.ranking import Keywords, METHODS, rerank
    from backend.services.retriever import compare_search
    dev = questions()
    ids = prepare()
    keywords = {k:Keywords(CACHE,v) for k,v in ids.items()}
    rerank("warmup", [{"text":"a circuit"}])
    details = []
    jobs = [(m,q) for m in METHODS for q in dev.values()]
    random.Random(10).shuffle(jobs)
    OUT.mkdir(exist_ok=True)
    for idx,(method,q) in enumerate(jobs,1):
        book = q["book"]
        start = perf_counter()
        rows, extra = compare_search(CACHE,ids[book],q["question"],method,keywords[book],q["history"])
        elapsed = (perf_counter()-start)*1000
        assert all(p["document_id"] == ids[book] for p in rows)
        pages = [p["page_number"] for p in rows]
        recall,rr = grade_hits(pages,q["pages"])
        details.append(dict(id=q["id"],method=method,category=q["category"],
                     pages=json.dumps(pages),expected=json.dumps(q["pages"]),
                     positions=json.dumps([int(r["chunk_id"].split(":")[-1]) for r in rows]),
                     scores=json.dumps([p["score"] for p in rows]),
                     score=rows[0]["score"] if rows else 0.,recall=recall,rr=rr,
                     ms=elapsed,rerank_ms=extra))
        if idx%50 == 0:
            print(idx,"of",len(jobs),flush=True)
            pd.DataFrame(details).to_csv(ROOT/"indexes"/"week10_progress.csv",index=False)
    frame = pd.DataFrame(details)
    summary = summarize_week10(frame).set_index("method").loc[list(METHODS)].reset_index()
    frame.sort_values(["id","method"]).to_csv(OUT/"week10_queries.csv",index=False)
    summary.to_csv(OUT/"week10.csv",index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--week10", action="store_true")
    if parser.parse_args().week10:
        week10()
    else:
        with TemporaryDirectory() as directory:
            run(Path(directory))
