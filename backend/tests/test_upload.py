import sqlite3

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend import main


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DIAGRAMAI_TOKEN", "test")
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "test.db")
    with TestClient(main.app, headers={"Authorization": "Bearer test"}) as api:
        yield api


def book(*texts):
    with pymupdf.open() as pdf:
        for text in texts:
            page = pdf.new_page()
            if text:
                page.insert_text((50, 50), text)
            else:
                page.insert_image(page.rect, stream=pdf[0].get_pixmap().tobytes())
        return pdf.tobytes()


def upload(client, data, name="book.pdf", mime="application/pdf"):
    return client.post("/documents/upload", files={"file": (name, data, mime)})


def test_auth(client, monkeypatch):
    assert client.get("/health").json() == {"status": "ok"}
    client.headers.clear()
    assert client.get("/health").status_code == 401
    assert upload(client, b"").status_code == 401
    monkeypatch.delenv("DIAGRAMAI_TOKEN")
    assert client.get("/health").status_code == 503


def test_pages(client):
    first = upload(client, book("Roots absorb water.", "", "Leaves exchange gases."))
    second = upload(client, book("Current is measured in amperes."), "physics.pdf")
    assert first.status_code == second.status_code == 201
    assert first.json()["needs_ocr"] == [2]
    assert first.json()["warnings"]
    assert first.json()["document_id"] != second.json()["document_id"]
    with sqlite3.connect(main.DB_PATH) as db:
        assert db.execute("""
            SELECT name,page_number,text,needs_ocr FROM documents
            JOIN pages ON documents.id=pages.document_id ORDER BY name,page_number
        """).fetchall() == [
            ("book.pdf", 1, "Roots absorb water.", 0),
            ("book.pdf", 2, "", 1),
            ("book.pdf", 3, "Leaves exchange gases.", 0),
            ("physics.pdf", 1, "Current is measured in amperes.", 0),
        ]


def test_rejections(client, monkeypatch):
    assert upload(client, b"", "text.txt").status_code == 415
    assert upload(client, b"", mime="text/plain").status_code == 415
    for data in (b"", b"fake", b"%PDF-1.7 broken"):
        assert upload(client, data).status_code == 422
    assert "OCR" in upload(client, book("")).json()["detail"]
    monkeypatch.setattr(main, "MAX_BYTES", 20)
    assert upload(client, b"x" * 21).status_code == 413
    assert not main.DB_PATH.exists()
