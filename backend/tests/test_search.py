import sqlite3

from backend import main
from backend.services.chunker import chunks
from backend.services.embeddings import get_model
from .test_upload import book, client, upload

CASES = [
    ("Roots absorb water from the soil.", "How do plants take in moisture?"),
    ("Leaves exchange gases through stomata.", "Where does gas exchange occur in a leaf?"),
    ("Chlorophyll absorbs sunlight.", "Which pigment captures light?"),
    ("Pollen is transported by bees.", "Which insects carry pollen?"),
    ("Seeds germinate in warm moist conditions.", "What helps seeds sprout?"),
    ("Electric current is measured in amperes.", "What unit measures current?"),
    ("Voltage is the potential difference between two points.", "What is electric potential difference?"),
    ("Resistance opposes current flow.", "What restricts the flow of electricity?"),
    ("Copper is a good electrical conductor.", "Which metal conducts electricity well?"),
    ("A fuse melts to break an overloaded circuit.", "What protects circuits from overload?"),
]


def test_overlap():
    text = " ".join(["cat"] * 361)
    parts = list(chunks([(3, text)], get_model().tokenizer))
    assert [(p, len(t.split())) for p, t in parts] == [(3, 200), (3, 200), (3, 41)]


def test_search(client, monkeypatch):
    def search(doc, question):
        return client.post("/retrieve", json={"document_id": doc, "question": question})

    assert search("a" * 32, "missing").status_code == 404
    assert search("a" * 32, " ").status_code == 422
    for start in (0, 5):
        texts = [t for t, _ in CASES[start:start + 5]] + ["Appendix and bibliography."]
        doc = upload(client, book(*texts)).json()["document_id"]
        for i, (_, question) in enumerate(CASES):
            rows = search(doc, question).json()["passages"]
            assert len(rows) == 5
            assert all(r["document_id"] == doc and r["text"] == texts[r["page_number"] - 1]
                       and r["chunk_id"].startswith(doc + ":") for r in rows)
            assert rows == sorted(rows, key=lambda r: -r["score"])
            if start <= i < start + 5:
                rank = [r["page_number"] for r in rows].index(i - start + 1) + 1
                print(question, rank)
        with sqlite3.connect(main.DB_PATH) as db:
            assert db.execute("SELECT count(*) FROM passages WHERE document_id=?", (doc,)).fetchone()[0] == 6
    monkeypatch.setattr("backend.services.vector_store.chunks", None)
    assert search(doc, question).json()["passages"] == rows

def test_management(client):
    assert client.get("/documents").json() == []
    doc = upload(client, book("A cell contains DNA.")).json()["document_id"]
    url = "/documents/" + doc
    assert client.get(url + "/status").json()["status"] == "extracted"
    assert client.post(url + "/index", json={}).json()["status"] == "ready"
    assert client.get("/documents").json()[0]["document_id"] == doc
    assert client.delete(url).status_code == 204
    assert client.get(url + "/status").status_code == 404
    assert client.post("/retrieve", json={"document_id": doc, "question": "DNA"}).status_code == 404
    with sqlite3.connect(main.DB_PATH) as db:
        for table in ("documents", "pages", "vector_indexes", "passages"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
