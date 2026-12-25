"""Reconcile 2414 origins, fee boundaries, physical approaches and the 7/8 transfer.

Only the payment is modeled as a controlled balance change. Walking witnesses
are bounded static paths. They do not prove live availability or native travel.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_balance as balance
from tools import stoneage_quest_request_fare_approach as approach
from tools import stoneage_quest_request_ingress as ingress
from tools import stoneage_quest_request_passage as passage
from tools import stoneage_quest_request_postfare as postfare
from tools import stoneage_quest_request_timed as timed
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-JOURNEY-20261225.json"
BLOB = "c055c5c067bdc55de5543b190211f2a93e4acc5e"
LIMITS = dict(earned_funds=False, spawned_at_origin=False, native_payment=False,
              one_continuous_native_execution=False, active_runtime=False,
              original_31001_choice=False, actual_npc_presence=False, player_write=False)


def _itineraries(origins, approaches, charges, links, walks):
    """Join exact positions and directed keys, not just floor IDs."""
    site, = [r for r in approaches["approaches"] if r["ingress"] == 2183]
    charge, = [r for r in charges["paid"] if r["path"] == site["path"]]
    units = charge["money"]
    require(charge["key"] == site["key"] and charge["source"] == site["site"] and
            charge["confirmation_required"] and units == 300 and site["stand"] == [40, 12, 17]
            and not site["east_usable"] and site["facing"] == 4, "fare station")
    first, east, west = links["segments"]
    require(first["placement"] == 2142 and first["start"] == charge["target"]
            and links["conditional_source"] == site["path"], "fee destination")
    paths = walks["observation"]["paths"]
    result = []
    for name in ("23", "24"):
        source = origins["origins"][name]
        require(source["landing"] == site["start"] and source["placements"][-1] == site["ingress"],
                "wrong floor-40 arrival")
        for edge, branch, exit_id in ((east, "primary", 1822), (west, "secondary", 1824)):
            require(edge["placement"] == exit_id and first["landing"] == edge["start"]
                    and edge["landing"] == paths[branch][0]["start"] == paths["axis_" + branch][0]["start"],
                    "transfer landing mismatch")
            counts = {}
            for field, key in (("steps", branch), ("cardinal_steps", "axis_" + branch)):
                legs = [r[field] for r in (source, site, first, edge)]
                legs.extend(r["steps"] for r in paths[key])
                counts[field] = sum(legs)
            result.append(dict(origin=int(name), exit=exit_id, **counts, price=units,
                               local_save_fixture=branch == "primary"))
    return result


def collect(data):
    callbacks = balance.verify_private(data)
    walked = walk.load_report()
    walk.verify(walked)
    sources = [m.source_scope() for m in (ingress, approach, timed, postfare)]
    plans = _itineraries(*sources, walked)
    for r in data["trials"]:
        n = r["origin"]
        require(r["before"] in (300, 301) and r["after"] == r["before"] - 300
                and r["balances"] == [r["before"]] + [r["after"]] * 5
                and r["boundary"] == [[[5, 2414]], [n], [], 31, 20]
                and r["terminal"] == [[[5, 2414], [6, 1206]], [n], [7, 8], 31, 20],
                "state continuity across payment")
    return dict(schema="stoneage.quest.request-journey.r1", passage_blob=passage.BLOB,
                walk_blob=walk.BLOB, source_sha256=digest(sources), balances=data,
                itineraries=plans, summary=callbacks, limits=LIMITS)


def private_check(root):
    for module in (ingress, approach, timed, postfare):
        require(digest(module.private_check(root)) == digest(module.source_scope()), "source mismatch")
    require(digest(walk.private_check(root)) == digest(walk.load_report()["observation"]), "walk mismatch")
    return collect(balance.private_check(root))


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    require(digest(collect(report["balances"])) == digest(report), "journey drift")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified journey")
    return report["itineraries"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(private_check(args.root)))
    else:
        print(serialize(verify(load_report())))
