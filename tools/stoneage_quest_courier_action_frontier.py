"""Original reward action/selector static frontier, exact recovered25 PE.

Identify script field spellings (including case variants and suffixed strings),
their bounded references, and action call sites before executing callbacks.
No raw executable, text, original source, or reward mutation.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from tools.stoneage_quest_courier_conditions import audit_private
from tools.stoneage_map_world_original_117_fee_probe import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections

PINS={
    "_NPC_WarpManTalked":"c95a46051a155fa3ca07a6f28a160c663e51d47a8dad906fb7451f8f1e89a02b",
    "_NPC_WarpManWindowTalked":"2f3d849fdead2a1eb7236ffe1547d8f32d74e9696a8189f0aa35844e26cf122a",
    "_Action_RunDoEventAction":"43d6b2d9f8a3884812b6bfb8463314bb30c8a1781cf2373692f37e2bc617bc7d",
    "_NPC_ActionDelItem":"ff73d9fc374a60864ac6abbd14635a8712ac0c48ef0647e13436c2172be83202",
}
TOKENS=(b"AddExps",b"AddExp",b"AddGold",b"DelItem",b"DelPet",b"TALKEVENT",b"NOFREE",b"NEWWARPMAN")
CALL=re.compile(r"^call\s+([0-9a-f]+)\s+<([^>]+)>$",re.I)
IMMEDIATE=re.compile(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])")
def require(ok,why):
    if not ok:raise ValueError(why)

def literal_candidates(raw,base,pieces):
    """Match ASCII fragments case-insensitively even inside C strings.
    Return token identity, address and exact/fragment flags; no surrounding text.
    """
    out={k.decode():[] for k in TOKENS}
    for section,rva,length,offset,_ in pieces:
        data=raw[offset:offset+length]
        for token in TOKENS:
            for hit in re.finditer(re.escape(token),data,re.I):
                pos=hit.start();end=hit.end()
                # Include the start of a containing string for embedded labels.
                start=pos
                while start>0 and pos-start<64 and 32<=data[start-1]<=126:start-=1
                if start>0 and data[start-1]!=0:start=pos
                tail=end
                while tail<len(data) and tail-end<64 and 32<=data[tail]<=126:tail+=1
                if tail>=len(data) or data[tail]!=0:continue
                out[token.decode()].append(dict(va=base+rva+pos,string_va=base+rva+start,
                    exact=pos==start and end==tail,case_exact=data[pos:end]==token,section=section,
                    string_sha256=sha256(data[start:tail]).hexdigest()))
    require(all(len(v)<=128 for v in out.values()),"literal inventory exceeds scope")
    return out

def trace(functions,literals):
    out={}
    for name,pin in PINS.items():
        rows=[f for f in functions if f["symbol"]==name]
        require(len(rows)==1,"ambiguous original action symbol")
        f=rows[0];ins=f["instructions"]
        digest=sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest()
        require(digest==pin,"original action fingerprint changed")
        calls=[];refs=[]
        for i,(address,op) in enumerate(ins):
            match=CALL.fullmatch(op)
            if match:
                callee=match[2]
                if re.search(r"Action|Gold|Exp|Item|Pet|CHAR_.*Int|GetStrFromStr|WarpMan|[Ww]indow",callee):
                    calls.append(dict(va=address,target=callee,window=ins[max(0,i-5):i+3]))
            operands={int(v,16) for v in IMMEDIATE.findall(op)}
            keys=[k for k,rows in literals.items() if operands&{v[a] for v in rows for a in ("va","string_va")}]
            if keys:refs.append(dict(va=address,keys=keys,window=ins[max(0,i-5):i+4]))
        require(len(calls)<=100 and len(refs)<=60,"trace extent exceeds bound")
        out[name]=dict(sha256=digest,entry=f["va"],references=refs,calls=calls)
    require(any(x["target"]=="_NPC_ActionDelItem" for x in out["_Action_RunDoEventAction"]["calls"]),"dispatcher item call absent")
    require(any(x["target"]=="_Action_RunDoEventAction" for x in out["_NPC_WarpManWindowTalked"]["calls"]),"callback dispatch absent")
    return out

def audit(exe,npc):
    private=audit_private(npc)
    raw=Path(exe).read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"original PE changed")
    base,pieces=sections(raw);literals=literal_candidates(raw,base,pieces)
    functions=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    report=trace(functions,literals)
    # Retain separate bounded inventory of compiled experience-related functions.
    exp=[dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(f["instructions"]))
         for f in functions if re.search(r"(?:AddExp|setMaxExp|levelUp|upLevel|setExp)",f["symbol"],re.I)]
    require(len(exp)<=100,"experience symbol scope")
    return dict(schema="stoneage.quest.courier.action-frontier.r1",private=private,
                literals=literals,functions=report,experience_symbols=exp,
                actual_callback_executed=False,delitem_executed=False,gold_executed=False,experience_executed=False,
                save_modified=False,raw_source_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True);p.add_argument("--npc-dir",type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.exe,a.npc_dir),sort_keys=True))
