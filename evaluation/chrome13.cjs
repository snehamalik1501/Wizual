// From repo root. Use a fresh test directory, never a personal Chrome profile.
const { chromium }=require("playwright");
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {spawn,execFileSync}=require("node:child_process");
const dir=path.resolve(process.argv[2]),output=path.resolve(process.argv[3]);
const ext=path.join(dir,"extension"),port=48976,base="http://127.0.0.1:"+port;
const token=require("node:crypto").randomUUID();
const pause=n=>new Promise(r=>setTimeout(r,n));
let server,browser;
async function boot(){
  server=spawn(process.env.DEMO_PYTHON||".venv/Scripts/python.exe",["-m","evaluation.demo_server",dir,port,...(server?[]:['warm'])],
    {stdio:"inherit",env:{...process.env,DIAGRAMAI_TOKEN:token,HF_HUB_OFFLINE:"1"}});
  for(let i=0;i<600;i++){
    if(server.exitCode!==null) throw Error("Test backend exited");
    try{if((await fetch(base+"/health",{headers:{Authorization:"Bearer "+token}})).ok)return}catch{}
    await pause(250);
  }
  throw Error("Backend startup timeout");
}
function simulate(url,opts){
  const req=JSON.parse(opts.body),p=req.contents.at(-1).parts;
  const reply=part=>Response.json({candidates:[{content:{role:"model",parts:[part]}}]});
  let claims=[];
  if(req.tools){
    if(!p[0].functionResponse)return reply({functionCall:{name:"compare_sections",args:{first_page:1,second_page:2}}});
    claims=p[0].functionResponse.response.excerpts.map(e=>({id:e.id,
      quote:e.page===1?"assigned partner":"Read the arrows from left",
      text:e.page===1?"Page 1 assigns a partner.":"Page 2 shows the route from left to right."}));
  }else if(p[1]?.text){
    const src=JSON.parse(p[1].text).excerpts.find(e=>e.text.includes("purple"));
    claims=[{id:src.id,quote:"purple card for book returns",text:"Use the purple card for book returns."}];
  }else return reply({text:"The barcode reader is in the middle."});
  return reply({text:JSON.stringify({observation:"The reader sits between the slot and the cart.",claims,quiz:[]})});
}
async function record(){
  fs.mkdirSync(ext,{recursive:true});
  for(const f of ["manifest.json","assets","icons","lib","avatar.css","options.html","options.js","study-agent.js","grounding.js"])
    fs.cpSync(f,path.join(ext,f),{recursive:true});
  const read=f=>fs.readFileSync(f,"utf8");
  fs.writeFileSync(path.join(ext,"background.js"),simulate.toString()+"\n"+read("background.js")
    .replace("await geminiFetch(url, {","await simulate(url, {").replace("http://127.0.0.1:8000",base)
    .replace("https://generativelanguage.googleapis.com","invalid:offline"));
  fs.writeFileSync(path.join(ext,"avatar.js"),read("avatar.js").split("  // -------------------------------------------------------------------- init")[0]
    .replace('mode: "closed"','mode: "open"')+`
    (async()=>{
      state.settings.apiKey="fixture";
      state.capture={dataUrl:document.querySelector("article img").src};
      state.img=new Image();state.img.src=state.capture.dataUrl;await state.img.decode();
      await runAsk();
    })();
    })();`);
  await boot();
  const data=JSON.parse(read(path.join(dir,"demo.json")));
  browser=await chromium.launchPersistentContext("",{channel:"chromium",headless:true,
    args:["--disable-extensions-except="+ext,"--load-extension="+ext,"--disable-background-networking"],
    viewport:{width:1280,height:800}});
  const worker=browser.serviceWorkers()[0]||await browser.waitForEvent("serviceworker");
  await worker.evaluate(t=>chrome.storage.session.set({localToken:t}),token);
  const page=await browser.newPage();
  page.setDefaultTimeout(12000);
  const template=read("evaluation/demo.cjs").split("page.setContent(`")[1].split("`);")[0];
  await page.route(base+"/demo",r=>r.fulfill({contentType:"text/html; charset=utf-8",body:template.replace('${data.image}',data.image)}));
  await page.goto(base+"/demo");
  const el=s=>page.locator(s).last(), toggle=el(".da-library input");
  const ask=async q=>{await el("#da-ask-input").fill(q);await el("#da-send-btn").click()};
  const approve=()=>page.locator(".da-review button").first().click();
  let step=0;
  async function frame(title,body){
    await page.evaluate(([t,b,n])=>{
      document.querySelector("h1").textContent=t;document.querySelector("p").textContent=b;
      document.querySelector("#step").textContent="0"+n+"   /   06";
    },[title,body,++step]);
    await pause(450);
    await page.screenshot({path:path.join(dir,"frame"+step+".png"),animations:"disabled"});
    console.log(title);
  }
  try{
    await ask("What is in the middle?");await approve();
    await page.getByText(/barcode reader is in/).last().waitFor();
    await toggle.check();
    await el(".da-study-mode").waitFor();
    await frame("Follow a book return","The diagram shows the route. Select Library.pdf to look up the procedure that goes with it.");
    await ask("Which colour card identifies book returns?");
    await el(".da-review").waitFor();
    await frame("Review the excerpts","Check the selected book and screenshot before sharing. This offline demo simulates every Gemini reply.");
    await approve();await el(".da-passage").waitFor();
    await el(".da-passage").evaluate(e=>{e.open=true;
      const mark=e.querySelector('mark');
      if(!mark || !mark.textContent.includes("purple card"))throw Error("Missing citation highlight");
      mark.scrollIntoView({block:"center"});
    });
    assert.match(await el(".da-passage").textContent(),/purple card/i);
    await frame("Verify the citation","Page 1 names the purple card. Compare the quoted words with the answer before relying on it.");
    await el(".da-study-mode").selectOption("tools");
    await ask("Compare pages 1 and 2.");
    await page.getByText("Review recent conversation").waitFor();
    await approve();await page.getByText(/Review local tool results/).last().waitFor();
    await frame("Compare two sections","The agent requested pages 1 and 2. Review both excerpts before allowing another request.");
    await approve();await page.getByText(/Page 2 shows the route/).last().waitFor();
    await frame("Check both sources","Page 1 explains how partners work together. Page 2 explains how to read the arrows.");
    await page.reload();await toggle.check();await el(".da-study-mode").waitFor();
    await ask("How many minutes does book returns take?");
    await page.getByText(/Weak evidence/).last().waitFor();
    assert.equal(await page.locator(".da-passage").count(),0);
    await frame("Leave the time unknown","No passage clears the cutoff. Ask a more specific question or check another source. This question stays local.");
    server.kill();await pause(600);await boot();await page.reload();await toggle.check();
    assert.equal(await el(".da-library select").inputValue(),data.doc);
    fs.writeFileSync("evaluation/results/chrome13.json",JSON.stringify({chrome:browser.browser().version(),
      fixture:"Library.pdf, supplied diagram crop, simulated Gemini",passed:["screenshot answer","PDF citation","history preview","compare_sections","weak evidence","same document after restart"]},null,2));
  }catch(e){console.error((await el(".da-library").evaluate(e=>e.getRootNode().textContent.slice(-700)).catch(()=>'')));throw e}
  execFileSync("ffmpeg",["-v","error","-y","-framerate","1/15","-start_number","1","-i",path.join(dir,"frame%d.png"),"-vf","fps=12","-t","90","-c:v","libx264","-threads","3","-preset","veryfast","-crf","16","-pix_fmt","yuv420p","-movflags","+faststart",output]);
}
record().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{server?.kill();await browser?.close()});
