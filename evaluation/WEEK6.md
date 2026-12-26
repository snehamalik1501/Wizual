# Week 6 | Offline comparison

The two reserved manuals supply 40 test questions. Both runs use the same three text labels from the diagram region on the corresponding PDF page. The second run also supplies up to five passages from the selected book, subject to the frozen similarity cutoff. The reader is a deterministic parser tailored to the fictional handbook templates. It sees the question and evidence. The answer key is used only for grading.

| Input | Correct on answerable items | Correct refusals | Supported citations | p95 local time |
| --- | ---: | ---: | ---: | ---: |
| Diagram labels | 12/34 | 6/6 | None issued | 0.03 ms |
| Labels and local search | 33/34 | 6/6 | 21/21 | 63.67 ms |

[Paired records](results/test.csv) contain the answer, timing, ranked pages, scores and decision for each run. [Summary](results/offline_summary.csv) gives the aggregates. Each ID maps to the [answer key](benchmark.json). Timing begins after reading the labels and building the index. It includes question embedding and retrieval when enabled. The baseline only runs string rules. No Gemini requests were made. Token usage is blank. These figures cannot establish visual comprehension, Gemini accuracy or production latency.

Correctness requires an exact answer after normalising case and whitespace. Refusal means the reader returned insufficient evidence. Citation checks require the expected page and the extracted fact in both that page and the reference. Only the retrieved part of a combined answer receives a citation. This checks literal support for templated facts. No independent human or model grading was performed. The reader rejects unfamiliar question forms, including all six unsupported examples.

## Three cutoff errors

| Item | Observation | Cause and follow-up |
| --- | --- | --- |
| Library-1-065 | Pages 2 and 1 ranked first and second. A top score of 0.3814 blocked both. | The gate lost a valid two-page answer. Evaluate separate subqueries for the card and destination on development data. |
| Library-2-072 | A question asking who designed journal binding scored 0.5163. Pages 4 and 3 describe the process. | Topic similarity admitted evidence without a designer. Check that a cited sentence identifies a person. |
| Observatory-1-086 | A duration question scored 0.5471 on star tracing. Pages 1 and 2 lack a duration. | The gate accepted the activity match. Require an explicit duration before answering a time question. |

The last two are retrieval false positives. The rule-based reader still refused them. No settings were changed after inspecting the held-out data.

## Reproduce from the repository root

Use the Python 3.11 [installation instructions](../backend/README.md) and install the evaluation dependencies. MiniLM must already be cached for offline use.

```powershell
.\.venv\Scripts\python.exe -m pip install -r evaluation/requirements.txt
$env:HF_HUB_OFFLINE = "1"
.\.venv\Scripts\python.exe -m evaluation.evaluate_answers
.\.venv\Scripts\python.exe -m pytest -q
node --test tests/grounding.test.cjs
```

## Recreate the silent demo

The 90-second video uses nine timed browser captures of the Ask panel in a Chromium harness. The harness replays locally retrieved Library.pdf passages and substitutes scripted responses for Gemini. It does not install the extension in your profile. The first question opens the purple card citation on page 1. The second asks for a duration absent from the manual. Regenerating with Week 7 shows the weak-evidence warning before sharing. No PDF is sent externally.

With Node.js, FFmpeg and the Python environment above, run the following in PowerShell. The first two commands install tools and require network access on first use.

```powershell
npm.cmd install --prefix .demo-tools playwright@1.66.1
 .\.demo-tools\node_modules\.bin\playwright.cmd install chromium --only-shell
$env:NODE_PATH = (Resolve-Path .demo-tools/node_modules).Path
.\.venv\Scripts\python.exe -m evaluation.demo_data .demo-tools/demo.json
node evaluation/demo.cjs .demo-tools Wizual-offline-demo.mp4
```

The fresh Windows Python environment used pinned packages and an existing MiniLM cache. A live Gemini comparison, live Chrome installation and manual grading remain untested.
