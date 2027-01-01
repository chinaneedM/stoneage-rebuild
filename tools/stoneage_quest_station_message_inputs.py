"""Verify the 56 MESSAGE selections in the single-condition controls.

Keep the three silent returns, three early operations and repeated inputs
at their own addresses. Export numeric snapshots only.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_redirect_messages as compared
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

PIN = "505dbfaae848f18cd1771c41137637c53718f7849d14879116667df19730253a"


def targets():
    trials = conditions.load_report()["observations"]
    cases, pins = {}, []
    for r in compared.report()["entries"]:
        i, before = r["index"], r["before"]
        start = Start(tuple(v for _,v in before[0]),tuple(before[1]),tuple(before[2]),*before[3:])
        original = trials[i]
        require(i not in cases and r["position"] == ["observations",i] and r["trace"] == digest(original)
                and conditions.anon._post(start) == before and r["request"]["ordinal"] != r["ordinal"]
                and r["selected"] == [r["ordinal"],r["group"]] and r["header"] in (None,[0,4,231])
                and original == [r["selected"],"return",r["header"],False,r["early_change"]],
                "changed message input")
        cases[i] = r, start, original
        pins.append([i,r["script"],r["selected"],before,original,r["section"]])
    require(len(cases) == 56 and digest(pins) == PIN, "different selection addresses")
    return cases


def _observe(probe, script, target):
    r, start, opening = target
    first, bag, work = probe.step(script,*probe.start(start),None,None,None)
    current = probe.state(bag)
    delta = None
    if probe.ops or current != r["before"]:
        delta = [probe.ops,first["cleared"],first["requested"],first["inserted"],current]
    require([conditions._selected(first),first["stop"],first["header"],30 in first["fields"],delta] == opening
            and not first["prices"] and not first["writes"] and probe.gold == probe.fixture_gold,
            "changed first effect")
    if not first["header"]:
        return dict(reply=None,post=current)
    last, after, _ = probe.stage(script,bag,work,first["header"],4)
    require(last["response"] == 4 and last["stop"] == "return" and last["header"] is None
            and conditions._selected(last) is None and not last["ops"] and after == bag
            and probe.state(after) == current and not any(last[k] for k in
                ("cleared","requested","inserted","retired","deletion_flags")), "changed acknowledgement")
    return dict(reply=4,post=current)


def verify(root):
    cases = targets()
    raw, scripts = sources(root,(r["script"] for r,_,_ in cases.values()))
    refs = conditions.request_index()["requests"]
    groups = conditions._resolve(refs,conditions.load_report()["supplements"])
    allowed = {v for values in groups.values() for terms in values for k,_,v,_,_ in terms if k in ("NOWEV","ENDEV")}
    probe = conditions.sp.BranchProbe(raw,symbols(raw))
    probe.allowed_flags = frozenset(allowed | {r["event_number"] for r in refs if r["event_number"]>0}
                                    | {12,22,47,55,56,57,71,180})
    records = []
    for i, target in cases.items():
        ref, _, opening = target
        script = scripts[ref["script"]]
        probe.field30 = 0 if ref["script"] in (conditions.sp.PATHS[21],conditions.sp.PATHS[22]) else None
        try:
            result = _observe(probe,script,target)
            require(serialize(result) == serialize(_observe(probe,script,target)), "different repeat")
        except ValueError:
            raise ValueError(f"unverified message position {i}") from None
        record = [i,digest([ref["section"],ref["before"],opening]),result]
        records.append(record)
        print("MESSAGE_CHANGE_REPLY "+serialize(record),flush=True)
    return dict(schema="stoneage.quest.changed-messages.r1",inputs=PIN,rows=len(records),repeat=2,
                sha256=digest(records),player_write=False,service_return=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",required=True,type=Path)
    print("MESSAGE_CHANGE_SUMMARY "+serialize(verify(parser.parse_args().root)))
