from backend.services import retriever, ranking
from backend.services.settings import ADVANCED_THRESHOLD
from .test_upload import client, book, upload


def test_opt_in_search_and_cleanup(client, monkeypatch):
    monkeypatch.setenv("DIAGRAMAI_SEARCH","rewritten")
    doc = upload(client,book("Current passes through R3.","A voltage source." )).json()["document_id"]
    def fake(query, rows):
        assert query == "Which? Context: Which resistor? R3"
        return [dict(rows[0],score=ADVANCED_THRESHOLD)]
    monkeypatch.setattr(ranking,"rerank",fake)
    body = {"document_id":doc,"question":"Which? Which resistor?", "original":"Which?",
            "previous":{"question":"Which resistor?", "answer":"R3"}}
    response = client.post("/retrieve",json=body).json()
    assert response["accepted"] and response["method"]=="rewritten"
    assert response["rerank_ms"] >= 0
    assert retriever.keyword_index.cache_info().currsize == 1
    assert client.delete("/documents/"+doc).status_code == 204
    assert retriever.keyword_index.cache_info().currsize == 0
    assert client.post("/retrieve",json=body).status_code == 404
