"""Original dispatcher first-stage AddItem requests and reward wallet cap.
The predicate and action helper return values are explicit synthetic fixtures.
No actual original actor, item creation, native callback or save execution.
"""
import argparse
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
from tools.stoneage_quest_courier_action_replay import replay,source_cases,EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly
ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
RECEIPT="STONEAGE-QUEST-COURIER-GRANT-CONDITIONS-CI-20261225.json"
BLOB="35c8c076efae12a048a041c4b1178bd8aeb31eea"
def require(ok,why):
    if not ok:raise ValueError(why)
def fields(root=ROOT):
    raw=(Path(root)/RECEIPT).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==BLOB,"grant receipt changed")
    rows=json.loads(raw)["result"]
    require(len(rows)==4 and {x["item"] for x in rows}=={2622,2623,2624,2625},"grant scope")
    return [(str(x["item"]),{"FREE":x["source_expression"],"AddItem":x["source_additem"]}) for x in rows]
def audit(exe,npc):
    raw=Path(exe).read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    grants=[]
    for label,f in fields():
        for passes,helper in ((1,1),(1,0),(0,1),(0,0)):
            grants.append((f"ITEM{label}:P{passes}:H{helper}",f,passes,helper,{9:100}))
    grants=replay(raw,funcs,grants,record_additem=True)
    cap=[]
    for label,f in source_cases(npc):
        gold=int(f["AddGold"])
        for tag,balance in (("EXACT",1000000-gold),("OVER",1000000-gold+1),("FULL",1000000),("ABOVE",1000001)):
            cap.append((label+":"+tag,f,1,1,{9:balance}))
    cap=replay(raw,funcs,cap)
    require(len(grants)==16 and len(cap)==48,"fixture extent")
    return dict(schema="stoneage.quest.courier.grant-action-cap.r1",grants=grants,wallet_cap=cap,
                actual_item_created=False,actual_wallet_changed=False,native_callback=False,save_modified=False)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True);p.add_argument("--npc-dir",type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.exe,a.npc_dir),sort_keys=True))
