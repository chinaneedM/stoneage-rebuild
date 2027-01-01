"""Replay condition changes only at their actual REQUEST and ACCEPT destinations."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_condition_inversions as conditions
from tools import stoneage_quest_request_redirect_accepts as deliveries
from tools import stoneage_quest_request_redirect_requests as issues
from tools import stoneage_quest_station_credit_inputs as credit
from tools import stoneage_quest_station_issue_replies as original
from tools import stoneage_quest_station_ordinary_inputs as ordinary
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

PIN = "f99815c7a93cc0a601409bfb875b836cc3b0c946652bdafc52f7531219182ac0"
MISSES = (6,17,116,119,255,271,281,282)


def targets():
    base = original.coverage.load_report()
    variants = {r["index"]: r for r in conditions.report()["entries"]}
    different = [r for r in issues.report()["entries"] if not r["comparison"]["same_input"]]
    different += [r for r in deliveries.report()["entries"] if r["status"] == "different_input"]
    result, pins = {}, []
    for detail in sorted(different,key=lambda r:r["index"]):
        i = detail["index"]
        r = variants[i]
        b, t, scan = r["before"], r["target"], base["observations"][i]
        state = Start(tuple(v for _,v in b[0]),tuple(b[1]),tuple(b[2]),*b[3:])
        require(r["position"] == detail["position"] == ["observations",i] and r["ordinal"] != t["ordinal"]
                and detail["trace"] == r["trace"] == digest(scan) and r["field30"] == 0
                and b == detail["before"] == original.coverage.anon._post(state)
                and scan == [[t["ordinal"],t["group"]],"return",r["header"],False,None]
                and r["script"] == t["script"] and t["role"] == r["status"]
                and (t["role"] == "ACCEPT") == (i in (6,17)), "different redirect input")
        result[i] = dict(t, before=b, opening=scan, field30=None, state=state)
        pins.append([i,t["script"],t["role"],t["number"],scan[0],b,scan,t["section"]])
    require(tuple(result) == MISSES and digest(pins) == PIN, "changed inversion set")
    return result


def _bind(target, previous):
    ref, _, scan, *_ = previous
    require(target["script"] == ref["script"] and target["section"] == ref["section"]
            and target["opening"][0] == ref["physical_selected"] and target["opening"][2] == scan[2]
            and target["before"] != ref["before"], "wrong standard input")
    return (dict(ref,before=target["before"]),target["state"],scan,*previous[3:])


def verify(root):
    refs = targets()
    raw, scripts = sources(root, (r["script"] for r in refs.values()))
    names = symbols(raw)
    baseline, manifest = ordinary.targets()
    allowed = {v for _, now, end, _ in manifest["inputs"] for v in now+end} | {9,12,18,37,38,105,123,160,173,177,180}
    mail = _bind(refs[6],baseline[34])
    currency = _bind(refs[17],credit.targets()[0][59])
    records = []
    for i, target in refs.items():
        script = scripts[target["script"]]

        def replay(option):
            if i == 6:
                probe = ordinary.openings.OpeningProbe(raw,names)
                probe.allowed_flags = frozenset(allowed)
                return ordinary._trial(probe,script,mail,option,b"")
            if i == 17:
                probe = credit.CreditCheck(raw,names)
                probe.allowed_flags = frozenset(allowed)
                return credit.measure(probe,script,currency,option)
            qa = original.coverage
            probe = (qa.anon._Probe if target["number"] == -1 else qa.sp.BranchProbe)(raw,names)
            if target["number"] != -1:
                probe.allowed_flags = frozenset((4,15,16,32,33,34,35))
            return original._observe(probe,script,target,option)

        try:
            yes,no = replay(4),replay(8)
            require(serialize([yes,no]) == serialize([replay(4),replay(8)]), "different repeat")
        except ValueError:
            raise ValueError(f"unverified inversion {i}") from None
        row = [i,digest({k:v for k,v in target.items() if k!="state"}),yes,no]
        records.append(row)
        print("SWITCH_REPLY "+serialize(row), flush=True)
    return dict(schema="stoneage.quest.switched-inputs.r1", inputs=PIN, rows=len(records), repeat=2,
                sha256=digest(records), intended_selection=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("SWITCH_SUMMARY "+serialize(verify(parser.parse_args().root)))
