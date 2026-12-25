"""Verify the four observed 3/5 transitions and keep failure controls out of saves."""
from dataclasses import asdict
import json
import re

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_pending import BLOB as PREVIOUS
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import request_index
from tools.stoneage_quest_request_sites import paired_sites, site_report, verify_private
from tools.stoneage_quest_request_probe import LEFT, ORDER, RIGHT, STARTS, Check, Start, checks

NAME = "STONEAGE-QUEST-REQUEST-CHAIN-20261225.json"
BLOB = "85b1a1587a69e621225c0c1db0b558c245aea448"
LIMITS = dict(native_flag_storage=False, native_insertion=False, live_route=False, production_write=False,
              native_atomicity=False, field17_meaning=False, other_pairs_enabled=False)


def _expected(c, decline=False):
    s, first = c.start, c.path
    ids = c.drift[1] if c.drift else s.ids
    now, end, field = set(s.now), set(s.end), s.field17
    bag = dict(enumerate(ids, 5))
    selected, headers, replies, changes = [], [], [], []
    cleared, requests, inserted, ops = [], [], [], []
    stop = "return"
    event = 3 if first == RIGHT else 5
    turn_in = 5 if first == RIGHT else 3
    item = 2423 if turn_in == 5 else 2416

    def issue(n):
        requests.append(n)
        ops.append(["create"])
        if c.fault != "factory":
            ops.append(["insert"])
        if not c.fault:
            dest = next(i for i in range(5, 20) if i not in bag)
            bag[dest] = n
            inserted.append(dest)

    def remove(n):
        for i in sorted(k for k, value in bag.items() if value == n):
            ops.append(["remove"])
            cleared.append(i)
            del bag[i]

    if turn_in in now and item in s.ids:
        headers, replies = [[12, 235], [1, 430]], [4, 1]
        selected = [[0, 1]] * 3
        if item in ids:
            remove(item)
            if turn_in == 5:
                issue(2448)
            now.remove(turn_in)
            end.add(turn_in)
            ops += [["clear", turn_in], ["finish", turn_in]]
            changes.append([2, ops])
        else:
            when = c.drift[0]
            selected[when:] = [[2, 1] if first == RIGHT else [-1, -1]] * (3 - when)
    elif event not in end and (s.level > 0 if event == 3 else 3 in end):
        active = event in now
        headers, replies = [[12, 232 if active else 234]], [c.option]
        selected = [[1, 1], [1, 1]]
        if active:
            if c.option == 4:
                remove(2416 if event == 3 else 2423)
                now.remove(event)
                field -= 1
                ops += [["clear", event], ["field17", field]]
        elif len(ids) < 15:
            issue(2416 if event == 3 else 2423)
            if not c.fault:
                now.add(event)
                ops.append(["take", event])
        if ops:
            changes.append([1, ops])
        if not c.fault:
            headers.append([1, 231])
            replies.append(1)
            selected.append(None)
    elif first == RIGHT and 3 in end:
        selected = [[2, 1]]
    else:
        stop = "_rand"
        selected = [None if {3, 5} <= end else [-1, -1]]
    post = [[[i, bag[i]] for i in sorted(bag)], sorted(now), sorted(end), s.level, field]
    return dict(selected=selected, headers=headers, replies=replies, decline=decline, stop=stop,
                changes=changes, cleared=cleared, requested=requests, inserted=inserted, post=post)


def _matrix(observation, index):
    main = observation["main"]
    start = Start()
    steps = []
    refs = (*paired_sites(3), *paired_sites(5))
    require(len(main) == 6 and len(refs) == 4, "route size")
    for i, (path, before, ref, source, row) in enumerate(zip(
            ORDER, STARTS, refs, index["focus"]["order"], main[:4], strict=True)):
        event = (3, 3, 5, 5)[i]
        require(start == before and path == source["path"] == ref["path"] and source["floor"] == ref["floor"]
                and source["ordinal"] == row["selected"][0][0] and source["event_number"] == event
                and ref["key"][1] == source["create_ordinal"] and ref["qualification"] == "fixed_reference",
                "event, site or inventory mismatch")
        require(digest(row) == digest(_expected(Check("route", path, before), True)),
                "main exchange mismatch")
        post, now, end, level, field = row["post"]
        require([slot for slot, _ in post] == list(range(5, 5 + len(post))), "unexpected item gap")
        start = Start(tuple(n for _, n in post), tuple(now), tuple(end), level, field)
        steps.append(dict(path=path, event=event, ordinal=source["ordinal"],
                          before=before.ids, after=start.ids, now=before.now, end=before.end,
                          post_now=start.now, post_end=start.end))
    require(start == Start((2448,), end=(3, 5)), "wrong terminal state")
    for path, row in zip((RIGHT, LEFT), main[4:], strict=True):
        require(digest(row) == digest(_expected(Check("done", path, start))), "terminal reopen")
    variants = list(checks())
    require(len({c.tag for c in variants}) == len(variants) and
            observation["inputs_sha256"] == digest([asdict(c) for c in variants])
            and re.fullmatch("[0-9a-f]{64}", observation["trace_sha256"]), "probe inputs")
    controls = {c.tag: _expected(c) for c in variants}
    require(digest(controls) == digest(observation["controls"]), "unexpected control observation")
    summary = dict(route_steps=len(steps), declines=sum(r["decline"] for r in main), reopened=2,
                   controls=len(controls), inventory_drift=sum(c.drift is not None for c in variants),
                   faults=sum(c.fault is not None for c in variants),
                   failed_grant_but_finished=sum(c.fault is not None and 5 in controls[c.tag]["post"][2]
                                                 for c in variants),
                   stop_offers=sum(r["headers"][:1] == [[12, 232]] for r in controls.values()))
    return tuple(steps), summary


def _assemble(observation, private_sites):
    index, sites = request_index(), site_report()
    verified = verify_private(private_sites)
    steps, summary = _matrix(observation, index)
    return dict(schema="stoneage.quest.request-chain.r1", previous_blob=PREVIOUS,
                carrier_sha256=sites["carrier_sha256"], index_sha256=digest(index), sites_sha256=digest(sites),
                create_observations=private_sites, create_summary=verified, observation=observation,
                steps_sha256=digest(steps), summary=summary, limits=LIMITS), steps


def collect(observation, private_sites):
    return _assemble(observation, private_sites)[0]


def serialize(data):
    def encode(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":"))
    return "{\n" + ",\n".join(" " + encode(k) + ": " + encode(data[k]) for k in sorted(data)) + "\n}"


def load_report():
    return _load(NAME, BLOB)


def verify(data):
    expected, steps = _assemble(data["observation"], data["create_observations"])
    require(digest(expected) == digest(data), "request source, scope or summary drift")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "unverified request observation")
    return steps


def replay_steps():
    return verify(load_report())


if __name__ == "__main__":
    report = load_report()
    print(json.dumps(dict(summary=report["summary"], steps=verify(report),
                          creates=report["create_summary"]), indent=1, sort_keys=True))
