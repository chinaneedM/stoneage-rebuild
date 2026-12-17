"""Hash-gated static carried-slot screen for preserved mixed25.
Numeric operands are candidates, not proven capacity or official deployment.
No original executable or full disassembly is emitted.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA

EXE_BYTES = 1897867
REQUIRED = {"_NPC_SetNewItem": 0x49c7c0,
            "_CHAR_addItemSpecificItemIndex": 0x475d50}
OPTIONAL = ("_CHAR_findEmptyItemBox", "_CHAR_findEmptyItemBoxFromChar",
            "_CHAR_getItemIndex", "_CHAR_setItemIndex",
            "_CheckCharMaxItem", "_CheckCharMaxItemChar")
DIRECT = re.compile(r"^call\s+([0-9a-f]+)\s+<([^>]+)>$", re.I)
BRANCH = re.compile(r"^j[a-z]+\s+([0-9a-f]+)(?:\s+<[^>]+>)?$", re.I)
IMM = re.compile(r"(?:0x[0-9a-f]+|[0-9]+)$", re.I)


def summarize(functions):
    by_name = {}
    for fn in functions:
        by_name.setdefault(fn["symbol"], []).append(fn)
    result = {}
    for name in (*REQUIRED, *OPTIONAL):
        candidates = by_name.get(name, [])
        if len(candidates) != 1:
            if name in REQUIRED or len(candidates) > 1:
                raise ValueError("missing or ambiguous symbol: " + name)
            result[name] = {"status": "SYMBOL_NOT_FOUND"}
            continue
        fn = candidates[0]
        ins = fn["instructions"]
        if (not ins or ins[0][0] != fn["va"]
                or len({a for a, _ in ins}) != len(ins)
                or (name in REQUIRED and fn["va"] != REQUIRED[name])):
            raise ValueError("function entry/instruction identity drift: " + name)
        prefix = ins[:100 if name == "_NPC_SetNewItem" else 96]
        calls, branches, immediates = [], [], []
        for addr, line in prefix:
            direct = DIRECT.fullmatch(line)
            if direct:
                calls.append([hex(addr), hex(int(direct[1], 16)), direct[2]])
            jump = BRANCH.fullmatch(line)
            if jump:
                target = int(jump[1], 16)
                branches.append([hex(addr), line.split()[0], hex(target), target < addr])
            op = line.split(None, 1)
            if (len(op) == 2 and op[0] in ("cmp", "mov", "add", "sub", "test", "and")
                    and "," in op[1]):
                left, right = (v.strip() for v in op[1].rsplit(",", 1))
                if IMM.fullmatch(right):
                    number = int(right, 16 if right.lower().startswith("0x") else 10)
                    if number <= 255 or number == 0xffffffff:
                        immediates.append([hex(addr), op[0], left, number])
        result[name] = {"status": "DECODED_CANDIDATES", "entry": hex(fn["va"]),
                        "instruction_count": len(ins),
                        "trace_sha256": hashlib.sha256(json.dumps(ins,separators=(",", ":")).encode()).hexdigest(),
                        "prefix_instruction_count": len(prefix),
                        "direct_calls": calls, "branches": branches,
                        "small_immediate_operands": immediates}
    return {"schema": "stoneage.recovered25.carried_slot_screen.r1",
            "exe_sha256": EXE_EXPECTED_SHA, "functions": result,
            "carried_capacity": None, "physical_first_slot": None,
            "allocation_replayed": False, "shop_count_replayed": False,
            "native_server_execution": False, "official_deployment_verified": False,
            "qualification": "STATIC_CANDIDATES_REQUIRE_DATAFLOW_REVIEW"}


def sale_cap_candidates(functions):
    """Bounded numeric comparison windows, not proof of currency limit."""
    hits=[]
    for f in functions:
        if not re.search(r"NPC_.*Sell|CHAR_.*Gold|CHAR_.*Money",f["symbol"],re.I):
            continue
        ins=f["instructions"]
        for i,(addr,line) in enumerate(ins):
            op=line.split(None,1)
            if len(op)!=2 or op[0] not in ("cmp","sub") or "," not in op[1]:
                continue
            rhs=op[1].rsplit(",",1)[1].strip()
            if not IMM.fullmatch(rhs):
                continue
            n=int(rhs,16 if rhs.lower().startswith("0x") else 10)
            if not 1000<=n<0x80000000:
                continue
            hits.append({"symbol":f["symbol"],"entry":hex(f["va"]),
                "comparison":hex(addr),"operand":n,
                "window":[[hex(a),s] for a,s in ins[max(0,i-7):i+6]]})
    return {"status":"STATIC_NUMERIC_CANDIDATES_NOT_CAP_AUTHORIZATION",
            "candidate_count":len(hits),"windows":hits[:24],"verified_cap":None}


def sale_cap_trace(functions):
    """Trace named sale/max-gold entry points; do not infer wallet from bank code."""
    candidates=[]
    for fn in functions:
        name=fn["symbol"]
        if not re.search(r"NPC_.*Sell|CHAR_.*Max.*Gold|CHAR_.*Gold.*Max",name,re.I):
            continue
        ins=fn["instructions"]
        calls=[]
        windows=[]
        for i,(addr,line) in enumerate(ins):
            if DIRECT.fullmatch(line):
                calls.append([hex(addr),line])
            if re.match(r"^(cmp|test|jge|jg|jl|jle|jae|ja|jb|jbe)\s",line):
                if len(windows)<18:
                    windows.append([[hex(a),v] for a,v in ins[max(0,i-4):i+4]])
        candidates.append({"symbol":name,"entry":hex(fn["va"]),
            "instruction_count":len(ins),"direct_calls":calls[:32],
            "comparison_windows":windows,
            "small_function_trace":[[hex(a),v] for a,v in ins] if len(ins)<=45 else []})
    return {"status":"SOURCE_SCOPED_TRACE_NOT_CAP_AUTHORIZATION",
            "matched_functions":len(candidates),"functions":candidates[:12],
            "verified_cap":None}


# Scope only existing item/equipment entry points, not a whole-server dump.
EQUIP_SYMBOLS = ("ITEM_getEquipPlace", "CHAR_ItemUse", "CHAR_moveEquipItem",
                 "CHAR_moveItemFromItemBoxToEquip", "CHAR_moveItemFromEquipToItemBox",
                 "CHAR_sendItemAttachEvent", "CHAR_sendItemDetachEvent",
                 "CHAR_complianceParameter")

def equipment_trace(functions):
    """Bounded static entry/call/branch evidence; no mutation authorization."""
    result={}
    for name in EQUIP_SYMBOLS:
        candidates=[f for f in functions if f["symbol"].lstrip("_")==name]
        if not candidates:
            result[name]={"status":"SYMBOL_NOT_FOUND"}
            continue
        if len(candidates)!=1:
            raise ValueError("ambiguous equipment symbol: "+name)
        fn=candidates[0]
        ins=fn["instructions"]
        if not ins or ins[0][0]!=fn["va"] or len(dict(ins))!=len(ins):
            raise ValueError("equipment instruction identity drift: "+name)
        calls=[[hex(a),line] for a,line in ins if DIRECT.fullmatch(line)]
        # Keep only selected call sites and bounded surrounding windows;
        # count all direct calls independently of the retained sample.
        focused=[]
        for i,(a,line) in enumerate(ins):
            if DIRECT.fullmatch(line) and re.search(
                r"ITEM_get(?:Int|EquipPlace)|CHAR_(?:getInt|setItemIndex|getItemIndex|complianceParameter|moveItem|sendItem)",line,re.I):
                focused.append([[hex(va),s] for va,s in ins[max(0,i-5):i+3]])
        comparisons=[[hex(a),line] for a,line in ins if re.match(r"^(cmp|test|jge|jg|jl|jle|jae|ja|jb|jbe)\s",line)]
        result[name]={"status":"DECODED_CANDIDATES","entry":hex(fn["va"]),
            "instruction_count":len(ins),
            "trace_sha256":hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
            "direct_call_count":len(calls),"direct_calls":calls[:32],
            "focused_call_count":len(focused),"focused_call_windows":focused[:24],
            "comparison_count":len(comparisons),"comparisons":comparisons[:32],
            "small_function_trace":[[hex(a),line] for a,line in ins] if len(ins)<=100 else []}
    return {"status":"SOURCE_SCOPED_EQUIPMENT_TRACE_NOT_ACTIVATION",
            "functions":result,"equip_place_verified":False,
            "eligibility_verified":False,"parameter_recompute_verified":False,
            "native_mutation_replayed":False}

def equipment_parameter_trace(functions):
    """Inspect item-effect calls without truncating them behind early base-stat calls."""
    names=("CHAR_complianceParameter","CHAR_initcharWorkInt","ITEM_equipEffect",
           "Other_DefcharWorkInt","ITEM_makeItemFromItemTableIndex")
    result={}
    for name in names:
        found=[f for f in functions if f["symbol"].lstrip("_")==name]
        if len(found)>1:
            raise ValueError("ambiguous parameter function: "+name)
        if not found:
            result[name]={"status":"SYMBOL_NOT_FOUND"}
            continue
        fn=found[0]
        ins=fn["instructions"]
        if not ins or ins[0][0]!=fn["va"] or len(dict(ins))!=len(ins):
            raise ValueError("parameter instruction identity drift")
        windows=[]
        for i,(addr,line) in enumerate(ins):
            if DIRECT.fullmatch(line) and re.search(
                    r"ITEM_|CHAR_getItemIndex|CHAR_initcharWorkInt|Other_DefcharWorkInt",line,re.I):
                windows.append([[hex(a),s] for a,s in ins[max(0,i-8):i+5]])
        result[name]={"status":"DECODED_CANDIDATES","entry":hex(fn["va"]),
                      "instruction_count":len(ins),
                      "trace_sha256":hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
                      "item_related_call_count":len(windows),"item_related_windows":windows[:48]}
    return {"functions":result,"effective_stats_verified":False,
            "empty_requirement_default_verified":False}

def screen(path):
    path = Path(path)
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != (EXE_BYTES, EXE_EXPECTED_SHA):
        raise ValueError("recovered25 executable identity mismatch")
    decoded = subprocess.check_output(
        ["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(path)],
        text=True, errors="replace", timeout=60)
    functions=parse_disassembly(decoded)
    report=summarize(functions)
    report["sale_cap_candidates"]=sale_cap_candidates(functions)
    report["sale_cap_trace"]=sale_cap_trace(functions)
    report["equipment_trace"]=equipment_trace(functions)
    report["equipment_parameter_trace"]=equipment_parameter_trace(functions)
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exe", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(screen(args.exe), sort_keys=True))


if __name__ == "__main__":
    main()
