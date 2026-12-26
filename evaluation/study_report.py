"""Score the fixed station fixture without model calls. Never infer support from quote presence alone."""
import csv
import json
import re
from pathlib import Path
from collections import Counter
from .live_study import FACTS, NAMES, VALUES, OUT, MODEL, tasks

def assess(claim, quote, expected):
    name=NAMES[expected-1]
    value=str(VALUES[expected-1])
    # Closed-world check for this particular inventory relation only.
    def relation(s):
        return (name.lower() in s.lower() and re.search(r"\bbatter(?:y|ies)\b",s,re.I)
                and re.findall(r"\d+",s)==[value] and not re.search(r"\b(no|not|never|less|more|except)\b",s,re.I))
    return bool(relation(claim) and relation(quote))

def score(r):
    cat=r["category"]
    pages=r["expected"]
    t=r["tools"]
    names=[x["name"] for x in t]
    answer=r.get("answer",{})
    raw=answer.get("raw",{}).get("claims",[])
    exact=supported=0
    for claim in raw:
        match=re.fullmatch("P([1-5])",claim.get("id",""))
        if not match or int(match[1])>len(r["matches"]):continue
        entry=r["matches"][int(match[1])-1]
        q=claim.get("quote","")
        if len(q.strip())<12 or q not in entry["text"]:continue
        exact+=1
        supported+=int(entry["page_number"]==pages[0] and assess(claim["text"],q,pages[0]))
    chosen={"direct":[],"search":["search_document"],"page":["retrieve_page"],
            "compare":["compare_sections"],"quiz":["compare_sections"],
            "multi":["search_document","compare_sections"],
            "recovery":["retrieve_page","retrieve_page"]}[cat]
    selection=names==chosen
    source_pages=set(x["page_number"] for x in answer.get("sources",[]))
    numbers=set(re.findall(r"\d+",re.sub(r"Textbook \[\d+\]","",answer.get("answer",""))))
    correct=set(pages)<=source_pages and all(str(VALUES[n-1]) in numbers for n in pages)
    if cat=="quiz":
        correct=correct and len(answer.get("cards",[]))==3
    if cat=="recovery":
        correct=correct and [x["outcome"] for x in t]==["empty","ok"]
    if cat=="direct": correct=bool(supported and supported==len(raw))
    calls=r["calls"]
    return dict(id=r["id"],category=cat,question=r["question"],expected=pages,tools=names,
        selection=int(selection),complete=int(correct and selection and not r.get("error")),
        citations=len(raw),exact=exact,supported=supported,attempts=len(calls),
        tokens=sum(x.get("tokens") or 0 for x in calls),ms=sum(x["ms"] for x in calls),
        error=r.get("error",""),answer=answer.get("answer",""),quiz=answer.get("cards",[]))

def report():
    records=[json.loads(p.read_text(encoding="utf8")) for p in sorted(OUT.glob("[0-9][0-9].json"))]
    assert len(records)==len(list(tasks())) and all(x.get("error")!="inflight" for x in records)
    rows=[score(x) for x in records]
    with (OUT.parent/"study_scores.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    def sums(group):
        return {k:sum(x[k] for x in group) for k in ["selection","complete","citations","exact","supported","attempts","tokens"]}
    summary={"model":MODEL,"direct":sums(rows[:20]),"agent":sums(rows[20:]),
             "statuses":dict(Counter(str(c["status"]) for r in records for c in r["calls"])),
             "categories":{cat:sums([r for r in rows if r["category"]==cat]) for cat in sorted({r["category"] for r in rows})}}
    (OUT.parent/"study_summary.json").write_text(json.dumps(summary,indent=2))
    print(summary)
if __name__=="__main__": report()
