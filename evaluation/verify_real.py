"""Verify the Week 8 corpus offline without invoking a model."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent
COUNTS = {"factual":20, "conceptual":20, "visual":20, "multi-page":15,
          "follow-up":10, "unanswerable":15}


def verify(render=False):
    rows = json.loads((ROOT/"real_benchmark.json").read_text())
    inventory = json.loads((ROOT/"real_inventory.json").read_text())
    assert Counter(q["category"] for q in rows) == COUNTS
    assert Counter(q["split"] for q in rows) == {"dev":60,"test":40}
    lookup = {q["id"]:q for q in rows}
    assert len(lookup) == len(rows) == len(set(q["question"] for q in rows))
    assert len({b["sha256"] for b in inventory}) == len(inventory) == 5
    assert {q["book"] for q in rows} == {b["book"] for b in inventory}
    images = set()
    for book in inventory:
        pdf = ROOT/book["pdf"]
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == book["sha256"]
        with pymupdf.open(pdf) as doc:
            assert len(doc) == book["page_count"]
            assert book["edition"] in " ".join(doc[2].get_text().split())
            assert book["license"] in " ".join(doc[book["license_page"]-1].get_text().split())
            full = " ".join(" ".join(p.get_text().split()) for p in doc).casefold()
            for q in (item for item in rows if item["book"] == book["book"]):
                assert q["split"] == book["split"] and q["pdf"] == book["pdf"]
                assert q["question"] and q["reference"]
                n = q["screenshot_page"]
                assert 1 <= n <= len(doc)
                img = ROOT/q["screenshot"]
                if img not in images:
                    pix = doc[n-1].get_pixmap(matrix=pymupdf.Matrix(1.75,1.75))
                    if render:
                        img.parent.mkdir(exist_ok=True,parents=True)
                        pix.save(img)
                    images.add(img)
                assert img.name == f"{book['book']}-{n}.png"
                expected = doc[n-1].get_pixmap(matrix=pymupdf.Matrix(1.75,1.75))
                assert pymupdf.Pixmap(str(img)).samples == expected.samples, q["id"]
                if q["category"] == "unanswerable":
                    assert not q["pages"]
                    assert q["refusal_check"]["missing_term"].casefold() not in full, q["id"]
                else:
                    assert n in q["pages"]
                    assert all(1 <= i <= len(doc) and doc[i-1].get_text().strip() for i in q["pages"])
                    assert (len(set(q["pages"])) > 1) == (q["category"] == "multi-page")
                assert bool(q["history"]) == (q["category"] == "follow-up")
                for h in q["history"]:
                    parent = lookup[h["id"]]
                    assert parent["book"] == q["book"] and parent["split"] == q["split"]
                    assert (parent["question"],parent["reference"]) == (h["question"],h["answer"])
    print(f"Verified {len(rows)} items, {len(images)} unique page images and {len(inventory)} PDFs.")


if __name__ == "__main__":
    verify("--render" in sys.argv)
