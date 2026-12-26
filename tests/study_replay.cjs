// Recheck the complete raw direct sample against today's validator offline.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const context={};
vm.runInNewContext(fs.readFileSync("grounding.js","utf8"),context);
let exact=0,total=0;
for(let i=1;i<=20;i++){
  const row=JSON.parse(fs.readFileSync("evaluation/results/study_live/"+String(i).padStart(2,"0")+".json"));
  const result=context.DiagramGrounding.validate(JSON.stringify(row.answer.raw),row.matches,false,true);
  total+=row.answer.raw.claims.length;
  exact+=result.audit.filter(c=>c.reason==="exact").length;
  assert.equal(result.answer,row.answer.answer);
}
console.log({exact,total});
