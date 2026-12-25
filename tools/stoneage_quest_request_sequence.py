"""Replay whole callback sequences, retaining physical slots and independent flags.

The alternate completion of event 4 has no verified point. The fixed sequence
that does not deliver 2418 is evidence only and is never returned for replay.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_origin as origin
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_routes as routes
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-SEQUENCE-20261225.json"
BLOB = "ee9f25a6b51924f2cfa2bdb36c1b4f97f4a421f8"
GROUPS = {"interlock_first": ("interlock", "relay"), "relay_first": ("relay", "interlock"),
          "from23": ("transfer",), "from24": ("transfer",)}
LIMITS = dict(fixed4_grant=False, live_alternate_position=False, player_write=False,
              native_inventory=False, native_storage=False, travel=False, level_earned=False,
              origin_completed=False, official_deployment=False)


def _advance(before, row, event):
    """Recompute the post-state from successful operations only."""
    items, active, completed, level, field = before
    bag, now, end = dict(items), set(active), set(completed)
    ((commit, ops),) = row["changes"]
    require(row["decline"] is True and row["stop"] == "return" and
            1 <= commit <= len(row["replies"]) == len(row["headers"]), "invalid confirmation")
    require(row["headers"][commit - 1] + [row["replies"][commit - 1]] in ([12, 234, 4], [1, 430, 1]),
            "commit on unreviewed page")
    cleared, inserted, requested = row["cleared"], row["inserted"], row["requested"]
    require([op for op in ops if op[0] in ("remove", "create", "insert")] ==
            [["remove"]] * len(cleared) + [["create"], ["insert"]] * len(inserted)
            and len(inserted) == len(requested), "partial grant")
    for slot in cleared:
        require(slot in bag, "removed absent item")
        del bag[slot]
    for slot, item in zip(inserted, requested, strict=True):
        require(slot == next((s for s in range(5, 20) if s not in bag), None), "wrong insertion")
        bag[slot] = item
    for op in ops:
        if op[0] in ("remove", "create", "insert"):
            continue
        action, value = op
        if action == "field17":
            require(value == field + 1 and event in (41, 42), "unmeasured field change")
            field = value
            continue
        require(value == event and value not in end, "wrong flag or repeat")
        if action == "take":
            require(value not in now, "already active")
            now.add(value)
        elif action == "clear":
            require(value == 4 or value in now, "missing task")
            now.discard(value)
        else:
            require(action == "finish" and value not in now, "invalid completion")
            end.add(value)
    state = [sorted(bag.items()), sorted(now), sorted(end), level, field]
    require(digest(row["post"]) == digest(state) and not now & end, "unexplained carried state")
    return state, commit - 1


def _project(name, observations, refs):
    if name in entrance.ORDERS:
        paths = observations["entrance"]["chains"][name]
        header = (entrance.ALTERNATE, 0, 4)
        level = 30
    else:
        n = int(name[-2:])
        paths = observations["origin"]["results"][str(n)]["route"]
        header = (origin.PATHS[n], 3, n)
        level = 31
    plan = [header]
    for group in GROUPS[name]:
        plan.extend((s["path"], s["ordinal"], s["event"]) for s in refs[group])
    state = [[], [], [], level, 20]
    for (path, ordinal, event), row in zip(plan, paths, strict=True):
        require(row["selected"][0] == [ordinal, 1], "unexpected section")
        items, now, end, _, field = state
        state, commit = _advance(state, row, event)
        slots, active, done, _, updated = state
        yield dict(path=path, ordinal=ordinal, event=event, level=level, slots=tuple(items),
                   post_slots=tuple(slots), before=tuple(v for _, v in items), after=tuple(v for _, v in slots),
                   now=tuple(now), end=tuple(end), post_now=tuple(active), post_end=tuple(done),
                   field17=field, post_field17=updated, headers=tuple(map(tuple, row["headers"])),
                   replies=tuple(row["replies"]), commit_index=commit)


def _assemble(data):
    require(set(data) == {"entrance", "origin"}, "sequence scope")
    sources = {"entrance": entrance, "origin": origin}
    checks = {k: m.verify_private(data[k]) for k, m in sources.items()}
    scopes = {k: digest(m.source_scope()) for k, m in sources.items()}
    refs = routes.verify(routes.load_report())
    refs["relay"] = relay.replay_steps()
    steps = {n: tuple(_project(n, data, refs)) for n in GROUPS}
    require([len(v) for v in steps.values()] == [11, 11, 6, 6], "sequence length")
    for k, records in steps.items():
        last = records[-1]
        if k in entrance.ORDERS:
            expected = (2735, 2606, 2605, 2604) if k == "interlock_first" else (2606, 2605, 2604, 2735)
            require(last["post_end"] == (4, 32, 33, 34, 41, 42) and last["post_now"] == ()
                    and last["post_field17"] == 22 and last["after"] == expected, "ordered result")
        else:
            require(last["post_end"] == (7, 8) and last["post_now"] == (int(k[-2:]),)
                    and last["post_field17"] == 20 and last["after"] == (2414, 1206), "origin still active")
    return dict(schema="stoneage.quest.request-sequence.r1", previous_blob=routes.BLOB,
                scope_sha256=scopes, steps_sha256=digest(steps), observation=data,
                summary=checks, limits=LIMITS), steps


def collect(data):
    return _assemble(data)[0]


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    expected, steps = _assemble(report["observation"])
    require(digest(expected) == digest(report), "sequence scope or summary")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified sequence")
    return steps


def replay_steps(name):
    require(name in GROUPS, "unavailable sequence")
    return verify(load_report())[name]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(collect(dict(entrance=entrance.private_check(args.root),
                                     origin=origin.private_check(args.root)))))
    else:
        report = load_report()
        verify(report)
        print(json.dumps(report["summary"], indent=1))
