import math
import sqlite3
from types import SimpleNamespace

import pandas as pd
import pytest

from backend.services import ranking
from backend.services.retriever import compare_search
from evaluation.evaluate_retrieval import grade_hits, summarize_week10


def row(i):
    return dict(chunk_id=f"book:{i}",document_id="book",page_number=i,text=f"item {i}",score=10.)


def test_terms_and_history():
    assert ranking.tokens("RMS, SPICE and 4.7 kΩ") == ["rms","spice","4.7","kω"]
    q = "What resistance does that branch have?"
    assert ranking.rewrite(q,[]) == q
    context = [{"question":"Which resistor?", "answer":"R3"}]
    assert "R3" in ranking.rewrite(q,context)
    assert len(ranking.rewrite(q*100,context)) <= 2000


def test_keyword_isolation(tmp_path):
    dbfile = tmp_path/"test.db"
    with sqlite3.connect(dbfile) as db:
        db.execute("CREATE TABLE passages(position,page_number,text,document_id)")
        db.executemany("INSERT INTO passages VALUES (?,?,?,?)",
                       [(0,1,"RMS voltage","a"),(1,2,"RMS","b"),(2,3,"wire","a"),(3,4,"circuit","a")])
    index = ranking.Keywords(dbfile,"a")
    assert [r["page_number"] for r in index.search("RMS",5)] == [1]
    assert index.search("absent",5) == []
    with pytest.raises(ValueError):
        compare_search(dbfile,"b","RMS","hybrid",index)


def test_reciprocal_rank_fusion():
    first = [row(1),row(2)]
    out = ranking.fuse(first,[row(3),row(2)])
    assert out[0]["chunk_id"] == "book:2"
    assert out[0]["score"] == pytest.approx(2/62)
    assert out[1]["score"] == pytest.approx(1/61)
    assert first[0]["score"] == 10
    assert len(ranking.fuse([row(i) for i in range(50)])) == 20


def test_rerank_twenty_to_five(monkeypatch):
    def predict(pairs,**kwargs):
        assert len(pairs) == 20
        assert all("R3" in q for q,_ in pairs)
        return list(range(20))
    monkeypatch.setattr(ranking,"cross_encoder",lambda:SimpleNamespace(predict=predict))
    monkeypatch.setattr("backend.services.retriever.retrieve",
                        lambda *a,**kw:[row(i) for i in range(60)])
    kw = SimpleNamespace(doc_id="book",search=lambda q,n:[])
    hits,ms = compare_search(None,"book","Which?","rewritten",kw,
                             [{"question":"What resistor?", "answer":"R3"}])
    assert [r["page_number"] for r in hits] == [19,18,17,16,15]
    assert ms >= 0


def test_recall_mrr_and_independent_cutoffs():
    assert grade_hits([1,2,2,3,4],[2,5]) == (.5,.5)
    assert grade_hits([1],[2]) == (0,0)
    assert math.isnan(grade_hits([1],[])[0])
    frame = pd.DataFrame([dict(method=m,score=s*scale,ms=10,rerank_ms=2,category="follow-up",
                               recall=r,rr=r)
                          for m,scale in [("a",1),("b",100)] for s,r in [(0.5,1),(0.1,float("nan"))]])
    result = summarize_week10(frame)
    assert result.threshold.tolist() == [0.5,50]
    assert result.correct_refusals.tolist() == [1,1]
    assert result.false_refusals.tolist() == [0,0]
