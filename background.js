// Wizual — background service worker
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
        const body = JSON.stringify({ contents, generationConfig, tools:msg.tools, toolConfig:msg.toolConfig });
        if (body.length > 5000000 || generationConfig?.maxOutputTokens > 4096)
          throw new Error("Request too large. Use a smaller image or shorter question.");
        const res = await geminiFetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body,
        }, msg.retryApproved === true);
        const data = await res.json();
        sendResponse({ ok: res.ok, status: res.status, data });
      } catch (err) {
        if (err.name === "TimeoutError") return sendResponse({ ok: false, error: "Gemini timed out. Retry your question." });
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

// Retries repeat only the exact approved model payload, never local tool actions.
async function geminiFetch(url, options, approved) {
  for (let attempt=0; ; attempt++) {
    try {
      const response = await fetch(url, {...options,signal:AbortSignal.timeout(25000)});
      if (!response.ok) console.warn("Gemini request", {attempt:attempt+1,status:response.status});
      if (!approved || attempt===2 || ![500,502,503,504].includes(response.status)) return response;
    } catch (err) {
      console.warn("Gemini request", {attempt:attempt+1,status:err.name});
      if (!approved || attempt===2 || !["TimeoutError","TypeError"].includes(err.name)) throw err;
    }
    await new Promise(resolve=>setTimeout(resolve, 1000 * 2**attempt));
  }
}

// One retry for idempotent local reads. Both attempts share a deadline.
async function localRequest(url, options, read) {
  if (!read) return fetch(url, options);
  try {
    const result = await fetch(url, options);
    if (![502,503,504].includes(result.status) ||
        result.headers.get("X-DiagramAI-Error") === "model_unavailable") return result;
  } catch (error) {
    if (error.name !== "TypeError" || options.signal.aborted) throw error;
  }
  await new Promise(resolve => setTimeout(resolve, 150));
  return fetch(url, options);
}

// Only the trusted options page and worker can read storage.session.
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (sender.id !== chrome.runtime.id || !["DA_BOOKS", "DA_SEARCH", "DA_AGENT_START", "DA_AGENT_STEP"].includes(msg?.type)) return;
  (async () => {
    const { localToken } = await chrome.storage.session.get("localToken");
    if (!localToken) throw new Error("Connect a local library in Settings.");
    const search = msg.type === "DA_SEARCH";
    const route = {DA_BOOKS:"documents",DA_SEARCH:"retrieve",DA_AGENT_START:"agent/start",DA_AGENT_STEP:"agent/step"}[msg.type];
    const post = msg.type !== "DA_BOOKS";
    const response = await localRequest("http://127.0.0.1:8000/" + route, {
      redirect: "error", cache: "no-store", signal: AbortSignal.timeout(post ? 25000 : 4000),
      headers: { Authorization: "Bearer " + localToken, "Content-Type": "application/json" },
      method: post ? "POST" : "GET",
      body: search ? JSON.stringify({ document_id: msg.id, question: msg.question, original: msg.original,
        previous: msg.previous && {question: msg.previous.question.slice(0,2000), answer: msg.previous.answer.slice(0,2000)} }) : post ? JSON.stringify({document_id:msg.id,session:msg.session,name:msg.name,args:msg.args}) : undefined,
    }, !post || search);
    if (response.status === 401) throw new Error("Reconnect the library in Settings.");
    if (response.status === 403) throw new Error("Book session expired. Ask again.");
    if (response.status === 422) throw new Error("The tool arguments were invalid.");
    if (response.status === 404) throw new Error("This PDF was deleted.");
    if (response.headers.get("X-DiagramAI-Error") === "model_unavailable")
      throw new Error("MiniLM is unavailable. Check the local model download.");
    if (!response.ok) throw new Error("Local document request failed (" + response.status + ").");
    const data = await response.json();
    return post ? data : data.filter(book => book.status === "ready");
  })().then(data => reply({ data }), err => reply({ error:
    err.name === "TimeoutError" ? "Local backend timed out. Retry shortly." :
    err instanceof TypeError ? "Local library offline." : err.message }));
  return true;
});
