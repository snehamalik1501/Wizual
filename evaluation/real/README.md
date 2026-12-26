# Week 8 | Real technical benchmark

[Browse development questions](development.md) · [Document inventory](../real_inventory.json) · [Complete benchmark](../real_benchmark.json)

Tony R. Kuphaldt's [Lessons In Electric Circuits](https://www.ibiblio.org/kuphaldt/electricCircuits/) supplies five complete volumes. Appendix A-3 of each downloaded PDF identifies [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). The PDFs are unchanged. Screenshots are PNG renderings of complete pages at 1.75 times PDF dimensions. The questions and answer key were written for Wizual. The inventory includes the exact source URL, license page, edition, date, PDF offset and SHA-256 fingerprint for each file.

| Volume | Edition | Set | Items |
| --- | --- | --- | ---: |
| [I · DC](books/DC.pdf) | Fifth | Development | 20 |
| [II · AC](books/AC.pdf) | Sixth | Development | 20 |
| [III · Semiconductors](books/SEMI.pdf) | Fifth | Development | 20 |
| [IV · Digital](books/DIGI.pdf) | Fourth | Final | 20 |
| [V · Reference](books/REF.pdf) | Fourth | Final | 20 |

All files identify November 6, 2021 as the update date. The PDFs contain 2,354 pages in total. Each volume has four factual, four conceptual, four visual, three multi-page, two follow-up and three unanswerable questions. The resulting split is 60 development and 40 final questions. Keep the final volumes out of tuning and scoring until Week 13. The legacy synthetic dataset remains separate.

## Reading the records

Paths resolve from the evaluation directory. The screenshot page and supporting pages count from the PDF cover as page 1. Several questions can share the same page. Multi-page records show the first supporting page and require the second as well. Follow-ups include the prior question ID, wording and answer. Refusals have an empty evidence list and a missing term for the requested external detail. Use only the question, history and screenshot as model inputs. Keep the references, category, refusal checks and evidence page labels for grading.

Run `python -m evaluation.verify_real` from the repository root to check source hashes, edition and license metadata, full-text absence checks, category counts, history links, split isolation and every rendered image. Add `--render` to regenerate PNGs with the pinned PyMuPDF version. These checks do not grade model responses. Reference answers were checked against rendered pages, including diagrams and worked calculations.

## Limits

These books share a subject, author and terminology. The split separates files but some concepts recur across volumes. Full-page screenshots can expose answer text, especially for single-page items. Refusals primarily test missing provenance or measurement details. Absence of an exact term alone cannot establish whether an answer exists, so the source examples were also reviewed. This is a focused electronics dataset, not a measure of performance across all disciplines.
