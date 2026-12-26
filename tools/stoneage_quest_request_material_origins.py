"""Trace the 16 delivery materials supplied before seven single-pair requests.

Join numeric declarations, observed prefixes and stock records. A placement
is not a purchase, an item operand is not an award, and no stopped call
provides the input to another observation. No original files are needed.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_carried_stops as carried
from tools import stoneage_quest_request_carried_teams as teams
from tools import stoneage_quest_request_collection_sources as collection
from tools import stoneage_quest_request_minus_roster as offers
from tools import stoneage_quest_request_poru_handoffs as poru
from tools import stoneage_quest_request_supplied_handoffs as supplied
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize

SHARD7 = collection.index.SHARD.replace("02-R1", "07-R1")
PIN7 = "dbb958e77aed796faf86570c7523d3f0dc5748fd"
SHOP = "my/shop/ACCESSORY1.arg"
OWNER = ("my/shop/shopall.create", 2)
TEMPLATE = ("genout/npcgen.template", 8)
MATERIALS = {13: [2428, 2429, 2430], 35: [2607], 39: [2698], 40: [2706],
             45: [2760, 2761, 2762, 2763], 64: [18556, 18557, 18558, 18559], 65: [18551, 18552]}
FOCUS = frozenset(v for group in MATERIALS.values() for v in group)
REGION = teams.CASES[35][0]
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _inputs():
    # Only preloaded IDs also declared for delivery. Exclude filler and
    # the additional 2431, 2699 and 2764 issued at request time.
    counts = Counter()
    for mod in (supplied, poru):
        for name in mod.names():
            first, last = mod.route(name)[:2]
            n, = set(first.after.now) - set(first.before.now)
            require(sorted(first.before.ids) == MATERIALS[n] and first.after == last.before
                    and n in last.after.end, "changed supplied input")
            counts[n] += 1
    trials = carried._verify(_load(carried.NAME, carried.BLOB))["trials"]
    for n in (45, 64):
        trial = trials[str(n)]
        require(trial["start"][0] == [[5+i, item] for i, item in enumerate(MATERIALS[n])]
                and n in trial["boundary"]["before"][1], "changed service input")
        counts[n] += 1
    inputs = [r for r in teams.report()["entries"] if r["number"] == 35]
    require(all(r["before"][0] == [[5, 2607]] and r["ordinal"] == 0 for r in inputs),
            "regional delivery material")
    counts[35] = len(inputs)
    require(counts == {13: 6, 35: 7, 39: 1, 40: 1, 45: 1, 64: 1, 65: 1}, "different input scope")
    return {str(k): v for k, v in counts.items()}


def _catalogue(blocks):
    grants, missing, deposits = {}, [], {}
    issued = {13: [2431], 39: [2699], 45: [2764]}
    for b in blocks:
        n, path, ordinal = b["event_number"], b["script_path"], b["script_block_ordinal"]
        refs = b["item_numeric_refs"]
        if b["raw_type"] == "ACCEPT" and n in MATERIALS:
            require(n not in deposits and refs["DelItem"] == MATERIALS[n] + issued.get(n, []),
                    "mismatched delivery declaration")
            deposits[n] = [path, ordinal]
        for op in ("GetItem", "GetRandItem"):
            if op in b["has_noninteger_operation_arguments"]:
                missing.append([path, ordinal, op])
            for item in refs.get(op, []):
                if item in FOCUS:
                    require(op == "GetItem" and type(item) is int and b["source_operations"][op] == 1,
                            "uncertain numeric grant")
                    grants.setdefault(item, []).append([path, ordinal, b["raw_type"], n, b[SECTION]])
    require(len(blocks) == 1349 and deposits.keys() == MATERIALS.keys()
            and missing == [["quiz/equiz_03", 0, "GetRandItem"]], "catalogue scope changed")
    require(FOCUS - grants.keys() == set(collection.MISSING)
            and {k: len(v) for k, v in grants.items()} ==
            {2607: 2, 2698: 1, 2706: 1, 18551: 1, 18552: 1, 18556: 2, 18557: 2, 18558: 2, 18559: 2},
            "different grant sources")
    return deposits, grants, missing


def _definitions():
    result = {}
    for name, pin in ((collection.index.SHARD, collection.index.PINS[collection.index.SHARD]),
                      (SHARD7, PIN7)):
        doc = _load(name, pin)
        require(doc["source_itemset_rows_sha256_provenance"] == collection.ITEM_TABLES["itemset.txt"][1]
                and doc["source_itemset0710_rows_sha256_provenance"] == collection.ITEM_TABLES["itemset0710.txt"][1]
                and doc["column_labels"][:3] == ["item_id", "source_a_complete_row_sha256_if_present",
                                                  "source_b_complete_row_sha256"], "different item index")
        for item, first, second, *_ in doc["rows"]:
            if item in FOCUS:
                require(item not in result and first == second and len(first) == 64, "item identity")
                result[item] = first
    require(result.keys() == FOCUS, "missing material definition")
    return result


def _shop(doc, npc):
    args = doc["ordered_argument_tokens"]
    counts = [(path, i+1, item, kind) for path, arg in args.items()
              for i, item, kind in collection.stock.occurrences(arg["tokens"])]
    hits = [r for r in counts if r[2] in FOCUS]
    require(doc["source_archive_sha256"] == CARRIER and len(args) == 224 and len(counts) == 2385
            and hits == [(SHOP, i, item, "literal") for i, item in enumerate(MATERIALS[64], 29)]
            and all(not set(marked) & FOCUS for marked in doc["item_table_hash_marked_ids"]),
            "unverified stock, range or item status")
    links = [r for r in doc["creations"] if r["argument_path"] == SHOP]
    require(len(links) == 1 and len(doc["creations"]) == 191, "ambiguous stock placement")
    ref = links[0]
    files = {r[0]: r[2] for r in npc["source_files"]}
    row = indexed(npc["create_rows"])[OWNER]
    template = indexed(npc["template_rows"])[TEMPLATE]
    require(ref["create_path"] == OWNER[0] and files[OWNER[0]] == ref["create_full_sha256"]
            and row[4] == ref["source_block_sha256"] and row[5] == ref["source_floorid_raw"] == 2000
            and ref["source_location_fields"] == {"borncenter": "65,67"}
            and row[13] == [list(TEMPLATE)] and template[2] == doc["source_template"][2]
            and template[3:5] == [row[11], "ItemShop"]
            and row[15] == [[SHOP, "EXACT_SAME_NPC_SUBTREE_PATH", files[SHOP]]]
            and files[SHOP] == args[SHOP]["source_sha256"] == ref["argument_sha256"],
            "stock binding or placement changed")
    return dict(stock_blob=collection.STOCK, argument=SHOP, create=list(OWNER), template=list(TEMPLATE),
                floor=row[5], center=[65, 67], lists=len(args), occurrences=len(counts),
                literal_positions=[[p, item] for _, p, item, _ in hits])


def _offers(grants, rows):
    checks = [r for r in rows if r["script"] == REGION and r["ordinal"] in (2, 6)]
    require(len(checks) == 2, "missing regional offer")
    outcome = []
    for r, pos, ids in zip(sorted(checks, key=lambda x: x["ordinal"]), (2, 6), ([223, 224], [291, 294]),
                           strict=True):
        flags = [[35], []] if pos == 2 else [[], [35]]
        require([REGION, pos, "ACCEPT", -1, r["section"]] in grants[2607]
                and r["ordinal"] == pos and _same(r["selected"], [pos, 1])
                and r["input"] == [[], *flags, 1, 20] and r["roster"] == [[x, 0, 25] for x in ids]
                and r["short"]["selected"] == [pos+1, 1] and r["status"] == "selected"
                and r["header"] == [0, 12, 235] and "post" not in r, "unverified 2607 source")
        outcome.append(dict(ordinal=pos, input=r["input"], roster=r["roster"], shortened=pos+1))
    return outcome


def _warp(grants, item, path, ordinal, start, boundary, handoff):
    slot = 5 + len(start[0])
    require([r[:4] for r in grants[item]] == [[path, ordinal, "ACCEPT", -1]]
            and _same(boundary["selected"], [[ordinal, 1]] * 2)
            and boundary["stop"] == poru.source.SERVICE and "post" not in boundary
            and boundary["calls"] == [["create"], ["insert"]] and not boundary["cleared"]
            and boundary["requested"] == [item] and boundary["inserted"] == [slot],
            "changed warp prefix or invented return")
    # This compares slot order before the unsupported call only. There is
    # no prediction of inventory, flags or location after the call.
    prefix = start[0] + [[slot, item]]
    return dict(item=item, input=start, inserted_at=slot, supplied_slots=handoff,
                same_slot_prefix=_same(prefix, handoff), stop=boundary["stop"])


def _warps(grants):
    result = []
    for n, mod, place in ((39, supplied.ruri, 3), (40, supplied.sink, 1)):
        obs = mod.load_report()["observations"]
        start = obs["route"][0]["post"]
        require(_same(start, _post(mod.STATES[1])), "warp request input")
        hand = supplied.route(f"supplied-{n}")[1]
        result.append(_warp(grants, MATERIALS[n][0], mod.PATHS[place], 1, start, obs["boundary"],
                            list(map(list, hand.slots))))
    doc = poru.source.load_report()
    inputs = doc["service_inputs"]
    trials = doc["observations"]["65"]["service_stops"]
    poru._boundaries(inputs, trials)
    hand = poru.route(poru.NAME)[1]
    for i, name in enumerate(("first", "second")):
        result.append(_warp(grants, MATERIALS[65][i], poru.source.AUX, 3-i, inputs[name],
                            trials[name], list(map(list, hand.slots))))
    require([r["same_slot_prefix"] for r in result] == [False, True, False, True],
            "different prefix comparison")
    return result


@cache
def _verified():
    counts = _inputs()
    definitions = _definitions()
    deposits, grants, missing = _catalogue(frozen_catalogue()["source_event_blocks"])
    stock = _shop(_load(collection.stock.REPORT.name, collection.STOCK), read(collection.NPC))
    windows = _offers(grants, _load(offers.NAME, offers.BLOB)["entries"])
    stops = _warps(grants)
    stock_ids = {n for _, n in stock["literal_positions"]}
    entries = [dict(number=n, input_profiles=counts[str(n)], accept=deposits[n],
                    materials=[dict(item=i, definition=definitions[i], declared_grants=grants.get(i, []),
                                    listed=i in stock_ids) for i in ids])
               for n, ids in MATERIALS.items()]
    return serialize(dict(schema="stoneage.quest.request-material-origins.r1", carrier=CARRIER,
                          events=len(entries), items=len(FOCUS), grant_sites=sum(map(len, grants.values())),
                          no_numeric_grant=sorted(FOCUS - grants.keys()), unresolved=missing,
                          stock=stock, warp_prefixes=stops, offers=windows, entries=entries,
                          limits=dict(purchased=False, travel=False, drop_verified=False,
                                      warp_return=False, supplied_by_observed_route=False,
                                      player_write=False, exhaustive=False)))


def report():
    return json.loads(_verified())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    if not parser.parse_args().details:
        del data["entries"]
    print(serialize(data))
