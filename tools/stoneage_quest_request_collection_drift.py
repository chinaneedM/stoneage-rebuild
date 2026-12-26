"""Read-only comparisons of physical inventory changes during 13/45 delivery.

Each contact starts from the same full controlled preset for that number.
Only the chosen inventory changes, without compacting the remaining slots.
A service call has no return image. No UI text or resource content is saved.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_collection_retry as retry
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

events = retry.events
PAGES = ((12, 235), (1, 430))
BUTTONS = (4, 1)


def _variants(n, slots):
    wanted = events.ITEMS[n]
    ordinary = dict(slots)
    positions = {v: k for k, v in slots if v in wanted}
    filler = next(k for k, v in slots if v == retry.FILLER)
    for mask in range(1 << len(wanted)):
        keep = {item for i, item in enumerate(wanted) if mask & (1 << i)}
        yield f"mask-{mask}", {k: v for k, v in slots if v in keep or v == retry.FILLER}
    for item in wanted:
        other = ordinary.copy()
        a = positions[item]
        other[a], other[filler] = other[filler], other[a]
        yield f"move-{item}", other
        yield f"double-{item}", {**ordinary, filler: item}
    yield "different-filler", {**ordinary, filler: 2416}
    yield "free-filler", {k: v for k, v in slots if k != filler}
    yield "empty", {}


def cases():
    for (n, layout, shift), initial, slots in retry.seeds():
        if layout == "full" and shift == 0:
            for change in range(2):
                for name, bag in _variants(n, slots):
                    yield n, initial, slots, change, name, tuple(bag.items())


def _observe(probe, script, case):
    n, initial, slots, change, name, altered = case
    _, work = probe.start(initial)
    bag = {k: (v, 1) for k, v in slots}
    opening, bag, work = probe.stage(script, bag, work)
    require(opening["header"] == [0, *PAGES[0]] and _selected(opening) == [0, 1], "opening")
    phases = []
    for i, (header, button) in enumerate(zip(PAGES, BUTTONS, strict=True)):
        if i == change:
            bag = {k: (v, 1) for k, v in altered}
        try:
            row, bag, work = probe.stage(script, bag, work, [0, *header], button)
        except ValueError as error:
            if n != 45 or i != 1 or not str(error).startswith("unsupported call " + events.SERVICE + " at "):
                raise
            require(probe.gold == 99 and not probe.writes and not probe.prices, "wallet before service")
            outcome = dict(stop=events.SERVICE)
            break
        phases.append([_selected(row), row["header"]])
        outcome = dict(stop=row["stop"], post=row["state"])
        if row["header"] is None:
            break
        require(i == 0 and row["header"] == [0, *PAGES[1]], "different offered window")
    return [n, change, name, list(map(list, altered)), dict(outcome, phases=phases,
            calls=probe.ops, cleared=probe.removed, requested=probe.requested, inserted=probe.added)]


def _batch(job):
    raw, scripts, entries = job
    probe = events.CollectionProbe(raw, symbols(raw))
    return [_observe(probe, scripts[events.PATHS[c[0]]], c) for c in entries]


def _measure(root):
    root = Path(root).resolve()
    events._scope(root)
    raw, scripts = sources(root, events.PATHS.values())
    entries = list(cases())
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [(raw, scripts, entries[i:i+8]) for i in range(0, len(entries), 8)]
        return [row for batch in pool.map(_batch, jobs) for row in batch]


TRACE = "d917e34e59e73d14f73f7ec5bbdff3b4b65a73ac5f4ad2194a9304b2b651c9ab"


def _project(n, change, altered):
    bag = dict(altered)
    issued, *materials = events.ITEMS[n]
    # 13 does not require its issued item. 45 requires all five.
    complete = set(materials) <= set(bag.values()) and (n == 13 or issued in bag.values())
    part = 0 if complete else 1 if n == 45 or issued not in bag.values() else 2
    phases = [[[0 if change else part, 1], [0, 1, 430]]]
    calls, cleared, requested, inserted = [], [], [], []
    result = dict(phases=phases, calls=calls, cleared=cleared, requested=requested, inserted=inserted)
    if complete:
        order = (*materials, issued) if n == 13 else (issued, *materials)
        cleared.extend(k for item in order for k, value in altered if value == item)
        for k in cleared:
            del bag[k]
            calls.append(["remove"])
        requested.append(events.REWARDS[n])
    elif n == 45 or part == 2:
        requested.append(issued)
    if requested:
        free = next(k for k in range(5, 20) if k not in bag)
        calls.extend([["create"], ["insert"]])
        bag[free] = requested[0]
        inserted.append(free)
    if complete:
        calls.extend([["clear", n], ["finish", n]])
        if n == 45:
            return dict(result, stop=events.SERVICE)
    phases.append([[part, 1], None])
    final = [list(map(list, sorted(bag.items()))), [] if complete else [n],
             [n] if complete else [], events.LEVELS[n], 20]
    return dict(result, stop="return", post=final)


def _expand():
    return [[n, change, name, list(map(list, altered)), _project(n, change, altered)]
            for n, _, _, change, name, altered in cases()]


def _verify(rows):
    require(digest(rows) == TRACE and serialize(rows) == serialize(_expand()), "changed confirmation trace")
    counts = Counter()
    for n, _, _, slots, row in rows:
        if row["stop"] == events.SERVICE:
            require(n == 45 and "post" not in row, "unobserved service return")
            counts["service"] += 1
        elif not row["requested"]:
            counts["no_item"] += 1
        elif row["requested"] == [events.ITEMS[n][0]]:
            counts["issued_instead"] += 1
            if events.ITEMS[n][0] in dict(slots).values():
                counts["second_copy"] += 1
        else:
            require(n == 13 and row["requested"] == [2450], "unknown reward")
            counts["delivered"] += 1
    require(counts == dict(service=26, no_item=16, issued_instead=78, second_copy=44, delivered=24),
            "collection branch totals")
    return dict(counts)


def _guard(case):
    from tools import stoneage_quest_request_collection_confirmation as guard

    n, initial, slots, change, _, altered = case
    with guard.Trial(n, "full", 0) as trial:
        original = trial.store.load(guard.SLOT)
        page = trial.open()
        if change:
            page = trial.respond(page, n, 4)
        if altered != slots:
            replacement = events.Start(tuple(v for _, v in altered), initial.now, initial.end, initial.level)
            encoded = guard.disk._image(trial.profile, replacement, altered, {})
            inv = trial.actor.session.player_state.inventory
            inv.clear()
            inv.update(guard.disk.seq._decode(trial.profile, encoded).session.player_state.inventory)
            require(guard.disk.encode(trial.actor) == encoded != original, "unexpected live replacement")
            try:
                trial.respond(page, n, BUTTONS[change])
            except ValueError as exc:
                require(str(exc) == "stale collection actor" and trial.store.load(guard.SLOT) == original,
                        "changed collection saved")
                return "rejected"
            raise ValueError("stale confirmation authorized")
        if not change:
            page = trial.respond(page, n, 4)
        changed = trial.respond(page, n, 1)
        require(changed == (n == 13) and (trial.store.load(guard.SLOT) != original) == changed,
                "incorrect stable confirmation")
        return "committed" if changed else "held"


def report(root=None, *, details=False):
    retry._scope()
    rows = _measure(root) if root is not None else _expand()
    measured = _verify(rows)
    guarded = Counter(map(_guard, cases()))
    require(guarded == dict(rejected=140, committed=2, held=2), "unmatched stale confirmations")
    data = dict(schema="stoneage.quest.collection-drift.r1", observations_sha256=TRACE,
                measured=measured, guarded=dict(guarded), cases=len(rows),
                limits=dict(service_return=False, player_write=False, acquisition=False,
                            native_protection=False, first_free_test_double=True))
    if details:
        data["entries"] = rows
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    print(serialize(report(args.root, details=args.details)))
