const test = require("node:test"), assert = require("node:assert/strict");
const vm = require("node:vm"), fs = require("node:fs");
test("local reads retry once within their deadline", async () => {
  let calls=0;
  const context={chrome:{action:{onClicked:{addListener(){}}},runtime:{onMessage:{addListener(){}}}},
    fetch:async()=>{calls++; return new Response("",{status:503})},setTimeout};
  vm.runInNewContext(fs.readFileSync("background.js","utf8"),context);
  for(const read of [true,false]){
    calls=0;
    await context.localRequest("url",{signal:AbortSignal.timeout(2000)},read);
    assert.equal(calls,read?2:1);
  }
  calls=0;
  context.fetch=async()=>{calls++;throw new DOMException("expired","TimeoutError")};
  await assert.rejects(context.localRequest("url",{signal:AbortSignal.timeout(2000)},true));
  assert.equal(calls,1);
});
