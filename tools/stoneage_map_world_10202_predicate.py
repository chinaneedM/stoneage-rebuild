"""Source and compiled condition evidence for the three held cave entrances.

No native process, game session, item, payment, dialogue or transfer. Only
derived field and call-site facts leave the isolated data directory.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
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


# Captured from the exact preservation input by run 50882641066, job 157057959535.
PREDICATES = {
    "_NPC_ActionBigSmallCheck": "e0d4482bd38f39697b58cca00b314f64c9cdccae71402b75267f3ada5c563f4f",
    "_NPC_ActionBigSmallLastCheck": "dde79897ba44046cfd1f04430c0f03ef26464a823e5095700499b5aa4b3c08f6",
    "_NPC_ActionFreeIfCheck": "089ae4cbfa9ea6ce6ae351c2f0a8cd58eaf9c3f1d4767863eb9172dd17622d9d",
    "_NPC_ActionItemCheck": "15a703efbed7ba451600c6db62ddc3dedd4ae01299abbd78592a413b628f20b6",
    "_NPC_ActionLevelCheck": "dc69a3038695c944346fed7d8e4781a2a52c9f0043628a431a139380422d15ba",
    "_NPC_ActionPassCheck": "f414a1a13700412fea87569c4f58a4196ccaa9d4fb3f33ce4407e11c34b05038",
}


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
        digest = sha256(json.dumps(ins, separators=(",", ":")).encode()).hexdigest()
        calls = [[a, DIRECT.fullmatch(op)[2]] for a, op in ins if op.startswith("call")]
        if name in PREDICATES:
            require(digest == PREDICATES[name], "predicate fingerprint drift")
        records[name] = dict(sha256=digest, calls=calls)
    require(FOCUS == records.keys(), "incomplete call inventory")
    require({PASS, SELECT, CALLBACK} <= records.keys() and [0x4a55b2, PASS] in records[SELECT]["calls"],
            "FREE caller changed")
    return records


def verify(exe, npc):
    raw = exe.read_bytes()
    require((len(raw), sha256(raw).hexdigest()) == (EXE_BYTES, EXE_EXPECTED_SHA), "wrong PC carrier")
    listing = subprocess.check_output(["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(exe)],
                                      text=True, errors="replace", timeout=60)
    functions = parse_disassembly(listing)
    from tools.stoneage_map_world_10202_gate_replay import replay
    fields = inputs(npc)
    records = inventory(functions)
    scripts = [(row["site"], merge_file(npc / gate[0])) for row, gate in zip(fields, GATES, strict=True)]
    rows, confirmations = replay(raw, functions, scripts)
    prior = dict(schema="stoneage.map-world.10202-condition.r1", exe_sha256=EXE_EXPECTED_SHA,
                fields=fields, fingerprints={k: v["sha256"] for k, v in records.items()},
                rows=rows, native_process=False, window_sent=False, item_deletion_verified=False,
                real_actor=False, callback_executed=False, new_active_edges=0)
    require(sha256(json.dumps(prior, sort_keys=True).encode()).hexdigest() ==
            "e30b62bbd85ae3e1c51b64580a68c7cd43898e3f0dc1ce9c1715a8bf171c9ecf", "19 selector fixtures changed")
    return dict(schema="stoneage.map-world.10202-response.r1", selector_replayed=True,
                native_process=False, real_actor=False, new_active_edges=0, **confirmations)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--npc-dir", type=Path, required=True)
    options = p.parse_args()
    print(json.dumps(verify(options.exe, options.npc_dir), sort_keys=True))
