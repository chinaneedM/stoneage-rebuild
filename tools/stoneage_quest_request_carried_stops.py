"""Carry five inputs across four events to their first unsupported service.

Pet and warp calls never execute. A final call prefix has no post-state.
"""
import argparse
from dataclasses import replace
from functools import cache
from pathlib import Path

from tools import stoneage_quest_request_collections as stones
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_service_decisions as service
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CARRIED-STOPS-20261226.json"
BLOB = "0b6878c917c57955e8c7696827d6e1f2b634f394"


def _inputs():
    for used in (0, 14):
        yield f"44-{used}", 44, quiz._Probe, Start((2479,)*used), quiz.ASK, quiz.GIVE
    for n in (63, 64):
        start = replace(poru.INITIAL[n], ids=poru.MATERIALS.get(n, ()))
        yield str(n), n, poru.PoruProbe, start, poru.ASK[n], poru.GIVE[n]
    path = stones.PATHS[45]
    yield "45", 45, stones.CollectionProbe, Start(stones.ITEMS[45][1:], level=60), path, path


def _prefix(probe, script, bag, work, target):
    before = probe.state(bag)
    opening, bag, work = probe.stage(script, bag, work)
    require(opening["header"] == service.OFFER and not opening["ops"], "wrong handoff offer")
    # Independent refusal from the same offer. Keep only its checked outcome.
    cancel, copy, _ = probe.stage(script, bag, work, opening["header"], 8)
    require(cancel["header"] is None and cancel["state"] == before and not cancel["ops"]
            and copy == bag, "changed decline")
    page = opening["header"]
    replies, headers, selected = [], [page], [_selected(opening)]
    for _ in range(6):
        reply = 4 if page == service.OFFER else page[1]
        replies.append(reply)
        try:
            row, bag, work = probe.stage(script, bag, work, page, reply)
        except ValueError as exc:
            if page != service.FINAL or not str(exc).startswith("unsupported call " + target + " at "):
                raise
            require(probe.gold == 99 and not probe.writes and not probe.prices, "unverified balance")
            return dict(before=before, declined=True, selected=selected, headers=headers, replies=replies,
                        stop=target, calls=probe.ops, requested=probe.requested, inserted=probe.added,
                        cleared=probe.removed)
        page = row["header"]
        require(page in ([0, 32, 430], service.FINAL) and not row["ops"] and row["state"] == before,
                "unknown page or changed service state")
        selected.append(_selected(row))
        headers.append(page)
    raise ValueError("no verified service stop")


def _receipt(trials):
    return dict(schema="stoneage.quest.request-carried-stops.r1", carrier=CARRIER,
                prior=[quiz.BLOB, poru.BLOB, stones.BLOB], trials=trials,
                limits=dict(service_return=False, materials_earned=False, final_inventory=False,
                            movement=False, player_write=False, native_rollback=False))


def _measure(root):
    paths = {path for *_, ask, give in _inputs() for path in (ask, give)}
    raw, scripts = sources(Path(root), paths)
    bound = symbols(raw)
    trials = {}
    for name, n, kind, start, ask, give in _inputs():
        probe = kind(raw, bound)
        row, bag, work = talk(probe, scripts[ask], *probe.start(start), decline=True)
        contacts = [compact(row)]
        if n == 63:
            active, bag, work = talk(probe, scripts[ask], bag, work)
            contacts.append(compact(active))
        if n == 64:
            active, bag, work = poru._opening(probe, scripts[ask], bag, work)
            contacts.append(active)
        end = _prefix(probe, scripts[give], bag, work, stones.SERVICE if n == 45 else service.PET)
        trials[name] = dict(start=_post(start), contacts=contacts, boundary=end)
    return _receipt(trials)


@cache
def _expected():
    trials = {}
    known = quiz.load_report()["observations"]["trials"]
    prior = poru.load_report()["observations"]
    for name, n, _, start, _, _ in _inputs():
        warp = n == 45
        if n == 44:
            contacts = [known[str(len(start.ids))][0]]
        elif n in (63, 64):
            keys = ("request", "active") if n == 63 else ("preloaded", "ready")
            contacts = [prior[str(n)][key] for key in keys]
        else:
            # The original empty-bag pickup put 2764 in slot 5. Preloading
            # the four materials moves that newly issued stone to slot 9.
            pickup = stones.load_report()["observations"]["45"]["request"]
            loaded = replace(start, ids=start.ids+(2764,), now=(45,))
            contacts = [dict(pickup, inserted=[9], post=_post(loaded))]
        pages = 3 if n == 63 else 0
        transfers = [["remove"]]*5 + [["create"], ["insert"], ["clear", 45], ["finish", 45]]
        section = {44: 4, 45: 0, 63: 1, 64: 0}[n]
        boundary = dict(before=contacts[-1]["post"], declined=True,
                        selected=[[section, 1]]*(2+pages),
                        headers=[service.OFFER]+[[0, 32, 430]]*pages+[service.FINAL],
                        replies=[4]+[32]*pages+[1], stop=stones.SERVICE if warp else service.PET,
                        calls=transfers if warp else [], requested=[2765] if warp else [],
                        inserted=[5] if warp else [], cleared=[9, 5, 6, 7, 8] if warp else [])
        trials[name] = dict(start=_post(start), contacts=contacts, boundary=boundary)
    return _receipt(trials)


def _verify(doc):
    require(_same(doc, _expected()), "changed carried service input, callback or boundary")
    require(git_blob((serialize(doc)+"\n").encode()) == BLOB, "unverified service trial")
    return doc


def summary():
    doc = _verify(_load(NAME, BLOB))
    trials = doc["trials"]
    return dict(schema="stoneage.quest.request-carried-stops-review.r1", source=BLOB,
                profiles=len(trials), contacts=sum(len(t["contacts"])+1 for t in trials.values()),
                stops={k: row["boundary"]["stop"] for k, row in trials.items()},
                confirmed_service_returns=0, limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(_verify(_measure(args.root)) if args.root else summary()))
