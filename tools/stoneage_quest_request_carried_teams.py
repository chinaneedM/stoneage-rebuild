"""Follow the supplied team across both windows; stop before any transfer.

Use a single actor, inventory and work area per ordered input. The earlier
confirmation-only matrix deliberately reconstructed the actor and changed
the roster at the final page. Those controls remain an independent baseline.
"""
import argparse
from copy import deepcopy
from dataclasses import replace
from functools import cache
from pathlib import Path

from tools import stoneage_quest_request_team_checks as checks
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

base = checks.base
NAME = "STONEAGE-QUEST-REQUEST-CARRIED-TEAMS-20261226.json"
BLOB = "62807ef05a3ee48888934e792d9da233594c5230"
CASES = {15: (base.pets.MAIN, 0, Start(level=10), [[74, 0, 15]]),
         16: (base.pets.MAIN, 1, Start(end=(15,), level=16), [[191, 0, 30]]),
         35: (base.regional.PET, 0, Start((2607,)), [[221, 0, 25], [222, 0, 25]])}


class _Probe(checks._Check):
    allowed_flags = frozenset(CASES)


def _final(probe, script, bag, work, before):
    try:
        probe.step(script, bag, work, base.FINAL, 1, None)
    except checks._StopTransfer:
        require(probe.names[probe.cpu.reg_read(probe.ip)] == checks.TRANSFER
                and probe.calls[base.TEAM] == len(probe.offsets), "unbound transfer")
    else:
        raise ValueError("unexpected transfer result")
    physical = {slot: probe.items[v] for slot, v in probe.slots.items()}
    require(probe.state(physical) == before and probe.gold == 99
            and not any((probe.ops, probe.added, probe.removed, probe.ended, probe.requested,
                         probe.breaks, probe.writes, probe.prices, probe.windows))
            and not probe.calls["_NPC_EventDelItem"] and not probe.calls["_NPC_EventAddItem"],
            "pre-transfer mutation")
    values = {k[5:]: v for k, v in probe.results.items() if v and k != base.TEAM}
    mark = probe.offsets[0]
    return [probe.checked, values, checks.TRANSFER, list(probe.pending.values()),
            probe.results[base.TEAM], [i-mark for i in probe.offsets], probe.reads_pet[mark:]]


def _one(probe, script, initial, units):
    probe.roster = checks.switches._members(units)
    first, bag, work = talk(probe, script, *probe.start(initial), decline=True)
    request = compact(first)
    before = probe.state(bag)
    require(request["post"] == before and first["cancel"]["state"] == _post(initial),
            "request or cancellation drift")
    header, scans = None, []
    for reply in (None, 8, 4):
        step, post, carry, _ = base._stage(probe, script, bag, work, header, reply)
        require(probe.state(post) == before and not probe.offsets, "premature team change")
        scans.append(step)
        if reply != 8:
            header, bag, work = step[3], post, carry
    require(header == base.FINAL, "not a final confirmation")
    final = _final(probe, script, bag, work, before)
    require(probe.roster == checks.switches._members(units), "roster changed in transit")
    return dict(units=units, request=request, scans=scans, final=final)


def _receipt(records):
    return dict(schema="stoneage.quest.request-carried-teams.r1", carrier=CARRIER,
                prior=[base.pets.BLOB, base.regional.BLOB, base.BLOB, checks.BLOB],
                records=records, limits=dict(materials_earned=False, team_earned=False,
                transfer_executed=False, returned=False, reward=False, player_write=False))


def _measure(root):
    raw, scripts = sources(Path(root), {case[0] for case in CASES.values()})
    functions = symbols(raw)
    rows = {}
    for n, (path, _, initial, full) in CASES.items():
        rows[str(n)] = {tag: _one(_Probe(raw, functions), scripts[path], initial, units)
                        for tag, units in checks._orders(full)}
    return _receipt(rows)


@cache
def _baseline():
    # The checked section and its source must both match. The order_0
    # numeric confirmation traces of 15 and 35 alone are indistinguishable.
    earlier = [r for r in base.report()["entries"] if r["stop"] == base.TEAM]
    trials = _load(checks.NAME, checks.BLOB)["observations"]
    requests = base.pets.load_report()["observations"]
    extra = base.regional.load_report()["observations"]["request35"]
    expected = {}
    for n, (path, ordinal, initial, full) in CASES.items():
        i, = (i for i, r in enumerate(earlier) if (r["script"], r["ordinal"], r["group"]) ==
              (path, ordinal, 1))
        source = earlier[i]
        before = _post(replace(initial, now=(n,)))
        require(source["before"] == before and source["roster"] == full, "changed team baseline")
        request = dict(extra, post=before) if n == 35 else requests[str(n)]["request"]
        require(request["post"] == before, "unmatched request actor")
        group = {}
        for (tag, units), final in zip(checks._orders(full), trials[i], strict=True):
            group[tag] = dict(units=units, request=request, scans=source["scans"][:-1], final=final)
        expected[str(n)] = dict(origin=checks._origin(source), group=group,
                                final_check=source["scans"][-1][1:3])
    return serialize(expected)


def _bind(records):
    import json
    inputs = json.loads(_baseline())
    require(type(records) is dict and records.keys() == inputs.keys(), "different request scope")
    rows = []
    for n, expected in inputs.items():
        group = records[n]
        require(_same(group, expected["group"]), "different carried actor, roster or confirmation")
        origin = expected["origin"]
        for tag, trial in group.items():
            first, decline, decision = trial["scans"]
            require(first[3] == base.OFFER and decline[0] == 8 and decline[3] is None
                    and decision[0] == 4 and decision[3] == base.FINAL, "invalid offer response")
            # All phases of this trace carry the measured units, including
            # any nonmatching members that precede the first positive check.
            units = trial["units"]
            row = dict(origin, roster=deepcopy(units))
            review = checks._verify(row, tag, trial["request"]["post"], deepcopy(units),
                                    decision[1:3], deepcopy(units), expected["final_check"],
                                    [origin["ordinal"], origin["group"]], trial["final"],
                                    matching_member=CASES[int(n)][3][0])
            require(review["stop"] == checks.TRANSFER, "unobserved transfer result")
            rows.append(dict(number=int(n), **review))
    require(len(rows) == 19 and len({(r["number"], r["case"]) for r in rows}) == 19,
            "missing team case")
    return rows


def _verify(doc):
    require(_same(doc, _receipt(doc["records"])) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "changed carried team receipt")
    return _bind(doc["records"])


def report():
    rows = _verify(_load(NAME, BLOB))
    return dict(schema="stoneage.quest.request-carried-teams-review.r1", source=BLOB,
                counts={str(n): sum(r["number"] == n for r in rows) for n in CASES},
                transfer_entries=len(rows), service_returns=0, limits=_receipt({})["limits"], entries=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.root:
        data = _measure(args.root)
        _verify(data)
    else:
        data = report()
        if not args.details:
            del data["entries"]
    print(serialize(data))
