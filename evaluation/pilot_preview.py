"""Static review of public pilot inputs. This file contains no network code."""
from html import escape
from pathlib import Path
import json


def write_preview(path,records):
    header = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'">
<title>Wizual | Offline pilot</title>
<style>
body{font:16px/1.55 system-ui;color:#18314a;background:#f3f6f8;max-width:1050px;margin:36px auto;padding:0 18px}
h1{font: bold 38px Georgia;margin:12px 0}h2{font-size:22px;line-height:1.3}
article{background:white;border:1px solid #d7e1e7;border-radius:16px;padding:24px;margin:26px 0;display:grid;grid-template-columns:minmax(0,38%) 1fr;gap:28px}
img{width:100%;border:1px solid #e0e1eb}b,summary,a{color:#076b66}summary{cursor:pointer;padding:7px 0}
small{font-weight:700;letter-spacing:.06em;color:#50657b}details p{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:700px){article{display:block}}
</style><main><small>WIZUAL &nbsp; / &nbsp; WEEK 9 &nbsp; / &nbsp; OFFLINE</small>
<h1>What would Gemini receive?</h1>
<p>Five questions · Eleven request previews · No API calls</p>
<p>Each comparison uses the same screenshot. Only the retrieval variants include accepted passages.
The reference answer is for grading and stays out of the request. Click a screenshot to enlarge it.</p>"""
    cards=[]
    for q,info,ctx in records:
        img="../"+q["screenshot"]
        label="Passages included" if info["accepted"] else "Below cutoff · no passages included"
        body=[f'<article><a href="{img}"><img alt="PDF page {q["screenshot_page"]}" src="{img}"></a><section>',
              f'<small>{q["id"]} &nbsp; / &nbsp; {q["category"].upper()}</small>',
              f'<h2>{escape(q["question"])}</h2><b>{label}</b>',
              f'<p>Highest similarity {info["top_score"]:.4f} · Retrieved pages {info["retrieved_pages"]}</p>']
        if ctx["history"]:
            body.append("<details><summary>Extra history variant only</summary>")
            for h in ctx["history"]:
                body.append(f'<p>{escape(h["question"])}<br>{escape(h["answer"])}</p>')
            body.append("</details>")
        for n,p in zip(json.loads(info["pages"]),ctx["excerpts"]):
            body.append(f'<details><summary>Page {n} · excerpt</summary><p>{escape(p["text"])}</p></details>')
        body.append(f'<details><summary>Grading key · local only</summary><p>{escape(q["reference"])}<br>Evidence pages {q["pages"]}</p></details></section></article>')
        cards.append("".join(body))
    Path(path).write_text(header+"".join(cards)+"</main></html>",encoding="utf8")
