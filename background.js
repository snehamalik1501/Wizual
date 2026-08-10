// DiagramAI — background service worker
// There is no side panel any more. The UI lives entirely on the page as a
// floating avatar widget injected by avatar.js. This worker only does the
// things a content script can't do on its own:
//   1. Toggle the avatar's visibility when the toolbar icon is clicked.
//   2. Capture a screenshot of the visible tab (chrome.tabs.*).
//   3. Proxy calls to the Gemini API (keeps requests off the host page's
//      CSP, since fetches from a content script are subject to it).

chrome.action.onClicked.addListener(async (tab) => {
  if (tab?.id == null) return;
  try {
    await chrome.tabs.sendMessage(tab.id, { type: "DIAGRAMAI_TOGGLE_AVATAR" });
  } catch (e) {
    // Content script isn't present on this page (e.g. chrome:// or the
    // Chrome Web Store) — nothing we can do there.
  }
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.type === "DIAGRAMAI_CAPTURE") {
    (async () => {
      try {
        const windowId = sender.tab?.windowId;
        const dataUrl = await chrome.tabs.captureVisibleTab(windowId, { format: "png" });
        sendResponse({ ok: true, dataUrl });
      } catch (err) {
        sendResponse({ ok: false, error: String(err?.message || err) });
      }
    })();
    return true; // keep the message channel open for the async response
  }

  if (msg?.type === "DIAGRAMAI_GEMINI") {
    (async () => {
      try {
        const { apiKey, model, contents, generationConfig } = msg;
        if (!apiKey) throw new Error("No Gemini API key set.");
        const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model || "gemini-2.5-flash")}:generateContent?key=${encodeURIComponent(apiKey)}`;
        const res = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ contents, generationConfig }),
        });
        const data = await res.json();
        sendResponse({ ok: res.ok, status: res.status, data });
      } catch (err) {
        sendResponse({ ok: false, error: String(err?.message || err) });
      }
    })();
    return true;
  }

  if (msg?.type === "DIAGRAMAI_OPEN_OPTIONS") {
    chrome.runtime.openOptionsPage();
    return false;
  }

  if (msg?.type === "DIAGRAMAI_DOWNLOAD") {
    chrome.downloads.download({ url: msg.url, filename: msg.filename, saveAs: false }).catch(() => {});
    return false;
  }

  return false;
});
