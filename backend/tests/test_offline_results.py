import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "evaluation"


def test_paired_offline_results():
    questions = json.loads((ROOT / "benchmark.json").read_text())
    held = {q["id"]:q for q in questions if q["split"] == "test"}
    with (ROOT/"results/test.csv").open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 80
    assert {(r["id"],r["mode"]) for r in rows} == {
        (qid,mode) for qid in held for mode in ("diagram_text","diagram_text_plus_search")}
    for r in rows:
        assert r["engine"] == "offline_rules_v1" and not r["gemini_tokens"]
        assert int(r["supported"]) <= int(r["citations"])
        assert float(r["elapsed_ms"]) >= 0
        if r["mode"] == "diagram_text":
            assert not json.loads(r["retrieved_pages"])
        else:
            assert len(json.loads(r["retrieved_pages"])) == 5
        assert bool(r["correct"]) == bool(held[r["id"]]["pages"])
        assert bool(r["correct_refusal"]) != bool(r["correct"])
