"""Validate the exported rankings and produce a compact diagnostic table and chart."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from .evaluate_retrieval import OUT, grade_hits, summarize_week10
from .live_inputs import questions
from backend.services.ranking import METHODS


def check():
    dev = questions()
    frame = pd.read_csv(OUT/"week10_queries.csv")
    summary = pd.read_csv(OUT/"week10.csv")
    assert len(frame) == len(dev)*len(METHODS)
    assert set(zip(frame.method,frame.id)) == {(m,k) for m in METHODS for k in dev}
    for r in frame.itertuples():
        q = dev[r.id]
        pages = json.loads(r.pages)
        positions = json.loads(r.positions)
        scores = json.loads(r.scores)
        assert len(pages) == len(set(positions)) == len(scores) <= 5
        assert scores == sorted(scores,reverse=True)
        assert r.category == q["category"] and json.loads(r.expected) == q["pages"]
        assert r.accepted == (r.score >= r.cutoff)
        assert 0 <= r.rerank_ms <= r.ms
        assert (r.rerank_ms>0) == (r.method in ("reranked","rewritten"))
        np.testing.assert_allclose(grade_hits(pages,q["pages"]),[r.recall,r.rr],equal_nan=True)
    calc = summarize_week10(frame).set_index("method").loc[list(METHODS)]
    pd.testing.assert_frame_equal(calc,summary.set_index("method"),check_exact=False)
    for k,q in dev.items():
        if q["history"]:
            continue
        pair = frame[(frame.id==k)&frame.method.isin(["reranked","rewritten"])]
        assert pair.positions.nunique()==1
    diagnostics = frame.pivot(index="id",columns="method",values="rr")[list(METHODS)]
    diagnostics.insert(0,"question",[dev[k]["question"] for k in diagnostics.index])
    diagnostics.insert(0,"category",[dev[k]["category"] for k in diagnostics.index])
    diagnostics.to_csv(OUT/"week10_first_hits.csv")
    print("Verified 300 development rankings and all five summaries.")
    return summary


def chart(data):
    labels = ["Dense","BM25","Hybrid","Reranked","Reranked + context"]
    fig,axes = plt.subplots(1,2,figsize=(11,4.5),gridspec_kw={"wspace":.23})
    fig.subplots_adjust(left=.18,right=.95,top=.72,bottom=.15)
    fig.text(.045,.9,"Wizual    /    Retrieval quality and response time",fontsize=17,weight="bold",color="#192f42")
    fig.text(.045,.81,"60 development questions per method. Recall uses the 51 answerable questions before filtering.",fontsize=10)
    for ax,column,title in zip(axes,["recall_at_5","p95_ms"],["Page recall at five","95th percentile latency"]):
        vals = data[column].to_numpy()
        ax.barh(range(5),vals,height=.57,color="#126763" if column=="recall_at_5" else "#b45932")
        ax.set_yticks(range(5),labels if column=="recall_at_5" else [""]*5)
        ax.set_title(title,loc="left",fontsize=11,pad=10)
        ax.invert_yaxis()
        ax.set_xlim(0,max(vals)*1.32)
        ax.set_xticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0)
        for i,v in enumerate(vals):
            ax.text(v+max(vals)*.02,i,f"{v:.1%}" if column=="recall_at_5" else f"{v:,.1f} ms",va="center")
    fig.text(.045,.07,"Warm CPU searches on three electronics volumes. Indexing, model loading and Gemini are excluded.",fontsize=9)
    fig.savefig(OUT/"week10.png",dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    chart(check())
