# Week 11 | Read-only book tools

## Try Pixi

After stopping the previous server, run `.\.venv\Scripts\python.exe -m backend` from this folder. Reload the unpacked extension in Chrome, refresh the study tab and reconnect Settings with the current local token. Make sure the book status is **Ready**. Choose Ask, select the diagram, enable **Use document** and select the PDF.

| Mode | Behaviour |
|---|---|
| Direct Ask | Default. One retrieval preview and the existing single answer flow. Screenshot-only questions remain available when Use document is off. |
| Book tools | Gemini can answer from the image or request a local search, a page or a two-page comparison. |
| Compare + 3 quiz questions | Requires claims from both compared pages and three different questions with cited answers spanning both pages. Expand a question to check its answer. |

For an example, use the included [Semiconductors textbook](evaluation/real/books/SEMI.pdf). Ask “Compare the realistic machine on PDF page 13 with the amplifier on PDF page 15. Explain where the extra signal power comes from.” Select the quiz mode to add three questions. Page numbers count from the PDF cover. Each section is represented by one page. For longer sections select the two most relevant pages. The page tools use up to 8,000 extracted characters per page and do not perform OCR.

## Review and privacy

The first approval sends your question, available screenshot, prior exchanges and tool descriptions to Google Gemini. A tool request runs locally against the selected book. New excerpts appear as expandable cards. Each continuation requires another approval and resends previously approved context. Cancellation stops future sharing. It cannot retract a completed request. Each approved Gemini request may use quota. To stay offline do not press Send to Gemini. The verification run used scripted responses and no external generation.

The visible trace lists tool names, outcomes and durations. The server logs only those fields for tool executions. It retains the selected book ID, counts and digests of previous calls in memory for up to 15 minutes of validity. No API key is sent to the local tool endpoints. Tool results and earlier exchanges are untrusted data. Valid source IDs and exact quote checks verify provenance, not the meaning of a claim.

## Implementation and limits

- The authenticated POST /agent/start endpoint binds a generated session to the selected document. POST /agent/step accepts a session, document ID, name and arguments. The model cannot supply a different document through tool arguments.
- search_document takes a question. retrieve_page takes a positive integer page. compare_sections takes distinct positive first_page and second_page values. A missing or scanned section cannot form a complete comparison.
- Each turn allows at most five tool attempts including invalid requests. A sixth tool is blocked. A final answer may still follow the fifth result. A duplicate call or expired session stops the flow. Empty results, invalid page numbers and timeouts are reported in the trace.
- A 20-second tool deadline bounds response waiting. A CPU operation already in progress may finish locally. Large models can still need warm-up after restarting. Index uploaded books before searching.
- The UI ignores stale results when switching books. Direct Ask remains available without a tool session.
- Test with `python -m pytest -q` and `node --test tests/*.test.cjs`. The optional model cache is required to run the retrieval tests offline. Real Gemini tool selection, answer quality and billing remain unmeasured.
