"""Exact-carrier WarpMan MONEY field and compiled reference evidence.

No activation, native execution, original NPC text or executable publication.
A numeric field, literal reference or nearby call is not a debit proof.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from tools.stoneage_map_world_priority_warpman import INDEX,audit,key_fields,require
from tools.stoneage_transport_usage_probe import merge_file
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals,parse_disassembly

KEYS=(b"MONEY",b"Money",b"money",b"FREE",b"Free",b"free",b"WARP",b"Warp",b"warp")
SCOPE={(100,10601),(100,11101),(10202,10204),(1020,1021),(10918,10919),
       (120,122),(1400,10402),(200,20901),(20604,20605),(20710,20711),(3020,3021)}
def field_summary(data):
    fields=key_fields(data)
    money=fields.get(b"money",[])
    values=[int(v) for v in money if re.fullmatch(rb"[+-]?[0-9]+",v)]
    return dict(money_field_count=len(money),numeric_money_values=values,
                exact_single_integer_money=len(money)==len(values)==1,
                free_field_count=len(fields.get(b"free",[])),
                free_empty=fields.get(b"free")==[b""],
                field_keys=sorted(k.decode("ascii","replace") for k in fields))
def message_shape(data):
    fields=key_fields(data)
    def shape(name):
        values=fields.get(name,[])
        return dict(count=len(values),contains_percent8d=any(b"%8d" in v for v in values),
                    contains_percent4d=any(b"%4d" in v for v in values),
                    other_percent_directives=any(b"%" in v.replace(b"%8d",b"").replace(b"%4d",b"").replace(b"%%",b"") for v in values))
    return dict(free_message=shape(b"freemsg"),pay_message=shape(b"paymsg"),
                unrecognized_segments=[dict(bytes=len(v),sha256=hashlib.sha256(v).hexdigest(),
                    comment_like=v.lstrip().startswith((b"#",b"//",b";")))
                    for v in fields.get(b"<unrecognized>",[])])

def source_rows(npc_dir,setup):
    pre=audit(npc_dir,setup)
    index=json.loads(INDEX.read_bytes())
    out=[]
    for row in index["rows"]:
        pair=(row["source_floor"],row["target_floor"])
        if pair not in SCOPE:continue
        script=npc_dir/row["script_path"]
        raw=script.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==row["script_sha256"],"exact source identity")
        matching=[p for p in pre["rows"] if p["source_floor"]==pair[0] and p["target"][0]==pair[1]]
        require(len(matching)==1,"preflight pair multiplicity")
        p=matching[0]
        out.append(dict(source_floor=pair[0],target_floor=pair[1],script_sha256=row["script_sha256"],
                        status=p["status"],source_hashes_verified=p["source_hashes_verified"],
                        ordinal_verified=p["ordinal_verified"],collector_match_count=p["collector_match_count"],
                        level_one_predicate_only=p.get("level_one_predicate_only"),
                        **field_summary(merge_file(script)),**message_shape(merge_file(script))))
    require(len(out)==len(SCOPE) and {(r["source_floor"],r["target_floor"]) for r in out}==SCOPE,
            "source candidate scope")
    return out
def compiled_summary(functions,literals):
    names=[f for f in functions if re.search(r"warpman",f["symbol"],re.I)]
    require(bool(names),"no WarpMan compiled symbols")
    require(len({f["symbol"] for f in names})==len(names),"ambiguous WarpMan symbols")
    report=[]
    for f in names:
        ins=f["instructions"]
        require(ins and ins[0][0]==f["va"] and len(dict(ins))==len(ins),"compiled entry drift")
        refs=[];calls=[]
        for i,(addr,line) in enumerate(ins):
            operands={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",line)}
            keys=sorted(k for k,locations in literals.items() if operands&{v["va"] for v in locations})
            if keys:
                refs.append(dict(va=addr,keys=keys,window=ins[max(0,i-8):i+12]))
            m=DIRECT.fullmatch(line)
            if m and re.search(r"getint|setint|gold|money|warp|atoi|strtol|getstrfromstr",m[2],re.I):
                calls.append(dict(va=addr,target=m[2],window=ins[max(0,i-7):i+6]))
        report.append(dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(ins),
                           trace_sha256=hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
                           literal_reference_count=len(refs),literal_references=refs[:24],
                           focused_call_count=len(calls),focused_calls=calls[:48]))
    return report
def negative_branch_trace(functions,literals):
    """Exact previous function fingerprints, focused branch/call operands only.

    The descendant C implementation motivates the hypothesis, not admission.
    Preserve both confirmation and refusal paths for independent dataflow review.
    """
    require({r["va"] for r in literals["MONEY"]}=={0x59dcd9},"MONEY literal identity drift")
    pins={
        "_NPC_WarpMan_selectWindow":(0x4a52b0,622,"f89462dfa68559bc2c7726d7b0813a15e251a7af56276554b05483c4431e6a49"),
        "_NPC_WarpManWindowTalked":(0x4a6da0,415,"2f3d849fdead2a1eb7236ffe1547d8f32d74e9696a8189f0aa35844e26cf122a")}
    spans={
        "_NPC_WarpMan_selectWindow":[(0x4a5576,0x4a5610),(0x4a5b4f,0x4a5ba5),(0x4a5cd0,0x4a5d35)],
        "_NPC_WarpManWindowTalked":[(0x4a72b0,0x4a7335),(0x4a7469,0x4a748e)]}
    expected_calls={0x4a5b6b:"_NPC_Util_GetStrFromStrWithDelim",0x4a5b7c:"_strchr",
                    0x4a5cec:"_NPC_Util_GetStrFromStrWithDelim",0x4a5cfd:"_strchr",
                    0x4a730d:"__CHAR_DelGold",0x4a7489:"__CHAR_warpToSpecificPoint"}
    out={}
    for name,(entry,count,digest) in pins.items():
        found=[f for f in functions if f["symbol"]==name]
        require(len(found)==1,"negative branch compiled symbol drift")
        f=found[0];ins=f["instructions"];by_va=dict(ins)
        require(f["va"]==entry and len(ins)==len(by_va)==count and
                hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest()==digest,
                "negative branch function fingerprint drift")
        for addr,target in expected_calls.items():
            if addr in by_va:
                m=DIRECT.fullmatch(by_va[addr])
                require(m is not None and m[2]==target,"negative branch call target drift")
        windows=[]
        for a,b in spans[name]:
            lines=[(va,line) for va,line in ins if a<=va<=b]
            require(bool(lines),"negative branch empty span")
            windows.append(dict(start=a,end=b,instructions=lines))
        # Keep only call sites and immediate comparisons outside the small windows.
        calls=[(a,line) for a,line in ins if DIRECT.fullmatch(line) and
               re.search(r"PassCheck|GetStrFromStrWithDelim|strchr|strstr|WN_send|setWorkInt|getWorkInt|DelGold|warpToSpecificPoint|CONNECT_set_pass|CONNECT_set_first_warp",line)]
        branches=[(a,line) for a,line in ins if re.match(r"^(cmp|test)\s",line) and
                  re.search(r"(?:0xffffffff|0xfffffffe|0x989681|0x989680|0x0|,0x1|,0x2)$",line)]
        out[name]=dict(entry=entry,instruction_count=count,trace_sha256=digest,windows=windows,
                       relevant_calls=calls,selected_comparisons=branches[:48])
    return dict(functions=out,descendant_source={"repository":"BismarckDD/Stoneage",
                "commit":"2f736808ff4361f5429ee919b718c88fabb60346",
                "path":"server/gmsv/npc/npc_warpman.c","blob":"f0e6d737cbc5ec7039e5ca32dd717159dcb93e28",
                "free_success_lines":[270,283],"negative_money_refusal_lines":[304,331],
                "qualification":"DESCENDANT_ONLY_HYPOTHESIS"},
                exact_compiled_reference_verified=True,negative_money_semantics_verified=False,
                native_execution=False,new_active_edges=0)

def run(exe,npc_dir,setup):
    raw=exe.read_bytes()
    require((len(raw),hashlib.sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"original executable identity")
    base,sects=sections(raw)
    literals=locate_literals(raw,base,sects,KEYS)
    decoded=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                    text=True,errors="replace",timeout=60)
    return dict(schema="stoneage.map-world.warpman-money-source.r1",exe_sha256=EXE_EXPECTED_SHA,
                source_rows=source_rows(npc_dir,setup),literal_locations=literals,
                compiled_functions=compiled_summary(parse_disassembly(decoded),literals),
                negative_money_branch=negative_branch_trace(parse_disassembly(decoded),literals),
                money_semantics_verified=False,native_execution=False,new_active_edges=0,raw_assets_published=False)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("exe","npc-dir","setup"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.exe,a.npc_dir,a.setup),sort_keys=True))
if __name__=="__main__":main()
