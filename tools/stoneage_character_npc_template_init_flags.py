"""Bound original NPC initialization flag evidence for template and transit roles.
Direct/descendant observations are not a native initialization execution proof.
"""
import argparse,json,re,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_template_registration import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly,DIRECT

BYTES=45470
SHA="200ecfc77a27ed12e34ca7cb1175b27f45bc60c7e3502ad1d7d7ac8b2b4f7858"
ROLE_INIT={"Quiz":"_NPC_QuizInit","Transmigration":"_NPC_TransmigrationInit","TranserMan":"_NPC_TranserManInit","Airplane":"_NPC_AirInit","Bus":"_NPC_BusInit"}

def digest(raw):return sha256(raw).hexdigest()

def inspect(fn):
    seq=fn["instructions"];calls=[]
    for i,(addr,op) in enumerate(seq):
        m=DIRECT.fullmatch(op)
        if m:calls.append(dict(va=addr,target=m[2],window=seq[max(i-10,0):i+2]))
    flags=[c for c in calls if re.search(r"setFlg|getFlg|setFlag|getFlag",c["target"],re.I)]
    indirect=[dict(va=a,instruction=o) for a,o in seq if o.startswith("call") and not DIRECT.fullmatch(o)]
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),
                direct_call_targets=dict(__import__("collections").Counter(x["target"] for x in calls)),
                flag_calls=flags,indirect_calls=indirect,
                instructions=seq if len(seq)<=240 else None)

def run(exe,report):
    prior=exact(Path(report).read_bytes(),BYTES,SHA)
    require(prior["exact_shape_matches"]=={r:1 for r in ROLE_INIT} and prior["original_template_rows"]==116,
            "accepted original registration shape")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs}
    roles={}
    for role,name in ROLE_INIT.items():
        f=byname[name]
        accepted=prior["compiled_callback_symbols"][role][name[5:]]
        require(accepted==[True,f["va"]],"exact original registered init symbol")
        roles[role]=inspect(f)
    default_names=("_CHAR_getDefaultChar","_CHAR_initCharOneArray","_NPC_setDefaultNPCTemplate",
                   "_NPC_copyFunctionSetToChar","_NPC_generateLoop","_NPC_searchFunctionSet")
    default={name:inspect(byname[name]) for name in default_names if name in byname}
    require(all(n in default for n in default_names[2:]),"exact original template chain")
    for name in default_names[2:]:
        require(default[name]["trace_sha256"]==prior["traces"][name]["trace_sha256"],"same accepted compiled template trace")
    # Identify possible helper chains without treating unexamined indirect
    # calls or absence of a direct flag call as evidence of overability.
    helpers={}
    for role,record in roles.items():
        hits={}
        for target in record["direct_call_targets"]:
            if target in byname and re.search(r"NPC|CHAR",target) and target not in ROLE_INIT.values():
                hits[target]=inspect(byname[target])
        require(len(hits)<=80,"bounded role helper scope")
        helpers[role]=hits
    return dict(schema="stoneage.character-npc.template-init-flags.r1",roles=roles,default_chain=default,
                immediate_role_helpers=helpers,registered_roles=5,original_template_rows=116,
                native_initialization_executed=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("roles","default_chain","immediate_role_helpers")},
                      "role_summary":{k:{a:b for a,b in v.items() if a!="instructions"} for k,v in r["roles"].items()},
                      "default_symbols":list(r["default_chain"]),
                      "helper_counts":{k:len(v) for k,v in r["immediate_role_helpers"].items()},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
