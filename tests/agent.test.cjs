const {test}=require("node:test");
const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
const ctx={};
vm.runInNewContext(fs.readFileSync(require.resolve("../study-agent.js"),"utf8"),ctx);
const a=ctx.StudyAgent;
const start=(mode="tools")=>a.start({doc:"A",q:"Example",history:[],image:"data:image/png;base64,AA",mode},
  {session:"test",pages:2,declarations:[]},"English");
const active=()=>true;
const model=parts=>({candidates:[{content:{role:"model",parts}}]});
const final=x=>model([{text:JSON.stringify(x)}]);
const ask=(name,args={})=>model([{thoughtSignature:"preserved",functionCall:{name,args,id:"call1"}}]);
const evidence=["Roots absorb water.","Leaves exchange gases."].map((text,i)=>({
  document_id:"A",page_number:i+1,chunk_id:"page"+i,text}));
const claims=evidence.map(p=>({id:p.chunk_id,quote:p.text,text:p.text}));
const quiz=[0,1,0].map((j,i)=>({...claims[j],question:"Question "+i,answer:claims[j].text}));

test("simple image question finishes without a local call",async()=>{
  const run=start();
  const r=await a.advance(run,async()=>final({observation:"Three circles."}),()=>assert.fail(),active);
  assert.match(r.final.answer,/Three circles/);
  assert.equal(run.trace.length,0);
});

test("comparison pauses for consent, preserves signature and verifies both sections and three questions",async()=>{
  const run=start("quiz");
  let requests=0;
  const first=await a.advance(run,async()=>{requests++;return ask("compare_sections",{first_page:1,second_page:2})},
    async()=>({outcome:"ok",duration_ms:3,passages:evidence}),active);
  assert.equal(first.review,true);
  assert.equal(requests,1);
  assert(!JSON.stringify(run.trace).includes("Roots"));
  const next=await a.advance(run,async req=>{
    assert.equal(req.contents[1].parts[0].thoughtSignature,"preserved");
    assert.equal(req.contents[2].parts[0].functionResponse.id,"call1");
    return final({claims,quiz});
  },()=>assert.fail(),active);
  assert.equal(next.final.sources.length,2);
  assert.equal(next.final.cards.length,3);
  assert.throws(()=>a.finish(run,JSON.stringify({claims:claims.slice(1),quiz})),/both sections/);
  assert.throws(()=>a.finish(run,JSON.stringify({claims,quiz:quiz.slice(1)})),/three quiz/);
  assert.throws(()=>a.finish(run,JSON.stringify({claims,quiz:[...quiz.slice(1),{...quiz[0],id:"fake"}]})),/three quiz/);
});

test("no sixth call, unknown tool or cross-book data",async()=>{
  const run=start();
  await assert.rejects(a.advance(run,async()=>ask("unknown"),()=>assert.fail(),active),/unknown/);
  await assert.rejects(a.advance(run,async()=>ask("retrieve_page"),async()=>({
    outcome:"ok",passages:[{document_id:"B"}]}),active),/different book/);
  assert.equal(run.sources.length,0);
  run.trace=Array(5).fill({});
  await assert.rejects(a.advance(run,async req=>{
    assert.equal(req.toolConfig.functionCallingConfig.mode,"NONE");
    return ask("retrieve_page");
  },()=>assert.fail(),active),/limit/);
});

test("irrelevant image cannot replace a missing or unverifiable book citation",async()=>{
  for (const outcome of ["out_of_bounds","empty","timeout","ok"]) {
    const run=start();
    await a.advance(run,async()=>ask("retrieve_page",{page:700}),
      async()=>({outcome,duration_ms:1,passages:outcome==="ok"?evidence:[]}),active);
    const result=a.finish(run,JSON.stringify({observation:"The sensor draws 89 watts.",
      claims:[{id:"unknown",text:"Invented",quote:"A fabricated quote."}]}));
    assert.match(result.answer,/Insufficient evidence/);
    assert.equal(result.sources.length,0);
  }
});

test("switching books discards in-flight results",async()=>{
  let current=true;
  const run=start();
  const result=await a.advance(run,async()=>ask("retrieve_page"),async()=>{
    current=false;return {outcome:"ok",passages:evidence};
  },()=>current);
  assert.equal(result,undefined);
  assert.equal(run.sources.length,0);
});