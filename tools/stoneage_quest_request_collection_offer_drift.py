"""Compare offer-time inventory changes with a stale reply and receipt guard."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path

from tools import stoneage_quest_request_collection_reoffer as offers
from tools import stoneage_quest_request_collection_retry as retry
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

events = retry.events
PAD = (retry.FILLER,) * 14


def _cases():
    for n, items in events.ITEMS.items():
        for kind in ("accept", "abandon", "reoffer"):
            abandoning = kind == "abandon"
            initial = Start(PAD + (items[:1] if abandoning else ()), (n,) if abandoning else (),
                            (), events.LEVELS[n])
            if kind == "reoffer":
                initial = Start(PAD[:-1]+items[:1], level=events.LEVELS[n], field17=19)
            commit = 2 if n == 45 and not abandoning else 1
            for change in range(1, commit+2):
                before = initial.ids if change <= commit or abandoning else initial.ids + items[:1]
                variants = dict(same=before, empty=(), full=PAD+(retry.FILLER,), other=(2416,)*10,
                                issued=items[:1], materials=items[1:], all=items, reverse=items[::-1],
                                moved=items[:1]+PAD)
                for name, ids in variants.items():
                    yield n, kind, change, name, initial, ids


def _observe(probe, script, case):
    n, kind, change, name, initial, ids = case
    if kind == "reoffer":
        # Accept and abandon on this same probe. No material or item is
        # injected between those two earlier contacts.
        bag, work = probe.start(Start(PAD[:-1], level=initial.level))
        for _ in range(2):
            _, bag, work = talk(probe, script, bag, work)
        require(probe.state(bag) == events._post(initial), "wrong re-offer history")
    else:
        bag, work = probe.start(initial)
    first, bag, work = probe.stage(script, bag, work)
    phases = [first]
    buttons = (32, 4, 1) if kind != "abandon" and n == 45 else (4, 1)
    for i, button in enumerate(buttons, 1):
        if i == change:
            bag = {k: (item, 1) for k, item in enumerate(ids, 5)}
        header = phases[-1]["header"]
        require(header and (header[1] == button or (header[1], button) == (12, 4)), "response mismatch")
        try:
            phase, bag, work = probe.stage(script, bag, work, header, button)
        except ValueError as error:
            if n != 45 or kind == "abandon" or i != 2 or not str(error).startswith(
                    "unsupported call " + events.SERVICE + " at "):
                raise
            require(probe.gold == 99 and not probe.writes and not probe.prices
                    and all(not p["ops"] for p in phases), "unexpected service effects")
            result = dict(selected=[_selected(p) for p in phases], headers=[p["header"][1:] for p in phases],
                          replies=list(buttons[:i]), stop=events.SERVICE, calls=probe.ops,
                          cleared=probe.removed, requested=probe.requested, inserted=probe.added)
            break
        phases.append(phase)
    else:
        require(phases[-1]["header"] is None, "unclosed offer")
        result = compact(dict(phases=phases, cancel=None))
    return [n, kind, change, name, list(ids), result]


def _batch(job):
    raw, scripts, cases = job
    probe = events.CollectionProbe(raw, symbols(raw))
    return [_observe(probe, scripts[events.PATHS[c[0]]], c) for c in cases]


def _measure(root):
    root = Path(root).resolve()
    events._scope(root)
    raw, scripts = sources(root, events.PATHS.values())
    cases = list(_cases())
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [(raw, scripts, cases[i:i+8]) for i in range(0, len(cases), 8)]
        return [entry for batch in pool.map(_batch, jobs) for entry in batch]


TRACE = "8432750bcf4ece12a58e4f8c67e61d75137433dc25f2641e398c67bc62fb69b5"


def _project(case, controls):
    n, kind, at, _, initial, ids = case
    abandon = kind == "abandon"
    template = deepcopy(controls["abandon" if abandon else "last"])
    if kind == "reoffer":
        template["post"][-1] = initial.field17
    acknowledgment = at == len(template["replies"])
    issued, *materials = events.ITEMS[n]
    if acknowledgment:
        # The confirmed state already exists. Only the supplied physical slots change.
        row = deepcopy(template)
        row["post"][0] = [list(s) for s in enumerate(ids, 5)]
        return row
    complete = set(materials) <= set(ids) and (n == 13 or issued in ids)
    if abandon:
        row = deepcopy(template)
        row["post"][0] = [list(s) for s in enumerate(ids, 5)]
        if complete or n == 13 and issued not in ids:
            row["selected"][1] = [0 if complete else 1, 1]
            row["changes"] = []
            row["post"][1:] = [[n], [], initial.level, initial.field17]
        return row
    if n == 45 and complete:
        cleared = [ids.index(item)+5 for item in events.ITEMS[n]]
        return dict(selected=[[1, 1], None], headers=[[32, 234], [12, 234]], replies=[32, 4],
                    stop=events.SERVICE, cleared=cleared, requested=[2765], inserted=[5],
                    calls=[["remove"] for _ in cleared] +
                    [["create"], ["insert"], ["take", 45], ["clear", 45], ["finish", 45]])
    if len(ids) == 15:
        row = deepcopy(controls["full"])
        row["post"][-1] = initial.field17
    else:
        row = deepcopy(template)
        row["inserted"] = [5+len(ids)]
        ids = (*ids, issued)
    row["post"][0] = [list(s) for s in enumerate(ids, 5)]
    return row


def _expand():
    records = events.load_report()["observations"]
    require(digest(offers._expand()) == offers.TRACE, "re-offer evidence")
    rows = []
    for case in _cases():
        n, kind, at, name, _, ids = case
        rows.append([n, kind, at, name, list(ids), _project(case, records[str(n)]["controls"])])
    return rows


def _verify(rows):
    require(digest(rows) == TRACE and serialize(rows) == serialize(_expand()), "different offer observations")
    counts = Counter()
    for n, kind, at, _, _, row in rows:
        if row["stop"] == events.SERVICE:
            require("post" not in row and n == 45 and kind != "abandon", "unexpected service boundary")
            counts["service"] += 1
        elif at == len(row["replies"]):
            counts["receipt"] += 1
        elif kind == "abandon":
            counts["cleared" if row["changes"] else "retained"] += 1
        else:
            counts["issued" if row["changes"] else "full"] += 1
    require(counts == dict(service=8, receipt=54, cleared=10, retained=8, issued=34, full=12),
            "unexpected offer branches")
    return dict(counts)


def _guard(case):
    from tools import stoneage_quest_request_collection_offer_guard as guard

    n, kind, change, name, start, ids = case
    buttons = (32, 4, 1) if n == 45 and kind != "abandon" else (4, 1)
    with guard.Trial(n, kind, (18, 19) if kind == "reoffer" else (19,)) as trial:
        opening = trial.store.load(guard.SLOT)
        page = trial.open()
        for button in buttons[:change-1]:
            page = trial.respond(page, n, button)
        saved = trial.store.load(guard.SLOT)
        receipt = change == len(buttons)
        require(receipt == (saved != opening), "incorrect offer write phase")
        if name == "same":
            for button in buttons[change-1:]:
                page = trial.respond(page, n, button)
            require(page is None and not trial.reopen(), "unchanged offer refused")
            return "accepted"
        # Copy only the live inventory. Flags, field 17 and the on-disk
        # checkpoint (including an already issued item) are left untouched.
        image = guard.disk._image(trial.profile, Start(ids, level=start.level), tuple(enumerate(ids, 5)), {})
        inv = trial.actor.session.player_state.inventory
        inv.clear()
        inv.update(guard.disk.seq._decode(trial.profile, image).session.player_state.inventory)
        try:
            trial.respond(page, n, buttons[change-1])
        except ValueError as exc:
            require(str(exc) == "stale collection actor" and trial.store.load(guard.SLOT) == saved
                    and trial.reopen() != receipt and guard.disk.encode(trial.actor) == saved,
                    "stale offer changed its checkpoint")
            return "receipt_preserved" if receipt else "rejected"
        raise ValueError("stale offer authorized")


def report(root=None, *, details=False):
    retry._scope()
    rows = _measure(root) if root is not None else _expand()
    observed = _verify(rows)
    guarded = Counter(map(_guard, _cases()))
    require(guarded == dict(accepted=14, rejected=64, receipt_preserved=48), "offer comparison scope")
    data = dict(schema="stoneage.quest.collection-offer-drift.r1", observations_sha256=TRACE,
                measured=observed, guarded=dict(guarded), cases=len(rows),
                limits=dict(player_write=False, service_return=False, native_protection=False,
                            acquired=False, first_free_test_double=True))
    if details:
        data["entries"] = rows
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    print(serialize(report(args.root, details=args.details)))
