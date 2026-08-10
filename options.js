const $ = (id) => document.getElementById(id);

async function load() {
  const data = await chrome.storage.local.get(["diagramai_api_key", "diagramai_model"]);
  if (data.diagramai_api_key) $("api-key").value = data.diagramai_api_key;
  $("model").value = data.diagramai_model || "gemini-3.1-flash-lite";
}

$("btn-save").addEventListener("click", async () => {
  const apiKey = $("api-key").value.trim();
  const model = $("model").value;
  await chrome.storage.local.set({ diagramai_api_key: apiKey, diagramai_model: model });
  flash(apiKey ? "Saved." : "Saved (no key set — analysis will be disabled).");
});

$("btn-clear").addEventListener("click", async () => {
  $("api-key").value = "";
  await chrome.storage.local.set({ diagramai_api_key: "" });
  flash("Key cleared.");
});

function flash(msg) {
  $("status").textContent = msg;
  setTimeout(() => { $("status").textContent = ""; }, 2500);
}

load();
