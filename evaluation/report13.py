"""Rebuild a self-contained report from saved results without model calls."""
from pathlib import Path
import json
import pandas as pd

root = Path(__file__).parent / "results"
df = pd.read_csv(root/"final.csv")
assert len(df)==200 and not df.duplicated(["method","id"]).any()
runtime=json.loads((root/"final_runtime.json").read_text())
agent=json.loads((root/"agent_summary.json").read_text())
offline=pd.read_csv(root/"offline_summary.csv")
live=pd.read_csv(root/"live_dev.csv")
completed=live[live.status=="ok"]
def bar(n,d):
    return f'<meter min="0" max="{d}" value="{n}"></meter> {n}/{d}' if d else "No citations"

rows=[]
for method in ["dense","bm25","hybrid","reranked","rewritten"]:
    all_rows=df[df.method==method]
    assert len(all_rows)==40
    ok=all_rows[all_rows.failure.isna()]
    a=ok[ok.expected!="[]"]
    u=ok[ok.expected=="[]"]
    full=(a.recall==1)&a.accepted
    ms=ok.ms.quantile(.95)
    rows.append([method, f"{a.recall.mean():.1%}",bar(full.sum(),len(a)),bar((~u.accepted).sum(),len(u)),
                 f'<meter max="{df.ms.max()}" value="{ms}"></meter> {ms:.1f}',len(all_rows)-len(ok),f"${all_rows.cost_usd.sum()}"])
print(rows)
def table(cols,rows):
    return "<table><tr>"+''.join(f"<th>{v}</th>" for v in cols)+"</tr>"+''.join(
        "<tr>"+''.join(f"<td>{v}</td>" for v in row)+"</tr>" for row in rows)+"</table>"

html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Wizual | Local and Gemini comparison</title>
<style>body{font:17px/1.55 system-ui;color:#152d39;background:#f7faf9;margin:5% auto;padding:0 4%;max-width:1140px}
h1{font-size:2.3em;line-height:1.1}h2{margin-top:2em;color:#096660}table{width:100%;background:white;border-collapse:collapse;display:block;overflow:auto}
td,th{text-align:left;padding:.7em;border-bottom:1px solid #dae3e4;white-space:nowrap;width:20%}th{background:#153849;color:white;font-size:.85em}meter{width:70px;accent-color:teal}
small{letter-spacing:.15em;color:#086662;font-weight:bold}li{margin:1em 0} @media print{body{font-size:11px}table{display:table}meter{width:40px}}</style>
<small>WIZUAL &nbsp; / &nbsp; WEEK 13 &nbsp; / &nbsp; LOCAL AND GEMINI</small>
<h1>Can search find the evidence?</h1>
<p>Five methods on the same 40 held-out questions from Tony R. Kuphaldt’s <i>Lessons in Electric Circuits</i>, Digital and Reference volumes. The 34 answerable questions include comparisons that require both pages. Six questions have no supporting answer.</p>"""
html+=table(["Method","Recall@5","All pages + accepted","Correct refusals","p95 ms","Errors","API cost"],rows)
html+="""<p>Recall averages the fraction of required pages in five passages before applying the cutoff. The next column also requires acceptance and every expected page. Latency measures warm local search including reranking where applicable. Errors remain in final.csv and are excluded from quality and latency. API cost excludes local hardware and power.</p>
<p>Dense uses all-MiniLM-L6-v2. Hybrid combines dense and BM25. Reranked adds ms-marco-MiniLM-L-6-v2. Rewritten adds follow-up context. See final_lock.json, frozen.json, week10_settings.json and real_benchmark.json for the frozen inputs. The dense comparison uses its Week 10 cutoff.</p>
<h2>Three accepted or rejected searches worth inspecting</h2>
<ul><li><b>DIGI-17 · search miss.</b> The LED question about input B needs page 62. The rewritten search accepted pages 220, 220, 284, 69 and 59. Test adding the diagram’s gate label on development examples.</li>
<li><b>DIGI-14 · partial coverage.</b> The decimal 87 conversion requires pages 22 and 23. Page 24 occupied three slots and page 23 was missing. Test page diversity on development comparisons.</li>
<li><b>REF-06 · false refusal.</b> The capacitor question retrieved page 12 first. Its 0.00129 score fell below 0.00867. Check calibration on development questions before any future change.</li></ul>
<p>These failures occurred before generation or tool use. No final scores were used to adjust settings.</p>"""
html+=f"""<h2>One local benchmark process</h2><p>From script start with cached weights, dense ready in {runtime['dense_ready_s']:.2f} s and both models ready in {runtime['both_models_ready_s']:.2f} s. Peak process working set {runtime['peak_working_set_mib']:.1f} MiB. Timings depend on machine load. Source files are final_runtime.json and final.csv.</p>"""
html+=table(["Book","Passages","Index or load (s)","Reload (ms)","Reload writes"],[[k,v["passages"],round(v["initial_index_s"],2),round(v["reload_ms"],2),v["reload_writes"]] for k,v in runtime["books"].items()])
html+="<h2>Synthetic reader · earlier offline_summary.csv</h2><p>Deterministic reader on fictional handbooks. These answer and citation scores apply only to this separate benchmark.</p>"
html+=table(["Mode","Correct answers","Supported citations","Refusals","p95 ms"],[[r.mode,bar(int(r.correct),r.answerable),bar(r.supported,r.citations),bar(int(r.refusals),r.unsupported),round(r.p95_ms,3)] for r in offline.itertuples()])
html+="<h2>Live Gemini · live_dev.csv</h2>"+table(["Planned model","Pending development rows","Live answers","Held-out answer quality"],[[live.model.iloc[0],int(live.status.eq("pending").sum()),len(completed),"Unmeasured"]])
if len(completed):
    from .evaluate_gemini import paired
    matches=paired(completed.to_dict("records"))
    pilot=[]
    for mode,g in completed[completed.id.isin(matches.keys())].groupby("mode"):
        def graded(k):
            v=g[k].dropna()
            return f"{int(v.sum())}/{len(v)}" if len(v) else "N/A"
        pilot.append([mode,len(g),graded("correct"),graded("correct_refusal"),bar(int(g.supported.sum()),int(g.checked.sum())),round(g.total_ms.quantile(.95)),int(g.total_tokens.sum())])
    html+=table(["Mode","Calls","Correct","Refusals","Excerpt matches","p95 ms","Tokens"],pilot)
    errors=live[live.status=="failed"]
    html+=f"<p>{len(matches)} complete question pairs across three development textbooks. The history condition covers a subset of follow-ups. Codex checked answers against references and accepted correct mappings even if other components were listed. Excerpt matches require a supplied ID and a quotation matching after whitespace normalization. This check alone cannot establish factual support. No separate full claim audit was performed.</p>"
    html+=f"<p>Estimated Free tier cost $0. All returned answers used {int(completed.total_tokens.sum()):,} reported tokens. Failed calls have unknown usage. Missing responses were excluded from paired scores. The comparison cannot establish accuracy on the held-out books.</p>"
    if len(errors):
        html+=table(["Question","Mode","Failure","Elapsed ms"],[[r.id,r.mode,r.failure,round(r.total_ms)] for r in errors.itertuples()])
html+="<h2>Scripted agent · agent_summary.json</h2>"+table(["Offline tasks completed","Tool set match","Recovered failures","Live requests","API cost"],[[bar(agent["completed"],agent["tasks"]),bar(agent["tool_set_match"],agent["tasks"]),bar(agent["recovered"],agent["failure_tasks"]),agent["live_requests"],"$0"]])
(root/"final.html").write_text(html,encoding="utf8")
