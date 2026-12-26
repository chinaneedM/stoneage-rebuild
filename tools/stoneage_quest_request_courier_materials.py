"""Second-stage source rows with a matching single atom and raw value.

This is a controlled comparison of table fields. It does not evaluate pet
adjustments, learned skills, input quantities, selection, stock availability,
travel or purchases. ItemList references are source candidates only.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_courier_issue as issue
from tools import stoneage_quest_request_courier_receipt as receipt
from tools.stoneage_encount_chain_probe import clean_rows, setup_values
from tools.stoneage_preserved_item_shop_r44 import EXPECTED, parse_items
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

WORLD = "STONEAGE-STAGE-A-WORLD30-COOKING-SOURCE-R1.json"
STOCK = "STONEAGE-ITEM-EQUIPMENT-SHOP-MODULE-01-224-SOURCE-ITEMLISTS-191-CREATE-REFERENCES-R1.json"
LATER = "STONEAGE-QUEST-COURIER-LATER-ACQUISITION-CI-20261225.json"
ACQUISITION = "STONEAGE-QUEST-COURIER-ACQUISITION-CI-20261225.json"
PINS = {WORLD: "243ab3a6eb565cc7a37c474fc7005f0fcdec5d84", STOCK: "3bde3b7df43725f28cdac355823667a0ba87e9b1",
        LATER: "2744edd8b97cec1f6e567f7ee45f12cf3b3ec415", ACQUISITION: "658e06da6d7251732699c11cfd413697060af047"}
INPUT = "63db479168501601f4e720401a59f3f8af0336835154a31fac5c32d9e61884bf"
OBS = "b3e19407ea9fbbbe230021a7915c4a5a7e91839f91ef081e2eff99e68fc356a9"

# Atom indices are zero-based in the active dictionary, in physical slot
# order after omitting unnamed slots. Never substitute a same-name SKU.
TARGETS = {4212: [3, 10, [62, 34, 29]], 4224: [3, 10, [62, 34, 58]],
           12874: [20, 69, [52, 79, 71]], 12879: [20, 69, [52, 79, 69]]}
# Atom, same-mode singles, singles in lists, IDs with equal raw value.
SINGLES = [[29, 12, 8, [2452, 12020]], [34, 20, 15, [11800]], [52, 208, 5, [2346]],
           [58, 12, 8, [2454, 12040]], [62, 15, 10, [2569, 2570, 2571, 11810]],
           [69, 4, 4, [12172]], [71, 4, 4, [12156]], [79, 4, 4, [12212]]]
OUTPUTS = [[4212, 36, [4212]], [4224, 36, [4224]], [12874, 1, [12874]], [12879, 1, [12879]]]


def _sources():
    world, stock, later, prior = (_load(name, PINS[name]) for name in (WORLD, STOCK, LATER, ACQUISITION))
    records = {v["target"][5:]: (v["unpacked_bytes"], v["member_sha256"])
               for v in world["archive_witness"]["members"] if v["target"].startswith("gmsv/")}
    base = prior["result"]
    require(records["setup.cf"] == EXPECTED["setup.cf"] and records["data/itemset.txt"] == EXPECTED["data/itemset.txt"]
            and world["archive_sha256"] == stock["source_original_mixed25_community_RAR_SHA256"]
            and world["atom_dictionary_rows"] == 83 and not world["fixed_recipe_or_success_rate_proven"],
            "source or scope mismatch")
    require(base["npc_files"] == 2205 and base["shop_argument_files"] == len(stock["shop_argument_rows"]) == 224
            and base["transfer_files"] == 410 and not any(base[k] for k in (
                "enemy_drop_candidates", "transfer_grant_candidates", "shop_expanded_candidates"))
            and not any(v["item"] in TARGETS for v in base["npc_grant_or_shop_candidates"]),
            "direct acquisition evidence changed")
    old = {v["item"]: v for v in later["result"]["items"]}
    senders = issue._sources()[1]
    require(set(old) == set(TARGETS) == {v[3] for v in senders} == {r[3] for r in receipt.NUMBERS.values()}
            and not later["result"]["atom_values_are_proven_recipe_quantities"], "second stage drift")
    for n, (_, value, _) in TARGETS.items():
        require([a["source_value"] for a in old[n]["source_atom_vector"]] == [value]*3, "value drift")
    return world, stock, records, old, senders


def _offered(stock):
    # Only a join against the pinned inclusive interval index. A separate
    # list-reader experiment determines which IDs it actually enumerates.
    by_item = defaultdict(list)
    for index, arg in enumerate(stock["shop_argument_rows"]):
        for item in set(arg["expanded_candidate_IDs_not_proven_runtime"]):
            by_item[item].append(index)
    return by_item


def _measure(root, sources, offered):
    world, _, records, old, _ = sources
    for name in ("setup.cf", "data/itematom.txt"):
        checked(root, name, records[name])
    settings = setup_values(root / "setup.cf")
    require(all(settings.get(k) == v for k, v in world["configured_paths"].items()), "inactive table")
    atoms = clean_rows(root / "data/itematom.txt")
    lookup = {r[0]: i for i, r in enumerate(atoms)}
    require(len(lookup) == len(atoms) == 83, "atom dictionary")
    table, count = parse_items(checked(root, "data/itemset.txt", records["data/itemset.txt"]))
    require(count == 13252, "active item count")
    needles = {}
    for target, (kind, value, indices) in TARGETS.items():
        _, _, row, c = table[target]
        tags = [[lookup[a], int(b)] for a, b in zip(c[84::2], c[85::2], strict=True) if a]
        require(sha256(row).hexdigest() == old[target]["source_row_sha256"] and int(c[19]) == kind
                and c[83] == b"1" and tags == [[i, value] for i in indices], "target row drift")
        for i in indices:
            marker = (kind == 20, value)
            require(needles.setdefault(i, marker) == marker, "inconsistent atom filter")
    singles, same, exact = defaultdict(list), defaultdict(list), defaultdict(list)
    for n, (_, _, _, row) in table.items():
        mode = row[19] == b"20"
        tags = [(lookup.get(a), b) for a, b in zip(row[84::2], row[85::2], strict=True) if a]
        if not tags or any(i not in needles for i, _ in tags):
            continue
        if len(tags) == 1 and row[82] == b"1" and mode == needles[tags[0][0]][0]:
            i, b = tags[0]
            singles[i].append((n, int(b)))
        if row[83] != b"1" or len(tags) != 3:
            continue
        for target, (kind, value, indices) in TARGETS.items():
            if mode == (kind == 20) and sorted(i for i, _ in tags) == sorted(indices):
                same[target].append(n)
                if all(int(b) == value for _, b in tags):
                    exact[target].append(n)
    groups = [[i, len(v), sum(n in offered for n, _ in v), sorted(n for n, b in v if b == needles[i][1])]
              for i, v in sorted(singles.items())]
    outputs = [[n, len(same[n]), sorted(exact[n])] for n in TARGETS]
    return groups, outputs


def _join(stock, offered, groups, senders):
    registered = defaultdict(list)
    for j, row in enumerate(stock["npcgen_shop_creation_rows"]):
        if row["argument_has_itemlist"]:
            registered[row["argument_path"], row["argument_sha256"]].append((j, row["source_floorid_raw"]))
    numbers = {a: ids for a, _, _, ids in groups}
    links, common = [], []
    for target, (_, _, indices) in TARGETS.items():
        send, = [r[1] for r in senders if r[3] == target]
        receive, = [v*1000+11 for v, r in receipt.NUMBERS.items() if r[3] == target]
        coverage = []
        for atom in indices:
            floors = set()
            for item in numbers[atom]:
                for index in offered.get(item, ()):
                    arg = stock["shop_argument_rows"][index]
                    for placement, floor in registered[arg["path"], arg["source_sha256"]]:
                        links.append([target, atom, item, index, placement, floor])
                        floors.add(floor)
            coverage.append(floors)
        common.append([target, send, receive, sorted(set.intersection(*coverage))])
    return links, common


def _positions(stock, links, root):
    """Resolve exact creation records. A stock file's name is never a position."""
    npc = read(NPC)
    files = {path: (size, pin) for path, size, pin, *_ in npc["source_files"]}
    blocks = defaultdict(list)
    for row in npc["create_rows"]:
        if row[11] == "npcgen_shop" and row[7] is not None:
            blocks[row[0], row[5], tuple(row[7])].append(row)
    sites, opened = [], {}
    for index, placement, floor in sorted({tuple(link[-3:]) for link in links}):
        arg = stock["shop_argument_rows"][index]
        site = stock["npcgen_shop_creation_rows"][placement]
        source = site["create_path"]
        rect = tuple(map(int, site["source_location_raw"].split(",")))
        block, = blocks[source, floor, rect]
        require(len(rect) == 4 and rect[:2] == rect[2:] and site["source_floorid_raw"] == floor
                and site["create_full_sha256"] == files[source][1]
                and block[15] == [[arg["path"], "EXACT_SAME_NPC_SUBTREE_PATH", arg["source_sha256"]]]
                and arg["source_sha256"] == files[arg["path"]][1], "unverified counter")
        if root is not None:
            for path in (source, arg["path"]):
                if path not in opened:
                    opened[path] = checked(root, "data/npc/"+path, files[path])
            require(sha256(opened[source][block[2]:block[3]]).hexdigest() == block[4], "different placement")
        sites.append([index, placement, floor, *rect[:2], block[1]])
    return sites


def report(root=None):
    sources = _sources()
    _, stock, records, old, senders = sources
    offered = _offered(stock)
    root = None if root is None else Path(root).resolve()
    groups, outputs = deepcopy((SINGLES, OUTPUTS)) if root is None else _measure(root, sources, offered)
    identity = digest([PINS, records, TARGETS, old, senders, receipt.NUMBERS, issue.INPUT])
    links, common = _join(stock, offered, groups, senders)
    sites = _positions(stock, links, root)
    obs = digest([groups, outputs, links, common, sites])
    require(identity == INPUT and obs == OBS and serialize([groups, outputs]) == serialize([SINGLES, OUTPUTS]),
            "different raw-value observations")
    all_ids = {n for _, _, _, ids in groups for n in ids}
    seen = all_ids.intersection(offered)
    require(seen == {r[2] for r in links}, "indexed candidate without a bound placement")
    return dict(schema="stoneage.quest.request-courier-materials.r1", inputs_sha256=identity,
                observations_sha256=obs, configured_items=13252, atom_rows=83,
                atom_columns=["atom", "single_inputs", "in_list_index", "equal_raw_value_inputs"],
                atoms=groups, output_columns=["item", "same_three_labels", "also_same_raw_values"], outputs=outputs,
                link_columns=["target", "atom", "input", "argument_index", "creation_index", "floor"], links=links,
                site_columns=["argument_index", "creation_index", "floor", "x", "y", "create_ordinal"], sites=sites,
                absent_from_lists=sorted(all_ids-seen), indexed_inputs=sorted(seen),
                common_columns=["target", "issuer_condition_floor", "receiver_floor", "same_floor_candidates"],
                common=common, limits=dict(ingredient_quantities=False, adjusted_values=False, recipe=False,
                    purchase=False, travel=False, skill_learned=False, original_crafting=False, delivery=False,
                    source_text=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
