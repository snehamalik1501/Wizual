// Exercise the shipped orchestration in an isolated process. No key in this process.
const vm=require("node:vm"),fs=require("node:fs");
const ctx={};
for(const file of ["grounding.js","study-agent.js"])
  vm.runInNewContext(fs.readFileSync(file,"utf8"),ctx);
const input=require("node:readline").createInterface({input:process.stdin})[Symbol.asyncIterator]();
async function exchange(type,data){
  console.log(JSON.stringify({type,data}));
  return JSON.parse((await input.next()).value);
}
async function main(){
  const t=JSON.parse((await input.next()).value);
  if(t.mode==="direct"){
    const req=ctx.DiagramGrounding.request(t,"English");
    const result=await exchange("model",req);
    const raw=result.candidates[0].content.parts.filter(p=>!p.thought).map(p=>p.text).join("");
    return {...ctx.DiagramGrounding.validate(raw,t.matches,false,true),raw:JSON.parse(raw)};
  }
  const run=ctx.StudyAgent.start(t,t.session,"English");
  for(let i=0;i<6;i++){
    const result=await ctx.StudyAgent.advance(run,r=>exchange("model",r),(_,x)=>exchange("step",x),()=>true);
    if(result.final)return result.final;
  }
  throw Error("Tool limit");
}
main().then(data=>console.log(JSON.stringify({type:"done",data})))
.catch(e=>console.log(JSON.stringify({type:"error",data:e.message})));
