"""Controlled retries of three blocked PC handoffs, keeping exact physical vacancies."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from dataclasses import replace
from functools import cache
from itertools import combinations
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_exchange_initialization as items
from tools import stoneage_quest_request_quartet as q
from tools import stoneage_quest_request_quartet_gate as gate
from tools import stoneage_quest_request_quartet_handoffs as binding
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

PADS = (13, 14, 15)
TRACE = "5bd4cc6174cb44f6feafcccdaf5501aabb1bfe8c8fafd13a93a9ada0a7b9519a"


def _cases(used):
    # Select filler slots only, up to three vacancies in total.
    for n in range(used-11):
        yield from combinations(range(5, 5+used), n)


def _prefix(probe, scripts, used):
    bag, work = probe.start(replace(q.ENTRY, ids=(2479,)*used))
    original = q._capacity(used)
    for site, expected in zip(q.sequence(10)[:len(original)], original, strict=True):
        trace, bag, work = talk(probe, scripts[q.PATHS[site]], bag, work, decline=True)
        require(serialize(compact(trace)) == serialize(expected), "wrong blocked history")
    return bag, work


def _batch(job):
    raw, scripts, used, masks = job
    probe = q.QuartetProbe(raw, symbols(raw))
    initial, work = _prefix(probe, scripts, used)
    slots, now, end, level, field = probe.state(initial)
    state = Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
    entries = []
    for holes in masks:
        probe.start(state)
        bag, carry = dict(initial), deepcopy(work)
        for k in holes:
            require(bag.pop(k) == (2479, 1), "unrelated vacancy only")
        rows = []
        for n in q.sequence(10)[6 if used == 13 else 3:]:
            trace, bag, carry = talk(probe, scripts[q.PATHS[n]], bag, carry, decline=True)
            row = compact(trace)
            rows.append(row)
            if not row["changes"]:
                break
        entries.append([used, list(holes), rows])
    return entries


def _measure(root):
    raw, scripts = sources(Path(root), q.PATHS.values())
    jobs = []
    for used in PADS:
        masks = list(_cases(used))
        for i in range(0, len(masks), 24):
            jobs.append((raw, scripts, used, masks[i:i+24]))
    with ProcessPoolExecutor(max_workers=6) as pool:
        return [r for batch in pool.map(_batch, jobs) for r in batch]


@cache
def _blocked(used):
    last = binding.route(f"loaded-{used}")[-1]
    require(last.commit_index == -1 and last.after == last.before and last.post_slots == last.slots
            and last.site == (9 if used == 13 else 12), "not the original full-bag response")
    return last


def _seed(used, holes):
    require(type(used) is int and used in PADS and type(holes) is tuple
            and all(type(x) is int and 5 <= x < 5+used for x in holes)
            and len(holes) <= used-12 and holes == tuple(sorted(set(holes))), "unbound vacancy set")
    last = _blocked(used)
    bag = dict(last.slots)
    for k in holes:
        require(bag.pop(k) == 2479, "attempt to clear a task item")
    return replace(last.after, ids=tuple(bag.values())), tuple(bag.items())


def _project(used, holes):
    """Project the successful and blocked templates onto the actual surviving slots."""
    before, slots = _seed(used, holes)
    bag = dict(slots)
    templates = q._expected_route(10)
    start = 6 if used == 13 else 3
    rows = []
    for i in range(start, 7):
        template = templates[i]
        if i in (3, 6) and 15-len(bag) < len(template["requested"]):
            blocked = q._capacity(13 if i == 6 else 14)[-1]
            rows.append(dict(blocked, post=[list(map(list, bag.items())), *q._post(before)[1:]]))
            break
        cleared, inserted = [], []
        if i in (4, 5):
            item = 2420 if i == 4 else 2419
            position, = [k for k, v in bag.items() if v == item]
            cleared.append(position)
            del bag[position]
        for item in template["requested"]:
            position = next(k for k in range(5, 20) if k not in bag)
            inserted.append(position)
            bag[position] = item
        bag = dict(sorted(bag.items()))
        post = [list(map(list, bag.items())), *template["post"][1:]]
        rows.append(dict(template, post=post, cleared=cleared, inserted=inserted))
        before = Start(tuple(bag.values()), tuple(post[1]), tuple(post[2]), *post[3:])
    return rows


def _expand():
    return [[n, list(h), _project(n, h)] for n in PADS for h in _cases(n)]


def _item_scope():
    catalogue = q.frozen_catalogue()["source_event_blocks"]
    gate._items(catalogue, gate._report("31"))
    shard = _load(items.SHARD, items.PINS[items.SHARD])
    filler, = [r for r in shard["rows"] if r[0] == 2479]
    require(filler[1] == filler[2] and len(filler[1]) == 64
            and all(shard[k] == gate.ITEM_TABLES[table][1] for k, table in
                    (("source_itemset_rows_sha256_provenance", "itemset.txt"),
                     ("source_itemset0710_rows_sha256_provenance", "itemset0710.txt"))),
            "different filler definition")
    require(not any(2479 in ids for block in catalogue if block["script_path"] in q.PATHS.values()
                    for ids in block["item_numeric_refs"].values()), "filler used by quartet")


def _bind(rows):
    _item_scope()
    require(digest(rows) == TRACE, "changed physical vacancy observations")
    plans = {}
    keys = [(n, h) for n in PADS for h in _cases(n)]
    for (used, holes), (n, h, observed) in zip(keys, rows, strict=True):
        require(n == used and h == list(holes), "different capacity history")
        before, slots = _seed(used, holes)
        expected = _project(used, holes)
        sites = q.sequence(10)[6 if used == 13 else 3:]
        steps = []
        for site, row, template in zip(sites[:len(expected)], observed, expected, strict=True):
            step = binding._step(site, before, slots, row, template)
            steps.append(step)
            before, slots = step.after, step.post_slots
        plans[used, holes] = tuple(steps)
    return MappingProxyType(plans)


@cache
def plans():
    return _bind(_expand())


def inspect_case(used, holes):
    """Look up a supplied case by its original history, never by the resulting bag alone."""
    state, slots = _seed(used, holes)
    steps = plans()[used, holes]
    require((steps[0].before, steps[0].slots) == (state, slots), "unbound capacity lookup")
    return dict(source=f"loaded-{used}", vacancies=list(holes), before=list(slots),
                contacts=[dict(site=s.site, cleared=s.cleared, inserted=s.grants, post=s.post_slots,
                               active=s.after.now, done=s.after.end, field17=s.after.field17,
                               changed=s.commit_index >= 0) for s in steps],
                observations_sha256=TRACE, first_free_test_double=True, earned_space=False, player_write=False)


def report(root=None):
    routes = plans() if root is None else _bind(_measure(root))
    results, unique = Counter(), {}
    terminals = set()
    for (used, holes), steps in routes.items():
        first, last = steps[0], steps[-1]
        if used == 14:
            peer = routes[15, (*holes, 19)]
            require(peer == steps and all(a is not b for a, b in zip(peer, steps, strict=True)),
                    "equal actor observations must retain independent owners")
        terminals.add((last.after, last.post_slots))
        key = first.before, first.slots
        require(unique.setdefault(key, steps) == steps, "conflicting same-input outcomes")
        results["finished_9" if last.commit_index >= 0 else "held_"+str(last.site)] += 1
    steps = [s for route in routes.values() for s in route]
    summary = dict(histories=len(routes), inputs=len(unique), terminals=len(terminals),
                   outcomes=dict(results), contacts=len(steps),
                   replies=sum(len(s.replies) for s in steps), cleared=sum(len(s.cleared) for s in steps),
                   inserted=sum(len(s.grants) for s in steps), changes=sum(s.commit_index >= 0 for s in steps))
    require(summary == dict(histories=696, inputs=590, terminals=589, outcomes=dict(finished_9=559, held_9=120, held_12=17),
                            contacts=2691, replies=5519, cleared=1330, inserted=3219, changes=2554),
            "capacity evidence scope")
    return dict(schema="stoneage.quest.quartet-capacity.r1", source=q.BLOB, observations_sha256=TRACE,
                summary=summary, first_free_test_double=True,
                limits=dict(earned_space=False, player_write=False, native_inventory=False,
                            native_save=False, movement=False, general_capacity_rule=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--root", type=Path)
    mode.add_argument("--used", type=int, choices=PADS)
    parser.add_argument("--holes", type=int, nargs="+", help="vacated filler slots in ascending order")
    args = parser.parse_args()
    if args.holes and args.used is None:
        parser.error("--holes requires --used")
    if args.used is not None:
        try:
            result = inspect_case(args.used, tuple(args.holes or ()))
        except ValueError as exc:
            parser.error(str(exc))
    else:
        result = report(args.root)
    print(serialize(result))
