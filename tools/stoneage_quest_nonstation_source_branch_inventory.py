"""Inventory the exact original source/NPC/map/item joins for 23 pending inputs.

This is a derived metadata inventory. It does not execute native scripts or
promote the opening inputs into real NPC replies or completed tasks.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"

TARGETS = "STONEAGE-QUEST-NONSTATION-PENDING-SOURCE-TARGETS-20261227.json"
TARGETS_BLOB = "37a1d5fa947515336e22eae2d602496103cd465e"
TARGETS_REPORT_SHA256 = "dbb39f6ea72ac249ce2b8d51e454663428316d3e69cb8056065b8dab61aebbda"

CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
NPC_INDEX = "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
NPC_INDEX_BLOB = "a088b61a3212f7049e7793f587123ffb29bebad7"
MAP_INDEX = "STONEAGE-MAP-SCENE-MODULE-01-ORIGINAL-SOURCE-MANIFEST-R1.json"
MAP_INDEX_BLOB = "03675ee98d391f9ef0246315b2426f2a8b721fd3"
REPAIR = "STONEAGE-STAGE-A-INDEPENDENT-RAR-MAP-PIXEL-RECOVERY-R1.json"
REPAIR_BLOB = "391eb7aa12d4772194178dacfc0b49afd042b170"
ITEM_INDEXES = (
    ("item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-01-R1.json",
     "d39ef58c88f1326d227b2844ca06ed5e23e2965a"),
    ("item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json",
     "b91bc8335db508998f4595144ce371979ea8c849"),
)

EXPECTED_INDICES = (7, 8, 9, 10, 12, 14, 15, 24, 31, 36, 37, 38, 39, 40, 41, 47, 51, 52, 55, 57, 58, 59, 60)


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_pinned(path: str, expected_blob: str):
    raw = (REC / path).read_bytes()
    require(git_blob(raw) == expected_blob, "pinned source drift: " + path)
    return json.loads(raw)


def map_records():
    manifest = read_pinned(MAP_INDEX, MAP_INDEX_BLOB)
    repair = read_pinned(REPAIR, REPAIR_BLOB)
    require(repair["archive"]["sha256"] == manifest["original_rar_sha256"]
            and manifest["group_codes"]["0"] == "client_original_saved", "different map source")
    manifest["recovered"] = {r["name"].upper(): r for r in repair["recovered_MAP01_failures"]
                             if r["group"] == 0 and r["name"].upper().endswith(".DAT")}
    return manifest


def _map_binding(manifest, floor_id, coordinate):
    name, dat_name = f"{floor_id}.MAP", f"{floor_id}.DAT"
    decoded = manifest["original_decoded_source_rows"]
    maps = [r for r in decoded if r[1].upper() == name]
    original = [r for r in maps if r[0] == 0]
    dat = [r for r in decoded if r[0] == 0 and r[1].upper() == dat_name]
    errors = [r for r in manifest["source_extraction_errors_not_reclassified_as_corruption"]
              if r[0] == 0 and r[1].upper() == dat_name]
    require(len(original) <= 1 and len(dat) + len(errors) <= 1, "ambiguous client map or DAT")
    row = original[0] if original else None
    width, height = row[6:8] if row else (None, None)
    recovered = manifest["recovered"].get(dat_name)
    if recovered:
        require(errors and errors[0][2:5] == [recovered["bytes"], recovered["prior_libarchive_emitted_bytes"],
                recovered["prior_libarchive_error"]], "different recovered DAT")
    dims = recovered["dimensions"] if recovered else dat[0][6:8] if dat else None
    return dict(
        map_grid=dict(map_file=row[1] if row else None, map_sha256=row[3] if row else None,
                      width=width, height=height,
                      coordinate_in_grid=bool(row and coordinate and 0 <= coordinate[0] < width
                                              and 0 <= coordinate[1] < height),
                      alternate_hashes=[r[3] for r in maps if r[0] != 0 and (not row or r[3] != row[3])]),
        dat=dict(status="CRC_READ_ERROR" if errors else "DECODED_ROW" if dat else "NO_ROW",
                 file=dat_name if errors or dat else None, error=errors[0][4] if errors else None,
                 independently_recovered=bool(recovered),
                 sha256=recovered["sha256"] if recovered else dat[0][3] if dat else None,
                 dimensions_match=bool(row and dims == [width, height])),
        terrain_collision_and_walkability_verified=False,
    )


def _npc_bindings(script_path, catalogue, npc, manifest):
    refs = [row for row in catalogue["source_creation_references"]
            if row["original_script_path"] == script_path]
    create_rows = {(row[0], row[1]): row for row in npc["create_rows"]}
    templates = {(row[0], row[1]): row for row in npc["template_rows"]}
    if not refs:
        return [dict(status="CREATE_ROW_MISSING", create_path=None, create_ordinal=None,
                     floor_id=None, spawn_coordinate=None,
                     map_grid=dict(map_file=None, width=None, height=None, coordinate_in_grid=False),
                     dat=dict(status="NO_ROW", file=None, sha256=None, error=None),
                     origin_class="UNRESOLVED")]
    results = []
    for ref in refs:
        key = (ref["create_source_path"], ref["create_brace_ordinal"])
        row = create_rows.get(key)
        if row is None:
            results.append(dict(
                status="CREATE_ROW_MISSING", create_path=key[0], create_ordinal=key[1],
                floor_id=None, spawn_coordinate=None,
                map_grid=dict(map_file=None, width=None, height=None, coordinate_in_grid=False),
                dat=dict(status="NO_ROW", file=None, sha256=None, error=None),
                origin_class=ref.get("origin_class", "UNRESOLVED"),
            ))
            continue
        floor_id = int(row[5])
        corner = row[7]
        coordinate = [int(corner[0]), int(corner[1])] if corner else None
        template_refs = row[13] or []
        template = templates.get(tuple(template_refs[0])) if len(template_refs) == 1 else None
        map_info = _map_binding(manifest, floor_id, coordinate)
        results.append(dict(
            status="PARTIAL_BINDING",
            create_path=key[0],
            create_ordinal=key[1],
            create_block_sha256=row[4],
            create_floor_id=floor_id,
            floor_id=floor_id,
            graphic_alias=row[6],
            spawn_coordinate=coordinate,
            direction=row[10],
            create_count=row[9],
            enemy_token=row[11],
            template_link_class=row[12],
            template_reference=template_refs,
            template_source_path=template[0] if template else None,
            template_block_ordinal=template[1] if template else None,
            template_block_sha256=template[2] if template else None,
            template_token=template[3] if template else None,
            template_functionset=template[4] if template else None,
            source_create_file_sha256=ref["create_source_sha"],
            original_script_sha256=ref["original_script_sha"],
            origin_class=ref.get("origin_class", "UNRESOLVED"),
            map_grid=map_info["map_grid"],
            dat=map_info["dat"],
            terrain_collision_and_walkability_verified=False,
        ))
    return results


def _numeric_ids(value):
    if isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value}
    if isinstance(value, list):
        result = set()
        for child in value:
            result.update(_numeric_ids(child))
        return result
    if isinstance(value, dict):
        result = set()
        for child in value.values():
            result.update(_numeric_ids(child))
        return result
    return set()


def _item_crosswalk(target, block, item_rows):
    ids = set()
    ids.update(_numeric_ids(block.get("item_numeric_refs", {})))
    for slot in target["before"][0]:
        if len(slot) == 2:
            ids.add(int(slot[1]))
    results = []
    for item_id in sorted(ids):
        row = item_rows.get(item_id)
        a = row[1] if row else None
        b = row[2] if row else None
        results.append(dict(
            item_id=item_id,
            found_in_two_itemset_indexes=bool(a and b),
            itemset_row_sha256=a,
            itemset0710_row_sha256=b,
            row_hashes_equal=bool(a and b and a == b),
        ))
    return results


def _source_status(target, script, block):
    if script is None:
        return "SOURCE_SCRIPT_MISSING"
    if block is None:
        return "SOURCE_BLOCK_MISSING"
    if block["raw_type"] != "ACCEPT" or block["event_number"] != target["number"]:
        return "SOURCE_BLOCK_NOT_ACCEPT"
    if block["source_section_decoded_cp950_normalized_UTF8_sha256"] != target["section_expected"]:
        return "SECTION_HASH_MISMATCH"
    if block["source_file_sha"] != script["original_sha256"]:
        return "SCRIPT_SHA_MISMATCH"
    return "SOURCE_BLOCK_AND_SECTION_MATCH"


def pending_targets():
    targets = read_pinned(TARGETS, TARGETS_BLOB)
    require(targets["schema"] == "stoneage.quest.nonstation.pending-source-targets.r1"
            and targets["source_coverage_report_sha256"] == TARGETS_REPORT_SHA256,
            "pending target provenance changed")
    require(targets["target_count"] == len(EXPECTED_INDICES)
            and tuple(row["index"] for row in targets["targets"]) == EXPECTED_INDICES,
            "pending target index set changed")

    return targets["targets"]


def load_indexes():
    catalogue = read_pinned(CATALOGUE, CATALOGUE_BLOB)
    npc = read_pinned(NPC_INDEX, NPC_INDEX_BLOB)
    manifest = map_records()
    require(npc["original_rar_sha256"] == manifest["original_rar_sha256"]
            and npc["original_rar_bytes"] == manifest["original_rar_bytes"],
            "NPC and map carrier provenance differs")

    scripts = {row["path"]: row for row in catalogue["source_scripts"]}
    blocks = {(row["script_path"], row["script_block_ordinal"]): row
              for row in catalogue["source_event_blocks"]}
    item_rows = {}
    item_pins = {}
    for relative, blob in ITEM_INDEXES:
        index = read_pinned(relative, blob)
        item_pins[relative] = blob
        for row in index["rows"]:
            item_id = int(row[0])
            require(item_id not in item_rows, "duplicate item ID across index shards")
            item_rows[item_id] = row

    return catalogue, npc, manifest, scripts, blocks, item_rows, item_pins


def report():
    catalogue, npc, manifest, scripts, blocks, item_rows, item_pins = load_indexes()
    results = []
    for target in pending_targets():
        script = scripts.get(target["script"])
        block = blocks.get((target["script"], target["ordinal"]))
        source_status = _source_status(target, script, block)
        source_block = None
        if block is not None:
            source_block = dict(
                ordinal=block["script_block_ordinal"],
                event_number=block["event_number"],
                raw_type=block["raw_type"],
                source_eventno_line=block["source_eventno_line"],
                source_type_line=block["source_type_line"],
                source_file_sha256=block["source_file_sha"],
                section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                condition_present=block["condition_present"],
                condition_keywords=block["condition_keywords"],
                source_operations=block["source_operations"],
                end_set_flags=block["end_set_flags"],
                item_numeric_refs=block["item_numeric_refs"],
                origin_class=block["origin_class"],
            )
        source_script = (dict(
            path=script["path"], bytes=script["original_size"],
            sha256=script["original_sha256"], crc32=script["original_crc32"],
            quest_origin=script["quest_origin"],
        ) if script else None)
        npc_bindings = _npc_bindings(target["script"], catalogue, npc, manifest)
        item_crosswalk = _item_crosswalk(target, block or {}, item_rows)
        results.append(dict(
            index=target["index"],
            number=target["number"],
            script=target["script"],
            ordinal=target["ordinal"],
            group=target["group"],
            section_expected=target["section_expected"],
            header=target["header"],
            field30=target["field30"],
            before=target["before"],
            comparisons=target["comparisons"],
            expectations=target["expectations"],
            other_selections=target["other_selections"],
            min_ordinary_fields=target["min_ordinary_fields"],
            source_status=source_status,
            source_script=source_script,
            source_block=source_block,
            npc_bindings=npc_bindings,
            item_crosswalk=item_crosswalk,
        ))

    status_counts = Counter(row["source_status"] for row in results)
    npc_status_counts = Counter(binding["status"] for row in results for binding in row["npc_bindings"])
    item_ids = sorted({item["item_id"] for row in results for item in row["item_crosswalk"]})
    document = dict(
        schema="stoneage.quest.nonstation.source-branch-inventory.r1",
        sources=dict(
            pending_targets_blob=TARGETS_BLOB,
            coverage_report_sha256=TARGETS_REPORT_SHA256,
            quest_catalogue_blob=CATALOGUE_BLOB,
            npc_index_blob=NPC_INDEX_BLOB,
            map_manifest_blob=MAP_INDEX_BLOB,
            dat_recovery_blob=REPAIR_BLOB,
            item_index_blobs=item_pins,
            original_community_carrier_sha256=npc["original_rar_sha256"],
            original_community_carrier_bytes=npc["original_rar_bytes"],
        ),
        summary=dict(
            target_count=len(results),
            unique_scripts=len({row["script"] for row in results}),
            source_block_status_counts=dict(status_counts),
            npc_binding_status_counts=dict(npc_status_counts),
            target_item_ids=item_ids,
            target_item_id_count=len(item_ids),
            item_ids_present_in_both=len({item["item_id"] for row in results for item in row["item_crosswalk"]
                                          if item["found_in_two_itemset_indexes"]}),
        ),
        targets=results,
        limits=dict(
            condition_hash_and_keyword_inventory_is_not_full_predicate_evaluation=True,
            source_block_metadata_is_not_native_dispatch=True,
            direct_reply_or_continuous_session_inferred=False,
            npc_creation_reference_proves_historical_character_authentication=False,
            itemset_presence_proves_item_acquisition=False,
            map_grid_proves_terrain_or_collision=False,
            original_retail_or_live_server_authenticated=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


def verify(document=None):
    actual = report()
    if document is not None:
        require(json.dumps(actual, ensure_ascii=False, sort_keys=True) ==
                json.dumps(document, ensure_ascii=False, sort_keys=True),
                "source inventory report drift")
    require(actual["sha256"] == digest({key: value for key, value in actual.items() if key != "sha256"}),
            "source inventory digest mismatch")
    return actual


if __name__ == "__main__":
    print(json.dumps(verify()["summary"], ensure_ascii=False, sort_keys=True, indent=2))
