"""Check previously unconfirmed roster windows. No roster service is supplied."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_minus_roster as openings
from tools import stoneage_quest_request_minus_roster_comparisons as comparisons
from tools import stoneage_quest_request_roster_debits as checks
from tools import stoneage_quest_request_service_decisions as decisions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

PIN = "12ac996b716fe0794396b0344cf0b69036ba480ceeb0ef8292187d44d40361db"


def targets():
    data = openings.load_report()["entries"]
    blocks = {(r["script_path"],r["script_block_ordinal"]):r for r in frozen_catalogue()["source_event_blocks"]}
    selected = {}
    for ref in comparisons.report()["entries"]:
        if ref["status"] != "selected" or (ref["reply_reference"] and
                ref["reply_reference"]["scope"] != "decline_only"):
            continue
        i = ref["index"]
        old = data[i]
        block = blocks[old["script"],old["ordinal"]]
        require(ref["trace"] == digest(old) and ref["position"] == ["entries",i]
                and old["section"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and old["selected"] == [old["ordinal"],old["group"]]
                and openings._logical(old["script"],old["physical_selected"]) == old["selected"]
                and old["input"][3:] == [1,20] and block["source_operations"].get("DelPet") == 1
                and not {"GetPet","GetRandItem"}.intersection(block["source_operations"])
                and ((i == 71) == bool(ref["reply_reference"])), "changed roster comparison")
        selected[i] = old
    require(len(selected) == 35 and digest(list(selected.items())) == PIN, "different roster inputs")
    return selected


def _state(r):
    slots, now, end, level, flag = r["input"]
    state = Start(tuple(v for _,v in slots),tuple(now),tuple(end),level,flag)
    require(openings._post(state) == r["input"], "shifted physical slot")
    return state


def _observe(probe, script, case):
    state = _state(case)
    probe.allowed_flags = frozenset((4,35,42))
    probe.roster = tuple({53:c,67:f,8:level} for c,f,level in case["roster"])
    try:
        probe.observation = "opening"
        offer, t0, bag, work = checks._phase(probe, script, *probe.start(state), state)
        require(offer["selected"] == case["physical_selected"] and offer["header"] == case["header"]
                and len(probe.reads_pet) == case["reads"], "different first scan")
        if offer["header"] == [0,1,231]:
            notice, t1, _, _ = checks._phase(probe, script, bag, work, state, offer["header"], 1)
            require(not notice["header"], "notice continuation")
            return dict(offer=offer, notice=notice, trace=digest([t0,t1]))
        require(offer["header"] == [0,12,235], "unexpected roster window")
        probe.observation = "decline"
        decline, t8, _, _ = checks._phase(probe, script, bag, work, state, offer["header"], 8)
        require(not decline["header"], "decline continuation")
        probe.start(state)
        probe.observation = "decision"
        decision, t4, bag, work = checks._phase(probe, script, bag, work, state, offer["header"], 4)
        require(decision["selected"] == case["physical_selected"], "different confirmation selection")
        require(decision["header"] == decisions.FINAL, "unexpected confirmation window")
        # This population is outside the six exceptional debit declarations.
        # Use the general confirmation guard and require the exact roster stop.
        probe.observation = "confirmation"
        scan, _, _, t1 = decisions._stage(probe,script,bag,work,decision["header"],1)
        answer, checked, values, window, stop, ops, removed, retired = scan
        require(stop == decisions.TEAM == checks.STOP and window is None
                and not any((ops,removed,retired,probe.breaks)), "service boundary")
        final = dict(reply=answer, selected=checks._selected(dict(checks=checked,returns=values)),
                     stop=stop, checks=checked, returns=values, pending=list(probe.pending.values()),
                     ops=ops, cleared=removed, retired=retired)
        require(final["selected"] == case["physical_selected"] and final["stop"] == checks.STOP,
                "different service selection")
        return dict(offer=offer, decline=decline, decision=decision, final=final, trace=digest([t0,t8,t4,t1]))
    finally:
        probe.roster = ()


def verify(root):
    refs = targets()
    raw, scripts = sources(root, (r["script"] for r in refs.values()))
    names = symbols(raw)
    records, failed = [], []
    for i, r in refs.items():
        def trial():
            probe = checks.roster._ReadOnlyProbe(raw,names)
            try:
                return _observe(probe, scripts[r["script"]],r)
            except ValueError as exc:
                # Only emit stage labels and fixed error categories, never raw errors.
                why = str(exc)
                for name in (decisions.TEAM, "_NPC_EventDelPet", "_CHAR_getUseName", "_NPC_EventDelItem"):
                    if why.startswith("unsupported call "+name+" at "):
                        why = name
                        break
                if why.startswith("unsupported call "):
                    why = "other unsupported service"
                print("ROSTER_STAGE", i, getattr(probe,"observation","start"),flush=True)
                raise ValueError(why) from None

        try:
            outcome = trial()
            require(serialize(outcome) == serialize(trial()), "different repeat")
        except ValueError as exc:
            safe = {"early mutation or interruption", "different first scan", "notice continuation",
                    "different confirmation selection", "different service selection", "service boundary",
                    "unexpected confirmation window", "different repeat", "unreviewed task flag",
                    "wallet effect","wrong service interruption","unexpected wallet or credit",
                    "unknown pet caller","unexpected early mutation","invalid flag input",
                    "unrecognized display number","unknown display format","unreviewed transition",
                    "other unsupported service","unreviewed boundary","unreviewed roster field",
                    decisions.TEAM,"_NPC_EventDelPet","_CHAR_getUseName","_NPC_EventDelItem"}
            print("ROSTER_UNRESOLVED",i,str(exc) if str(exc) in safe else "unverified",flush=True)
            failed.append(i)
            continue
        record = [i, digest(r), outcome]
        print("ROSTER_PREFIX "+serialize(record),flush=True)
        records.append(record)
    require(not failed, f"unverified roster positions {failed}")
    return dict(schema="stoneage.quest.roster-inputs.r1", inputs=PIN, rows=len(records), repeat=2,
                sha256=digest(records), player_write=False, service_return=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("ROSTER_SUMMARY " + serialize(verify(parser.parse_args().root)))
