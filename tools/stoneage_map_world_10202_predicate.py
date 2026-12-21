"""Source and compiled condition evidence for the three held cave entrances.

No native process, game session, item, payment, dialogue or transfer. Only
derived field and call-site facts leave the isolated data directory.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from tools.stoneage_map_world_10202_access import GATES, inspect as sources
from tools.stoneage_map_world_10202_access_walk import REPORT
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_map_world_original_117_fee_probe import (
    EXE_BYTES, EXE_EXPECTED_SHA, parse_disassembly, require, screen,
)
from tools.stoneage_map_world_warpman_money_screen import DIRECT, key_fields, merge_file

PASS = "_NPC_ActionPassCheck"
SELECT = "_NPC_WarpMan_selectWindow"
CALLBACK = "_NPC_WarpManWindowTalked"
FOCUS = {PASS, SELECT, CALLBACK, "_NPC_ActionBigSmallCheck", "_NPC_ActionFreeIfCheck",
         "_NPC_ActionLevelCheck", "_NPC_ActionItemCheck", "_NPC_ActionBigSmallLastCheck"}


def gate_fields(data):
    fields = key_fields(data)
    require(all(len(fields.get(k, [])) == 1 for k in
                (b"free", b"money", b"warp", b"freemsg", b"paymsg")), "missing or duplicate selector field")
    # Presence anywhere is conservative. A script token is not an executed action.
    low = data.lower()
    return dict(free=fields[b"free"][0].decode("ascii"), money=fields[b"money"][0].decode("ascii"),
                pay_format=[n for n in ("%4d", "%8d") if n.encode() in fields[b"paymsg"][0]],
                free_format=[n for n in ("%4d", "%8d") if n.encode() in fields[b"freemsg"][0]],
                action_tokens=[k for k in ("delitem", "additem", "getitem", "itemdel", "takeitem")
                               if k.encode() in low],
                all_free=b"ALLFREE" in fields[b"free"][0],
                quantity_forms=any(c in fields[b"free"][0] for c in (b"*", b"^")))


def inputs(npc):
    actual = sources(npc)
    require(actual == pinned(REPORT, "7ef94a96b83d3f6ab0643e570f3ca5ad652c7ad9")["result"],
            "source receipt mismatch")
    result = []
    for (path, _, _, _), gate in zip(GATES, actual["gates"], strict=True):
        detail = gate_fields(merge_file(npc / path))
        require(detail["free"] == gate["predicate"] and detail["money"] == "-1", "gate literal drift")
        result.append(dict(site=gate["point"], script_sha256=gate["script_sha256"], **detail))
    return result


def inventory(functions):
    screen(functions)
    records = {}
    for fn in functions:
        name = fn["symbol"]
        if name not in FOCUS:
            continue
        ins = fn["instructions"]
        require(name not in records and len(ins) == len(dict(ins)) and ins[0][0] == fn["va"],
                "ambiguous condition function")
        calls, indirect, selected = [], [], []
        for i, (pc, op) in enumerate(ins):
            if not op.startswith("call"):
                continue
            m = DIRECT.fullmatch(op)
            if not m:
                indirect.append(pc)
                continue
            calls.append([pc, m[2]])
            if (name == PASS and not selected and "getStringFromIndex" in m[2]) or (
                    name in ("_NPC_ActionItemCheck", "_NPC_ActionLevelCheck")
                    and re.search("getInt|ItemIndex|CHECKINDEX", m[2], re.I)):
                # Retain only small integer operands used for field/slot arguments.
                values = [int(n, 16) for _, s in ins[max(0, i-9):i]
                          for n in re.findall(r",0x([0-9a-f]+)$", s) if int(n, 16) <= 1024]
                selected.append([pc, m[2], values])
        records[name] = dict(entry=fn["va"], count=len(ins), calls=calls, indirect=indirect,
                             nearby_small_immediates=selected,
                             sha256=sha256(json.dumps(ins, separators=(",", ":")).encode()).hexdigest())
    require({PASS, SELECT, CALLBACK} <= records.keys() and [0x4a55b2, PASS] in records[SELECT]["calls"],
            "FREE caller changed")
    return records


def verify(exe, npc):
    raw = exe.read_bytes()
    require((len(raw), sha256(raw).hexdigest()) == (EXE_BYTES, EXE_EXPECTED_SHA), "wrong PC carrier")
    listing = subprocess.check_output(["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(exe)],
                                      text=True, errors="replace", timeout=60)
    functions = parse_disassembly(listing)
    return dict(schema="stoneage.map-world.10202-gate-static.r1", exe_sha256=EXE_EXPECTED_SHA,
                fields=inputs(npc), functions=inventory(functions), native_process=False,
                item_deletion_verified=False, predicate_executed=False, new_active_edges=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--npc-dir", type=Path, required=True)
    options = p.parse_args()
    print(json.dumps(verify(options.exe, options.npc_dir), sort_keys=True))
