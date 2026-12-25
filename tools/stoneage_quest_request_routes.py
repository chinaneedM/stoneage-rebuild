"""Bind the intermediate transfer and two simultaneous tasks to exact PC observations."""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_request_interlock as interlock
from tools import stoneage_quest_request_transfer as transfer
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import BLOB as PREVIOUS, serialize

NAME = "STONEAGE-QUEST-REQUEST-ROUTES-20261225.json"
BLOB = "01aeb848b56b142939fc02d162d55a66425a5bf8"
ROUTES = {"transfer": transfer, "interlock": interlock}
LIMITS = dict(item2414_supplied=True, completed4_supplied=True, travel=False, presence=False,
              native_storage=False, field17_interpreted=False, player_write=False)


def _references(name, scope):
    if name == "transfer":
        points = {r[0]: r[1:5] for r in scope["owners"]}
        labels = {(i, j): n for i, j, kind, n, *_ in scope["conditions"] if kind in ("REQUEST", "ACCEPT")}
        for i, j in zip(transfer.ORDER, (1, 0, 0, 1, 0), strict=True):
            index, *site = points[i]
            yield transfer.PATHS[i], j, labels[i, j], (transfer.CREATE, index), tuple(site)
    else:
        for r in scope:
            yield r["path"], r["ordinal"], r["event_number"], tuple(r["key"]), (r["floor"], r["x"], r["y"])


def _steps(name, data, scope):
    states = transfer.STATES if name == "transfer" else interlock.STARTS + (interlock.DONE,)
    refs = tuple(_references(name, scope))
    route = data["main"][:len(refs)]  # exclude read-only revisits
    for ref, row, s, t in zip(refs, route, states[:-1], states[1:], strict=True):
        path, ordinal, event, key, site = ref
        items, now, end, level, field = row["post"]
        require(items == [[i, v] for i, v in enumerate(t.ids, 5)] and tuple(now) == t.now
                and tuple(end) == t.end and level == t.level == s.level and field == t.field17,
                "route post-state")
        ((change, _),) = row["changes"]
        require(row["decline"] and row["selected"][0] == [ordinal, 1] and row["replies"] == [4, 1]
                and change in (1, 2), "route commit point")
        yield dict(path=path, ordinal=ordinal, event=event, key=key, site=site,
                   before=s.ids, now=s.now, end=s.end, field17=s.field17,
                   after=t.ids, post_now=t.now, post_end=t.end, post_field17=t.field17,
                   headers=tuple(map(tuple, row["headers"])), replies=tuple(row["replies"]),
                   commit_index=change - 1)


def _assemble(data):
    require(set(data) == set(ROUTES), "unexpected route")
    scopes, steps, summaries = {}, {}, {}
    for name, module in ROUTES.items():
        summary = module.verify_private(data[name])
        scope = module.source_scope()
        scopes[name] = digest(scope)
        steps[name] = tuple(_steps(name, data[name], scope))
        summaries[name] = summary
    return dict(schema="stoneage.quest.request-routes.r1", previous_blob=PREVIOUS, scope_sha256=scopes,
                observation=data, summary=summaries, steps_sha256=digest(steps), limits=LIMITS), steps


def collect(data):
    return _assemble(data)[0]


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    expected, steps = _assemble(report["observation"])
    require(digest(expected) == digest(report), "route scope or summary")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified route trace")
    return steps


def replay_steps(name):
    require(name in ROUTES, "unknown route")
    return verify(load_report())[name]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(collect({name: module.private_check(args.root) for name, module in ROUTES.items()})))
    else:
        report = load_report()
        verify(report)
        print(json.dumps(report["summary"], indent=1))
