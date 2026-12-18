"""Bounded original recovered25 timed Warp PE screen, not runtime activation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

CORE=("NPC_WarpInit","NPC_WarpWatch","NPC_TimeWarpCheck",
      "RealTimeToLSTime","getLSTime")
EXTRA=re.compile(r"^(?:NPC_.*(?:TimeWarp|WarpTime)|.*(?:EventType|LSTime))$",re.I)
CALL=re.compile(r"^(?:call|jmp)\s+.*<([^>]+)>")
BRANCH=re.compile(r"^(j[a-z]+)\s+([0-9a-fA-F]+)(?:\s|$)")
IMMEDIATE=re.compile(r"^(cmp|test|mov|push|add|sub|imul|and|or|shr|shl|sar)\s+(.+)$")


def name(s):
    return s.lstrip("_").split("@",1)[0]


def trace(f):
    ins=f["instructions"]
    if not ins or len({a for a,_ in ins})!=len(ins):
        raise ValueError("empty or duplicate instruction addresses")
    calls=[]; branches=[]; immediates=[]
    for va,op in ins:
        m=CALL.match(op)
        if m:
            calls.append([va,op.split()[0],m[1]])
        m=BRANCH.match(op)
        if m:
            branches.append([va,m[1],int(m[2],16)])
        m=IMMEDIATE.match(op)
        if m:
            args=m[2].split(",")
            last=args[-1].strip()
            if re.fullmatch(r"(?:0x[0-9a-fA-F]+|[0-9]+)",last):
                immediates.append([va,m[1],args[0].strip() if len(args)>1 else None,int(last,0)])
    return dict(symbol=f["symbol"],entry_va=f["va"],instruction_count=len(ins),
                decoded_trace_sha256=hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
                direct_call_or_jump_count=len(calls),branch_count=len(branches),
                immediate_count=len(immediates),direct_calls_or_jumps=calls[:128],
                branch_targets=branches[:128],immediate_operands=immediates[:128],
                truncated=len(calls)>128 or len(branches)>128 or len(immediates)>128)


def screen_disassembly(decoded):
    fs=parse_disassembly(decoded)
    if not fs:
        raise ValueError("empty decoded function table")
    rows={};missing=[];ambiguous=[]
    for key in CORE:
        matches=[f for f in fs if name(f["symbol"])==key]
        if len(matches)==1:
            rows[key]=trace(matches[0])
        elif not matches:missing.append(key)
        else:ambiguous.append(key)
    extra=[dict(symbol=f["symbol"],entry_va=f["va"],instruction_count=len(f["instructions"]))
           for f in fs if name(f["symbol"]) not in CORE and EXTRA.fullmatch(name(f["symbol"]))]
    return dict(schema="stoneage.recovered25.timed-warp-binary-screen.r1",
                qualification="STATIC_CANDIDATES_NOT_TIME_GATE_EXECUTION",
                function_table_count=len(fs),core=rows,missing_core=missing,ambiguous_core=ambiguous,
                additional_candidates=extra[:64],additional_candidate_count=len(extra),
                original_time_gate_semantics_verified=False,
                native_execution=False,time_gate_activated=False,new_active_edges=0,
                newly_verified_floor_ids=[])


def screen(raw,decoded):
    if hashlib.sha256(raw).hexdigest()!=EXE_EXPECTED_SHA:
        raise ValueError("recovered25 executable fingerprint mismatch")
    return dict(screen_disassembly(decoded),exe_sha256=EXE_EXPECTED_SHA,
                original_full_exe_verified=True)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--exe",type=Path,required=True)
    args=ap.parse_args()
    raw=args.exe.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=EXE_EXPECTED_SHA:
        raise ValueError("recovered25 executable fingerprint mismatch")
    decoded=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(args.exe)],
                                    text=True,errors="replace")
    print(json.dumps(screen(raw,decoded),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
