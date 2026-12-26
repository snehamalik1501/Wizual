"""Fresh text-only retrieval check. The original screenshot comparison stays frozen."""
import argparse, json, os
import httpx
from .live_study import ROOT, MODEL, execute, StopRun
from .live_inputs import prepare, CACHE, search_document

SAMPLE=[
 (15,"What name was given to the electrical charge associated with rubbed wax?", "negative"),
 (21,"Why does a break in the wire interrupt electron flow through air?", "Air insulates"),
 (26,"What happens to stored energy if water is pumped to a higher level?", "increases"),
 (42,"When does the lamp glow in the diode operation example?", "When the diode permits current"),
 (46,"What is the proper term for opposition to motion of free electrons in a conductor?", "resistance"),
 (54,"How does the review define power in terms of work and time?", "work per unit time"),
 (56,"Who first discovered the mathematical relationship between power dissipation and current through resistance?", "James Prescott Joule"),
 (60,"How many surface-mount resistors are on the circuit board excluding those inside chips?", "over one hundred"),
 (73,"What kind of program creates a text file for circuit simulation?", "text editor"),
 (81,"What filename is used for the edited SPICE output in the example?", "output.txt")]
def run():
    parser=argparse.ArgumentParser()
    parser.add_argument("--confirmed-free-tier",action="store_true",required=True)
    parser.parse_args()
    key=os.environ.pop("GEMINI_API_KEY")
    os.environ["HF_HUB_OFFLINE"]="1"
    folder=ROOT/"results"/"fresh_book"
    folder.mkdir(exist_ok=True)
    doc=prepare()["DC"]
    with httpx.Client(timeout=45,follow_redirects=False) as client:
        for i,(page,q,ref) in enumerate(SAMPLE,1):
            dest=folder/f"{i:02}.json"
            if dest.exists():continue
            found=search_document(CACHE,doc,q)
            record=dict(id=i,question=q,reference=ref,page=page,model=MODEL,calls=[],tools=[],matches=found["passages"])
            dest.write_text(json.dumps({**record,"error":"inflight"}))
            try:
                if found["accepted"]:
                    turn=dict(q=q,mode="direct",doc=doc,matches=record["matches"],history=[])
                    record["answer"]=execute(turn,None,client,key,record)
                else: record["error"]="below cutoff"
            except (StopRun,ValueError) as exc:
                record["error"]=str(exc)
                if isinstance(exc,StopRun):raise
            finally:
                dest.write_text(json.dumps(record,indent=2))
                print(i,record.get("error","ok"),flush=True)
if __name__=="__main__":run()
