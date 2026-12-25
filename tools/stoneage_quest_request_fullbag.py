"""Cross-check issue, delivery and the disposable-save guard for fixed task four."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_capacity as capacity
from tools import stoneage_quest_request_fullbag_lab as lab
from tools import stoneage_quest_request_quantity as quantity
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-FULLBAG-20261225.json"
BLOB = "737c2ec0c7a74c988a5be0117c84d1c3499cb69f"


def collect(items, debit, guard):
    require(all(r["sequence_blob"] == sequence.BLOB for r in (items, debit, guard)), "sequence identity")
    few, enough = debit["windows"]
    count, number, reward = items["old_units_retained"], 2417, 2418
    require(items["unit_values"] == [[number, 1, 0], [reward, 1, 0]]
            and debit["source"]["item_field8"] == 1 and debit["source"]["terms"] == [[number, count]]
            and count == enough["held"] == 15 and few["held"] == 14 and not few["requested"]
            and few["deletion"] is None and few["active"] == [4], "item assumptions")
    deletion = enough["deletion"]
    require(enough["requested"] == [reward] and enough["completed"] == [4] and not enough["active"]
            and not enough["inserted"] and enough["grant"] == [0] and enough["outer"] == [1]
            and enough["retired_new"] == [2001] and deletion["flag"] == 0 and deletion["result"] == 1
            and deletion["cleared"] == deletion["slot_reads"] == deletion["retired_old"] == 0
            and deletion["remaining"] == count and items["claimed_completion"] and not items["reward_received"],
            "incomplete delivery changed")
    require(guard["observed"] == dict(cleared=deletion["cleared"], requested=enough["requested"],
                                      inserted=len(enough["inserted"]), end=enough["completed"])
            and guard["retained"] == dict(items_2417=count, now=[4], end=[])
            and guard["committed_and_reopened"] == guard["rejected_deliveries"] == 2
            and not any(guard["limits"].values()), "discarded draft escaped")
    return dict(schema="stoneage.quest.request-fullbag.r1", capacity=items, quantity=debit, lab=guard,
                summary=dict(issue_cases=items["issue_cases"], finish_cases=items["finish_cases"],
                             registrations=sum(items["registration_counts"]), direct=debit["summary"]["direct_calls"],
                             saved_items=count, reward_delivered=False, safe_to_promote=False))


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    reconstructed = collect(capacity.source_scope(), quantity.source_scope(), lab.lab_report())
    require(digest(reconstructed) == digest(report)
            and git_blob((serialize(report) + "\n").encode()) == BLOB, "full bag record drift")
    return report["summary"]


def private_check(root):
    return collect(capacity.private_check(root), quantity.private_check(root), lab.lab_report())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else verify(load_report())))
