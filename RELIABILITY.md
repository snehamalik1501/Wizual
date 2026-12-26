# Wizual · live reliability review

Gemini 3.1 Flash-Lite ran on the previously confirmed free project. The original development CSV is unchanged. New calls used a fictional station inventory and public excerpts from Tony R. Kuphaldt’s Lessons in Electric Circuits, volume I (DC), CC BY 4.0. See evaluation/real_inventory.json. No personal uploads or held-out books were used. No paid fallback was used. Free tier is an account setting and cannot be enforced by the request body.

## Citation checks

| Sample | Raw verbatim | Exact spans after replay | Supported claims |
|---|---:|---:|---:|
| Original retrieval citations, 56 matched pairs | 11/59 | Not rescored | No complete independent review |
| Fresh station questions, 20 | 20/20 | 20/20 | 20/20 |
| Fresh DC questions, 10 | 4/12 | 12/12 | 11/12 |

The original 28/59 included 17 whitespace-only differences. Six more differed in Unicode or spacing, ten IDs were unknown and fifteen quotes mismatched. A mismatch alone cannot establish that a claim is false. See evaluation/results/citation_audit.csv.

The new Direct Ask schema restricts IDs to P1 through P5 as applicable. Each maps to one local passage and its stored page. Invalid claims are dropped before rendering. Exact matches are highlighted. A unique sequence that differs only in whitespace or a line break after a hyphen can be mapped back to the literal stored substring. Ambiguous repairs, missing IDs, altered quotations and substituted numbers are rejected. The number guard is conservative and may suppress legitimate arithmetic. It does not prove meaning.

Station checks require the expected page, station and count in the claim and quote. The textbook support column is a Codex review of each raw claim against its passage and reference. The 90% threshold was exceeded after local repair and review on this small sample. Raw textbook quotation accuracy fell short. The whitespace repair was developed while examining these cases and evaluated by offline replay, so this is not an independent confirmation of generalization. The new questions are text-only and differ from the original screenshot tasks.

DC question 10 failed. Page 79 says output.txt and then output1.txt. The cited line describes creating a file, while the question asks for the edited filename on page 81. Retrieval missed page 81. A real quote therefore gave incomplete support for the answer. See evaluation/results/book_replay.json and fresh_book/10.json.

## Live tool use

| Four tasks per category | Expected sequence | Completed |
|---|---:|---:|
| Document search | 4 | 4 |
| Page retrieval | 4 | 4 |
| Compare sections | 4 | 4 |
| Search then compare | 4 | 4 |
| Quiz | 4 | 3 |
| Empty page then fallback | 4 | 4 |
| Total | 24/24 | 23/24 |

The runner exercised the extension’s StudyAgent using real Gemini tool proposals and local FastAPI handlers. The harness approved each model turn automatically for this fixed fixture. The prompts specify the requested actions. These scores measure guided use, not open-ended planning. The agent made 58 HTTP attempts for 56 returned model turns. Task 25 chose the comparison tool but did not yield three verifiable cards across two pages. Completion requires the expected tool sequence, page coverage and counts, plus three accepted cards for quizzes or empty then successful retrieval for recovery. Comparison quiz cards can need both pages even when a card has one reference. Completion is not a claim-by-claim citation score. Agent citation fields in study_scores.csv are unused. The live run preceded the final shared whitespace-repair change. No live failures were overwritten.

## Transport and reproduction

The 30 citation questions and 24 agent tasks produced 86 returned model turns in 91 attempts. Five read timeouts recovered. An unanswered attempt may consume quota. Original DC-06, AC-12, AC-13 and AC-14 retrieval timeouts remain in evaluation/results/live_dev.csv. The old 65-second experiment stays frozen.

The new live Python harness caps serialized text requests at 48,000 bytes, output at 2,048 tokens for direct answers or 4,096 for agents, and HTTP reads at 45 seconds. The Chrome worker uses 25 seconds per attempt, a payload size guard and explicit retry consent. Direct Ask limits history to two exchanges and five excerpts of 2,400 characters each. For transient network failures and selected 5xx errors, both transports allow two retries with one- and two-second backoff. The harness also spaces attempts for quota. Authorization and quota errors stop generation. Logs contain attempt numbers, duration and status without API keys. The extension logs transient failures to its worker console. The live harness saves evidence only for the benchmark fixtures.

From the project root, after installing the evaluation requirements, reproduce the saved scores offline with Node and Python.

```powershell
node tests/study_replay.cjs
node evaluation/replay_book.cjs
.\.venv\Scripts\python -m evaluation.citation_audit
.\.venv\Scripts\python -m evaluation.study_report
```

The live runners evaluation.live_study and evaluation.fresh_book require GEMINI_API_KEY and the explicit --confirmed-free-tier flag. They skip existing records. Use a separate copy and new result directories for a new experiment. Keep the reference run intact.
