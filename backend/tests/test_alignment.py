import math
import sqlite3

import pymupdf
import pytest

from backend import main
from backend.services import retriever
from backend.services.settings import THRESHOLD, TOP_K
from evaluation.evaluate_answers import search_document
from .test_upload import client, upload, book


@pytest.mark.parametrize("score,expected", [
    (math.nextafter(THRESHOLD, -math.inf), False),
    (THRESHOLD, True),
    (math.nextafter(THRESHOLD, math.inf), True),
])
def test_boundary(client, monkeypatch, score, expected):
    monkeypatch.setattr(retriever, "retrieve", lambda *args: [{"score": score}])
    body = {"document_id": "a"*32, "question": "threshold"}
    api = client.post("/retrieve", json=body).json()
    assert api == search_document(main.DB_PATH, "a"*32, "threshold")
    assert api["accepted"] is expected


def test_real_alignment_switch_and_delete(client):
    topic = "Plants absorb water through roots."
    a = upload(client, book(*([topic]*6 + ["Leaves", "Flowers", "Stems", "Bark"]))).json()["document_id"]
    b = upload(client, book("A circuit carries current."), "other.pdf").json()["document_id"]
    for doc in (a,b,a):
        body = {"document_id":doc,"question":topic}
        result = client.post("/retrieve",json=body).json()
        other = search_document(main.DB_PATH,doc,topic)
        assert result == other
        hits = result["passages"]
        assert len({r["text"] for r in hits}) == len(hits) == (TOP_K if doc == a else 1)
        assert all(r["document_id"] == doc for r in hits)
    assert client.delete("/documents/"+a).status_code == 204
    with sqlite3.connect(main.DB_PATH) as db:
        for table in ("pages","passages","vector_indexes"):
            assert db.execute(f"SELECT distinct document_id FROM {table}").fetchall() == [(b,)]


def test_missing_model(client,monkeypatch):
    doc = upload(client, book("Local text")).json()["document_id"]
    def unavailable():
        raise OSError("missing")
    monkeypatch.setattr(retriever, "get_model", unavailable)
    response = client.post("/retrieve",json={"document_id":doc,"question":"Local"})
    assert response.status_code == 503
    assert response.headers["X-DiagramAI-Error"] == "model_unavailable"


def test_invalid_documents_leave_no_records(client):
    with pymupdf.open() as pdf:
        pdf.new_page()
        blank = pdf.tobytes()
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        with pymupdf.open(stream=book("Raster only"),filetype="pdf") as source:
            page.insert_image(page.rect,stream=source[0].get_pixmap().tobytes())
        scan = pdf.tobytes()
    for data in (blank,scan,b"",book("broken")[:80]):
        assert upload(client,data).status_code == 422
    assert client.get("/documents").json() == []
