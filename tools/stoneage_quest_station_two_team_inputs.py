"""Check the two full other-number roster offers previously tested only by refusal."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_other_cancellations as evidence
from tools import stoneage_quest_request_service_decisions as decisions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

EXPECTED = {17: ("poru/team01",5,55), 27: ("poru/team02",3,56)}


def targets():
    blocks = frozen_catalogue()["source_event_blocks"]
    selected = {}
    for r in evidence.report()["entries"]:
        if r["case"] != "full" or r["status"] != "decline_only":
            continue
        i = r["index"]
        b = blocks[r["catalogue_index"]]
        require(i in EXPECTED and i not in selected and (r["script"],r["ordinal"],r["number"]) == EXPECTED[i]
                and b[decisions.SECTION] == r["section"] and len(r["roster"]) == 1
                and b["source_operations"].get("DelPet") == 1
                and r["header"] == decisions.OFFER and r["selected"] == [r["ordinal"],1]
                and r["declined"] and r["stop"] == "return", "different unpaired offer")
        selected[i] = r
    require(set(selected) == set(EXPECTED), "unpaired offer set changed")
    return selected


def verify(root):
    refs = targets()
    raw,scripts = sources(root, (r["script"] for r in refs.values()))
    names = symbols(raw)
    records = []
    for i, ref in refs.items():
        case = dict(roster=ref["roster"], state=decisions._start(ref["before"]))

        def trial():
            return decisions._trial(evidence.offers._Probe(raw,names),scripts[ref["script"]],case)

        try:
            scans, reads = trial()
            require(serialize([scans,reads]) == serialize(trial()), "different repeat")
        except ValueError:
            raise ValueError(f"unverified other-number position {i}") from None
        require([s[0] for s in scans] == [None,8,4,1] and scans[0][3] == ref["header"]
                and scans[-1][4] == decisions.TEAM and all([s[1][-1],s[2]["ExChangeManEventCheck"][-1]]
                == ref["selected"] for s in (scans[0],scans[2],scans[3])), "other selection or service")
        row = [i,digest(ref),scans,reads]
        records.append(row)
        print("UNPAIRED_PREFIX "+serialize(row),flush=True)
    return dict(schema="stoneage.quest.other-roster-inputs.r1", rows=len(records), repeat=2,
                sha256=digest(records), service_return=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("UNPAIRED_SUMMARY "+serialize(verify(parser.parse_args().root)))
