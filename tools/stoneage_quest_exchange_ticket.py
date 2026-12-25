"""Verify a closed numeric matrix of PC ticket windows and local lab inputs.

The DR probes do not assign the field a meaning. Only unchanged, successfully
paid, pure-ticket cases at the four listed counters can enter the separate lab.
The prior section catalogue and player transactions are unaffected.
"""
from collections import Counter
from dataclasses import asdict
import json
import re

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_remaining import COLUMNS, _fields, load_report as prior_report
from tools.stoneage_quest_exchange_remaining_probe import TICKETS
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_ticket_probe import OFFER, plans
from tools.stoneage_quest_exchange_ticket_sources import CONTROL, REWARDS, source_report

NAME = "STONEAGE-QUEST-EXCHANGE-TICKET-20261225.json"
BLOB = "8ef9f9373939be3dfd9a24cf7fbf31915c36f3a7"
LIMITS = dict(dr_meaning=False, native_actor=False, native_purse=False, native_factory=False,
              native_insertion=False, native_rollback=False, normal_repeat_delivery=False,
              live_presence=False, production_write=False, catalogue_promotion=False)


def _conditions():
    # Observed numeric comparison, instrumented CHAR_getInt fields, number of
    # FreeIf entries and comparison result. A lack of callbacks is not a DR value.
    yes, no = [[11], [8], 1, 1], [[11], [8], 1, 0]
    terms = [no] + [[[n], [], 1, 0] for n in (11, 77, 777)]

    def missed(items, price=33):
        return [items, -1, [2, 1], [price]]

    controls = {"original-10": [[yes], 1, [0, 1], []], "original-11": missed(terms),
                "original-12": missed(terms, 36), "level-only": missed([no]),
                "DR<11": missed([terms[1]]), "DR=77": missed([terms[2]]),
                "DR=777": missed([terms[3]]), "DR=0": missed([[[0], [], 1, 0]]),
                "ZZ<11": missed([terms[1]])}
    for j in (2, 3, 4):
        controls[f"match-{j}"] = [terms[:j-1] + [yes], j, [0, j], []]
    return controls


def _branch(item, level, ids):
    if item <= 2524:
        return [0, 1] if level else [-1, -1]
    if level <= 10:
        return [0, 1]
    return [1 if item in ids else 2, 1]


def _projection(path, plan, debits):
    """Independent cross-check, only over the observations enumerated in plans()."""
    v, item = plan.case, REWARDS[path]
    first = _branch(item, v.level, v.ids)
    level = plan.level if plan.level is not None else v.level
    gold = plan.gold if plan.gold is not None else v.gold
    ids = v.changed if v.changed is not None else (v.ids if plan.ids is None else plan.ids)
    last = _branch(item, level, ids)
    bag = dict(enumerate(ids, 5))
    choices, masks = [first], []
    check = outer = grant = None
    effects, writes, cleared, requested, inserted = [], [], [], [], []
    prices = [3 * v.level] if first[0] == 2 else []
    if first[0] == 1:
        check = outer = 1
    elif first[0] >= 0:
        choices += [last if plan.when == 1 else first, last]
        masks = [12, 1]
        if last[0] != 1:
            cost = 3 * level if last[0] == 2 else 0
            targets = [slot for kind in debits[path, last[0]]
                       for slot, value in bag.items() if value == kind]
            check = int(len(bag) < 15 or bool(targets))
            outer = int(check and gold >= cost)
            if not outer:
                masks.append(1)
                choices.append(None)
            else:
                for slot in targets:
                    cleared.append(slot)
                    del bag[slot]
                    effects.append("clear")
                if cost:
                    prices.append(cost)
                    gold -= cost
                    writes.append(gold)
                    effects.append("balance")
                requested.append(item)
                effects.append("make")
                if v.failure != "factory":
                    effects.append("put")
                grant = int(v.failure is None)
                if grant:
                    free = next(n for n in range(5, 20) if n not in bag)
                    bag[free] = item
                    inserted.append(free)
    post = [[n, bag[n]] for n in sorted(bag)]
    compact = [v.tag, choices, masks, "_rand" if first[0] < 0 else "return", bool(masks),
               prices, writes, gold, check, cleared, requested, inserted, grant, outer, post]
    fresh = _branch(item, level, bag.values())
    reopen = [fresh, OFFER if fresh[0] in (0, 2) else None, [3 * level] if fresh[0] == 2 else []]
    repeat = None
    if plan.repeat:
        require(inserted and fresh[0] in (0, 1), "unsupported repeat control")
        repeat = [fresh, None, [], post, gold]
        if fresh[0] == 0:
            require(post == [[5, item]], "free repeat input")
            repeat = [fresh, None, ["make", "put"], post + [[6, item]], gold]
    return [compact, effects, reopen, repeat]


def _eligible(site, plan, row):
    v, path = plan.case, site["path"]
    # Original, stationary terms only. Exclude neighbour 110, mixed inventories,
    # held/newly arrived tickets, insufficient balance and all injected faults.
    if (path == CONTROL or site["reward"] <= 2524 or plan.when or v.changed is not None
            or v.failure or v.level not in (11, 12) or row["grant"] != 1
            or not set(v.ids) <= set(TICKETS) - {site["reward"]}):
        return None
    price = 3 * v.level
    require(row["selection"] == [[2, 1]] * 3 and row["prices"] == [price, price]
            and row["writes"] == [v.gold - price] and row["post"] == [[5, site["reward"]]]
            and row["cleared"] == list(range(5, 5 + len(v.ids))), "unstable paid sample")
    loc = site["site"]
    return dict(path=path, level=v.level, gold=v.gold, price=price, item=site["reward"],
                before=v.ids, after=(site["reward"],), map=loc["floor"], x=loc["x"], y=loc["y"])


def _check(report, windows):
    prior = {w["path"]: w["rows"] for w in prior_report()["windows"]}
    sites = {s["path"]: s for s in report["scripts"]}
    debits = {(s["path"], s["ordinal"]): [i for i, _ in s["DelItem"]]
              for s in report["sections"] + [report["neighbor"]]}
    require([w["path"] for w in windows] == sorted(sites), "ticket coverage")
    counts, admitted = Counter(), []
    for window in windows:
        path = window["path"]
        site = sites[path]
        cases = list(plans(path))
        controls = _conditions() if site["reward"] > 2524 else {}
        require(digest(controls) == digest(window["conditions"]), "ticket condition evidence")
        require(window["inputs_sha256"] == digest([asdict(p) for p in cases])
                and re.fullmatch("[0-9a-f]{64}", window["trace_sha256"])
                and len({p.case.tag for p in cases}) == len(cases), "ticket inputs or trace")
        counts["openings"] += len(controls)
        counts["unaltered_openings"] += sum(k.startswith("original-") for k in controls)
        require(digest([r[0] for r in window["rows"][:site["inputs"]]]) == digest(prior[path]),
                "earlier window changed")
        counts["prior_repeated"] += site["inputs"]
        for plan, actual in zip(cases, window["rows"], strict=True):
            require(digest(actual) == digest(_projection(path, plan, debits)),
                    f"ticket transition {path} {plan.case.tag}")
            row = _fields(actual[0])
            counts["sessions"] += 1
            counts["reopened"] += 1
            counts["declined"] += int(row["declined"])
            counts["random_boundary"] += int(row["stop"] == "_rand")
            counts["state_changes"] += int(bool(plan.when or plan.case.changed is not None))
            counts["charged"] += int(bool(row["writes"]))
            counts["paid_failures"] += int(bool(row["writes"]) and row["grant"] == 0)
            counts["changed_price"] += int(len(row["prices"]) == 2 and row["prices"][0] != row["prices"][1])
            counts["charge_without_initial_quote"] += int(bool(row["writes"]) and row["selection"][0][0] == 0)
            if actual[3] is not None:
                counts["repeat_added" if actual[3][2] else "repeat_no_write"] += 1
            candidate = _eligible(site, plan, row)
            if candidate:
                admitted.append(candidate)
    counts["paid_lab_samples"] = len(admitted)
    counts["paid_lab_sites"] = len({c["path"] for c in admitted})
    require(len({(c["path"], c["level"], c["gold"], c["before"]) for c in admitted}) == len(admitted),
            "duplicate sample")
    return dict(counts), tuple(admitted)


def _assemble(report, windows):
    summary, cases = _check(report, windows)
    data = dict(schema="stoneage.quest.exchange.ticket.r1", carrier_sha256=report["carrier_sha256"],
                previous_blob=report["prior_blob"], sources_sha256=digest(report),
                columns=["window", "effects", "reopen", "repeat_control"], window_columns=COLUMNS,
                term_columns=["numeric_inputs", "actor_int_fields", "free_if_calls", "result"],
                windows=windows, summary=summary, paid_sha256=digest(cases), limits=LIMITS)
    return data, cases


def collect(report, windows):
    return _assemble(report, windows)[0]


def serialize(data):
    def encode(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":"))

    lines = []
    for key, value in sorted(data.items()):
        field = encode(value) if key != "windows" else "[\n  " + ",\n  ".join(map(encode, value)) + "\n ]"
        lines.append(" " + encode(key) + ": " + field)
    return "{\n" + ",\n".join(lines) + "\n}"


def load_report():
    return _load(NAME, BLOB)


def verify(data):
    expected, cases = _assemble(source_report(), data["windows"])
    require(digest(data) == digest(expected), "ticket source, scope or totals")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "unverified ticket trace")
    return cases


def replay_candidates():
    return verify(load_report())


if __name__ == "__main__":
    result = load_report()
    verify(result)
    print(json.dumps(result["summary"], indent=1, sort_keys=True))
