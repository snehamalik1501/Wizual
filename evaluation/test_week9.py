"""Offline tests. No generation calls or model downloads."""
import json
import pytest
from evaluation import evaluate_gemini as ev


def test_pairs_and_pilot():
    dev = ev.questions()
    planned = list(ev.make_rows(dev))
    assert len(planned)==126
    assert len([r for r in planned if r["id"] in ev.PILOT])==11
    assert not ev.paired(planned)
    for key,q in dev.items():
        bodies = [ev.request(q,m,[{"chunk_id":"A","text":"Example"}]) for m in ev.modes(q)]
        parts = [b["contents"][0]["parts"] for b in bodies]
        assert all(p[0]==parts[0][0] and p[2]==parts[0][2] for p in parts)
        ctx = [json.loads(p[1]["text"]) for p in parts]
        assert not ctx[0]["excerpts"] and not ctx[1]["history"]
        assert all(set(c)=={"question","history","excerpts"} for c in ctx)
        assert all(c["question"]==q["question"] for c in ctx)
        if q["history"]:
            assert len(ctx[2]["history"])==2 and ctx[2]["excerpts"]==ctx[1]["excerpts"]
            assert ev.HISTORY[key]["page"]==q["screenshot_page"]


def test_model_version_mismatch_excluded():
    rows = [dict(id="fixture",status="ok",mode=m,version=v) for m,v in
            [("image","a"),("retrieval","b")]]
    assert not ev.paired(rows)


def test_usage_and_refusal():
    payload = {"answer":"No evidence","refused":True,"citations":[]}
    data = {"usageMetadata":{"promptTokenCount":100,"totalTokenCount":150,
                             "candidatesTokenCount":30,"thoughtsTokenCount":20},
            "modelVersion":"test","candidates":[{"content":{"parts":[{"text":json.dumps(payload)}]}}]}
    r = {}
    ev.parse(data,r)
    assert r["estimated_usd"]==pytest.approx(.0001)
    assert r["refused"] and r["thinking_tokens"]==20


def test_no_spend_by_default(monkeypatch,tmp_path):
    monkeypatch.setattr(ev,"CSV",tmp_path/"live.csv")
    monkeypatch.setattr(ev,"OUT",tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY","fixture")
    with pytest.raises(SystemExit):
        ev.run("pilot")
    with pytest.raises(SystemExit):
        ev.run("full",float("nan"))


def test_empty_report_and_fixture_summary(tmp_path,monkeypatch):
    monkeypatch.setattr(ev,"OUT",tmp_path)
    assert ev.report([]) is None
    assert not (tmp_path/"live_summary.json").exists()
    rows = [dict(status="ok",id="fixture",mode=m,total_ms=ms,estimated_usd=.001,correct=c)
            for m,ms,c in [("image",10,1),("retrieval",40,0)]]
    ev.report(rows)
    report = json.loads((tmp_path/"live_summary.json").read_text())
    assert report["review_harm"]==["fixture"]
    assert report["by_mode"]["image"]["median_ms"]==10

