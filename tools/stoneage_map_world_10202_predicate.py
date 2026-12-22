"""Source and compiled condition evidence for the three held cave entrances.

No native process, game session, payment, dialogue or transfer. Only
derived controls and fixture outcomes leave the isolated data directory.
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


SELECTOR = REPORT.with_name("STONEAGE-MAP-WORLD-10202-CONDITIONS-CI-20261222.json")
RESPONSE = REPORT.with_name("STONEAGE-MAP-WORLD-10202-RESPONSE-CI-20261222.json")
RECHECK = REPORT.with_name("STONEAGE-MAP-WORLD-10202-RECHECK-CI-20261222.json")


def _accepted(path, digest):
    receipt = pinned(path, digest)
    result = receipt["result"]
    require(sha256(json.dumps(result, sort_keys=True).encode()).hexdigest() == receipt["raw_json_sha256"],
            "log digest")
    return result


def accepted_cases():
    return _accepted(SELECTOR, "8f77e1cb19b485c0a4eec42fa85ac8503bf58ff9")


def accepted_replies():
    return _accepted(RESPONSE, "2758fb6a5877b9b1a2078755bb64ae51bd452cf4")


def accepted_changes():
    return _accepted(RECHECK, "fe7274ce130d68800ef4da2c7a27bbb4db697580")


def check_replies(pairs):
    """Check the cancellation and coordinate request separately for each gate."""
    for (cancel, confirm), (_, site, target, _) in zip(pairs, GATES, strict=True):
        require(cancel["choice"] == 8 and cancel["boundary"] == "RETURN"
                and cancel["events"] == cancel["point_checks"] == cancel["field_queries"] == 0
                and not cancel["suppressed"] and "requested" not in cancel
                and cancel["work_writes"] == [[29, 87, -1]], "unexpected cancel")
        require(confirm["choice"] == 4 and confirm["boundary"] == "_MAP_IsValidCoordinate"
                and confirm["literal_point"] == confirm["requested"] == list(target)
                and confirm["events"] == confirm["point_checks"] == 1, "coordinate handoff drift")
        require(confirm["hits"] == ["FREE", "WARP"] and confirm["delitem_queried"]
                and confirm["item_reads"] == ([5] if site[0] == 22 else [])
                and confirm["work_reads"][-1:] == [[29, 89, -1]]
                and confirm["suppressed"] == ["__CHAR_complianceParameter", "_CHAR_send_P_StatusString"],
                "response field drift")


def check_changes(rows):
    """A condition result and a coordinate request are distinct observations."""
    for row, (_, site, target, _) in zip(rows, GATES, strict=True):
        item = site[0] == 22
        labels = ("empty", "moved") if item else ("29", "31")
        require(row["site"] == [10202, *site] and set(row["cases"]) == set(labels),
                "confirmation control coverage")
        for expected, label in enumerate(labels):
            outcome = row["cases"][label]
            require(outcome["level"] == (1 if item else int(label))
                    and outcome["items"] == ([[19, 2422]] if label == "moved" else [])
                    and outcome["item_reads"] == ([19] if label == "moved" else [])
                    and outcome["slots"] == (list(range(5, 20)) if item else [])
                    and outcome["actor_reads"] == ([] if item else [8]), "changed input drift")
            require(outcome["checks"] == [[PASS, expected]]
                    and outcome["work_writes"] == [[29, 96, expected], [29, 96, 0]],
                    "confirmation condition result drift")
            require(outcome["choice"] == 4 and outcome["boundary"] == "_MAP_IsValidCoordinate"
                    and outcome["requested"] == outcome["literal_point"] == list(target)
                    and outcome["hits"] == ["FREE", "WARP"] and outcome["delitem_queried"]
                    and outcome["work_reads"][-1:] == [[29, 89, -1]], "control boundary drift")


def check_cases(rows):
    """Protect the measured cases independently of the byte-exact replay."""
    require([r["site"] for r in rows] == [[10202, *g[1]] for g in GATES], "gate order")
    require(rows[0]["cases"] == rows[1]["cases"], "two ITEM gates disagree")
    for row in rows:
        item = row["site"][1] == 22
        labels = {"empty", "other", "first", "last", "outside"} if item else {"1", "28", "29", "30", "31", "160"}
        require(set(row["cases"]) == labels | {"positive_fee_control"}, "case coverage")
        for label, case in row["cases"].items():
            control = label == "positive_fee_control"
            passed = label in {"first", "last", "30", "31", "160"}
            require(case["passed"] == int(passed) and case["minus_test"] == (not passed)
                    and case["fields"] == (["free", "freemsg"] if passed else ["free", "paymsg", "money"]),
                    "unexpected FREE/MONEY branch")
            fee = [w for w in case["work"] if w[1] == 89]
            require(fee == ([[29, 89, 1 if control else -1]] if passed or control else [])
                    and case["window"] == [0, 12 if passed or control else 1, 271],
                    "fee or window drift")
            if item:
                expected_reads = {"other": [5], "first": [5], "last": [5, 19]}.get(label, [])
                require(case["slots"] == ([5] if label == "first" else list(range(5, 20)))
                        and case["item_reads"] == expected_reads, "carried item scope drift")
            else:
                require(not case["slots"] and not case["item_reads"]
                        and case["level"] == (1 if control else int(label))
                        and case["reads"] == ([8, 4] if control else [8]), "level read drift")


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
        calls = []
        for address, op in ins:
            if op.startswith("call"):
                call = DIRECT.fullmatch(op)
                require(call is not None, "indirect call outside measured scope")
                calls.append([address, call[2]])
        if name in PREDICATES:
            require(digest == PREDICATES[name], "predicate fingerprint drift")
        records[name] = dict(sha256=digest, calls=calls)
    require(FOCUS == records.keys(), "incomplete call inventory")
    require([0x4a55b2, PASS] in records[SELECT]["calls"]
            and [0x4a6f0a, "_Action_RunDoEventAction"] in records[CALLBACK]["calls"],
            "selector or response caller changed")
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
    rows, confirmations, changes = replay(raw, functions, scripts)
    prior = dict(schema="stoneage.map-world.10202-condition.r1", exe_sha256=EXE_EXPECTED_SHA,
                fields=fields, fingerprints={k: v["sha256"] for k, v in records.items()},
                rows=rows, native_process=False, window_sent=False, item_deletion_verified=False,
                real_actor=False, callback_executed=False, new_active_edges=0)
    check_cases(rows)
    require(prior == accepted_cases(), "19 selector fixtures changed")
    actual = dict(schema="stoneage.map-world.10202-response.r1", selector_replayed=True,
                  native_process=False, real_actor=False, new_active_edges=0, **confirmations)
    check_replies(actual["responses"])
    require(actual == accepted_replies(), "six response fixtures changed")
    report = dict(schema="stoneage.map-world.10202-recheck.r1", selector_replayed=True,
                  responses_replayed=True, native_process=False, real_actor=False,
                  new_active_edges=0, rows=changes)
    check_changes(changes)
    require(report == accepted_changes(), "six confirmation controls changed")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--npc-dir", type=Path, required=True)
    options = p.parse_args()
    print(json.dumps(verify(options.exe, options.npc_dir), sort_keys=True))
