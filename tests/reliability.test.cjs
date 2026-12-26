const test=require("node:test"),assert=require("node:assert/strict");
const vm=require("node:vm"),fs=require("node:fs");
const ctx={};
vm.runInNewContext(fs.readFileSync("grounding.js","utf8"),ctx);
test("bounded passage aliases, schema and rejection reasons",()=>{
  const matches=Array.from({length:7},(_,i)=>({chunk_id:"doc:"+i,text:"The voltage is 12 volts. "+"x".repeat(3000)}));
  const req=ctx.DiagramGrounding.request({matches,q:"test",history:[]},"English");
  const input=JSON.parse(req.contents[0].parts[1].text);
  assert.equal(input.excerpts.length,5);
  assert.equal(input.excerpts[0].text.length,2400);
  assert.deepEqual(Array.from(req.generationConfig.responseSchema.properties.claims.items.properties.id.enum),input.excerpts.map(x=>x.id));
  const raw=JSON.stringify({observation:"",claims:[
    {id:"P7",text:"bad",quote:"The voltage is 12 volts."},
    {id:"P2",text:"bad",quote:"The voltage is 13 volts."},
    {id:"P1",text:"good",quote:"The voltage is 12 volts."}]});
  const out=ctx.DiagramGrounding.validate(raw,matches,false);
  assert.deepEqual(Array.from(out.audit,x=>x.reason),["unknown_id","quote_mismatch","exact"]);
  assert.equal(out.sources[0],matches[0]);
  assert.doesNotMatch(out.answer,/bad/);
});
test("a valid quote with a substituted quantity is not a supported claim",()=>{
  const quote="The station holds 35 batteries.";
  const raw=JSON.stringify({observation:"",claims:[{id:"P1",text:"The station holds 53 batteries.",quote}]});
  const result=ctx.DiagramGrounding.validate(raw,[{chunk_id:"a",text:quote}],false,true);
  assert.equal(result.audit[0].reason,"unsupported_number");
  assert.equal(result.sources.length,0);
});
test("line breaks resolve to a unique exact PDF span without changing words",()=>{
  const g=ctx.DiagramGrounding;
  const src="Voltage is\nmeasured in volts.";
  assert.equal(g.exactSpan(src,"Voltage is measured in volts."),src);
  assert.equal(g.exactSpan(src+" "+src,"Voltage is measured in volts."),null);
  assert.equal(g.exactSpan(src,"Voltage is measured in amps."),null);
  assert.equal(g.exactSpan("once-\ncontinuous path","once-continuous path"),"once-\ncontinuous path");
  assert.equal(g.exactSpan("once-\ncontinuous path","oncecontinuous path"),null);
});
test("Gemini retries require approval and never retry quota or auth",async()=>{
  const delays=[],outcomes=[];
  const c={chrome:{action:{onClicked:{addListener(){}}},runtime:{onMessage:{addListener(){}}}},
    AbortSignal,fetch:async(url,opts)=>{assert.ok(opts.signal);const item=outcomes.shift();
      if(item==="timeout")throw new DOMException("timeout","TimeoutError");return new Response("",{status:item})},
    setTimeout:(fn,ms)=>{delays.push(ms);fn()}};
  vm.runInNewContext(fs.readFileSync("background.js","utf8"),c);
  outcomes.push("timeout",503,200);
  assert.equal((await c.geminiFetch("url",{},true)).status,200);
  assert.deepEqual(delays,[1000,2000]);
  outcomes.push(429,403,503,502,502,502,200);
  for(const status of [429,403,503,502])assert.equal((await c.geminiFetch("url",{},status!==503)).status,status);
  assert.deepEqual(outcomes,[200]);
});
