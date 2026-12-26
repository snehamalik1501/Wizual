# Wizual — Chrome Extension

## Live reliability checks

See [the separate evaluation](RELIABILITY.md) for the 24 live agent tasks, 30 fresh citation questions, and the original four timeouts. Direct PDF Ask uses a response schema, per-request source IDs and verifiable quotation spans. Retry is optional on the review screen.

## Week 13 local results

[Open the comparison](evaluation/results/final.html) after extracting the project. [Raw searches](evaluation/results/final.csv) and [runtime](evaluation/results/final_runtime.json) cover 40 held-out questions across two books. Rewritten retrieval covered all required pages and passed the cutoff on 26/34 answerable questions versus 18/34 for dense. Both rejected 5/6 unsupported questions. Warm p95 rose from 49 ms to 1,577 ms. Dense remains the default. Held-out generation remains unmeasured. The [Gemini development evaluation](evaluation/results/live_dev.csv) returned 122 responses from 126 attempts. Four retrieval calls timed out. Among 56 matched pairs, screenshot-only answered 39/47 and retrieval 43/47 correctly. Both refused 9/9 unsupported questions. Only 28/59 retrieval citations matched a supplied ID and quote. See final.html for the comparison.

```mermaid
flowchart LR
  A[Chrome selection] --> B[Ask and selected PDF]
  P[PDF upload] --> C[Local FastAPI]
  B -->|Question and book ID| C
  C --> D[MiniLM and local SQLite vectors]
  D --> E[FAISS search]
  E --> F[Local excerpts and review]
  A --> F
  F -->|User approves image, question, excerpts and visible history| G[Gemini]
  G --> H[Local citation checks]
  G -->|Tool proposal| C
```

Ask reviews each tool result before another model call. Explain sends the selection directly. The PDF library stays local. Model downloads require an initial connection. Local reads in the worker can retry once within the original deadline. Mutations are never retried. Reviewed Gemini requests retry transient failures only when explicitly enabled.

### Reproduce on Windows

Use Python 3.11, Node 24 and FFmpeg on PATH. Run from the extracted root. First-time setup downloads dependencies and model weights. No Gemini key is needed. Use a fresh copy because reruns replace local result files.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r evaluation/requirements.txt
npm install --prefix .demo-tools playwright@1.66.1 jsdom@31.3.0
$env:NODE_PATH="$PWD\.demo-tools\node_modules"
.\.demo-tools\node_modules\.bin\playwright.cmd install chromium --no-shell
.\.venv\Scripts\python -m pytest -q
node --test tests/*.test.cjs
.\.venv\Scripts\python -m evaluation.final_check
.\.venv\Scripts\python -m evaluation.report13
$trial=Join-Path $env:TEMP ([guid]::NewGuid().ToString())
node evaluation/chrome13.cjs $trial Wizual-offline-demo.mp4
```

The test stages a disposable extension, supplies a crop from Library.pdf, opens Ask and simulates Gemini. Chrome uses the real local service on port 48976. See [checks](evaluation/results/chrome13.json). History checks cover conversation preview. Restart checks verify the same document ID. Manual drag capture, saved-history restoration and live API calls are outside this run. The silent video uses six 15-second Chrome frames. No benchmark question is sent externally.

## Extension overview

No sidebar. Just a small avatar that lives in the corner of the page —
click it, pick what you want ("Explain this diagram" or "Ask a
question"), then click/drag around any diagram, chart, or figure on the
page (including PDFs open in Chrome's built-in viewer). Everything else —
the step walkthrough, quiz, voice narration, real-world analogy,
interview prep, notes, Q&A, and your saved history — happens in
speech-bubble panels anchored to the avatar, each with a **← Back**
button so you can always step back to where you were.

The optional [local PDF service](backend/README.md) runs separately. Wizual calls the Gemini API directly (proxied
through the extension's background worker to avoid page CSP issues) using
your own API key, stored only in this browser's local extension storage.

## Ask with a study PDF

[Connect the local library](backend/README.md#connect-the-chrome-extension), open Ask, enable **Use document** and choose a PDF. For a diagram already explained, Pixi uses available labels to refine the search. Direct screenshot questions start with the question text.

Each Ask request shows what would go to Google Gemini. Review the screenshot, question, expandable excerpts and up to two recent exchanges. **Cancel** keeps the results local. **Send to Gemini** shares the previewed content. The separate Explain workflow still sends the selected image directly to Gemini. Changing books clears the chat.

Diagram observations and textbook claims appear separately. Open a numbered page card to check a claim against its original passage. Pixi checks the returned ID and an exact quoted span, but cannot guarantee the passage supports the model's interpretation. If no claim passes, try a more specific question. For a timeout, retry the request.

Run `node --test tests/grounding.test.cjs` to check the citation and retrieval helpers without a Gemini key.

## Install (unpacked, for development)

1. Open `chrome://extensions`.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked** and select this folder.
4. Refresh any open tab — the avatar bubble appears bottom-right.
5. Click it once, then the ⚙-shaped settings link (or click the toolbar
   icon → it just shows/hides the avatar; open Settings from the error
   bubble, or right-click the extension icon → Options) → paste a free
   Gemini API key from
   [aistudio.google.com/apikey](https://aistudio.google.com/apikey) → Save.

## Use it

1. Open any page or PDF with a diagram, chart, or figure.
2. Click the avatar bottom-right → pick **Explain this diagram** or
   **Ask a question**.
3. Drag a box around the diagram on the page (Esc cancels).
4. Watch the checklist (Capturing → Understanding → Building → Ready) as
   Wizual reads it, then a bubble opens with a structured breakdown:
   title, type, step-by-step walkthrough with highlighted regions, a
   4-question quiz, likely interview questions, a real-world analogy, and
   revision notes.
5. Use the toolbar inside the result bubble: 🔊 **Hear it** for spoken
   narration, 🎤 **Mic** to ask a follow-up question by voice right from
   the explanation (no need to switch modes first), ❓ **Ask** to type a
   question, 🧩 **Quiz**, 💡 **Real World** analogy, 🎯 **Interview**
   questions, and 📝 **Notes** — each opens its own bubble with a
   **← Back** button to return to the explanation, and 📌 **Save** to
   your local library.
6. 📷 exports the current highlighted frame as a PNG.
7. Click **🕘 Saved history** in the main menu any time to browse (and
   delete) everything you've saved, with thumbnails and dates.

### Using the mic

The mic button asks your browser for microphone permission the first
time — allow it via the address-bar prompt. If it's silently not
working, check the 🔒/site-info icon next to the address bar and make
sure Microphone is allowed for the page you're on; the mic button will
now show you the exact reason (blocked, no mic found, no speech heard,
etc.) instead of doing nothing.

## Add your own avatar art

The widget swaps mood art from `assets/mascot/`: `waiting.png` (idle),
`thinking.png`, `listening.png`, `happy.png` (explaining and
celebrating a correct quiz answer), `sad.png` (a wrong quiz answer or a
disappointing moment), and `error.png` (something went wrong). Drop in
your own images with those filenames — transparent PNGs work best, since
the art is shown at its natural shape rather than masked into a circle.
`sad.png`/`error.png` are optional: until you add them, Wizual falls
back to the idle art automatically. No code changes needed.

## Files

```
manifest.json     Manifest V3 config (content script + permissions, no side panel)
background.js     Toolbar-icon toggle, tab screenshot capture, Gemini API proxy
avatar.js         The entire on-page widget: avatar, menus, selection overlay,
                   capture → crop → Gemini → step/quiz/voice/ask/notes/history logic
avatar.css        Widget styling, loaded inside the widget's shadow root
options.html/js   API key + model settings
lib/effects.css   Reused animation-effects stylesheet
assets/mascot/    Mood art (waiting/thinking/listening/happy/sad/error) — replace with your own
icons/            Toolbar/extension icons
```

## Notes

- `host_permissions: <all_urls>` is needed so the avatar widget and
  `chrome.tabs.captureVisibleTab` work on any page you're reading,
  including Chrome's built-in PDF viewer.
- The widget renders inside a Shadow DOM, so host-page CSS can't break it
  and its CSS can't leak onto the page.
- Settings, the Gemini key and saved screenshots use browser local storage. The local library token uses session storage. PDF text and indexes stay in a local SQLite database. The first model download contacts Hugging Face. Explain sends the image directly to Gemini. Ask sends the reviewed material only after confirmation.
- Default model is `gemini-3.1-flash-lite`; change it in Settings if
  you'd rather use `gemini-3.1-flash` or `gemini-flash-latest`.
- Clicking the toolbar icon just shows/hides the avatar on the current
  tab — it no longer opens a side panel.

## Week 12 tool safety

[Read the offline safety evaluation](evaluation/WEEK12.md) for 43 scripted tasks, before-and-after traces and reproduction steps. Book tools with no verified supporting evidence now withhold image-only fallback answers.

## Week 11 book tools

[Use the new Ask modes](WEEK11.md) to search one textbook, inspect a page, compare two sections and build a three-question quiz. Each additional sharing step requires review. Direct Ask remains the default.

## Week 10 retrieval comparison

[See the five-method comparison and enable optional context-aware reranking](evaluation/WEEK10.md). The default remains dense retrieval. Run `python -m evaluation.evaluate_retrieval --week10` for the development benchmark.

## Week 9 offline pilot

[Review the five public examples](evaluation/results/pilot.html) and the [grading rubric](evaluation/GRADING.md). The [Week 9 guide](evaluation/WEEK9.md) distinguishes local previews from live measurements. No credentials are required for the preview.

## Week 8 textbook benchmark

[Open the five-volume inventory and verification guide](evaluation/real/README.md) or [browse the 60 development questions](evaluation/real/development.md). The other 40 questions are reserved for Week 13.

## Week 7 search settings

The backend and the offline evaluation read [frozen.json](evaluation/frozen.json) at startup. The extension uses the backend decision. Restart the server, reload the unpacked extension and reconnect the library after upgrading. Existing indexes with matching settings are reused.

Search keeps the highest scoring copy of each whitespace-normalised excerpt and fills up to five slots. The best score must meet or exceed the saved threshold for a sharing preview. A weak result stays local. Try a more specific query or turn off Use document. The threshold was tuned on synthetic PDFs and may reject relevant textbook passages. Model and timeout errors are reported separately.

Run `python -m pytest -q` and `node --test tests/*.test.cjs` from the project root.

## Retrieval benchmark

Run the [Week 5 evaluation](evaluation/README.md) to reproduce the [six configurations](evaluation/results/dev.csv). The [offline Week 6 comparison and demo guide](evaluation/WEEK6.md) uses the [frozen settings](evaluation/frozen.json). It uses scripted answers and no live Gemini calls.
