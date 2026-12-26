"""Static second-stage item flags, merge skills, shop lists and menu pointers.

A listed skill and a teaching window are separate source observations. No
skill use, learning, purchase, actor, crafting, combat, or game process.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

from tools import stoneage_quest_courier_conditions as courier
from tools.stoneage_preserved_item_shop_r44 import INDEX, parse_items
from tools.stoneage_quest_exchange_audit import NPC, git_blob, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_timed_crossing import iter_blocks
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections

PRIOR = {
    "STONEAGE-O75-ORIGINAL-COOKING-CRAFTING-NPC-SOURCE-R1.json": "71038e470b5334c080d4a910031b81442cbe2bc8",
    "STONEAGE-STAGE-A-WORLD30-COOKING-SOURCE-R1.json": "243ab3a6eb565cc7a37c474fc7005f0fcdec5d84",
}
SKILLS = (15112, "f9cefefda40e3a5de9b8cdcb9f8d5c75cd768257bb9b12f7591e86d61fe2f6d4")
SHOP = "_NPC_PetSkillShopInit"
MERGE, SELECT, SEARCH = "_PETSKILL_Merge", "_ITEM_mergeItem_merge", "_ITEM_mergeItem"
SIGNATURES = {
    SHOP: "4bc949c38d39319ff2d8577bb2d26cd4ec5386d32d4144576e0363ecaf572cd3",
    MERGE: "1ab66640b31b41e05308638eaaff71a480a8bda43995428ebadb9d992bf3b450",
    SELECT: "971ef5f82cf96207c46826fcd4aa574fabce30c2f86566fcaf7787ebdb78335e",
    SEARCH: "f799b55382b115ce366eee90712213fd46eff10b5fe23c008d41a61ec0739afb",
}
MENU = "jaruga/menu.create"
IDS = (200, 201)
INPUT = "0924fb797a0e197c300a5612908a475dd7a39d2355744e4fe1f73c39d2908e91"
OBS = "228939c91f294c0ed8d0faaa14bd13e627daf428b4640723f3da9a2ddb266f40"
SAMPLES = {'items': [[4212, 2991, 3, 1, 1],
           [4224, 3003, 3, 1, 1],
           [12874, 7607, 20, 0, 1],
           [12879, 7612, 20, 0, 1]],
 'mentions': {'cook_teacher': [0, 25], 'craft_teacher': [17, 1]},
 'shops': [[1003, 18, 13, 9, 10, [8, 9], 0],
           [1008, 28, 24, 1, 10, [], 0],
           [1103, 14, 13, 8, 10, [], 0],
           [1203, 18, 13, 10, 12, [], 0],
           [1303, 13, 13, 7, 11, [], 0],
           [1403, 19, 18, 6, 12, [], 0],
           [2003, 18, 14, 8, 10, [7, 8], 0],
           [3003, 16, 13, 8, 10, [7, 8], 0],
           [3008, 28, 23, 1, 10, [], 0],
           [3103, 18, 17, 7, 11, [], 0],
           [3203, 13, 13, 7, 12, [], 0],
           [3303, 13, 14, 7, 11, [], 0],
           [3403, 18, 14, 7, 12, [], 0],
           [4003, 18, 15, 9, 10, [8, 9], 0],
           [5003, 23, 13, 6, 12, [], 0],
           [5103, 11, 10, 6, 12, [], 1],
           [10408, 18, 34, 1, 12, [], 0],
           [10920, 41, 51, 9, 10, [], 0],
           [10920, 43, 51, 12, 10, [11, 12], 0],
           [20712, 20, 4, 9, 10, [], 0],
           [20712, 22, 4, 12, 10, [11, 12], 0]],
 'skills': [[29, 200, 2, 0, 1, 1500], [30, 201, 2, 0, 1, 1000]],
 'teachers': [['craft_teacher', 1009, 25, 30, 1, 1],
              ['craft_teacher', 4009, 25, 30, 1, 1],
              ['cook_teacher', 2009, 13, 14, 1, 1],
              ['cook_teacher', 3009, 13, 14, 1, 1]],
 'unbound_count': 5,
 'unbound_matches': [[7205, 1, 7, 7, 12, [4, 5], 0], [7306, 0, 6, 7, 12, [5, 6], 0]]}


def _sources():
    records = []
    for name, pin in PRIOR.items():
        data = (courier.ROOT/name).read_bytes()
        require(git_blob(data) == pin, "changed cooking evidence")
        records.append(json.loads(data))
    old, world = records
    require(world["archive_sha256"] == old["source_archive"]["sha256"]
            and not world["native_result_observed"] and not world["fixed_recipe_or_success_rate_proven"],
            "cooking source scope")
    catalogue = read(NPC)
    pins = {v[0]: tuple(v[1:3]) for v in catalogue["source_files"]}
    shops = [r for r in catalogue["create_rows"] if r[11] == "npcgen_petskillshop"]
    menus = [r for r in catalogue["create_rows"] if r[0] == MENU]
    templates = [r for r in catalogue["template_rows"] if r[3] in ("npcgen_petskillshop", "windowman")]
    lists = sorted(f for f in pins if f.startswith("genout/psks_"))
    items = sorted(v["stages"][1]["source_required_ITEM"] for v in courier.contract().values())
    require(items == [4212, 4224, 12874, 12879] and len(shops) == 21 and len(lists) == 26
            and len(menus) == 6 and len(templates) == 2, "changed source scope")
    pin = digest([items, shops, menus, templates, [(f, pins[f]) for f in lists], PRIOR, SIGNATURES, IDS,
                  EXE_EXPECTED_SHA, EXPECTED["setup.cf"], EXPECTED["data/itemset.txt"], SKILLS])
    require(pin == INPUT, "different skill inputs")
    return old, world, pins, shops, menus, templates, lists, items


def _static(raw, world):
    # Read-only instruction inventory and registration table. No emulation.
    body = {f["symbol"]: f["instructions"] for f in symbols(raw) if f["symbol"] in SIGNATURES}
    require({name: digest(v) for name, v in body.items()} == SIGNATURES, "different skill routines")
    base, pieces = sections(raw)

    def take(addr, size):
        offset, = [off+addr-base-rva for _, rva, length, off, _ in pieces
                   if base+rva <= addr and addr+size <= base+rva+length]
        return raw[offset:offset+size]

    registration = world["compiled"]["registration"]
    slot = take(registration["slot"], 8)
    addr, callback = struct.unpack("<II", slot)
    require(sha256(slot).hexdigest() == registration["slot_sha256"] and callback == body[MERGE][0][0]
            and take(addr, 15) == b"PETSKILL_Merge\0", "different callback")
    # The shop initializer reads a comma-separated field and resolves
    # decimal IDs through the pet skill array before the index check.
    require(take(0x59d794, 10) == b"pet_skill\0" and take(0x59d79e, 2) == b",\0"
            and body[SHOP][48][1].endswith(",0x59d794") and body[SHOP][65][1].endswith(",0x59d79e"),
            "different skill list reader")
    for name, i, callee in (
            (SHOP, 52, "_NPC_Util_GetStrFromStrWithDelim"), (SHOP, 70, "_getStringFromIndexWithDelim_body"),
            (SHOP, 76, "_atoi"), (SHOP, 79, "_PETSKILL_getPetskillArray"), (SHOP, 82, "_PETSKILL_CHECKINDEX"),
            (MERGE, 55, SELECT), (SELECT, 90, "_ITEM_getmergeItemFromFromITEMtabl"), (SELECT, 142, SEARCH)):
        require(body[name][i][1].endswith("<"+callee+">"), "different static dependency")
    for witness in ("require_more_than_one_accepted_item", "first_accepted_type_20_sets_mode_1"):
        window = world["compiled"]["instruction_windows"][witness]
        require(sha256(take(window["address"], window["bytes"])).hexdigest() == window["sha256"],
                "changed input classification")
    require(not any(op.startswith("cmp") and re.search(r",0xc[89]$", op)
                    for name in (MERGE, SELECT, SEARCH) for _, op in body[name]), "skill ID comparison")


def _inventory(root, world, targets):
    cfg = checked(root, "setup.cf", EXPECTED["setup.cf"])
    paths = dict(world["configured_paths"], petskillfile1=world["configured_paths"]["petskillfile2"])
    for key, path in paths.items():
        values = [line.partition(b"=")[2].strip() for line in cfg.splitlines()
                  if line.partition(b"=")[0].strip() == key.encode()]
        require(values == [path.encode()], "different active tables")
    skills, names, known = [], [], set()
    data = checked(root, "data/petskill.txt", SKILLS)
    for i, line in enumerate(data.splitlines(keepends=True), 1):
        cells = line.rstrip(b"\r\n").split(b",")
        require(len(cells) == 12 and cells[6].isdigit() and not line.startswith(b"#")
                and int(cells[6]) not in known, "invalid skill table")
        known.add(int(cells[6]))
        if cells[2] == b"PETSKILL_Merge":
            skill = world["pet_skill_rows"][len(skills)]
            require(sha256(line).hexdigest() == skill["row_sha256"]
                    and (i, int(cells[6]), cells[11]) == (skill["line"], skill["id"], skill["kind"].encode()),
                    "different physical skill")
            skills.append([i, *map(int, cells[6:11])])
            names.append(cells[0].decode("cp950"))
    require(tuple(s[1] for s in skills) == IDS and len(known) == 147, "skill scope")
    table = parse_items(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]))[0]
    indices = [INDEX[key] for key in ("type", "canmergefrom", "canmergeto")]
    require(indices == [19, 82, 83], "different item columns")
    items = [[n, table[n][0], *[int(table[n][3][j]) for j in indices]] for n in targets]
    require(not set(targets).intersection(v["id"] for v in world["chef_dishes"]), "chef item overlap")
    return skills, names, known, items


def _list(raw, known):
    lines = raw.splitlines()
    require(len(lines) == 3 and lines[1].startswith(b"main_msg:")
            and re.fullmatch(rb"skill_rate:1\.[012]", lines[0])
            and re.fullmatch(rb"pet_skill:\d+(?:,\d+)*,?", lines[2]), "skill field structure")
    cells = lines[2].split(b":", 1)[1].split(b",")
    ids = [int(c) for c in cells if c]
    require(len(ids) == len(set(ids)) and set(ids) <= known, "unresolved shop skill")
    positions = [ids.index(n)+1 for n in IDS if n in ids]
    require(len(positions) in (0, 2), "unpaired skills")
    return [len(ids), 10+int(lines[0][-1:]), positions, int(not cells[-1])]


def _measure(root, inputs):
    old, world, pins, shops, menus, templates, lists, targets = inputs
    _static(checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA)), world)
    skills, names, known, items = _inventory(root, world, targets)
    files = set(lists) | {r[0] for r in shops+menus+templates}
    windows = old["original_NPC_spawn_from_menu_create"]
    files.update(r["original_conf"].removeprefix("npc/") for r in windows)
    raw = {f: checked(root, "data/npc/"+f, pins[f]) for f in files}
    blocks = {f: list(iter_blocks(root/"data/npc"/f)) for f in {r[0] for r in shops+menus+templates}}
    for f, ordinal, _, token, function, *_ in templates:
        values = dict(blocks[f][ordinal])
        require(values[b"templatename"] == token.encode() and values[b"functionset"] == function.encode()
                and function in ("PetSkillShop", "Windowman"), "template function")
    rows = {f: _list(raw[f], known) for f in lists}
    bound, teachers, counts = [], [], {}
    for r in shops+menus:
        f, index, lo, hi, pin, floor, graphic, corner, center = r[:9]
        fields = dict(blocks[f][index])
        point = fields[b"borncorner" if corner else b"borncenter"]
        require(sha256(raw[f][lo:hi]).hexdigest() == pin and int(fields[b"floorid"]) == floor
                and list(map(int, point.split(b","))) == (corner or center)
                and r[13] == [t[:2] for t in templates if t[3] == r[11]]
                and fields[b"createnum"] == b"1", "different placement")
        if corner:
            ref, match, checksum = r[15][0]
            require(fields[b"enemy"] == b"npcgen_petskillshop|file:"+ref.encode()
                    and match == "EXACT_SAME_NPC_SUBTREE_PATH" and checksum == pins[ref][1]
                    and corner[:2] == corner[2:] and fields[b"time"] == b"0", "different shop binding")
            bound.append([floor, *corner[:2], *rows.pop(ref)])
        else:
            old_row = windows[index]
            ref = old_row["original_conf"].removeprefix("npc/")
            require([floor, center[:2], graphic] == [old_row[k] for k in ("floor", "xy", "graphic_alias")]
                    and center[2:] == [1, 1] and fields[b"enemy"] == b"windowman|conff:"+ref.encode()
                    and pins[ref][1] == old["actual_extracted_source_files"]["npc/"+ref]["sha256"],
                    "different teaching configuration")
            kind = old_row["kind"]
            if kind != "chef":
                teachers.append([kind, floor, *center])
                text = raw[ref].decode("cp950")
                counts[kind] = [text.count(label) for label in names]
    # Filename numbers for unmatched files are not verified locations.
    loose = [[*map(int, f.split("_")[1:]), *row] for f, row in rows.items() if row[2]]
    return dict(skills=skills, items=items, shops=sorted(bound), teachers=teachers,
                mentions=counts, unbound_count=len(rows), unbound_matches=loose)


def _check(data):
    require(digest(data) == OBS and serialize(data) == serialize(SAMPLES), "changed skill observations")
    return data


def report(root=None):
    sources = _sources()
    data = _check(deepcopy(SAMPLES) if root is None else _measure(Path(root).resolve(), sources))
    matches = [r[:3] for r in data["shops"] if r[5]]
    return dict(schema="stoneage.quest.request-courier-skills.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                carrier_sha256=EXE_EXPECTED_SHA, pet_skill_sha256=SKILLS[1], itemset_sha256=EXPECTED["data/itemset.txt"][1],
                skill_table_rows=147, skill_columns=["line", "id", "column8", "column9", "column10", "column11"],
                item_columns=["item", "line", "type", "can_merge_from", "can_merge_to"],
                shop_columns=["floor", "x", "y", "listed_ids", "rate_times_10", "positions_1_based", "trailing_empty"],
                teacher_columns=["role", "floor", "center_x", "center_y", "center_field3", "center_field4"],
                mention_and_position_order=list(IDS), unbound_prefix="filename_numbers_only", matched_sites=matches,
                shared_callback=True, direct_id_cmp_in_three_merge_functions=False,
                minimum_accepted_inputs=2, mode_one_if_first_accepted_type=20,
                exact_chef_menu_target_overlap=[], target_skill_assignment=None, **data,
                limits=dict(live_presence=False, window=False, skill_purchase=False, actual_price=False,
                            teaching=False, pet_eligibility=False, skill_use=False, crafting=False, recipe=False,
                            output_observed=False, combat=False, save=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
