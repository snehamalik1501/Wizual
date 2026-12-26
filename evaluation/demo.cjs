// Offline browser harness. Uses real Ask UI, captured search results and simulated Gemini.
const { chromium } = require("playwright");
const fs = require("node:fs"), path = require("node:path");
const {execFileSync} = require("node:child_process");
const dir = path.resolve(process.argv[2]), output = path.resolve(process.argv[3]);
const data = JSON.parse(fs.readFileSync(path.join(dir,"demo.json")));
const read = p => fs.readFileSync(path.join(__dirname,"..",p),"utf8");
const assets = {};
for(const name of ["happy","thinking","waiting","listening"]){
  const file = "assets/mascot/"+name+".png";
  assets[file]="data:image/png;base64,"+fs.readFileSync(file).toString("base64");
}
assets["avatar.css"]="data:text/css;base64,"+Buffer.from(read("avatar.css")).toString("base64");
async function record(){
  const browser=await chromium.launch();
  try {
    const page=await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1.5,offline:true});
    page.on("pageerror", e=>console.error(e.message));
    await page.setContent(`<style>
      body{margin:0;background:#f8f5fc;color:#302544;font:22px "Segoe UI",sans-serif}
      main{width:700px;margin:64px 0 0 68px}
      header{display:flex;align-items:center;gap:22px;font-weight:700}
      span{color:#963173;background:#f7dfee;border-radius:24px;padding:10px 18px;font-size:16px}
      h1{font-size:50px;letter-spacing:-1.5px;line-height:1.1;margin:22px 0}
      p{line-height:1.55;min-height:110px;color:#594e6d}
      article{background:white;border-radius:22px;padding:25px;border:1px solid #e4dcec}
      article img{width:100%;margin-top:15px}
      small{font-weight:600;color:#116866}
      footer{font-size:17px;margin-top:34px;color:#78668c}
      #step{font-size:17px;margin-top:62px;color:#963173;font-weight:700;letter-spacing:2px}
      </style><main><header>Wizual <span>Offline demo · Simulated Gemini responses</span></header>
      <div id="step"></div><h1></h1><p></p><article><small>Library.pdf &nbsp; / &nbsp; Book returns &nbsp; / &nbsp; Page 2</small>
      <img src="${data.image}"></article><footer>Fictional study material &nbsp; · &nbsp; No external requests</footer></main>`);
    await page.evaluate(({data,assets})=>{
      window.fixture=data;
      window.chrome ??= {};
      window.chrome.runtime={getURL:p=>assets[p],onMessage:{addListener(){}},async sendMessage(msg){
        if(msg.type==="DA_BOOKS")return {data:[{name:"Library.pdf",document_id:data.doc}]};
        if(msg.type==="DA_SEARCH")return {data:data.rows[Number(msg.question.includes("minutes"))]};
        if(msg.type!=="DIAGRAMAI_GEMINI")throw Error(msg.type);
        const input=JSON.parse(msg.contents[0].parts[1].text);
        const source=input.excerpts.find(s=>s.text.includes("purple"));
        const claims=input.question.includes("minutes")?[]:[{text:"Use the purple card for book returns.",id:source.id,quote:"purple card for book returns"}];
        const text=JSON.stringify({observation:"The barcode reader sits between the return slot and the sorting cart.",claims});
        return {ok:true,data:{candidates:[{content:{parts:[{text}]}}]}};
      }};
      window.chrome.storage={onChanged:{addListener(){}}};
    },{data,assets});
    await page.addScriptTag({content:read("grounding.js")});
    const script=read("avatar.js").split("  // -------------------------------------------------------------------- init")[0];
    await page.addScriptTag({content:script+"window.demo={state,shadow,runAsk,submitQuestion};})();"});
    await page.evaluate(async()=>{
      const {state,runAsk}=demo;
      state.settings.apiKey="simulation";
      state.capture={dataUrl:fixture.image};
      state.img=new Image();state.img.src=fixture.image;await state.img.decode();
      await runAsk();
    });
    let i=0;
    async function slide(title,body,action){
      await page.evaluate(([title,body,n])=>{
        document.querySelector("h1").textContent=title;
        document.querySelector("p").textContent=body;
        document.querySelector("#step").textContent="0"+n+"   /   09";
      },[title,body,++i]);
      if(action)await page.evaluate(action);
      await page.waitForTimeout(400);
      await page.screenshot({path:path.join(dir,"step"+i+".png"),animations:"disabled"});
    }
    await slide("Ask about a diagram","A return slot, a barcode reader and a sorting cart appear in this diagram. Which colour card goes with this activity?");
    await slide("Choose the source","Switch on Use document and choose Library.pdf. The diagram shows the route. The handbook explains the procedure.",()=>demo.shadow.querySelector(".da-library input").click());
    await slide("Ask a specific question","The local search engine ranks passages from the selected PDF. Here we replay its five highest-scoring matches.",()=>{demo.shadow.querySelector("#da-ask-input").value=fixture.questions[0]});
    await slide("Review before sharing","Check the screenshot and excerpts. Cancel keeps them local. This demonstration simulates sending the request.",()=>demo.submitQuestion(fixture.questions[0]));
    await slide("Read the answer","Pixi separates what is visible in the diagram from the handbook claim. The numbered reference opens the supporting page.",()=>demo.shadow.querySelector(".da-review button").onclick());
    await slide("Check the passage","On page 1, the identification instructions specify a purple card. Check the wording before relying on the answer.",()=>{
      const card=demo.shadow.querySelector(".da-passage");card.open=true;card.scrollIntoView({block:"end"});
    });
    await slide("Try a missing detail","The handbook describes the order of operations. Does it also say how long a return takes?",()=>{demo.shadow.querySelector(".da-passage").open=false;demo.shadow.querySelector("#da-ask-input").value=fixture.questions[1]});
    await slide("Check the evidence","The search score falls below the saved cutoff. Pixi keeps this question local.",()=>demo.submitQuestion(fixture.questions[1]));
    await slide("Leave the gap visible","No duration appears in the handbook. Pixi suggests a more specific question and adds no textbook citation.");
    await page.screenshot({path:path.join(dir,"last.png")});
    if(!await page.evaluate(()=>demo.state.chat[0].matches.length===1 && demo.state.chat[1].a.includes('Weak evidence') && !demo.state.chat[1].matches.length))throw Error("Demo validation failed");
  } finally {await browser.close()}
  execFileSync("ffmpeg",["-v","error","-y","-framerate","1/10","-start_number","1","-i",path.join(dir,"step%d.png"),"-vf","fps=12","-t","90","-c:v","libx264","-threads","3","-preset","veryfast","-crf","16","-pix_fmt","yuv420p","-movflags","+faststart",output]);
}
record().catch(e=>{console.error(e);process.exitCode=1});
