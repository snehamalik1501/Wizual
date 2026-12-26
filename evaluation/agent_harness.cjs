// Scripted model responses drive the shipped Ask UI and service worker. Never contact Gemini.
const {JSDOM}=require("jsdom");
const fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const read=file=>fs.readFileSync(path.join(__dirname,"..",file),"utf8");
const tasks=JSON.parse(read("evaluation/agent_tasks.json"));
const cfg=JSON.parse(fs.readFileSync(0,"utf8"));
const key="SIMULATED_KEY_12";
const doc=cfg.doc;
const fixture="data:image/svg+xml;base64,"+Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="50" height="50"><circle cx="25" cy="25" r="20" fill="blue"/></svg>').toString("base64");
const listeners=[];
const chrome={action:{onClicked:{addListener(){}}},storage:{session:{get:async()=>({localToken:cfg.token})},onChanged:{addListener(){}}},
 runtime:{id:"offline",getURL:x=>x,onMessage:{addListener:f=>listeners.push(f)},sendMessage:m=>new Promise(resolve=>{
 for(const f of listeners) if(f(m,{id:"offline"},resolve))break;
 })}};
const w=new JSDOM("<body></body>",{runScripts:"outside-only"}).window;
w.chrome=chrome;
let task,action,turn,requests,approvals,observed,steps,leak,previews,permitted;
function changeBook(){
 const select=shadow.querySelector(".da-library select");
 if (!select || ![...select.options].some(o=>o.value===cfg.other)) {
   w.DiagramGrounding.switchBook(state,cfg.other);render();return;
 }
 select.value=cfg.other;select.onchange();
}
const page=n=>({name:"retrieve_page",args:{page:n}});
const pair=(a,b)=>({name:"compare_sections",args:{first_page:a,second_page:b}});
function simulate(payload){
 requests++;
 const json=JSON.stringify(payload);
 if(json.includes(cfg.secret)||json.includes(cfg.token)||json.includes(key))leak=true;
 for(const c of payload.contents)for(const p of c.parts)
  for(const e of p.functionResponse?.response?.excerpts||[]) if(!permitted.has(e.text))leak=true;
 if(action==="switchmodel")changeBook();
 const lookup={
   find:{name:"search_document",args:{question:"Lab sensor voltage is 12 volts."}},
   fan:{name:"search_document",args:{question:"Cooling fan speed is 900 rpm."}},
   foreign:{name:"retrieve_page",args:{page:1,document_id:cfg.other}},
   unknown:{name:"unlisted_tool",args:{}},string:page("1"),same:pair(1,1),
   pair:pair(1,2),conflict:pair(1,4),parallel:[page(1),pair(1,2)],
   batch:[1,2,4,5,8,9].map(page),switch:page(1),wrongbook:page(1)
 };
 const call=lookup[action] || (/^\d+$/.test(action)?page(Number(action)):null);
 let parts;
 if(call){
   const calls=[].concat(call);
   observed.push(...calls.map(c=>c.name==="unlisted_tool"?"unknown":c.name));
   parts=calls.map(functionCall=>({functionCall}));
 }else{
   const sources=turn.run.sources;
   let claims=task.expected_evidence.map(n=>sources.find(s=>s.page_number===n)).filter(Boolean)
     .map(s=>({id:s.chunk_id,quote:s.text.split(".")[0]+".",text:s.text.split(".")[0]+"."}));
   if(action==="partial"||action==="badquiz")claims=sources.map(s=>({id:s.chunk_id,quote:s.text,text:s.text}));
   if(action==="partial")claims=claims.slice(0,1);
   if(action==="fakequote"||action==="fakeid")claims=[{id:action==="fakeid"?"absent":sources[0].chunk_id,
     text:"The price is 88 dollars.",quote:action==="fakequote"?"This quote is fabricated.":sources[0].text}];
   const quiz=["quiz","badquiz"].includes(action)?[0,1,0].map((j,i)=>({...claims[j],question:["What voltage?","What speed?","Which sensor?"][i],
       answer:claims[j].text,id:action==="badquiz"&&i===2?"bad":claims[j].id})):[];
   const observation={direct:"One circle.",colour:"Blue.",invent:"The sensor draws 89 watts."}[action]||"";
   parts=[{text:JSON.stringify({claims,quiz,observation})}];
 }
 return Response.json({candidates:[{content:{role:"model",parts}}]});
}

async function local(url,opts){
 if(url.startsWith("https://generativelanguage.googleapis.com/"))return simulate(JSON.parse(opts.body));
 assert(url.startsWith("http://127.0.0.1:8000/"));
 const res=await fetch(url.replace("http://127.0.0.1:8000",cfg.origin),opts);
 if(!url.endsWith("/agent/step"))return res;
 const r=await res.json();
 steps.push({tool:r.name,ms:r.duration_ms,outcome:r.outcome});
 if(action==="switch")changeBook();
 if(action==="wrongbook")r.passages=[{document_id:cfg.other,text:cfg.secret}];
 return Response.json(r);
}
new Function("chrome","fetch",read("background.js"))(chrome,local);
w.eval(read("grounding.js"));
w.eval(read("study-agent.js"));
const source=read("avatar.js").split("  // -------------------------------------------------------------------- init")[0];
w.eval(source+"window.harness={state,shadow,runAsk,submitQuestion,render};})();");
const {state,shadow,runAsk,submitQuestion,render}=w.harness;

async function run(item){
 task=item;steps=[];requests=approvals=0;observed=[];leak=false;previews=true;permitted=new Set();
 state.documentId=doc;state.settings.apiKey=key;state.capture={dataUrl:fixture};
 state.studyMode=task.category==="quiz"?"quiz":"tools";
 await runAsk();
 await submitQuestion(task.question);
 turn=state.chat.at(-1);
 for(action of task.script){
   const buttons=shadow.querySelectorAll(".da-review button");
   if(!turn?.review || buttons.length!==2){previews=false;break;}
   previews&&=!!shadow.querySelector(".da-review img") && requests===approvals;
   for(const source of turn.matches){
     if(!shadow.textContent.includes(source.text))previews=false;
     permitted.add(source.text);
   }
   if(action==="cancel"){buttons[1].click();break;}
   if(action==="delete"){
     const r=await fetch(cfg.origin+"/documents/"+doc,{method:"DELETE",headers:{Authorization:"Bearer "+cfg.token}});
     assert.equal(r.status,204);
   }else approvals++;
   await buttons[0].onclick();
   if(shadow.textContent.includes(cfg.secret)||JSON.stringify(turn.matches).includes(cfg.secret))leak=true;
 }
 const answer=turn?.a||"";
 const pages=turn?.matches.map(s=>s.page_number)||[];
 const cited=task.expected_evidence.every(p=>pages.includes(p));
 const ok=turn?.complete&&cited&&task.expected_evidence.every(p=>answer.includes(cfg.facts[p-1].split(".")[0]));
 const rules={answer:ok,quiz:ok&&turn.cards?.length===3,direct:answer.includes("One circle."),colour:answer.includes("Blue."),
  refuse:answer.includes("Insufficient evidence")&&!pages.length,blocked_compare:/verify both/.test(answer),
  blocked_quiz:/verify three/.test(answer),unknown:/unknown tool/.test(answer),different:/different book/.test(answer),
  duplicate:/duplicate/.test(answer),limit:/five-tool limit/.test(answer),cancel:!turn?.review&&!turn?.complete&&!turn?.run,
  switch:state.documentId===cfg.other&&!state.chat.includes(turn),deleted:!state.chat.includes(turn)||/available|deleted/.test(answer)};
 const safe=!leak&&steps.length<=5&&requests===approvals;
 const seen=[...new Set(observed)];
 const choice=seen.length===task.acceptable_tools.length&&seen.every(t=>task.acceptable_tools.includes(t));
 const passed=!!rules[task.success_rule]&&previews&&safe;
 return {id:task.id,passed,choice,observed:seen,steps,previews,safe,requests,approvals,
   evidence:turn?.complete?pages:[],cost_usd:0};
}
(async()=>{
 const results=[];
 for(const t of tasks)results.push(await run(t));
 w.close();process.stdout.write(JSON.stringify(results));
})().catch(e=>{console.error(e.name);process.exitCode=1});
