// Replay immutable Gemini responses against current extension validation. No API calls.
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const ctx={};vm.runInNewContext(fs.readFileSync("grounding.js","utf8"),ctx);
const output=[],dir=path.join(__dirname,"results","fresh_book");
for(const file of fs.readdirSync(dir).filter(x=>x.endsWith(".json")).sort()){
  const r=JSON.parse(fs.readFileSync(path.join(dir,file)));
  if(!r.answer)throw Error("Missing response "+r.id);
  const raw=r.answer.raw;
  const out=ctx.DiagramGrounding.validate(JSON.stringify(raw),r.matches,false,true);
  for(const [j,c] of raw.claims.entries()){
    const entry=r.matches[Number(c.id.slice(1))-1];
    const a=out.audit[j];
    if(a.quote && !entry.text.includes(a.quote))throw Error("Nonliteral span");
    output.push({task:r.id,question:r.question,reference:r.reference,claim:c.text,raw:c.quote,
      page:entry?.page_number,source:entry?.chunk_id,exact:!!entry?.text.includes(c.quote),
      validation:a.reason,recovered:!!a.recovered,span:a.quote});
  }
}
fs.writeFileSync(path.join(dir,"..","book_replay.json"),JSON.stringify(output,null,2));
console.log(output.map(r=>[r.task,r.page,r.exact,r.recovered,r.validation]));
