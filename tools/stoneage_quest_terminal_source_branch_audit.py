"""Audit four unresolved quest terminals against pinned original PC source metadata.

The public report contains derived identifiers, predicates, operands, source hashes,
NPC bindings and map-data boundaries only. Optional private ZIP replay verifies raw
CP950 source lines and item-table rows without publishing those private materials.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zlib
import zipfile

from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_terminal_input_matches import report as terminal_input_report


ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"

NPC_INDEX = "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
NPC_INDEX_BLOB = "a088b61a3212f7049e7793f587123ffb29bebad7"
MAP_INDEX = "STONEAGE-MAP-SCENE-MODULE-01-ORIGINAL-SOURCE-MANIFEST-R1.json"
MAP_INDEX_BLOB = "03675ee98d391f9ef0246315b2426f2a8b721fd3"
ITEM_INDEX_01 = "item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-01-R1.json"
ITEM_INDEX_01_BLOB = "d39ef58c88f1326d227b2844ca06ed5e23e2965a"
ITEM_INDEX_02 = "item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json"
ITEM_INDEX_02_BLOB = "b91bc8335db508998f4595144ce371979ea8c849"
TERMINAL_INPUTS = "STONEAGE-QUEST-TERMINAL-INPUT-MATCHES-20261227.json"
TERMINAL_INPUTS_BLOB = "13eed51dce7f0b8c89efc05474b4bb7192e3711b"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"

ORIGINAL_RAR_SHA256 = "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"
ORIGINAL_RAR_BYTES = 361255180
ITEMSET_A_SHA256 = "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688"
ITEMSET_A_BYTES = 3392473
ITEMSET_B_SHA256 = "6d6d63fda59c6bda2f239fe18c9361b5c9da18c84f678b7cc95bde24544292fb"
ITEMSET_B_BYTES = 3668487

NPC_PRIVATE_ZIP_SHA256 = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"
NPC_PRIVATE_ZIP_BYTES = 995176
NPC_PRIVATE_ZIP_MEMBERS = 2205
NPC_PRIVATE_ZIP_UNCOMPRESSED = 1930332
ITEM_PRIVATE_ZIP_SHA256 = "cb88d0a837686edae507910bdc11fcf6abb35df9aa43819fd80c741c51b755aa"
ITEM_PRIVATE_ZIP_BYTES = 5868386
ITEM_PRIVATE_ZIP_MEMBERS = 838
ITEM_PRIVATE_ZIP_UNCOMPRESSED = 65328964

ACTION_KEYS = {"GetItem", "DelItem", "EndSetFlg", "Charm"}
TARGET_SPECS = (
    dict(
        opening_index=11, quest_number=27, script_path="giiru/event/giruev2_1", ordinal=1,
        event_number=27, event_type="ACCEPT", condition="ITEM=2533&ENDEV!=27",
        section_sha256="ade2db0fa2c0e857f51b0214e954a2212971c9a9ca79bce5ac121929b3c445a0",
        condition_sha256="16873a832a1341c11517ba331e20998c45a2ecf9ef304265f2e223bcf97d1e5a",
        line_numbers=dict(event_no=23, type=24, condition=25, actions=[29, 30, 31], event_end=33),
        actions=[
            dict(line=29, operation="GetItem", raw_value="2527"),
            dict(line=30, operation="DelItem", raw_value="2533"),
            dict(line=31, operation="EndSetFlg", raw_value="27"),
        ],
        catalogue_end_set_flags=[27],
    ),
    dict(
        opening_index=32, quest_number=21, script_path="jaruga/event/event20_2", ordinal=0,
        event_number=21, event_type="ACCEPT", condition="ENDEV=20&NOWEV=21&ITEM=2488",
        section_sha256="7d919b4f628dd40a9bb700650f4c839d2134ad4cd88901cd27953787309f89d6",
        condition_sha256="b84ee8c863ba4b52cb00775fa88d90f91e535d9d68a46cb04ae826007b7f22c1",
        line_numbers=dict(event_no=5, type=6, condition=7, actions=[11, 12, 13], event_end=14),
        actions=[
            dict(line=11, operation="DelItem", raw_value="2488"),
            dict(line=12, operation="GetItem", raw_value="2489"),
            dict(line=13, operation="EndSetFlg", raw_value="21"),
        ],
        catalogue_end_set_flags=[21],
    ),
    dict(
        opening_index=53, quest_number=10, script_path="sainasu/event/event10", ordinal=1,
        event_number=10, event_type="ACCEPT", condition="ENDEV=12&ITEM=2419",
        section_sha256="3308f31b552cb9b00282fff3210a1d56bae89fa3d33fd6aa7a56059a915d01d3",
        condition_sha256="f16ef58660885e1dd391638b7f8454c7205654c38708c7dd9d94a3726fc8b7bf",
        line_numbers=dict(event_no=16, type=17, condition=18, actions=[22, 23, 24], event_end=25),
        actions=[
            dict(line=22, operation="GetItem", raw_value="2421"),
            dict(line=23, operation="DelItem", raw_value="2419"),
            dict(line=24, operation="EndSetFlg", raw_value="10"),
        ],
        catalogue_end_set_flags=[10],
    ),
    dict(
        opening_index=54, quest_number=11, script_path="sainasu/event/event11", ordinal=0,
        event_number=11, event_type="ACCEPT", condition="ENDEV=10&NOWEV=11&ITEM=2420",
        section_sha256="5b982d62a21715f7bc9b902d90e495e3f0fc9098083c38fed9c89d4ad8e816f8",
        condition_sha256="6b08f94c16ee3e9683458df383d390f99beb3998eb48a8a78ff569ac0bd5c29a",
        line_numbers=dict(event_no=4, type=5, condition=6, actions=[10, 11, 12, 13], event_end=14),
        actions=[
            dict(line=10, operation="GetItem", raw_value="1052"),
            dict(line=11, operation="DelItem", raw_value="2420"),
            dict(line=12, operation="EndSetFlg", raw_value="11,12"),
            dict(line=13, operation="Charm", raw_value="1"),
        ],
        catalogue_end_set_flags=[],
    ),
)

RELATED_ACCEPT_SPECS = (
    dict(
        script_path="sainasu/event/event10", ordinal=0, event_number=10, event_type="ACCEPT",
        condition="ENDEV=11&NOWEV=10&ITEM=2419",
        section_sha256="0717d66d01a3262012fa7428b9d929c44859a34782aeca325a138954766f94e8",
        condition_sha256="ab0cbd9d069140f7a6ea821118830d8a2c61680c6e53e6ae86c33dba526627e4",
        line_numbers=dict(event_no=4, type=5, condition=6, actions=[10, 11, 12], event_end=13),
        actions=[
            dict(line=10, operation="GetItem", raw_value="2421"),
            dict(line=11, operation="DelItem", raw_value="2419"),
            dict(line=12, operation="EndSetFlg", raw_value="10,12"),
        ],
        catalogue_end_set_flags=[],
        relation="Same script, alternate event-10 ACCEPT branch; writes flags 10 and 12.",
    ),
    dict(
        script_path="sainasu/event/event11", ordinal=1, event_number=11, event_type="ACCEPT",
        condition="NOWEV=11&ITEM=2420",
        section_sha256="059a45cfa0ff201a41c71d13ba490fb760fec1384d8cd041dd4683253d62de7d",
        condition_sha256="614b0aecf935a2f03003f4944cee1484a437034d2990fb7543decff833db5a0e",
        line_numbers=dict(event_no=16, type=17, condition=18, actions=[22, 23, 24, 25], event_end=26),
        actions=[
            dict(line=22, operation="GetItem", raw_value="1052"),
            dict(line=23, operation="DelItem", raw_value="2420"),
            dict(line=24, operation="EndSetFlg", raw_value="11"),
            dict(line=25, operation="Charm", raw_value="1"),
        ],
        catalogue_end_set_flags=[11],
        relation="Same script, alternate event-11 ACCEPT branch; writes flag 11 only and also calls Charm:1.",
    ),
    dict(
        script_path="jaruga/event/event20_2", ordinal=4, event_number=-1, event_type="ACCEPT",
        condition="LV>79&ENDEV=20&ENDEV=21&NOWEV=161&ITEM=2744",
        section_sha256="7bd9ce53de82f72de4cab13bae8cbd4f76820d56fa6bb564792d520283399537",
        condition_sha256="010f44d3ca933bd908543e46eafeef293a61c4fe17a730de85fc51c3cf0b8ad6",
        line_numbers=dict(event_no=41, type=42, condition=43, actions=[47, 48], event_end=49),
        actions=[
            dict(line=47, operation="GetItem", raw_value="2745*1"),
            dict(line=48, operation="DelItem", raw_value="2744"),
        ],
        catalogue_end_set_flags=[],
        relation="Adjacent ACCEPT branch in event20_2; no EndSetFlg operand in this block.",
    ),
)

ITEM_IDS = (1052, 2419, 2420, 2421, 2488, 2489, 2527, 2533, 2744, 2745)
CREATE_EXPECTATIONS = {
    "giiru/event/giruev2_1": dict(
        create_path="giiru/event/giruev2.create", ordinal=0, block_sha256="7c0baea30371e316a9470396771c398ddd95850c63a13a540d6cba71b8d2f59e",
        floor=31805, coordinate=[19, 21], graphic=16062, direction=4,
    ),
    "jaruga/event/event20_2": dict(
        create_path="jaruga/event/event20.create", ordinal=1, block_sha256="341de3b4495971ddd134052ee801ca33b09e21dab2cafbe18474161ac92f4590",
        floor=3406, coordinate=[27, 14], graphic=16017, direction=6,
    ),
    "sainasu/event/event10": dict(
        create_path="sainasu/event/event09-12.create", ordinal=1, block_sha256="4b1bee0f2b73709317d38007c3cba284958a61b73d154b93ca96e3d8bcd71306",
        floor=1300, coordinate=[65, 65], graphic=16206, direction=6,
    ),
    "sainasu/event/event11": dict(
        create_path="sainasu/event/event09-12.create", ordinal=2, block_sha256="27d39dbaba40f38a5cce2269b64422271c19503f1a7ae0789237b4b3ffe8781c",
        floor=1400, coordinate=[71, 76], graphic=16203, direction=4,
    ),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_pinned(path: str, blob: str):
    raw = (REC / path).read_bytes()
    require(git_blob(raw) == blob, "pinned source drift: " + path)
    return json.loads(raw)


def parse_predicates(expression: str):
    out = []
    for token in expression.split("&"):
        match = re.fullmatch(r"([A-Z]+)(!=|>=|<=|=|>|<)(-?\d+)", token)
        require(match is not None, "unsupported predicate token: " + token)
        out.append(dict(field=match.group(1), operator=match.group(2), value=int(match.group(3))))
    return out


def action_arguments(raw_value: str):
    values = []
    for token in raw_value.split(","):
        if "*" in token:
            item, quantity = token.split("*", 1)
            values.append(dict(value=int(item), quantity=int(quantity)))
        else:
            values.append(dict(value=int(token)))
    return values


def fixture_matches(predicates, state):
    slots, active, completed, level, _field17 = state
    inventory = {item for _slot, item in slots}
    values = dict(ITEM=inventory, NOWEV=set(active), ENDEV=set(completed), LV=level)
    for predicate in predicates:
        field, op, value = predicate["field"], predicate["operator"], predicate["value"]
        require(field in values, "unsupported fixture field: " + field)
        left = values[field]
        if op == "=":
            passed = value in left if isinstance(left, set) else left == value
        elif op == "!=":
            passed = value not in left if isinstance(left, set) else left != value
        elif op == ">":
            passed = left > value
        elif op == "<":
            passed = left < value
        elif op == ">=":
            passed = left >= value
        elif op == "<=":
            passed = left <= value
        else:
            raise ValueError("unsupported operator: " + op)
        if not passed:
            return False
    return True


def _catalogue_maps(catalogue):
    scripts = {row["path"]: row for row in catalogue["source_scripts"]}
    blocks = {(row["script_path"], row["script_block_ordinal"]): row
              for row in catalogue["source_event_blocks"]}
    return scripts, blocks


def _source_files(npc):
    return {row[0]: dict(bytes=row[1], sha256=row[2], crc32=row[3], kind=row[4])
            for row in npc["source_files"]}


def _map_info(manifest, floor, coordinate):
    name_map = str(floor) + ".MAP"
    name_dat = str(floor) + ".DAT"
    maps = [row for row in manifest["original_decoded_source_rows"] if row[1].upper() == name_map]
    dats = [row for row in manifest["original_decoded_source_rows"] if row[1].upper() == name_dat]
    errors = [row for row in manifest["source_extraction_errors_not_reclassified_as_corruption"]
              if row[1].upper() == name_dat]
    dimensions = sorted({(row[6], row[7]) for row in maps})
    require(maps and len(dimensions) == 1, "MAP grid missing or ambiguous for floor " + str(floor))
    width, height = dimensions[0]
    x, y = coordinate
    if dats:
        dat_status = "DECODED_SOURCE_ROW_PRESENT"
    elif errors:
        dat_status = "SOURCE_MEMBER_PRESENT_CRC_READ_ERROR"
    else:
        dat_status = "NO_DAT_ROW_OR_ERROR_IN_PINNED_MANIFEST"
    return dict(
        floor_id=floor,
        map_rows=[dict(carrier_index=row[0], bytes=row[2], sha256=row[3], crc32=row[4],
                       width=row[6], height=row[7]) for row in maps],
        map_grid=dict(width=width, height=height),
        coordinate=coordinate,
        coordinate_inside_map_grid=(0 <= x < width and 0 <= y < height),
        dat_status=dat_status,
        dat_rows=[dict(carrier_index=row[0], bytes=row[2], sha256=row[3], crc32=row[4])
                  for row in dats],
        dat_errors=[dict(carrier_index=row[0], bytes=row[2], error=row[4]) for row in errors],
        terrain_collision_and_walkability_verified=False,
    )


def _branch_record(spec, catalogue, scripts, blocks, npc, map_manifest, target=None):
    key = (spec["script_path"], spec["ordinal"])
    block = blocks.get(key)
    require(block is not None, "source block missing: " + repr(key))
    script = scripts.get(spec["script_path"])
    require(script is not None, "source script missing: " + spec["script_path"])
    require((block["event_number"], block["raw_type"]) == (spec["event_number"], spec["event_type"]),
            "source block identity changed: " + repr(key))
    require(block["source_section_decoded_cp950_normalized_UTF8_sha256"] == spec["section_sha256"],
            "source section digest changed: " + repr(key))
    require(block["condition_expression_decoded_cp950_UTF8_sha256"] == spec["condition_sha256"],
            "source condition digest changed: " + repr(key))
    require(hashlib.sha256(spec["condition"].encode()).hexdigest() == spec["condition_sha256"],
            "condition text does not match source digest: " + repr(key))
    require(block["source_file_sha"] == script["original_sha256"], "script and block source disagree")
    predicates = parse_predicates(spec["condition"])
    actions = []
    for action in spec["actions"]:
        actions.append(dict(
            line=action["line"], operation=action["operation"], raw_value=action["raw_value"],
            arguments=action_arguments(action["raw_value"]),
        ))
    raw_flags = next((a["arguments"] for a in actions if a["operation"] == "EndSetFlg"), [])
    raw_flag_values = [arg["value"] for arg in raw_flags]
    catalogue_ops = block["source_operations"]
    projection_gaps = [op for op in sorted({a["operation"] for a in actions})
                       if catalogue_ops.get(op, 0) == 0]
    if raw_flag_values != block["end_set_flags"]:
        projection_gaps.append("EndSetFlg_argument_list")
    result = dict(
        script_path=spec["script_path"],
        source_script=dict(bytes=script["original_size"], sha256=script["original_sha256"],
                           crc32=script["original_crc32"], quest_origin=script["quest_origin"]),
        source_block=dict(ordinal=spec["ordinal"], event_number=spec["event_number"],
                          event_type=spec["event_type"],
                          section_sha256=spec["section_sha256"],
                          condition_sha256=spec["condition_sha256"],
                          line_numbers=spec["line_numbers"]),
        condition=dict(raw_expression=spec["condition"], predicates=predicates),
        source_actions=actions,
        raw_completion_flags=raw_flag_values,
        catalogue_projection=dict(
            source_operations=catalogue_ops,
            end_set_flags=block["end_set_flags"],
            missing_or_incomplete_fields=projection_gaps,
        ),
        source_origin_class="UNRESOLVED",
    )
    if target is not None:
        before = target["before"]
        result.update(dict(
            opening=dict(index=target["index"], quest_number=target["number"],
                         status=target["status"], before=before,
                         state_sha256=target["state_sha256"], header=target["header"],
                         group=target["group"], field30=target["field30"]),
            condition_matches_controlled_opening=fixture_matches(predicates, before),
            npc_binding=_npc_binding(spec["script_path"], npc, catalogue),
        ))
        result["map_validation"] = _map_info(
            map_manifest, result["npc_binding"]["floor_id"], result["npc_binding"]["coordinate"])
    return result


def _npc_binding(script_path, npc, catalogue):
    create_spec = CREATE_EXPECTATIONS[script_path]
    refs = [row for row in catalogue["source_creation_references"]
            if row["original_script_path"] == script_path]
    require(len(refs) == 1, "NPC create reference missing or ambiguous: " + script_path)
    ref = refs[0]
    require((ref["create_source_path"], ref["create_brace_ordinal"],
             ref["original_script_sha"]) ==
            (create_spec["create_path"], create_spec["ordinal"],
             catalogue_script_sha(catalogue, script_path)),
            "NPC create reference identity changed")
    rows = {(row[0], row[1]): row for row in npc["create_rows"]}
    row = rows.get((create_spec["create_path"], create_spec["ordinal"]))
    require(row is not None, "NPC create row missing")
    require((row[4], row[5], row[6], row[7], row[9], row[10]) ==
            (create_spec["block_sha256"], create_spec["floor"], create_spec["graphic"],
             [*create_spec["coordinate"], *create_spec["coordinate"]], 1,
             create_spec["direction"]), "NPC create placement changed")
    template_ref = row[13]
    require(len(template_ref) == 1, "NPC template reference ambiguous")
    template_key = tuple(template_ref[0])
    templates = {(r[0], r[1]): r for r in npc["template_rows"]}
    template = templates.get(template_key)
    require(template is not None and template[3:5] == ["changeevent", "ExChangeMan"],
            "NPC template/functionset changed")
    return dict(
        create_source_path=create_spec["create_path"],
        create_block_ordinal=create_spec["ordinal"],
        create_block_sha256=create_spec["block_sha256"],
        floor_id=create_spec["floor"],
        coordinate=create_spec["coordinate"],
        create_count=row[9],
        direction=row[10],
        graphic_alias=row[6],
        enemy_token=row[11],
        template_link_class=row[12],
        template_source_path=template[0],
        template_block_ordinal=template[1],
        template_block_sha256=template[2],
        template_token=template[3],
        functionset=template[4],
        source_origin_class=ref["origin_class"],
    )


def catalogue_script_sha(catalogue, path):
    rows = [row for row in catalogue["source_scripts"] if row["path"] == path]
    require(len(rows) == 1, "script metadata missing or ambiguous: " + path)
    return rows[0]["original_sha256"]


def _item_crosswalk(item_a, item_b):
    rows = {}
    for source in (item_a, item_b):
        for row in source["rows"]:
            item_id = int(row[0])
            require(item_id not in rows, "duplicate item index ID")
            rows[item_id] = row
    result = []
    for item_id in ITEM_IDS:
        row = rows.get(item_id)
        a_sha = row[1] if row else None
        b_sha = row[2] if row else None
        result.append(dict(
            item_id=item_id,
            itemset_txt=dict(present=bool(a_sha), row_sha256=a_sha),
            itemset0710_txt=dict(present=bool(b_sha), row_sha256=b_sha),
            source_b_fields=(dict(cost_raw=row[5], type_raw=row[6], level_raw=row[7]) if row else None),
            row_hashes_equal=bool(a_sha and b_sha and a_sha == b_sha),
        ))
    return result


def report():
    npc = read_pinned(NPC_INDEX, NPC_INDEX_BLOB)
    map_manifest = read_pinned(MAP_INDEX, MAP_INDEX_BLOB)
    item_a = read_pinned(ITEM_INDEX_01, ITEM_INDEX_01_BLOB)
    item_b = read_pinned(ITEM_INDEX_02, ITEM_INDEX_02_BLOB)
    terminal_archived = read_pinned(TERMINAL_INPUTS, TERMINAL_INPUTS_BLOB)
    terminal = terminal_input_report()
    require(terminal == terminal_archived, "terminal reply scan no longer matches its pinned report")
    catalogue = frozen_catalogue()
    require(catalogue["source_create_references_count"] == 315
            and catalogue["source_script_distinct_count"] == 295
            and len(catalogue["source_event_blocks"]) == 1349,
            "quest source catalogue denominator changed")
    require(npc["original_rar_sha256"] == map_manifest["original_rar_sha256"] == ORIGINAL_RAR_SHA256
            and npc["original_rar_bytes"] == map_manifest["original_rar_bytes"] == ORIGINAL_RAR_BYTES,
            "NPC and map carrier provenance differs")
    for index in (item_a, item_b):
        require(index["source_itemset_rows_sha256_provenance"] == ITEMSET_A_SHA256
                and index["source_itemset0710_rows_sha256_provenance"] == ITEMSET_B_SHA256,
                "itemset source provenance changed")
    targets = {row["index"]: row for row in terminal["targets"]}
    require(list(targets) == [11, 32, 53, 54]
            and all(row["status"] == "opening_only" for row in targets.values()),
            "unresolved terminal target set changed")
    require(terminal["summary"]["curated_reply_source_positions"] == 425
            and terminal["summary"]["direct_accept_responses"] == 0
            and terminal["summary"]["exact_target_input_identities"] == 0,
            "curated reply-scan boundary changed")
    scripts, blocks = _catalogue_maps(catalogue)
    target_records = []
    for spec in TARGET_SPECS:
        target = targets[spec["opening_index"]]
        require((target["script"], target["ordinal"], target["number"]) ==
                (spec["script_path"], spec["ordinal"], spec["quest_number"]),
                "terminal input/source block binding changed")
        record = _branch_record(spec, catalogue, scripts, blocks, npc, map_manifest, target)
        require(record["condition_matches_controlled_opening"], "target condition does not match opening fixture")
        target_records.append(record)
    related = [_branch_record(spec, catalogue, scripts, blocks, npc, map_manifest)
               for spec in RELATED_ACCEPT_SPECS]
    items = _item_crosswalk(item_a, item_b)
    item_map = {row["item_id"]: row for row in items}
    for item_id in (1052, 2419, 2420, 2421, 2488, 2489, 2527, 2533):
        row = item_map[item_id]
        require(row["itemset_txt"]["present"] and row["itemset0710_txt"]["present"]
                and row["row_hashes_equal"], "target item row absent or changed: " + str(item_id))
    for item_id in (2744, 2745):
        row = item_map[item_id]
        require(not row["itemset_txt"]["present"] and not row["itemset0710_txt"]["present"],
                "adjacent branch item unexpectedly appeared in pinned itemsets")
    doc = dict(
        schema="stoneage.quest.terminal-source-branch-audit.r1",
        source_provenance=dict(
            original_community_rar_sha256=ORIGINAL_RAR_SHA256,
            original_community_rar_bytes=ORIGINAL_RAR_BYTES,
            npc_source_scope=npc["source_scope"],
            map_source_scope=map_manifest["source_scope"],
            same_recorded_community_carrier=(npc["original_rar_sha256"] == map_manifest["original_rar_sha256"]),
            original_rar_rehashed_this_run=False,
            npc_private_zip=dict(sha256=NPC_PRIVATE_ZIP_SHA256, bytes=NPC_PRIVATE_ZIP_BYTES,
                                 members=NPC_PRIVATE_ZIP_MEMBERS,
                                 uncompressed_bytes=NPC_PRIVATE_ZIP_UNCOMPRESSED),
            item_private_zip=dict(sha256=ITEM_PRIVATE_ZIP_SHA256, bytes=ITEM_PRIVATE_ZIP_BYTES,
                                  members=ITEM_PRIVATE_ZIP_MEMBERS,
                                  uncompressed_bytes=ITEM_PRIVATE_ZIP_UNCOMPRESSED),
            itemset_sources=dict(
                itemset_txt=dict(path="gmsv/data/itemset.txt", bytes=ITEMSET_A_BYTES, sha256=ITEMSET_A_SHA256),
                itemset0710_txt=dict(path="gmsv/data/itemset0710.txt", bytes=ITEMSET_B_BYTES, sha256=ITEMSET_B_SHA256),
                same_official_runtime_deployment_authenticated=False,
            ),
            pinned_git_blobs=dict(
                npc_index=NPC_INDEX_BLOB, map_manifest=MAP_INDEX_BLOB,
                item_index_01=ITEM_INDEX_01_BLOB, item_index_02=ITEM_INDEX_02_BLOB,
                quest_source_catalogue=CATALOGUE_BLOB, terminal_input_scan=TERMINAL_INPUTS_BLOB,
            ),
        ),
        terminal_reply_scan=dict(
            unresolved_inputs=4, opening_indices=[11, 32, 53, 54],
            curated_reply_source_positions=terminal["summary"]["curated_reply_source_positions"],
            source_files=terminal["summary"]["source_files"],
            exact_five_field_match_links=terminal["summary"]["five_field_match_links"],
            exact_target_input_identities=terminal["summary"]["exact_target_input_identities"],
            direct_accept_responses=terminal["summary"]["direct_accept_responses"],
            scope="curated reply_sources.observations() only",
        ),
        target_branches=target_records,
        related_accept_branches=related,
        item_crosswalk=items,
        limits=dict(
            controlled_openings_are_player_sessions=False,
            native_runtime_dispatch_proven=False,
            actual_npc_dialogue_reply_proven=False,
            quest_origin_resolved=False,
            map_terrain_collision_or_walkability_proven=False,
            original_rar_rehashed=False,
            official_retail_build_or_live_server_authenticated=False,
            two_itemset_tables_same_official_runtime_proven=False,
            missing_2744_2745_from_two_itemsets_proves_global_absence=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
            whole_task_completion_proven=False,
        ),
    )
    doc["sha256"] = digest(doc)
    return doc


def _parse_source_blocks(raw):
    lines = raw.decode("cp950").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("EventNo:")]
    blocks = []
    for ordinal, start in enumerate(starts):
        end = next((i for i in range(start + 1, len(lines)) if lines[i].strip() == "EventEnd"), None)
        require(end is not None, "source event block has no EventEnd")
        block = lines[start:end + 1]
        def field(name):
            found = [(i + 1, line[len(name) + 1:]) for i, line in enumerate(block)
                     if line.startswith(name + ":")]
            require(len(found) <= 1, "duplicate source field: " + name)
            return found[0] if found else None
        actions = []
        for offset, line in enumerate(block):
            if ":" not in line:
                continue
            name, value = line.split(":", 1)
            if name in ACTION_KEYS:
                actions.append(dict(line=start + offset + 1, operation=name, raw_value=value))
        blocks.append(dict(
            ordinal=ordinal, start_line=start + 1, end_line=end + 1,
            event_no=field("EventNo"), event_type=field("TYPE"), condition=field("EVENT"),
            actions=actions,
        ))
    return blocks


def private_check(npc_archive: Path, item_archive: Path):
    """Replay the two retained private ZIP packages without copying their contents to Git."""
    public = report()
    npc = read_pinned(NPC_INDEX, NPC_INDEX_BLOB)
    catalogue = frozen_catalogue()
    source_files = _source_files(npc)
    npc_archive = Path(npc_archive)
    item_archive = Path(item_archive)
    npc_raw = npc_archive.read_bytes()
    item_raw = item_archive.read_bytes()
    require(len(npc_raw) == NPC_PRIVATE_ZIP_BYTES
            and hashlib.sha256(npc_raw).hexdigest() == NPC_PRIVATE_ZIP_SHA256,
            "NPC private ZIP identity mismatch")
    require(len(item_raw) == ITEM_PRIVATE_ZIP_BYTES
            and hashlib.sha256(item_raw).hexdigest() == ITEM_PRIVATE_ZIP_SHA256,
            "item private ZIP identity mismatch")
    with zipfile.ZipFile(npc_archive) as z:
        infos = z.infolist()
        require(len(infos) == NPC_PRIVATE_ZIP_MEMBERS
                and sum(info.file_size for info in infos) == NPC_PRIVATE_ZIP_UNCOMPRESSED
                and z.testzip() is None, "NPC private ZIP integrity mismatch")
        required_paths = sorted(set(
            [spec["script_path"] for spec in TARGET_SPECS + RELATED_ACCEPT_SPECS]
            + [spec["create_path"] for spec in CREATE_EXPECTATIONS.values()]
            + ["jaruga/event/event.template"]
        ))
        checked_files = 0
        for path in required_paths:
            member = "npc/" + path
            raw = z.read(member)
            meta = source_files[path]
            require(len(raw) == meta["bytes"]
                    and hashlib.sha256(raw).hexdigest() == meta["sha256"]
                    and f"{zlib.crc32(raw):08x}" == meta["crc32"],
                    "private NPC source file drift: " + path)
            checked_files += 1
        checked_blocks = 0
        for spec in TARGET_SPECS + RELATED_ACCEPT_SPECS:
            raw = z.read("npc/" + spec["script_path"])
            blocks = _parse_source_blocks(raw)
            block = next((row for row in blocks if row["ordinal"] == spec["ordinal"]), None)
            require(block is not None, "private event block missing")
            require(block["start_line"] == spec["line_numbers"]["event_no"]
                    and block["end_line"] == spec["line_numbers"]["event_end"]
                    and block["event_no"] == (spec["line_numbers"]["event_no"], str(spec["event_number"]))
                    and block["event_type"] == (spec["line_numbers"]["type"], spec["event_type"])
                    and block["condition"] == (spec["line_numbers"]["condition"], spec["condition"])
                    and block["actions"] == spec["actions"],
                    "private raw source line/operand mismatch: " + repr((spec["script_path"], spec["ordinal"])))
            checked_blocks += 1
        create_rows = {(row[0], row[1]): row for row in npc["create_rows"]}
        checked_create_blocks = 0
        for spec in CREATE_EXPECTATIONS.values():
            row = create_rows[(spec["create_path"], spec["ordinal"])]
            raw = z.read("npc/" + spec["create_path"])
            start, end = row[2], row[3]
            block_raw = raw[start:end]
            require(hashlib.sha256(block_raw).hexdigest() == row[4] == spec["block_sha256"],
                    "private NPC create block mismatch")
            fields = {}
            for line in block_raw.decode("cp950").splitlines():
                if "=" in line:
                    key, value = line.split("=", 1)
                    fields[key] = value
            require(fields.get("floorid") == str(spec["floor"])
                    and fields.get("borncorner") == ",".join(map(str, spec["coordinate"] * 2))
                    and fields.get("time") == "0" and fields.get("createnum") == "1"
                    and fields.get("dir") == str(spec["direction"])
                    and fields.get("graphicname") == str(spec["graphic"])
                    and fields.get("enemy") == "changeevent|file:" + next(
                        s["script_path"] for s in TARGET_SPECS if s["script_path"] in
                        [p for p, v in CREATE_EXPECTATIONS.items() if v == spec]),
                    "private NPC create fields mismatch")
            checked_create_blocks += 1
        template_raw = z.read("npc/jaruga/event/event.template")
        require(b"templatename=changeevent" in template_raw and b"functionset=ExChangeMan" in template_raw,
                "private ExChangeMan template mismatch")
    with zipfile.ZipFile(item_archive) as z:
        infos = z.infolist()
        require(len(infos) == ITEM_PRIVATE_ZIP_MEMBERS
                and sum(info.file_size for info in infos) == ITEM_PRIVATE_ZIP_UNCOMPRESSED
                and z.testzip() is None, "item private ZIP integrity mismatch")
        private = json.loads(z.read("private-full-catalog.json"))
        provenance = private["origin_community_mixed25_source_tables_provenance"]
        require(provenance["mixed25_community_RAR_sha256"] == ORIGINAL_RAR_SHA256
                and provenance["itemset_a"]["sha256"] == ITEMSET_A_SHA256
                and provenance["itemset_a"]["source_size_bytes"] == ITEMSET_A_BYTES
                and provenance["itemset_b"]["sha256"] == ITEMSET_B_SHA256
                and provenance["itemset_b"]["source_size_bytes"] == ITEMSET_B_BYTES,
                "private itemset provenance mismatch")
        private_items = {row["id"]: row for row in private["items"]}
        crosswalk = {row["item_id"]: row for row in public["item_crosswalk"]}
        checked_items = 0
        for item_id in ITEM_IDS:
            row = private_items.get(item_id)
            expected = crosswalk[item_id]
            for table_name, field in (("itemset.txt", "itemset_txt"),
                                      ("itemset0710.txt", "itemset0710_txt")):
                actual = row.get(table_name) if row else None
                require(bool(actual) == expected[field]["present"], "private item presence mismatch: " + str(item_id))
                if actual:
                    require(actual["original_row_sha256"] == expected[field]["row_sha256"]
                            and len(actual["original_94_columns"]) == 94,
                            "private item row hash/column mismatch: " + str(item_id))
            checked_items += 1
    return dict(
        status="PRIVATE_DERIVED_ZIP_REPLAY_PASSED",
        npc_zip_sha256=NPC_PRIVATE_ZIP_SHA256,
        item_zip_sha256=ITEM_PRIVATE_ZIP_SHA256,
        npc_zip_members=NPC_PRIVATE_ZIP_MEMBERS,
        item_zip_members=ITEM_PRIVATE_ZIP_MEMBERS,
        npc_source_files_checked=checked_files,
        raw_event_blocks_checked=checked_blocks,
        npc_create_blocks_checked=checked_create_blocks,
        ExChangeMan_template_checked=True,
        item_ids_checked=checked_items,
        original_community_rar_rehashed=False,
        private_archives_copied_to_repository=False,
    )


def verify():
    doc = report()
    require(doc["sha256"] == digest({key: value for key, value in doc.items() if key != "sha256"}),
            "source branch audit digest mismatch")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npc-archive", type=Path)
    parser.add_argument("--item-archive", type=Path)
    args = parser.parse_args()
    require((args.npc_archive is None) == (args.item_archive is None),
            "supply both --npc-archive and --item-archive, or neither")
    result = verify()
    if args.npc_archive is not None:
        result["private_archive_replay"] = private_check(args.npc_archive, args.item_archive)
        result["sha256"] = digest({key: value for key, value in result.items() if key != "sha256"})
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
