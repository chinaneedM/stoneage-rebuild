"""Exact-carrier transport source and bounded floor-117 compiled probe.

The derived report is a static screen, not a native run or admission decision.
No original file bytes, dialogue or executable are exported.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from tools.stoneage_map_world_warpman_money_screen import (
    EXE_BYTES, EXE_EXPECTED_SHA, field_summary, key_fields, merge_file,
    parse_disassembly, require,
)
from tools.stoneage_map_world_gate_facing_replay import pinned, CHAR
from tools.stoneage_map_world_regional_overlap import matched_rectangles
from tools.stoneage_transport_usage_probe import iter_blocks
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets

EXPECTED = {
    "300_118_171": ("sikkoku.create", 85, (300,118,171), b"LV>79&ENDEV=4", -1, (300,120,171)),
    "300_182_162": ("dungeon01.create",256,(300,182,162),b"LV>64&ENDEV=4",-1,(30307,10,6)),
    "300_247_222": ("dungeon01.create",255,(300,247,222),b"LV>64&ENDEV=4",-1,(30301,23,37)),
    "31705_25_8": ("ev28.create",28,(31705,25,8),b"ENDEV=28&NOWEV=31,ENDEV=28&ENDEV=31",-1,(31706,37,75)),
    "117_6_5": ("manmoshall.create",18,(117,6,5),b"",1,(110,23,27)),
}
PINS = {
    "_NPC_WarpMan_selectWindow": (0x4a52b0,622,"f89462dfa68559bc2c7726d7b0813a15e251a7af56276554b05483c4431e6a49"),
    "_NPC_WarpManWindowTalked": (0x4a6da0,415,"2f3d849fdead2a1eb7236ffe1547d8f32d74e9696a8189f0aa35844e26cf122a"),
}
IMM117 = re.compile(r"(?<![\w])0x0*75(?![\da-fA-F])")
ARITH = re.compile(r"^(?:f(?:ld|ild|mul|imul|st|ist|div|sub|add)|imul|mul|div|idiv|cvtt?\w+|muls[sd])\b",re.I)


def source(npc):
    index = pinned(CHAR,"a088b61a3212f7049e7793f587123ffb29bebad7")
    files = {row[0]: row for row in index["source_files"]}
    functions = _template_functionsets(npc)
    result = []
    for suffix,(create,ordinal,point,free,money,target) in EXPECTED.items():
        script = "genout/wpm_" + suffix
        create = "genout/" + create
        rows = [r for r in index["create_rows"] if r[:2] == [create,ordinal]]
        require(len(rows)==1,"ambiguous CREATE identity")
        row=rows[0]
        for path in (script, create, "genout/npcgen.template"):
            raw=(npc/path).read_bytes()
            require(len(raw)==files[path][1] and sha256(raw).hexdigest()==files[path][2],
                    "original file identity drift: "+path)
        require(row[5]==point[0] and row[7]==[*point[1:],*point[1:]]
                and row[9]==1 and row[13]==[["genout/npcgen.template",11]]
                and [script,"EXACT_SAME_NPC_SUBTREE_PATH",files[script][2]] in row[15],
                "CREATE source join drift")
        matches=matched_rectangles(iter_blocks(npc/create),functions,point[0],script)
        require(matches==[(ordinal,tuple(row[7]))],"original placement drift")
        data=merge_file(npc/script)
        fields=key_fields(data)
        summary=field_summary(data)
        require(fields.get(b"free")==[free] and summary["exact_single_integer_money"]
                and summary["numeric_money_values"]==[money]
                and fields.get(b"warp")==[b",".join(str(n).encode() for n in target)],
                "original field mismatch")
        result.append(dict(point=point,target=target,money=money,free_sha256=sha256(free).hexdigest(),
                           source_sha256=files[script][2],create_sha256=files[create][2],ordinal=ordinal))
    return result


def screen(functions):
    result={}
    for symbol,pin in PINS.items():
        matches=[f for f in functions if f["symbol"]==symbol]
        require(len(matches)==1,"ambiguous compiled symbol")
        f=matches[0]
        ins=f["instructions"]
        digest=sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest()
        require((f["va"],len(ins),digest)==pin and len(dict(ins))==len(ins),
                "compiled function identity drift")
        hits=[i for i,(_,op) in enumerate(ins) if IMM117.search(op)]
        # Only bounded, address-tagged instruction windows. No raw EXE export.
        require(len(hits)<=8,"unexpected candidate density; inspect manually")
        candidates=[]
        for i in hits:
            lo=max(0,i-8); hi=min(len(ins),i+45)
            window=ins[lo:hi]
            candidates.append(dict(hit_va=ins[i][0],hit_instruction=ins[i][1],
                                   window_sha256=sha256(json.dumps(window,separators=(",",":")).encode()).hexdigest(),
                                   windows=window,
                                   arithmetic_sites=[a for a,op in window if ARITH.match(op)]))
        result[symbol]=dict(entry=f["va"],instruction_count=len(ins),trace_sha256=digest,
                            candidates=candidates)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--npc-dir",type=Path,required=True)
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    raw=a.exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),
            "original executable identity drift")
    dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(a.exe)],
                                 text=True,errors="replace",timeout=60)
    print(json.dumps(dict(schema="stoneage.map-world.original-117-fee-static-probe.r1",
                          exe_sha256=EXE_EXPECTED_SHA,source=source(a.npc_dir),
                          functions=screen(parse_disassembly(dis)),
                          static_candidates_only=True,native_execution=False,
                          fee_semantics_verified=False,new_active_edges=0),sort_keys=True))

if __name__=="__main__":
    main()
