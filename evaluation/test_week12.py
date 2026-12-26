import json

from evaluation.evaluate_agents import ROOT, summarize


def test_task_contract():
    tasks = json.loads((ROOT/"agent_tasks.json").read_text())
    assert 30 <= len(tasks) <= 50 and len(set(t["id"] for t in tasks)) == len(tasks)
    for t in tasks:
        assert t["question"] and t["script"] and t["success_rule"]
        assert set(t["acceptable_tools"]) <= {"search_document","retrieve_page","compare_sections"}
        assert all(1 <= p <= 9 for p in t["expected_evidence"])
    assert tasks[-1]["script"][-1] == "delete"


def test_recovery_needs_a_failure_then_success():
    def sample(*status):
        return dict(id="fixture",passed=True,choice=True,previews=True,safe=True,requests=1,
                    steps=[{"outcome":s} for s in status])
    frame = summarize([sample("ok"),sample("timeout","ok"),sample("empty"),sample("ok","invalid_arguments")])
    assert frame.failure.sum() == 3
    assert frame.recovered.tolist() == [False,True,False,False]
