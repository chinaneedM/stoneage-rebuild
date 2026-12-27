"""Replay raw CP950 source blocks for the 23 pending non-station ACCEPT inputs.

The private NPC archive is supplied by the operator at runtime and is never
committed. The report emits numeric operands, hashes and source locations only;
dialogue and NPC names are deliberately omitted.
"""
import argparse
from collections import Counter
import hashlib
import json
import re
import zipfile
from pathlib import Path

from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_character_npc_world_census import read as read_npc
from tools.stoneage_map_world_inventory_audit import read as read_map
from tools.stoneage_quest32_module_audit import ROOT, REC, git_blob
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_nonstation_source_branch_inventory import (
    ITEM_INDEXES, TARGETS, TARGETS_BLOB,
)
from tools.stoneage_quest_request_probe import digest

NPC_INDEX = "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
OP_KEYS = frozenset((
    "GetItem", "DelItem", "EndSetFlg", "GetPet", "Charm", "CleanFlg",
    "DelStone", "AddExp", "AddExps", "GetGold", "SetFlg", "NotDel", "Take",
))


def parse_event_blocks(raw: bytes):
    """Return numeric-only event block views with stable zero-based ordinals."""
    text = raw.decode("cp950")
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("EventNo:")]
    result = []
    for ordinal, start in enumerate(starts):
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].strip() == "EventEnd"), None)
        require(end is not None, "unterminated event block")
        block = lines[start:end + 1]
        fields = {}
        for line in block:
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            if key in ("EventNo", "TYPE", "EVENT"):
                fields[key] = value
        actions = []
        for offset, line in enumerate(block):
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            if key in OP_KEYS:
                actions.append(dict(
                    line=start + offset + 1,
                    operation=key,
                    operands=[int(x) for x in re.findall(r"-?\d+", value)],
                ))
        result.append(dict(
            ordinal=ordinal,
            start_line=start + 1,
            end_line=end + 1,
            event_number=int(fields["EventNo"]) if fields.get("EventNo", "").lstrip("-").isdigit() else None,
            raw_type=fields.get("TYPE"),
            condition=fields.get("EVENT", ""),
            condition_sha256=hashlib.sha256(fields.get("EVENT", "").encode("utf-8")).hexdigest(),
            actions=actions,
            action_counts=dict(Counter(a["operation"] for a in actions)),
            end_set_flags=[v for a in actions if a["operation"] == "EndSetFlg"
                           for v in a["operands"]],
            item_action_ids={
                key: [v for a in actions if a["operation"] == key for v in a["operands"]]
                for key in ("GetItem", "DelItem")
                if any(a["operation"] == key for a in actions)
            },
        ))
    return result


def _eval_atom(atom, state):
    atom = atom.strip()
    match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)(!=|>=|<=|=|>|<)(.+)", atom)
    if not match:
        return dict(atom=atom, result="UNKNOWN", reason="unparsed")
    field, operator, value = match.groups()
    if field == "ITEM":
        item_match = re.fullmatch(r"(\d+)(?:\*(\d+))?", value)
        if not item_match:
            return dict(atom=atom, result="UNKNOWN", reason="item operand format")
        item, quantity = int(item_match.group(1)), int(item_match.group(2) or 1)
        actual = sum(1 for _, item_id in state[0] if item_id == item) >= quantity
        passed = actual if operator == "=" else not actual if operator == "!=" else None
    elif field in ("NOWEV", "ENDEV"):
        if not value.isdigit() or operator not in ("=", "!="):
            return dict(atom=atom, result="UNKNOWN", reason="unsupported flag predicate")
        flags = state[1] if field == "NOWEV" else state[2]
        actual = int(value) in flags
        passed = actual if operator == "=" else not actual
    elif field in ("LV", "FIELD17", "VALUE17", "EV17"):
        if not value.isdigit():
            return dict(atom=atom, result="UNKNOWN", reason="non-numeric scalar")
        actual = state[3] if field == "LV" else state[4]
        expected = int(value)
        passed = {
            "=": actual == expected, "!=": actual != expected,
            ">": actual > expected, "<": actual < expected,
            ">=": actual >= expected, "<=": actual <= expected,
        }[operator]
    else:
        return dict(atom=atom, result="UNKNOWN", reason="unsupported field")
    if passed is None:
        return dict(atom=atom, result="UNKNOWN", reason="unsupported operator")
    return dict(atom=atom, result="PASS" if passed else "FAIL")


def evaluate_condition(expression, state, group):
    alternatives = [x.strip() for x in expression.split(",") if x.strip()]
    rows = []
    for index, alternative in enumerate(alternatives, 1):
        atoms = [_eval_atom(atom, state) for atom in alternative.split("&") if atom.strip()]
        outcomes = [row["result"] for row in atoms]
        result = ("FAIL" if "FAIL" in outcomes else
                  "PASS" if outcomes and all(x == "PASS" for x in outcomes) else
                  "PARTIAL_UNKNOWN")
        rows.append(dict(index=index, result=result, atoms=atoms))
    selected = rows[group - 1]["result"] if 1 <= group <= len(rows) else "GROUP_OUT_OF_RANGE"
    return dict(alternative_count=len(rows), selected_group=group,
                selected_group_result=selected, alternatives=rows)


def _numeric_ids(value):
    if isinstance(value, int) and not isinstance(value, bool):
        return {value}
    if isinstance(value, list):
        return set().union(*(_numeric_ids(x) for x in value)) if value else set()
    if isinstance(value, dict):
        return set().union(*(_numeric_ids(x) for x in value.values())) if value else set()
    return set()


def _map_info(manifest, floor, coordinate):
    def row_for(extension):
        name = f"{floor}.{extension}".upper()
        return next((row for row in manifest["original_decoded_source_rows"]
                     if str(row[1]).upper() == name), None)
    map_row, dat_row = row_for("MAP"), row_for("DAT")
    dat_error = next((row for row in manifest["source_extraction_errors_not_reclassified_as_corruption"]
                      if str(row[1]).upper() == f"{floor}.DAT"), None)
    width, height = (map_row[6], map_row[7]) if map_row else (None, None)
    return dict(
        map_file=map_row[1] if map_row else None,
        map_sha256=map_row[3] if map_row else None,
        width=width,
        height=height,
        coordinate_in_grid=bool(map_row and coordinate and
                                0 <= coordinate[0] < width and 0 <= coordinate[1] < height),
        dat_file=dat_row[1] if dat_row else None,
        dat_sha256=dat_row[3] if dat_row else None,
        dat_error=dat_error[4] if dat_error else None,
        dat_status="CRC_READ_ERROR" if dat_error else "DECODED_ROW" if dat_row else "NO_ROW",
    )


def _private_binding(ref, archive, names, npc, manifest):
    key = (ref["create_source_path"], ref["create_brace_ordinal"])
    rows = {tuple(row[:2]): row for row in npc["create_rows"]}
    source_files = {row[0]: row for row in npc["source_files"]}
    templates = {tuple(row[:2]): row for row in npc["template_rows"]}
    row = rows.get(key)
    if row is None:
        return dict(status="CREATE_ROW_MISSING", create_path=key[0], create_ordinal=key[1])
    member = "npc/" + key[0]
    raw = archive.read(member) if member in names else None
    file_meta = source_files.get(key[0])
    file_ok = bool(raw and file_meta and hashlib.sha256(raw).hexdigest() == file_meta[2])
    block_raw = raw[row[2]:row[3]] if raw else b""
    block_ok = bool(block_raw and hashlib.sha256(block_raw).hexdigest() == row[4])
    fields = {}
    if block_raw:
        for line in block_raw.decode("cp950").splitlines():
            if "=" in line:
                key_name, value = line.split("=", 1)
                fields[key_name] = value
    template_refs = row[13] or []
    template = templates.get(tuple(template_refs[0])) if len(template_refs) == 1 else None
    floor = int(row[5])
    corner = row[7]
    coordinate = [int(corner[0]), int(corner[1])] if corner else None
    expected = dict(
        floorid=str(floor), graphic=str(row[6]),
        borncorner=",".join(map(str, corner)) if corner else None,
        createnum=str(row[9]), dir=str(row[10]), enemy="changeevent|file:" + ref["original_script_path"],
    )
    field_matches = {key_name: fields.get(key_name) == value
                     for key_name, value in expected.items() if value is not None}
    return dict(
        status="BOUND" if file_ok and block_ok and template else "PARTIAL_BINDING",
        create_path=key[0],
        create_ordinal=key[1],
        create_file_sha_ok=file_ok,
        create_block_sha_ok=block_ok,
        create_field_matches=field_matches,
        floor_id=floor,
        spawn_coordinate=coordinate,
        template_reference=template_refs,
        template_block_sha256=template[2] if template else None,
        template_token=template[3] if template else None,
        template_functionset=template[4] if template else None,
        origin_class=ref.get("origin_class", "UNRESOLVED"),
        map=_map_info(manifest, floor, coordinate),
    )


def replay(npc_archive: Path):
    raw_targets = (ROOT / REC / TARGETS).read_bytes()
    require(git_blob(raw_targets) == TARGETS_BLOB, "pending target pin drift")
    target_doc = json.loads(raw_targets)
    catalogue = frozen_catalogue()
    npc = read_npc(NPC_INDEX)
    manifest = read_map("MAP-SCENE-MODULE-01-ORIGINAL-SOURCE-MANIFEST-R1.json")
    scripts = {row["path"]: row for row in catalogue["source_scripts"]}
    blocks = {(row["script_path"], row["script_block_ordinal"]): row
              for row in catalogue["source_event_blocks"]}
    creation_refs = catalogue["source_creation_references"]
    item_rows = {}
    item_pins = {}
    for relative, expected in ITEM_INDEXES:
        raw = (ROOT / REC / relative).read_bytes()
        require(git_blob(raw) == expected, "item index pin drift: " + relative)
        item_pins[relative] = expected
        for row in json.loads(raw)["rows"]:
            item_rows[int(row[0])] = row

    results = []
    with zipfile.ZipFile(npc_archive) as archive:
        bad_member = archive.testzip()
        names = set(archive.namelist())
        zip_uncompressed_bytes = sum(info.file_size for info in archive.infolist())
        for target in target_doc["targets"]:
            script_path = target["script"]
            member = "npc/" + script_path
            script_raw = archive.read(member) if member in names else None
            script_meta = scripts.get(script_path)
            script_sha_ok = bool(script_raw and script_meta and
                                 hashlib.sha256(script_raw).hexdigest() == script_meta["original_sha256"])
            raw_blocks = parse_event_blocks(script_raw) if script_raw else []
            raw_block = raw_blocks[target["ordinal"]] if target["ordinal"] < len(raw_blocks) else None
            catalogue_block = blocks.get((script_path, target["ordinal"]))
            identity_ok = bool(raw_block and catalogue_block
                               and raw_block["event_number"] == catalogue_block["event_number"]
                               and raw_block["raw_type"] == catalogue_block["raw_type"]
                               and raw_block["condition_sha256"] ==
                               catalogue_block["condition_expression_decoded_cp950_UTF8_sha256"])
            condition = (evaluate_condition(raw_block["condition"], target["before"], target["group"])
                         if raw_block else None)
            refs = [ref for ref in creation_refs if ref["original_script_path"] == script_path]
            bindings = [_private_binding(ref, archive, names, npc, manifest) for ref in refs]
            action_ids = raw_block["item_action_ids"] if raw_block else {}
            raw_action_counts = raw_block["action_counts"] if raw_block else {}
            catalogue_operations = ({key: value for key, value in catalogue_block["source_operations"].items() if key in OP_KEYS}\n                                  if catalogue_block else {})
            action_count_comparison = {
                key: dict(raw=raw_action_counts.get(key, 0), catalogue=catalogue_operations.get(key, 0),
                          equal=raw_action_counts.get(key, 0) == catalogue_operations.get(key, 0))
                for key in sorted(set(raw_action_counts) | set(catalogue_operations))
            }
            catalogue_item_refs = catalogue_block["item_numeric_refs"] if catalogue_block else {}
            item_ref_comparison = {
                key: dict(raw=action_ids.get(key, []), catalogue=catalogue_item_refs.get(key, []),
                          equal=action_ids.get(key, []) == catalogue_item_refs.get(key, []))
                for key in ("GetItem", "DelItem")
            }
            end_set_flag_projection_matches = bool(
                raw_block and catalogue_block and raw_block["end_set_flags"] == catalogue_block["end_set_flags"]
            )
            condition_ids = (sorted({int(x) for x in re.findall(r"ITEM!?=(\d+)", raw_block["condition"])})
                             if raw_block else [])
            item_ids = sorted(set(condition_ids + action_ids.get("GetItem", []) +
                                  action_ids.get("DelItem", [])))
            item_crosswalk = []
            for item_id in item_ids:
                row = item_rows.get(item_id)
                item_crosswalk.append(dict(
                    item_id=item_id,
                    present_in_any_index=row is not None,
                    itemset_row_sha256=row[1] if row else None,
                    itemset0710_row_sha256=row[2] if row else None,
                    present_in_both=bool(row and row[1] and row[2]),
                ))
            results.append(dict(
                index=target["index"],
                number=target["number"],
                script=script_path,
                ordinal=target["ordinal"],
                group=target["group"],
                source_file_sha_ok=script_sha_ok,
                raw_event_block_count=len(raw_blocks),
                raw_event_block_found=raw_block is not None,
                raw_event_number=raw_block["event_number"] if raw_block else None,
                raw_type=raw_block["raw_type"] if raw_block else None,
                catalogue_condition_sha_ok=identity_ok,
                raw_condition_sha256=raw_block["condition_sha256"] if raw_block else None,
                condition_evaluation=condition,
                raw_actions=raw_block["actions"] if raw_block else [],
                raw_action_counts=raw_action_counts,
                catalogue_source_operations=catalogue_operations,
                action_count_comparison=action_count_comparison,
                raw_end_set_flags=raw_block["end_set_flags"] if raw_block else [],
                catalogue_end_set_flags_projection=catalogue_block["end_set_flags"] if catalogue_block else None,
                end_set_flag_projection_matches=end_set_flag_projection_matches,
                raw_item_action_ids=action_ids,
                item_ref_comparison=item_ref_comparison,
                condition_item_ids=condition_ids,
                npc_bindings=bindings,
                item_crosswalk=item_crosswalk,
            ))
    summary = dict(
        target_count=len(results),
        unique_scripts=len({row["script"] for row in results}),
        npc_zip_sha256=hashlib.sha256(npc_archive.read_bytes()).hexdigest(),
        npc_zip_bytes=npc_archive.stat().st_size,
        npc_zip_testzip=bad_member,
        npc_zip_members=len(names),
        npc_zip_uncompressed_bytes=zip_uncompressed_bytes,
        script_sha_matches=sum(row["source_file_sha_ok"] for row in results),
        raw_event_blocks_found=sum(row["raw_event_block_found"] for row in results),
        raw_condition_sha_matches=sum(row["catalogue_condition_sha_ok"] for row in results),
        selected_group_condition_pass=sum(row["condition_evaluation"] and
                                          row["condition_evaluation"]["selected_group_result"] == "PASS"
                                          for row in results),
        selected_group_condition_fail=sum(row["condition_evaluation"] and
                                           row["condition_evaluation"]["selected_group_result"] == "FAIL"
                                           for row in results),
        selected_group_condition_unknown=sum(row["condition_evaluation"] and
                                              row["condition_evaluation"]["selected_group_result"] not in
                                              ("PASS", "FAIL") for row in results),
        npc_binding_count=sum(len(row["npc_bindings"]) for row in results),
        npc_create_files_sha_ok=sum(b["create_file_sha_ok"] for row in results for b in row["npc_bindings"]
                                    if "create_file_sha_ok" in b),
        npc_create_blocks_sha_ok=sum(b["create_block_sha_ok"] for row in results for b in row["npc_bindings"]
                                     if "create_block_sha_ok" in b),
        npc_create_field_mismatches=sum(
            1 for row in results for b in row["npc_bindings"]
            for matched in b.get("create_field_matches", {}).values() if not matched
        ),
        targets_with_action_count_mismatches=sum(
            not all(value["equal"] for value in row.get("action_count_comparison", {}).values())
            for row in results
        ),
        targets_with_item_reference_mismatches=sum(
            not all(value["equal"] for value in row.get("item_ref_comparison", {}).values())
            for row in results
        ),
        targets_with_end_set_flag_projection_mismatches=sum(
            not row.get("end_set_flag_projection_matches", False) for row in results
        ),
        npc_create_dat_crc_errors=sum(
            1 for row in results for b in row["npc_bindings"]
            if b.get("map", {}).get("dat_status") == "CRC_READ_ERROR"
        ),
        targets_with_multi_endset=sum(len(row["raw_end_set_flags"]) > 1 for row in results),
        item_ids=sorted({item["item_id"] for row in results for item in row["item_crosswalk"]}),
        item_ids_present_in_both=sum(item["present_in_both"] for row in results for item in row["item_crosswalk"]),
        item_ids_absent_from_both=sum(not item["present_in_any_index"] for row in results for item in row["item_crosswalk"]),
    )
    document = dict(
        schema="stoneage.quest.nonstation.raw-source-replay.r1",
        sources=dict(
            target_file_blob=TARGETS_BLOB,
            quest_catalogue_blob="52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2",
            npc_index_blob="a088b61a3212f7049e7793f587123ffb29bebad7",
            original_community_carrier_sha256=npc["source_archive"]["original_rar_sha256"],
            original_community_carrier_bytes=npc["source_archive"]["original_rar_bytes"],
            item_index_blobs=item_pins,
        ),
        summary=summary,
        targets=results,
        limits=dict(
            community_archive_not_official_retail_authentication=True,
            normalized_whole_section_hash_recomputed=False,
            condition_evaluation_supports_only_ITEM_NOWEV_ENDEV_LV_FIELD17=True,
            unsupported_predicates_remain_unknown=True,
            native_dispatch_or_service_return_proven=False,
            npc_template_binding_is_not_historical_character_authentication=True,
            map_grid_is_not_terrain_or_collision_validation=True,
            itemset_presence_is_not_item_acquisition=True,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npc-archive", type=Path, required=True,
                        help="Path to the private mixed25 NPC source ZIP; never copied into the repository.")
    args = parser.parse_args(argv)
    result = replay(args.npc_archive)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
