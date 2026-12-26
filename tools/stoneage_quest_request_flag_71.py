"""Trace the preloaded 71 control to the first unreturned service.

Script order is a test sequence. The supplied active flag, the eight items
and the order are not evidence of travel or a reachable starting character.
"""
import argparse
from collections import Counter
from functools import cache
from pathlib import Path
import re

from tools import stoneage_quest_request_debit_exceptions as exceptions
from tools import stoneage_quest_request_material_origins as origins
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_unpaired as prior
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-FLAG-71-20261226.json"
BLOB = "a34db8f87f32fc0ce44f81d1bf264012f4e1cd59"
A, B, C = (prior.K+str(n) for n in (11, 12, 14))
ORDER = (A, B, A, A, B, C)
SEED = Start(tuple(range(19633, 19641)), (71,), (4, 69, 70))
READY = (19637, 19638, 19639, 19640, 19645)
FLAGS = (71, 122, 123)


def input_sources():
    """Material definitions and stock positions are not earned inventory."""
    table = origins.collection
    key = set(SEED.ids) | {19645, 1292}
    items = _load(origins.SHARD7, origins.PIN7)
    definitions = {item:first for item, first, second, *_ in items["rows"]
                   if item in key and first == second and first and len(first) == 64}
    require(set(definitions) == key-{1292} and items["source_itemset_rows_sha256_provenance"] ==
            table.ITEM_TABLES["itemset.txt"][1] and items["source_itemset0710_rows_sha256_provenance"]
            == table.ITEM_TABLES["itemset0710.txt"][1], "unverified seed definitions")
    grants = []
    unresolved = []
    for i, b in enumerate(frozen_catalogue()["source_event_blocks"]):
        for operation in ("GetItem", "GetRandItem"):
            if operation in b["has_noninteger_operation_arguments"]:
                unresolved.append((b["script_path"], b["script_block_ordinal"], operation))
            grants.extend([i, operation, item] for item in b["item_numeric_refs"].get(operation, ())
                          if item in key)
    require(grants == [[807, "GetItem", 1292], [809, "GetItem", 19645]]
            and unresolved == [("quiz/equiz_03", 0, "GetRandItem")], "changed numeric award scope")
    stock = _load(table.stock.REPORT.name, table.STOCK)
    args = stock["ordered_argument_tokens"]
    positions = [[path, i+1, item, kind] for path, arg in args.items()
                 for i, item, kind in table.stock.occurrences(arg["tokens"])]
    matched = [p for p in positions if p[2] in key]
    linked = {r["argument_path"] for r in stock["creations"]}
    require(stock["source_archive_sha256"] == CARRIER and len(positions) == 2385 and len(args) == 224
            and len(stock["creations"]) == 191 and not any(p[0] in linked for p in matched)
            and sorted(matched) == [["genout/ser_26_8", 3, 1292, "literal"],
                                   ["my/shop/ACCESSORY1.arg.bak", 1, 1292, "literal"]],
            "changed stock references or placement")
    return dict(index=origins.PIN7, stock=table.STOCK, defined_here=sorted(definitions),
                numeric_grants=grants, unresolved_awards=unresolved, unlinked=matched, preloaded=list(SEED.ids))


def _inventory(root, cat):
    # This also checks the one previously recorded malformed flag token and
    # the three assignments with multiple targets against the raw sources.
    prior._catalogue(cat, root)
    offsets = {(b["script_path"], b["script_block_ordinal"]):i
               for i, b in enumerate(cat["source_event_blocks"])}
    hits = []
    for source in cat["source_scripts"]:
        name = source["path"]
        raw = prior.checked(root, "data/npc/"+name, (source["original_size"], source["original_sha256"]))
        ordinal = -1
        for line in raw.splitlines():
            if line.startswith(b"EVENT:"):
                ordinal += 1
                for group, expr in enumerate(line[6:].split(b","), 1):
                    for term in expr.split(b"&"):
                        match = re.fullmatch(rb"(ENDEV|NOWEV)(=|!=)(71|122|123)", term)
                        if match:
                            hits.append([offsets[name, ordinal], group, match[1].decode()+match[2].decode(),
                                         int(match[3])])
            if line.startswith(b"EndSetFlg:"):
                for value in map(int, line[10:].split(b",")):
                    if value in FLAGS:
                        hits.append([offsets[name, ordinal], 0, "finish", value])
    return hits


def _service(probe, script, bag, work):
    initial = probe.state(bag)
    scans, reads = [], []
    for header, reply in ((None, None), (service.OFFER, 8), (service.OFFER, 4), (service.FINAL, 1)):
        step, post, carry, trace = service._stage(probe, script, bag, work, header, reply)
        scans.append(step)
        reads.append(trace)
        if reply == 1:
            require(step[4] == service.RANDOM and post is carry is None, "unexpected service result")
        elif reply == 8:
            require(step[3] is None and probe.state(post) == initial, "changed decline")
        else:
            require(step[3] == (service.OFFER if reply is None else service.FINAL)
                    and probe.state(post) == initial, "unexpected service dialog")
            bag, work = post, carry
    return dict(before=initial, scans=scans, reads_sha256=digest(reads))


def _measure(root):
    root = Path(root).resolve()
    hits = _inventory(root, frozen_catalogue())
    raw, scripts = sources(root, ORDER)
    probe = service.pets._ReadOnlyProbe(raw, symbols(raw))
    probe.roster = ()
    probe.allowed_flags = frozenset((4, 69, 70, 71, 72, 122, 123))
    routes = {}
    for tag in ("normal", "factory", "insert"):
        bag, work = probe.start(SEED)
        rows = []
        for i, site in enumerate(ORDER):
            fault = tag if i == 2 and tag != "normal" else None
            t, bag, work = talk(probe, scripts[site], bag, work, fault=fault, decline=i in (0, 2, 5))
            rows.append(compact(t))
        routes[tag] = dict(rows=rows, boundary=_service(probe, scripts[C], bag, work))
    independent = []
    for flags in ((), (122,), (123,), (122, 123)):
        control = Start(READY, SEED.now, SEED.end+flags)
        trace, _, _ = talk(probe, scripts[A], *probe.start(control), option=8)
        independent.append([_post(control), compact(trace)])
    return hits, routes, independent


def _check_owners(hits):
    blocks = frozen_catalogue()["source_event_blocks"]
    require(len(blocks) == 1349 and not any(b["event_number"] in FLAGS for b in blocks)
            and digest(hits) == "fb03ce0fb278f69f769d6e3c3aea73888a0ac293790c2e912b601658fd860e2b",
            "flag positions changed")
    refs = [(blocks[i]["script_path"], blocks[i]["script_block_ordinal"], group, op, flag)
            for i, group, op, flag in hits]
    require([r for r in refs if r[3] == "finish" or r[4] != 71] == [
        (A, 0, 1, "ENDEV=", 123), (A, 1, 0, "finish", 122), (A, 1, 0, "finish", 123),
        (C, 3, 0, "finish", 71)], "changed setter or reader")
    for op, expected, sections in (("NOWEV=", 26, 19), ("ENDEV=", 28, 16)):
        reads = [(p, i) for p, i, _, k, flag in refs if flag == 71 and op == k]
        require(len(reads) == expected and len(set(reads)) == sections, "71 condition coverage")
    return [blocks[i][service.SECTION] for i in (806, 807, 818)]


def _idle(ordinal, post, cancel=False):
    return dict(selected=[[ordinal, 1], None], headers=[[12, 235] if cancel else [4, 231]],
                replies=[8 if cancel else 4], decline=False, stop="return", changes=[],
                cleared=[], requested=[], inserted=[], post=post)


def _contrast(controls):
    expected = []
    for flags in ((), (122,), (123,), (122, 123)):
        post = _post(Start(READY, SEED.now, SEED.end+flags))
        expected.append([post, _idle(0, post) if 123 in flags else _idle(1, post, True)])
    require(serialize(controls) == serialize(expected), "wrong 122/123 condition control")


@cache
def _references():
    request = prior.load_report()["observations"]["requests"]["72"]
    _, service_rows = service.collect()
    control, = [r for r in service_rows if r["script"] == C and r["ordinal"] == 3 and r["group"] == 1]
    require(control["stop"] == service.RANDOM and control["before"] == request["post"]
            and control["debit"] == "not_entered" and control["section"] ==
            frozen_catalogue()["source_event_blocks"][818][service.SECTION], "wrong independent stop")
    cases = {k:v for p, k, v in exceptions.collect()["trials"] if p == A}
    return request, control, cases


def _verify_route(tag, route):
    request, control, cases = _references()
    # No repacking after 19645 is inserted. Four original units remain in
    # physical 9..12, not at 6..9 as in a consecutively filled fixture.
    slots = [[5, 19645], *[[9+i, 19637+i] for i in range(4)]]
    mid = [slots, [71], [4, 69, 70], 1, 20]
    create = dict(selected=[[3, 1], None, None, [3, 1], [3, 1]],
                  headers=[[32, 235], [32, 235], [12, 235], [1, 430]], replies=[32, 32, 4, 1],
                  decline=True, stop="return", changes=[[4, [["remove"]]*4+[["create"], ["insert"]]]],
                  cleared=[5, 6, 7, 8], requested=[19645], inserted=[5], post=mid)
    old = cases[tag]
    # Join on item identity, not on the old packed slot numbers.
    actual = {item:pos for pos, item in slots}
    clear = [actual[READY[k-5]] for k in old["cleared"]]
    require(clear == [9, 10, 11, 12, 5], "missing ingredient")
    done = old["post"]
    deliver = dict(selected=old["selected"], headers=[[12, 235], [1, 430]], replies=[4, 1],
                   decline=True, stop="return", changes=[[2, old["ops"]]], cleared=clear,
                   requested=old["requested"], inserted=old["inserted"], post=done)
    last = [done[0], [71, 72], *done[2:]]
    expected = [create, _idle(1, mid), deliver, old["again"], _idle(0 if tag == "normal" else 2, done),
                dict(request, post=last)]
    edge = dict(before=last, scans=control["scans"], reads_sha256=control["reads_sha256"])
    require(serialize(route) == serialize(dict(rows=expected, boundary=edge)), "misbound 71 sequence: "+tag)


def _package(hits, routes, independent):
    owners = _check_owners(hits)
    _contrast(independent)
    require(set(routes) == {"normal", "factory", "insert"}, "missing failure branch")
    for tag, route in routes.items():
        _verify_route(tag, route)
    return dict(schema="stoneage.quest.request-flag-71.r1", carrier=CARRIER,
                sources=[prior.BLOB, exceptions.BLOB, service.BLOB], flag_positions=hits,
                owner_sections=owners, before=_post(SEED), order=list(ORDER), routes=routes,
                independent=independent, limits=dict(reachable_start=False, player_write=False,
                travel_verified=False, service_return=False, gameplay_enabled=False))


def collect(root=None):
    if root is None:
        doc = _load(NAME, BLOB)
        result = _package(doc["flag_positions"], doc["routes"], doc["independent"])
        require(serialize(doc) == serialize(result), "altered receipt")
    else:
        result = _package(*_measure(root))
    require(git_blob((serialize(result)+"\n").encode()) == BLOB, "unexpected flag receipt")
    return result


def _state(image):
    slots, now, end, level, field = image
    return Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)


def _step(site, before, row):
    post = row["post"]
    # A failed creation may request an item but never credit a slot.
    grants = tuple(zip(row["inserted"], row["requested"]))
    return Step(site, _state(before), _state(post), tuple(map(tuple, before[0])), tuple(map(tuple, post[0])),
                tuple(row["cleared"]), grants, tuple(map(tuple, row["headers"])), tuple(row["replies"]),
                row["changes"][0][0]-1 if row["changes"] else -1)


@cache
def _plans():
    doc = collect()
    rows = doc["routes"]["normal"]["rows"]
    sites = (809, 813, 807, 806, 812, 819)
    blocks = frozen_catalogue()["source_event_blocks"]
    before, steps = doc["before"], []
    for site, script, row in zip(sites, ORDER, rows, strict=True):
        block = blocks[site]
        require((block["script_path"], block["script_block_ordinal"]) == (script, row["selected"][0][0]),
                "wrong contact owner")
        steps.append(_step(site, before, row))
        before = row["post"]
    require(before == doc["routes"]["normal"]["boundary"]["before"], "not at the service entrance")
    # Faulted observations beyond the first failure have no accepted prefix.
    failures = []
    for tag in ("factory", "insert"):
        other = doc["routes"][tag]["rows"]
        require(other[:2] == rows[:2] and not other[2]["inserted"], "wrong failure prefix")
        failures.append(("preloaded-71", 2, tag, 1, _step(sites[2], rows[1]["post"], other[2])))
    return tuple(steps), tuple(failures)


def names():
    return ("preloaded-71",)


def route(name):
    require(type(name) is str and name in names(), "unknown 71 profile")
    return _plans()[0]


def failed():
    return _plans()[1]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    data = collect(args.root)
    rows = data["routes"]
    inputs = input_sources()
    print(serialize(dict(data, materials=inputs) if args.details else dict(source=BLOB,
          preloaded=inputs["preloaded"], flag_positions=len(data["flag_positions"]),
          controls=len(data["independent"]), replies={tag:sum(len(r["replies"]) for r in trial["rows"])
          for tag, trial in rows.items()}, stops=dict(Counter(r["boundary"]["scans"][-1][4]
          for r in rows.values())), limits=data["limits"])))
