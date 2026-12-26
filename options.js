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

const feedback = $("feedback");
const progress = document.querySelector("#library progress");

async function library(path = "", method = "GET", body) {
  const { localToken } = await chrome.storage.session.get("localToken");
  if (!localToken) throw new Error("Enter your server token and connect.");
  const response = await fetch("http://127.0.0.1:8000/documents" + path, {
    signal: AbortSignal.timeout(method === "POST" ? 900000 : 10000),
    method, body, redirect: "error", cache: "no-store",
    headers: { Authorization: "Bearer " + localToken },
  });
  if (response.status === 204) return;
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Request failed.");
  return data;
}

async function busy(task) {
  progress.hidden = false;
  const controls = document.querySelectorAll("#library button, #library input");
  controls.forEach(el => el.disabled = true);
  try {
    feedback.textContent = "Checking library…";
    await task();
  } catch (err) {
    feedback.textContent = err instanceof TypeError ? "Cannot reach the local server. Check that it is running." : err.message;
  } finally {
    progress.hidden = true;
    controls.forEach(el => el.disabled = false);
  }
}

async function indexBook(id) {
  feedback.textContent = "Indexing passages… Keep this tab open.";
  try {
    await library("/" + id + "/index", "POST", "{}");
  } finally {
    await refreshBooks();
  }
}

async function refreshBooks() {
  $("books").replaceChildren();
  const books = await library();
  feedback.textContent = books.length ? "Connected · " + books.length + " PDF(s)" : "Connected · No PDFs yet.";
  for (const book of books) {
    const row = document.createElement("div");
    row.className = "row";
    const name = document.createElement("span");
    name.textContent = book.name + " · " + book.page_count + " pages · " + book.status;
    row.append(name);
    function action(label, fn) {
      const button = document.createElement("button");
      button.className = "ghost";
      button.textContent = label;
      button.onclick = fn;
      row.append(button);
    }
    if (book.status !== "ready") action("Index", () => busy(() => indexBook(book.document_id)));
    action("Delete", () => {
      if (confirm("Delete the local text and index for " + book.name + "?")) busy(async () => {
        await library("/" + book.document_id, "DELETE");
        await refreshBooks();
      });
    });
    $("books").append(row);
  }
}

$("connect").onclick = () => busy(async () => {
  const token = $("token").value.trim();
  if (!token) throw new Error("Paste the token from your server.");
  await chrome.storage.session.set({ localToken: token });
  $("token").value = "";
  await refreshBooks();
});
$("disconnect").onclick = () => busy(async () => {
  await chrome.storage.session.remove("localToken");
  $("books").replaceChildren();
  feedback.textContent = "Disconnected.";
});
$("refresh").onclick = () => busy(refreshBooks);
$("upload").onclick = () => busy(async () => {
  const file = $("pdf").files[0];
  if (!file || !/\.pdf$/i.test(file.name) || file.size > 25 * 1024 * 1024)
    throw new Error("Choose a PDF up to 25 MiB.");
  const form = new FormData();
  form.append("file", file);
  feedback.textContent = "Uploading and extracting pages…";
  const doc = await library("/upload", "POST", form);
  $("pdf").value = "";
  await indexBook(doc.document_id);
  feedback.textContent = doc.name + " is ready." +
    (doc.needs_ocr.length ? " No text on pages " + doc.needs_ocr.join(", ") : "");
});
chrome.storage.session.get("localToken").then(({ localToken }) => {
  if (localToken) busy(refreshBooks);
});
