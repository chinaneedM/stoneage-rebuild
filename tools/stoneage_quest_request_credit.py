"""Controlled numeric exchange checks at level 31 with 2414 in slot five.

Each case starts afresh. Extra items are artificial inputs, not a source of
income for an actual player. The participant, wallet and inventory are stubs.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_exchange_remaining_probe as probe
from tools import stoneage_quest_request_journey as journey
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CREDIT-20261225.json"
BLOB = "4a89a71dadae762dd491b3b37fdfcd1cfd6fa546"


def _cases():
    for gold in (99, 299):
        for word in (0, 1, 2, 3):
            yield probe.Input(f"base-{gold}-{word}", (2414,), 31, gold, word)
    for word in (0, 1, 2, 3):
        yield probe.Input(f"single-{word}", (2414, 2708), 31, 99, word)
    for n in range(2709, 2719):
        yield probe.Input(f"only-{n}", (2414, n), 31, 99, 1)
        for i, pair in enumerate(((2708, n), (n, 2708))):
            yield probe.Input(f"both-{n}-{i}", (2414, *pair), 31, 99, 1)
    for word in (0, 2, 3):
        yield probe.Input(f"choice-{word}", (2414, 2708, 2709), 31, 99, word)


def _slots(ids):
    return [[i, n] for i, n in enumerate(ids, 5)]


def _expected(case):
    items, word, gold = case.ids, case.keyword, case.gold
    if 2708 not in items or (len(items) == 2 and not word):
        choice = 4 if 2708 in items else 5
        return [case.tag, [[choice, 1], None], [4], "return", False,
                [], [], gold, 1, [], [], [], None, 1, _slots(items)]
    if len(items) == 2:
        new = 2708 + word
        return [case.tag, [[word, 1]] * 3, [12, 1], "return", True,
                [], [], gold, 1, [6], [new], [6], 1, 1, [[5, 2414], [6, new]]]
    other, = [i for i in items if i > 2708]
    post = [r for r in _slots(items) if r[1] != 2708]
    return [case.tag, [[0, other - 2708]] * 3, [12, 1], "return", True, [1149],
            [gold + 1149], gold + 1149, 1, [items.index(2708) + 5], [], [], None, 1, post]


def collect(rows):
    cases = list(_cases())
    require(digest(rows) == digest([_expected(v) for v in cases]), "credit trace mismatch")
    controls = [remaining._fields(row) for row in rows]
    require(len(controls) == 45 and all(r["post"][0] == [5, 2414] for r in controls), "carried item")
    return dict(schema="stoneage.quest.request-credit.r1", source=remaining.BLOB,
                journey=journey.BLOB, case_sha256=digest([vars(v) for v in cases]), columns=remaining.COLUMNS,
                rows=rows, summary=dict(level=31, samples=len(cases), carried_only=8,
                                        carried_only_writes=sum(bool(r["writes"]) for r in controls[:8]),
                                        preloaded_credit=sum(bool(r["writes"]) for r in controls),
                                        declines=sum(r["declined"] for r in controls),
                                        callbacks=sum(len(r["selection"]) for r in controls)),
                limits=dict(quest_flags_exercised=False, original_inventory=False, actual_earnings=False,
                            item_acquisition=False, charged_fare=False, active_route=False, player_write=False))


def private_check(root):
    raw, scripts, words = probe.sources(root, {"sections": [{"path": probe.SINK}]})
    actor = probe.RemainingProbe(raw, probe.symbols(raw))
    rows = []
    for case in _cases():
        trace = probe.observe(actor, scripts[probe.SINK], words, case)
        rows.append(remaining._compact(case.tag, trace))
    return collect(rows)


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    require(digest(collect(report["rows"])) == digest(report)
            and git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified credit record")
    return report["summary"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else verify(load_report())))
