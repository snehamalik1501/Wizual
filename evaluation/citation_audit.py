"""Offline review of original paired citations. Never change the historical CSV."""
from pathlib import Path
import csv,json,unicodedata
from collections import Counter

ROOT=Path(__file__).parent/"results"
def norm(s):return " ".join(unicodedata.normalize("NFKC",s).split())

def audit():
    with (ROOT/"live_dev.csv").open(encoding="utf8") as f:
        rows=list(csv.DictReader(f))
    images={r["id"]:r for r in rows if r["status"]=="ok" and r["mode"]=="image"}
    records=[]
    for r in rows:
        i=r["id"]
        if r["mode"]!="retrieval" or r["status"]!="ok" or i not in images: continue
        if any(r[k]!=images[i][k] for k in ("version","settings","model","screenshot_sha256")): continue
        docs=json.loads((ROOT/"live_evidence"/f"{i}-retrieval.json").read_text())
        by_id={e["chunk_id"]:e for e in docs}
        for n,c in enumerate(json.loads(r["citations"]),1):
            doc=by_id.get(c.get("id"),{})
            q=c.get("quote","")
            src=doc.get("text","")
            if not doc: category="unknown_id"
            elif not q.strip(): category="empty_quote"
            elif q in src:category="verbatim"
            elif " ".join(q.split()) in " ".join(src.split()):category="whitespace_only"
            elif norm(q) in norm(src):category="unicode_or_spacing"
            elif any(norm(q) in norm(e["text"]) for e in docs):category="different_passage"
            else:category="quote_mismatch"
            records.append(dict(id=i,number=n,page=doc.get("page_number",""),classification=category,
                claim=c["claim"],quote=q,reference_review=r["rationale"]))
    with (ROOT/"citation_audit.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=records[0])
        w.writeheader()
        w.writerows(records)
    print(Counter(x["classification"] for x in records))

if __name__=="__main__":audit()
