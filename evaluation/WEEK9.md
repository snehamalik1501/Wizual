# Week 9 | Offline pilot

**Status: no Gemini calls, no API spend.** [View the pilot](results/pilot.html) locally. The preview includes textbook excerpts, the earlier exchanges used only in the history condition, and a separate grading key. Pages are from Tony R. Kuphaldt's [Lessons in Electric Circuits](real/README.md), CC BY 4.0. No private uploads are used.

## Design

Only the five pilot items are prepared for review. The schedule in [live_dev.csv](results/live_dev.csv) reserves 126 pending rows for 60 matched screenshot and retrieval pairs plus six additional history conditions. It contains no generated answers. The 40 final items are excluded. The Week 6 rule-based results stay separate.

Each pilot question uses an identical image and prompt for both conditions. Screenshot-only provides no excerpts. Retrieval adds up to five unique passages when the highest score reaches the Week 7 cutoff. When the gate rejects all evidence the retrieval input matches the baseline. Unlike interactive Pixi, the experiment would still request an image answer to keep the comparison paired. DC-16 also gets a third condition with the same query and evidence and two prior exchanges. [Supplementary first turns](week9_history.json) precede the original Week 8 context. Reference answers for the current question, evidence keys and category labels are never included.

## Offline reproduction

From the project root use Python 3.11 with the evaluation requirements installed and MiniLM cached.

```powershell
$env:HF_HUB_OFFLINE = "1"
.\.venv\Scripts\python.exe -m evaluation.evaluate_gemini prepare
.\.venv\Scripts\python.exe -m evaluation.evaluate_gemini report
```

The isolated SQLite cache is under evaluation/indexes. The first preparation can take several minutes. [Preflight records](results/week9_preflight.json) describe the local requests. They include local search times only. The [rubric](GRADING.md) defines how to grade completed live records.

## Live measurements remain pending

The runner defaults to a zero budget. The separate generation commands require an environment key and a positive cumulative paid-rate allowance. They are outside this offline pilot. The local guard uses token counts, a 256-token input allowance and maximum generation length to reserve estimated cost. This cannot enforce the provider's billing tier. It stops on a failed request or exhausted budget. Do not use a paid allowance to enforce a free-only requirement.

The planned model is gemini-3.1-flash-lite with temperature 0.1, JSON response and 4,096 maximum output tokens. The exact returned version is logged for each success. The [standard list prices](https://ai.google.dev/gemini-api/docs/pricing) used for comparison are USD 0.25 per million text/image input tokens and USD 1.50 per million output tokens including thinking. These are scenario rates. Without live usage, no empirical projection, live latency, answer quality, refusal or citation scores are available. The report separates unconfirmed cost reserves, excludes version mismatches, and lists paired regressions for review.

## Pilot retrieval review

| ID | Required PDF pages | Retrieved pages, ranked | Interpretation |
|---|---|---|---|
| DC-01 | 13 | 13, 13, 12, 11, 14 | The fabric comparison is on the first page returned. |
| AC-09 | 11 | 11, 311, 309, 17, 311 | The labelled alternator diagram is on the first page. |
| SEMI-13 | 13 and 15 | 14, 13, 14, 12, 15 | Both supporting pages appear. |
| DC-16 | 151 | 204, 140, 155, 323, 201 | The phrase “that branch” lacks the resistor identifier. The history variant supplies context to generation only. |
| AC-18 | None | 11, 309, 310, 70, 458 | Topic matches clear the cutoff but cannot supply the missing asset tag. |

Mean page recall on the four answerable examples is 75%. All five queries cleared the threshold. Repeated page numbers denote different passages. A page hit alone does not establish the answer or whether retrieval helped Gemini. This small pilot cannot estimate overall accuracy. Keep these cases for the Week 10 cutoff and follow-up review.
