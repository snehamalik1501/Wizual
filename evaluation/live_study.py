"""Fresh synthetic development fixture. Separate from historical and held-out runs."""
import argparse, json, os, secrets, sqlite3, subprocess, tempfile, time
from pathlib import Path
from contextlib import closing
import httpx
from fastapi.testclient import TestClient
from backend import main
from backend.services.retriever import prepare_index, search_document

ROOT=Path(__file__).parent
OUT=ROOT/"results"/"study_live"
MODEL="gemini-3.1-flash-lite"
NAMES="Aster Birch Cedar Dune Elm Fern Grove Hazel Iris Juniper Kestrel Linden Maple Nova Olive Pine Quartz Reed Sage Willow".split()
VALUES=[17,36,49,28,55,61,78,83,94,106,117,128,139,145,156,167,178,189,191,205]
FACTS=[f"The {name} station stores {v} spare batteries. Its inspection day is {day}."
       for name,v,day in zip(NAMES,VALUES,["Monday","Tuesday","Wednesday","Thursday","Friday"]*4)]+[""]
def tasks():
    for n,name in enumerate(NAMES,1):
        yield "direct",[n],f"How many spare batteries does the {name} station store? Give the number and cite its supporting sentence."
    for i in range(4):
        n=i+1
        yield "search",[n],f"Find the {NAMES[i]} station in the handbook. How many spare batteries does it store?"
        yield "page",[n+4],f"Read PDF page {n+4}. How many spare batteries are stored there?"
        yield "compare",[n,n+4],f"Compare the spare battery counts on pages {n} and {n+4}. Give both counts."
        yield "multi",[n+8,n+12],f"Find the page for {NAMES[i+8]} station by topic, then compare it with page {n+12}. Give both battery counts."
        yield "quiz",[n+4,n+8],f"Compare pages {n+4} and {n+8}, give both battery counts and make three quiz cards about these pages."
        yield "recovery",[n+16],f"Read page 21 first. Only if that page has no text, read page {n+16} instead. How many spare batteries does the readable page list?"

class StopRun(Exception): pass

def generate(client,key,body,log):
    # Text only. Cap serialized bytes conservatively, and enforce the output limit.
    if len(json.dumps(body).encode())>48000 or body["generationConfig"]["maxOutputTokens"]>4096:
        raise ValueError("Budget exceeded")
    for attempt in range(3):
        time.sleep(max(0,generate.next-time.monotonic()))
        generate.next=time.monotonic()+6.2
        entry={"attempt":attempt+1}
        log.append(entry)
        start=time.monotonic()
        try:
            response=client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                                 headers={"x-goog-api-key":key},json=body)
            entry["status"]=response.status_code
            if response.status_code==200:
                data=response.json()
                entry["tokens"]=data.get("usageMetadata",{}).get("totalTokenCount")
                entry["version"]=data.get("modelVersion")
                return data
            if response.status_code not in (500,502,503,504):
                raise StopRun("HTTP "+str(response.status_code))
        except (httpx.TimeoutException,httpx.NetworkError) as e:
            entry["status"]=type(e).__name__
        finally:
            entry["ms"]=round((time.monotonic()-start)*1000)
        if attempt<2:
            time.sleep(2**attempt)
    raise StopRun("Retries exhausted")
generate.next=0

def execute(t,api,client,key,log):
    env={k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","TEMP","TMP")}
    proc=subprocess.Popen(["node",str(ROOT/"live_bridge.cjs")],stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,text=True,encoding="utf8",env=env)
    try:
        payload=t
        for _ in range(13):
            print(json.dumps(payload),file=proc.stdin,flush=True)
            msg=json.loads(proc.stdout.readline())
            kind,x=msg["type"],msg["data"]
            if kind=="done":return x
            if kind=="error":raise ValueError(x)
            if kind=="model":
                payload=generate(client,key,x,log["calls"])
            elif kind=="step":
                r=api.post("/agent/step",json=dict(document_id=t["doc"],session=t["session"]["session"],name=x["name"],args=x["args"]))
                r.raise_for_status()
                payload=r.json()
                log["tools"].append(dict(name=x["name"],args=x["args"],outcome=payload["outcome"]))
            else: raise ValueError("Bad bridge message")
        raise ValueError("Turn limit")
    finally:
        proc.kill()
        proc.wait()

def main_run():
    parser=argparse.ArgumentParser()
    parser.add_argument("--confirmed-free-tier",action="store_true",required=True)
    parser.parse_args()
    key=os.environ.pop("GEMINI_API_KEY")
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["DIAGRAMAI_TOKEN"]=secrets.token_hex()
    os.environ["DIAGRAMAI_SEARCH"]="dense"
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, TestClient(main.app,headers={"Authorization":"Bearer "+os.environ["DIAGRAMAI_TOKEN"]}) as api,httpx.Client(timeout=45,follow_redirects=False) as client:
        db=main.DB_PATH=Path(tmp)/"fixture.sqlite"
        doc=main.save_document(db,"Station inventory",FACTS)
        with closing(sqlite3.connect(db)) as c:prepare_index(c,doc)
        for idx,(category,pages,q) in enumerate(tasks(),1):
            path=OUT/f"{idx:02d}.json"
            if path.exists():continue
            t=dict(q=q,doc=doc,mode="direct" if category=="direct" else "quiz" if category=="quiz" else "tools",history=[])
            log=dict(id=idx,category=category,question=q,expected=pages,tools=[],calls=[],model=MODEL)
            if category=="direct":
                res=search_document(db,doc,q)
                t["matches"]=res["passages"] if res["accepted"] else []
                log["matches"]=t["matches"]
            else:
                r=api.post("/agent/start",json={"document_id":doc})
                r.raise_for_status()
                t["session"]=r.json()
            path.write_text(json.dumps({**log,"error":"inflight"}))
            try:
                log["answer"]=execute(t,api,client,key,log)
            except (ValueError,StopRun) as exc:
                log["error"]=str(exc)
                if isinstance(exc,StopRun):raise
            finally:
                path.write_text(json.dumps(log,indent=2),encoding="utf8")
                print(idx,category,len(log["calls"]),log.get("error","ok"),flush=True)

if __name__=="__main__":main_run()
