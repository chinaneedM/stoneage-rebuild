"""Six independent reply-8 forks missing from the earlier compact histories.

The public check expands the measured numeric digest using pinned successful
contacts. The private check also retains live bags and work across each prefix
and compares both replies at the same offer. No player state is persisted.
"""
import argparse
from functools import cache
from pathlib import Path

from tools import stoneage_quest_request_linked_handoffs as linked
from tools import stoneage_quest_request_origin_handoffs as origins
from tools import stoneage_quest_request_sparse_handoffs as spaces
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_handoff_declines import OFFERS, _offset
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

origin, jaruga, relay = origins.origin, spaces.source, linked.relay
FORKS = "8cc269279267e66996ab163c659eb109eb92488587d8f68c7c7a54acc3bcce15"
OWNERS = "9dd1d2b1347836b92b1d93c58cc072e5d372f810eb098e546c251a0e2305341e"


def _cases():
    history = origins.sequence.load_report()["observation"]["origin"]["results"]
    for n in (23, 24):
        main = origin.PATHS[n]
        paths = (main, *(origin.transfer.PATHS[k] for k in origin.transfer.ORDER),
                 origin.PATHS[47-n], main, main, main)
        rows = history[str(n)]["route"] + history[str(n)]["reopen"]
        yield f"origin-{n}", origins, origin.OriginProbe, paths, rows
    controls = jaruga.load_report()["observations"]["controls"]
    for free in range(3):
        yield f"space-{free}", spaces, jaruga.JarugaProbe, (jaruga.PATHS[1],), [controls[f"3_space_{free}"]]
    last = relay.load_report()["observation"]["controls"]["last-slot"]
    yield "last-slot", linked, relay.RelayProbe, (relay.FROM,), [last]


def _bind(cases):
    owners, forks = [], []
    for number, (name, source, _, paths, rows) in enumerate(cases):
        plan = source.route(name)
        require(len(paths) == len(rows) == len(plan), "incomplete contact history")
        index, step, row = len(plan)-1, plan[-1], rows[-1]
        require(_offset(step, row) is None, "already observed decline")
        offset, = (i for i, header in enumerate(step.headers) if header in OFFERS)
        require(step.replies[offset] == 4 and offset <= step.commit_index, "wrong reply page")
        before = [step.slots, step.before.now, step.before.end, step.before.level, step.before.field17]
        owners.append([name, paths, rows])
        forks.append([number, index, step.site, offset, before, row["selected"][:offset+1]+[None],
                      row["headers"][:offset+1], row["replies"][:offset]+[8], before])
    require(len(forks) == 6 and digest(owners) == OWNERS and digest(forks) == FORKS,
            "reoffer history or fork mismatch")
    return forks


def _fork(trace, original, offset, before):
    row = compact(trace)
    require(row["decline"] and serialize(dict(row, decline=False)) == serialize(original),
            "changed successful branch")
    phases = trace["phases"][:offset+1] + [trace["cancel"]]
    observed = compact(dict(phases=phases, cancel=None))
    require(all(p["stop"] == "return" and not p["ops"] and serialize(p["state"]) == serialize(before)
                for p in phases) and phases[-1]["header"] is None and
            not any(observed[k] for k in ("cleared", "requested", "inserted")), "changed decline state")
    return [observed[k] for k in ("selected", "headers", "replies", "post")]


def _measure(root, cases, forks):
    raw, scripts = sources(root, [path for _, _, _, paths, _ in cases for path in paths])
    sym = symbols(raw)
    for case, expected in zip(cases, forks, strict=True):
        name, source, probe_type, paths, rows = case
        probe = probe_type(raw, sym)
        bag, work = probe.start(source.route(name)[0].before)
        # Never reconstruct the sparse origin-24 bag from its remaining IDs.
        for i, (path, row) in enumerate(zip(paths[:-1], rows[:-1], strict=True)):
            trace, bag, work = talk(probe, scripts[path], bag, work, decline=i < 6, option=8 if i == 7 else 4)
            require(serialize(compact(trace)) == serialize(row), "different origin prefix")
        before = probe.state(bag)
        require(serialize(before) == serialize(expected[4]), "different actor or physical slots")
        trace, _, _ = talk(probe, scripts[paths[-1]], bag, work, decline=True)
        actual = _fork(trace, rows[-1], expected[3], before)
        require(serialize(actual) == serialize(expected[5:]), "different reply-8 fork")


def report(root=None):
    cases = list(_cases())
    forks = _bind(cases)
    if root is not None:
        _measure(Path(root).resolve(), cases, forks)
    return dict(schema="stoneage.quest.request-handoff-reoffers.r1", owners_sha256=OWNERS,
                forks_sha256=FORKS, pages=[[case[0], row[1], row[3]] for case, row in zip(cases, forks)],
                replies=[r[7] for r in forks], unchanged=len(forks))


@cache
def confirmed():
    return frozenset(map(tuple, report()["pages"]))


def private_check(root):
    return report(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
