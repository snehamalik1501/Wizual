# Local PDF extraction and search

Run these PowerShell commands from the repository root. Skip the first two lines if the environment is already installed.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m backend
```

Keep the printed session token private. If DIAGRAMAI_TOKEN is already set, the server uses that value without printing it. In a second PowerShell window run

```powershell
$token = Read-Host "Session token"
curl.exe -H "Authorization: Bearer $token" http://127.0.0.1:8000/health
curl.exe -H "Authorization: Bearer $token" -F "file=@$HOME/Downloads/DiagramAI-RAG.pdf;type=application/pdf" http://127.0.0.1:8000/documents/upload
```

Use Ctrl+C to stop the server. Each successful upload creates a new document. SQLite stores the filename and page text in plain text at `%USERPROFILE%\.diagramai\documents.sqlite3`. The service keeps no original PDF. Upload trusted, unlocked PDFs up to 25 MiB and 1,500 pages. Pages without text may be blank or scanned. The API lists their one-based page numbers in needs_ocr and rejects documents with no text. OCR is future work.

Run `.\.venv\Scripts\python.exe -m pytest -q` to test with generated samples and a temporary database.

## Reference checks

| Sample | Question | Expected answer | PDF page |
| --- | --- | --- | --- |
| book.pdf | What absorbs water? | Roots | 1 |
| book.pdf | What exchanges gases? | Leaves | 3 |
| physics.pdf | What unit measures current? | Amperes | 1 |
| DiagramAI-RAG.pdf | Which weeks cover document search? | 1–2 | 1 |
| DiagramAI-RAG.pdf | When is the Chrome extension connected? | Weeks 3–4 | 2 |
| DiagramAI-RAG.pdf | When is quality measured? | Weeks 5–6 | 3 |

## Connect the Chrome extension

1. Start the backend as above. Load the repository folder at `chrome://extensions` in developer mode, or reload the extension and refresh your study tab.
2. Open extension Options → Study PDFs. Paste the session token and click Connect. Reconnect after a browser restart, extension reload or server token change.
3. Choose a PDF and click Upload and index. Keep Options open until the file shows ready. For existing extracted PDFs click Index.
4. In Ask, enable Use document and choose a book. Review the retrieved excerpts before sending to Gemini. Turn document mode off for screenshot-only questions. On the results screen select a book before saving to remember it with the diagram.
5. Delete removes the local pages, passage mapping and index. The original file on disk is unchanged.

The authenticated library endpoints are `GET /documents`, `GET /documents/{id}/status`, `POST /documents/{id}/index` and `DELETE /documents/{id}`.

## Search a PDF

The pinned environment targets 64-bit Windows with Python 3.11. Copy the document_id from the upload response. Use the same token as above.

```powershell
$id = Read-Host "Document ID"
$body = @{document_id=$id; question="When is the extension connected?"} | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/retrieve -Headers @{Authorization="Bearer $token"} -ContentType application/json -Body $body
$result.passages | Format-List
```

The first search downloads a pinned MiniLM model from Hugging Face if needed and builds a CPU FAISS index for the selected PDF. Allow extra time for long books. Search stays local. No questions or PDF content are sent to the model host. After download, set `$env:HF_HUB_OFFLINE=1` before starting the server for offline use.

Each page is split into 200-token passages with 40 tokens of overlap. SQLite stores the normalized vector index, model revision, chunk settings and page mapping. A settings change triggers a rebuild on the next search. Up to five passages are returned in descending cosine similarity order. Scores indicate similarity, not whether the passage answers the question. No answer is generated at this stage.

Run ` .\.venv\Scripts\python.exe -m pytest -qs ` to print supporting page ranks for the two generated study PDFs.

### Recorded retrieval results

Each question in tests/test_search.py was run against both PDFs. The ranks below refer to the PDF containing the answer. The other PDF was checked for document isolation.

| Generated PDF | Supporting pages in question order | First supporting ranks |
| --- | --- | --- |
| Plant biology | 1, 2, 3, 4, 5 | 1, 1, 1, 1, 1 |
| Electricity | 1, 2, 3, 4, 5 | 1, 1, 1, 1, 1 |

These are short synthetic examples. Full textbook performance remains unmeasured.
