"""The other 24 positive request IDs after event 1.

Three isolated confirmations retain the reward. Field 30 is swept as a
separate input contrast, never inferred from a hometown or saved actor.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_first_continuation as prior
from tools.stoneage_quest_exchange_audit import NPC, bindings, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import compact, digest, talk
from tools.stoneage_quest_request_relay import serialize

SCOPE = "19f8952e19e31a2285e8c31b9692eb4b0b6eda012f9c5c9f3e9f1b847bd21075"
OPEN = "0466e9f44c3d191efaf6eacc8c71accffaff2d5b34bef14767a1477ec0d66306"
FIELD = "97677ab285d0fe1af9b5a7dbbde211d01843d38d4d9efbe11dcd3bd2b77dc221"
CONFIRMED = "09c66b18f6adc2d9f99602919bdcb2616c55525becc9334d90ad5bc60826faee"
PLACEMENTS = "c7e0ca0880d666259cd1a29976ceac1905313837368590df82f4fcf87dd4a8ee"
OFFERS = {4: "jaruga/event/event04_1", 6: branch.PATHS[61], 17: branch.PATHS[174]}
TWO = {i: branch.PATHS[i] for i in (21, 22)}
ORDINAL = {4: 1, 6: 2, 17: 1}


def _scope(root):
    catalogue = frozen_catalogue()
    all_paths = defaultdict(list)
    for block in catalogue["source_event_blocks"]:
        if block["raw_type"] == "REQUEST" and block["event_number"] > 0:
            all_paths[block["script_path"]].append([block["event_number"], block["script_block_ordinal"]])
    require(digest(all_paths) == SCOPE and len(all_paths) == 49, "positive request set")
    old = dict(prior._groups(prior.sites.site_report()))
    paired = {n for ids in old.values() for n in ids}
    require(all(sorted(n for n, i in all_paths[p]) == ns for p, ns in old.items()), "overlapping paths")
    extra = {p: sorted(all_paths[p]) for p in sorted(all_paths.keys() - old.keys())}
    numbers = {n for ns in extra.values() for n, _ in ns}
    require(len(extra) == len(numbers) == 24 and len(numbers | paired) == 52
            and sum(map(len, extra.values())) == 30 and all(extra[p] == [[2, 2]] for p in TWO.values())
            and all(extra[p] == [[n, ORDINAL[n]]] for n, p in OFFERS.items()), "request partition")
    npc = read(NPC)
    locations = bindings(catalogue, npc)[0]
    stations = {p: [asdict(s) for s in locations[p]] for p in (*TWO.values(), *OFFERS.values())}
    require(digest(stations) == PLACEMENTS, "station identity")
    if root is not None:
        pins = {p: (sz, sha) for p, sz, sha, *_ in npc["source_files"]}
        for group in stations.values():
            site, = group
            path = site["key"][0]
            require(pins[path][1] == site["file_sha"], "source identity")
            checked(root, "data/npc/" + path, pins[path])
    return extra, numbers | paired, stations


def _expected(extra):
    rows = []
    for path, ns in extra.items():
        n = ns[0][0]
        if path in TWO.values():
            continue
        if n in OFFERS:
            rows.append([ns, [ORDINAL[n], 1], [0, 12, 234], "return"])
        elif n in (46, 173):
            rows.append([ns, [4 if n == 46 else 5, 1], [0, 4, 231], "return"])
        else:
            rows.append([ns, [-1, -1], None, "_rand"])
    fields = []
    for value in branch.FIELD30:
        for k, bits in ((21, (2, 4)), (22, (1, 8))):
            hit = next((i for i, mask in enumerate(bits, 1) if value & mask), None)
            selection = [[2, hit], [0, 12, 234], "return"] if hit else [[-1, -1], None, "_rand"]
            fields.append([value, k, *selection, True])
    confirms = {}
    for n, ordinal in ORDINAL.items():
        item = n == 17
        selected = [ordinal, 1]
        changes = ([["create"], ["insert"]] if item else []) + [["take", n]]
        slots = [[5, 2427]] + ([[6, 2505]] if item else [])
        confirms[str(n)] = dict(selected=[selected, selected, None], headers=[[12, 234], [1, 231]],
            replies=[4, 1], decline=True, stop="return", changes=[[1, changes]], cleared=[],
            requested=[2505] if item else [], inserted=[6] if item else [], post=[slots, [n], [1], 1, 20])
    require([digest(v) for v in (rows, fields, confirms)] == [OPEN, FIELD, CONFIRMED],
            "different alternative observations")
    return rows, fields, confirms


def _measure(root, extra, numbers):
    actor, scripts, bag, work = prior._finish(root, extra, prior.first.load_report(), branch.BranchProbe,
                                             numbers | {55, 56, 57, 123, 160, 165, 177, 180})
    def opening(path, initial, value=None):
        actor.start(prior.first.STATES[-1])
        actor.field30 = value
        phase, post, _ = actor.stage(scripts[path], dict(bag), deepcopy(initial))
        require(post == bag and phase["state"] == prior.POST and not phase["ops"]
                and not any(phase[k] for k in ("requested", "cleared", "inserted"))
                and (30 in actor.fields) == (value is not None), "unexpected opening effect or field")
        return [_selected(phase), phase["header"], phase["stop"]]

    batches = []
    for initial in (work, {}):
        rows = [[ns, *opening(p, initial)] for p, ns in extra.items() if p not in TWO.values()]
        fields = [[v, k, *opening(p, initial, v), 30 in actor.fields]
                  for v in branch.FIELD30 for k, p in TWO.items()]
        confirms = {}
        for n, path in OFFERS.items():
            actor.start(prior.first.STATES[-1])
            actor.field30 = None
            trace, _, _ = talk(actor, scripts[path], dict(bag), deepcopy(initial), decline=True)
            confirms[str(n)] = compact(trace)
        batches.append((rows, fields, confirms))
    return batches


def _check(expected, batches):
    require(serialize(batches) == serialize([expected, expected]), "alternative history changed")
    rows, fields, confirms = batches[0]
    selected = [n for ns, choice, header, _ in rows for n, ordinal in ns if choice[0] == ordinal]
    require(sorted(selected) == sorted(OFFERS), "wrong selected section")
    return dict(readings=rows, field30=fields, confirmations=confirms,
                field30_hits=sum(r[3] is not None for r in fields))


def report(root=None):
    root = Path(root).resolve() if root is not None else None
    extra, numbers, stations = _scope(root)
    expected = _expected(extra)
    batches = _measure(root, extra, numbers) if root is not None else [expected, expected]
    result = _check(expected, batches)
    access = prior.report()
    require(access["post"] == prior.POST and access["pairs"] == 28 and access["distinct_scripts"] == 25,
            "unmatched prior history")
    first = access["classes"]["request"]
    return dict(schema="stoneage.quest.request-first-alternatives.r1", carrier_sha256=prior.first.CARRIER,
                scope_sha256=SCOPE, pins=[prior.OPEN_HASH, OPEN, FIELD, CONFIRMED, PLACEMENTS],
                positive_numbers=len(numbers), positive_sections=58, scripts=49,
                selected_without_field30=sorted(first + list(OFFERS)), conditional_number=2,
                floors={str(k): stations[p][0]["floor"] for k, p in (TWO | OFFERS).items()},
                **result, limits=dict(player_write=False, movement=False, native_save=False,
                    natural_field30=False, field30_persisted=False, live_actor=False, delivery=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(report(parser.parse_args().root)))
