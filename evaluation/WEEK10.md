# Week 10 | Hybrid search and reranking

**Choose reranking with follow-up context when page coverage matters most.** It retrieved 79.4% of supporting pages, a 16.7 percentage point gain over dense search. P95 rose from 62 ms to 1.40 seconds. The faster dense path remains the interactive default. The development comparison ran entirely locally on 60 questions from DC, AC and Semiconductors. No answer generation was measured.

![Development comparison](results/week10.png)

| Search | Recall@5 | MRR@5 | Follow-ups found | False refusals | Correct refusals | P95 ms | Reranking p95 ms | Cutoff |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dense | 62.7% | .513 | 2/6 | 2/51 | 6/9 | 62 | — | .449677 |
| BM25 | 64.7% | .554 | 3/6 | 2/51 | 2/9 | 7 | — | 8.957399 |
| Hybrid | 66.7% | .527 | 2/6 | 2/51 | 5/9 | 103 | — | .028571 |
| Reranked | 75.5% | .609 | 3/6 | 1/51 | 7/9 | 1391 | 1331 | .007057 |
| Reranked with context | 79.4% | .661 | 5/6 | 1/51 | 7/9 | 1397 | 1351 | .008669 |

## Try the optional mode

The Downloads environment already has the keyword dependency and both cached models. On a clean installation follow [backend setup](../backend/README.md) and install evaluation/requirements.txt to reproduce the report. The first advanced search on a new machine needs the pinned cross-encoder download. Allow time for first use. If the extension times out during startup, retry after the model loads.

Stop the existing backend with Ctrl+C if running. In PowerShell at the project root run

```powershell
$env:DIAGRAMAI_SEARCH = "rewritten"
.\.venv\Scripts\python.exe -m backend
```

Reload the unpacked extension, refresh the study tab and reconnect using the new token. The optional profile uses the original question and, for short turns under 80 characters, the last completed exchange for the same book. The extension cannot reliably identify a topic change, so unrelated short turns can bring in unwanted context. Start a fresh chat to clear it. To restore dense search stop the server, run `Remove-Item Env:DIAGRAMAI_SEARCH` in that shell and restart. The original Week 7 dense cutoff remains unchanged for continuity. The dense cutoff in the table is a development estimate.

## What changed

BM25 uses case-folded terms and preserves technical identifiers. The hybrid path combines up to 60 hits per engine using the sum of 1/(60 + rank), with ranks starting at one. The cross-encoder scores the best 20 distinct candidates using cross-encoder/ms-marco-MiniLM-L-6-v2 with sigmoid output. The top five are returned. Scores have different scales and cannot be compared directly. Rewriting adds the prior question and answer before search and reranking. The six follow-ups use the benchmark's prior exchange. The other 54 queries had identical ranked positions in both reranked variants.

- DC-04 (SPICE) moved from a dense miss to first place on PDF page 75.
- AC-03 (RMS) moved from a dense miss to fourth with keywords and second after reranking. BM25 missed AC-04 (reactance), where dense search found the page at rank four.
- AC-16 (alternator orientation) reached rank one with context. DC-17 (component resistance) reached rank two. DC-16 (branch resistance) still missed page 151 in every method. A label such as R3 can recur in unrelated diagrams.

## Reproduce and audit

Run `python -m evaluation.evaluate_retrieval --week10` followed by `python -m evaluation.week10_report`. Omit the flag to run the earlier synthetic benchmark. The new comparison uses the [Week 8 development split](real/development.md). The final books remain reserved. The [summary](results/week10.csv), [per-question ranks and timing](results/week10_queries.csv), [reciprocal ranks](results/week10_first_hits.csv) and [selected settings](week10_settings.json) are saved separately.

Each answerable question contributes its fraction of distinct required pages found and the reciprocal rank of the first hit, zero on a miss. Both metrics are measured before filtering. For each method the top-score cutoff maximises balanced accuracy while rejecting at most 5% of answerable queries. Ties favour the lower cutoff. The same development set supplied tuning and measurement, so the refusal rates are exploratory. With nine unsupported items even one decision materially changes the rate.

Timings cover a shuffled warm search per method and question on four CPU threads, including query processing, database retrieval as applicable and ranking. Excluded are model and keyword-index construction, browser, network and generation. The service may incur additional setup costs. The reranker timing is nested inside the total. Quantiles are calculated independently. The three FastAPI checks DC-04, AC-16 and SEMI-16 all returned the expected page first with the optional profile.
