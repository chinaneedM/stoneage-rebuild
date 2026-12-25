"""Compare four externally supplied balance pairs with the retained 23/24 sequences.

Only the isolated quest callbacks are sampled. The two balances in each
case are independent test inputs. No fare, service or player wallet runs.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_request_origin as origin
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_transfer as transfer
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk

CASES = tuple((n, before, after) for n in (23, 24) for before, after in ((300, 0), (301, 1)))
FOLLOW = tuple(transfer.PATHS[i] for i in transfer.ORDER)
LIMITS = dict(external_balance_inputs=True, service_executed=False, fare_verified=False,
              player_write=False, travel_verified=False, origin_completed=False)
TRACE_SHA256 = {
    23: "4154d5a7774377df0e89c4972b94e1cdb4d38e2aacd477ca4db79da3bfe92389",
    24: "8dba43d8789fcd5b15bc33ffef093ab14db7b4562c1a2f79346f98d32ddbab9b",
}
CARRY_SHA256 = "eb57e36f34cb9d82dbc134e8b972962092393f0425b7171ff533eaefc29cb46a"


def _references():
    report = sequence.load_report()
    steps = sequence.verify(report)
    result = {}
    for n, path in origin.PATHS.items():
        route = steps[f"from{n}"]
        require(tuple(r["path"] for r in route) == (path, *FOLLOW)
                and tuple(r["event"] for r in route) == (n, 7, 7, 7, 8, 8)
                and all(r["level"] == 31 for r in route), "unexpected balance sequence")
        result[n] = report["observation"]["origin"]["results"][str(n)]["route"]
    return result


def _switch(probe, bag, work, case):
    """Change only the controlled integer after the first closed window."""
    n, before, after = case
    require(all(type(x) is int for x in case) and case in CASES and probe.gold == probe.fixture_gold == before
            and probe.state(bag) == [[[5, 2414]], [n], [], 31, 20] and len(work) == 3,
            "unreviewed external balance boundary")
    retained = digest([probe.state(bag), sorted(work.items())])
    probe.fixture_gold = probe.gold = after
    require(digest([probe.state(bag), sorted(work.items())]) == retained, "balance reset carried state")


def _observe(probe, scripts, case, baseline):
    n, before, after = case
    probe.fixture_gold = before
    bag, work = probe.start(origin.ENTRY)
    require(probe.state(bag) == [[], [], [], 31, 20] and not work, "unexpected balance seed")
    traces, balances, carry = [], [], []
    read_phases = writes = prices = callbacks = 0
    for i, (path, reference) in enumerate(zip((origin.PATHS[n], *FOLLOW), baseline, strict=True)):
        if i == 1:
            _switch(probe, bag, work, case)
        expected = after if i else before
        require(probe.gold == probe.fixture_gold == expected, "unexpected balance input")
        trace, bag, work = talk(probe, scripts[path], bag, work, decline=True)
        require(probe.gold == probe.fixture_gold == expected and digest(compact(trace)) == digest(reference)
                and probe.state(bag) == reference["post"], "changed balance sequence")
        for phase in (*trace["phases"], trace["cancel"]):
            callbacks += 1
            read_phases += int(9 in phase["fields"])
            writes += len(phase["writes"])
            prices += len(phase["prices"])
        balances.append(probe.gold)
        traces.append(trace)
        carry.append(sorted(work.items()))
    rows = [compact(t) for t in traces]
    return dict(origin=n, before=before, after=after, balances=balances,
                boundary=rows[0]["post"], terminal=rows[-1]["post"], callbacks=callbacks,
                field9_read_phases=read_phases, writes=writes, prices=prices, route_sha256=digest(rows),
                carry_sha256=digest(carry), trace_sha256=digest(traces))


def _package(trials):
    return dict(schema="stoneage.quest.request-balance.r1", sequence_blob=sequence.BLOB,
                inputs_sha256=digest(CASES), trials=trials, limits=LIMITS.copy())


def private_check(root):
    root = Path(root).resolve()
    raw, scripts = sources(root, [*origin.PATHS.values(), *transfer.PATHS.values()])
    origin._check_create(root)
    transfer._originals(root)
    probe = origin.OriginProbe(raw, symbols(raw))
    refs = _references()
    return _package([_observe(probe, scripts, case, refs[case[0]]) for case in CASES])


def _projection():
    """Rebuild public expectations from the prior observations and pinned trace digests."""
    refs = _references()
    trials = []
    for n, before, after in CASES:
        rows = refs[n]
        boundary = [[[5, 2414]], [n], [], 31, 20]
        terminal = [[[5, 2414], [6, 1206]], [n], [7, 8], 31, 20]
        require(len(rows) == 6 and rows[0]["post"] == boundary and rows[-1]["post"] == terminal
                and all(row["decline"] and len(row["selected"]) == 3 for row in rows),
                "balance reference state")
        trials.append(dict(origin=n, before=before, after=after, balances=[before] + [after] * 5,
                           boundary=boundary, terminal=terminal, callbacks=24, field9_read_phases=0,
                           writes=0, prices=0, route_sha256=digest(rows), carry_sha256=CARRY_SHA256,
                           trace_sha256=TRACE_SHA256[n]))
    return _package(trials)


def verify_private(data):
    require(digest(data) == digest(_projection()), "external balance comparison drift")
    rows = data["trials"]
    return dict(trials=len(rows), windows=sum(len(r["balances"]) for r in rows),
                callbacks=sum(r["callbacks"] for r in rows), external_switches=len(rows),
                field9_read_phases=sum(r["field9_read_phases"] for r in rows),
                writes=sum(r["writes"] for r in rows), prices=sum(r["prices"] for r in rows),
                origin_still_active=sum(r["terminal"][1] == [r["origin"]] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    local = parser.parse_args().root
    report = private_check(local) if local else _projection()
    summary = verify_private(report)
    print(json.dumps(report if local else dict(summary=summary, limits=report["limits"],
                                               cases=CASES, receipt_sha256=digest(report)),
                     sort_keys=True, separators=(",", ":")))
