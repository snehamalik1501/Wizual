# DiagramAI — Chrome Extension

No sidebar. Just a small avatar that lives in the corner of the page —
click it, pick what you want ("Explain this diagram" or "Ask a
question"), then click/drag around any diagram, chart, or figure on the
page (including PDFs open in Chrome's built-in viewer). Everything else —
the step walkthrough, quiz, voice narration, real-world analogy,
interview prep, notes, Q&A, and your saved history — happens in
speech-bubble panels anchored to the avatar, each with a **← Back**
button so you can always step back to where you were.

No backend server: DiagramAI calls the Gemini API directly (proxied
through the extension's background worker to avoid page CSP issues) using
your own API key, stored only in this browser's local extension storage.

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
   DiagramAI reads it, then a bubble opens with a structured breakdown:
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
`sad.png`/`error.png` are optional: until you add them, DiagramAI falls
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
- Everything (settings, saved diagrams) is stored locally via
  `chrome.storage.local` — nothing is sent anywhere except your own Gemini
  API calls.
- Default model is `gemini-3.1-flash-lite`; change it in Settings if
  you'd rather use `gemini-3.1-flash` or `gemini-flash-latest`.
- Clicking the toolbar icon just shows/hides the avatar on the current
  tab — it no longer opens a side panel.
