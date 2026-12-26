# Retrieval evaluation

Run from the repository root in the Python 3.11 environment.

```powershell
.\.venv\Scripts\python.exe -m pip install -r evaluation/requirements.txt
.\.venv\Scripts\python.exe -m evaluation.evaluate_retrieval
```

The five original fictional handbooks are included. To regenerate them and the answer key, run `python -m evaluation.build_benchmark`. All page references are one-based. The 100 questions cover 30 facts, 20 concepts, 20 diagram readings, 15 multi-page answers and 15 unsupported requests. Museum, Garden and Theatre supply 60 development items. Library and Observatory supply the 40 reserved items. Splitting by PDF keeps each activity together. Repeated question patterns and short, consistent documents make this a controlled test. Scores may be substantially lower on real textbooks. The diagram questions test retrieval of pages containing labelled figures, not visual reasoning.

## Measurement

The evaluator extracts only development PDFs and builds fresh SQLite/FAISS indexes using the production tokenizer and embedding model. It tests 100, 150 and 200 tokens, 40 overlap, and three or five passages. The same index serves both depths for each size. Query text comes directly from the benchmark without labels or conversation history. Model loading, PDF ingestion, index building, HTTP and generation are excluded. Warm search includes SQLite, question embedding, FAISS and passage lookup. The CPU run uses two Torch threads and a deterministic shuffle.

Each setting has 180 timing samples from three runs of 60 questions. The 95th percentile is reported in milliseconds. Ranking uses the first replicate of each question. For each of 51 answerable questions, recall equals the number of distinct supporting pages returned divided by the number expected. The mean gives each question equal weight. The nine unsupported questions do not contribute to page recall. Select the highest recall and break ties by lower p95. Timing varies across runs and hardware.

## No-answer policy

Test the highest cosine score against each candidate threshold. Keep a result when the score is at least the cutoff. Balanced accuracy averages the answerable acceptance rate and the unsupported rejection rate. The unconstrained optimum is recorded for comparison. The preferred threshold maximises balanced accuracy subject to refusing at most 5% of answerable questions. Equal scores favour the lower threshold. Gated recall counts false refusals as zero. This simulates a search policy, not an assessment of Gemini's answers.

## Files

- `benchmark.json` contains questions, references, categories, splits and page numbers.
- `results/dev_queries.csv` contains individual timings, ranked pages, top cosine scores and decisions. Filter repeat to zero for grading.
- `results/dev.csv` contains six configurations sorted by selection order.
- `results/candidate.json` is regenerated on each run. The separate `frozen.json` preserves the original selection for final testing.


## Frozen development run

| Tokens | Passages | Page recall | p95 (ms) |
|---:|---:|---:|---:|
| 200 | 5 | 100% | 39.50 |
| 100 | 5 | 100% | 40.40 |
| 200 | 3 | 100% | 40.81 |
| 150 | 3 | 99.02% | 35.38 |
| 100 | 3 | 99.02% | 37.88 |
| 150 | 5 | 99.02% | 38.29 |

The selected 200-token, five-passage setting matches the backend defaults. The p95 margin among tied configurations is small. At a cutoff of 0.43626222 the system withheld one of 51 answerable items and three of nine unsupported items. Page recall after this filter was 98.04%. Six unsupported items still passed. Week 7 applies this frozen threshold to both evaluation and live document questions. Its suitability for real textbooks remains to be checked.
