const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const context = {};
vm.runInNewContext(fs.readFileSync(require.resolve("../grounding.js"), "utf8"), context);
const g = context.DiagramGrounding;
const config = require("../evaluation/frozen.json");

test("respect backend cutoff and isolate duplicate or foreign excerpts", () => {
  const row = {document_id:"A",chunk_id:"A:1",text:"first page",score:config.threshold};
  const passages = [row,{...row,text:"first  page",chunk_id:"A:2"},{...row,document_id:"B",text:"other"}];
  assert.deepEqual(g.evidence({accepted:true,passages},"A"), [row]);
  assert.equal(g.evidence({accepted:false,passages},"A").length,0);
  assert.throws(()=>g.evidence(passages,"A"), /Restart/);
});

test("book switch drops pending turns and cross-book history", () => {
  const state = {documentId:"A",chat:[{doc:"A",complete:true,q:"private",a:"old"},{doc:"A",pending:true}]};
  const pending = state.chat[1];
  assert.equal(g.recent(state.chat,"B").length,0);
  g.switchBook(state,"B");
  assert.equal(state.documentId,"B");
  assert.equal(state.chat.includes(pending),false);
  assert.equal(state.chat.length,0);
  g.switchBook(state,"A");
  assert.equal(g.recent(state.chat,"A").length,0);
});

function worker(fetch) {
  const listeners = [];
  const chrome = {
    action:{onClicked:{addListener(){}}},
    storage:{session:{get:async()=>({localToken:"test"})}},
    runtime:{id:"test",onMessage:{addListener:fn=>listeners.push(fn)}}
  };
  vm.runInNewContext(fs.readFileSync(require.resolve("../background.js"),"utf8"),
                     {chrome,fetch,AbortSignal});
  return new Promise(resolve=>listeners.at(-1)({type:"DA_SEARCH",id:"A",question:"q"},{id:"test"},resolve));
}

test("worker preserves scores, IDs and the decision at each boundary", async () => {
  for (const delta of [-Number.EPSILON,0,Number.EPSILON]) {
    const score=config.threshold+delta;
    const row={document_id:"A",chunk_id:"A:2",text:"result",score};
    const fixture={accepted:delta>=0,passages:[row],threshold:config.threshold};
    const reply=await worker(async()=>Response.json(fixture));
    assert.deepEqual(reply.data,fixture);
    assert.equal(g.evidence(reply.data,"A").length,Number(delta>=0));
  }
});

test("model failure and timeout give different errors", async () => {
  const model=await worker(async()=>new Response("",{status:503,headers:{"X-DiagramAI-Error":"model_unavailable"}}));
  const timeout=await worker(async()=>{throw new DOMException("late","TimeoutError")});
  assert.match(model.error,/MiniLM is unavailable/);
  assert.match(timeout.error,/backend timed out/);
});