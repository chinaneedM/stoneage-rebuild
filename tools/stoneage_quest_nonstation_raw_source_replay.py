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
from io import BytesIO
from pathlib import Path

from tools import stoneage_quest_nonstation_source_branch_inventory as inventory
from tools.stoneage_quest_nonstation_source_branch_inventory import digest, require

NPC_PRIVATE_ZIP_SHA256 = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"
NPC_PRIVATE_ZIP_BYTES = 995176
NPC_PRIVATE_ZIP_MEMBERS = 2205
NPC_PRIVATE_ZIP_UNCOMPRESSED = 1930332
# Charm is present on four target sections but absent from the catalogue projection.
OP_KEYS = ("GetItem", "DelItem", "EndSetFlg", "Charm")
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _action(key, value, line):
    tokens = value.split(",")
    if key in ("EndSetFlg", "Charm"):
        require(all(re.fullmatch(r"-?[0-9]+", v) for v in tokens), "unsupported numeric operand")
        return dict(line=line, operation=key, operands=[int(v) for v in tokens])
    terms = []
    for token in tokens:
        match = re.fullmatch(r"([0-9]+)(?:\*([0-9]+))?", token)
        require(match and int(match[1]) > 0 and int(match[2] or 1) > 0, "unsupported item operand")
        terms.append([int(match[1]), int(match[2]) if match[2] else None])
    return dict(line=line, operation=key, operands=[t[0] for t in terms], terms=terms)


def parse_event_blocks(raw: bytes):
    """TYPE defines the ordinal. EventNo can be absent on an intervening MESSAGE."""
    lines = raw.decode("cp950").splitlines()
    result = []
    start = anchor = None
    for index, source in enumerate(lines):
        line = source.strip()
        if line.startswith("EventNo:"):
            require(start is None and anchor is None, "nested event")
            start = index
        elif line.startswith("TYPE:"):
            require(anchor is None, "nested TYPE")
            anchor = index
            if start is None:
                start = anchor
        elif line == "EventEnd" and anchor is not None:
            fields, actions, anomalies = {}, [], []
            for i in range(start, index):
                key, sep, value = lines[i].strip().partition(":")
                if sep and key in ("EventNo", "TYPE", "EVENT"):
                    require(key not in fields, "ambiguous event field")
                    fields[key] = value
                if sep and key in OP_KEYS:
                    actions.append(_action(key, value, i + 1))
                elif sep and key == "elItem":
                    # Preserve this spelling as evidence. Never infer a deletion.
                    anomalies.append(dict(line=i + 1, token="elItem", line_sha256=_sha(lines[i].encode())))
            condition = fields.get("EVENT", "")
            number = fields.get("EventNo")
            result.append(dict(
                ordinal=len(result), start_line=start + 1, type_line=anchor + 1, end_line=index + 1,
                event_number=int(number) if number is not None else None, raw_type=fields["TYPE"],
                section_sha256=_sha(("\n".join(lines[start:index + 1]) + "\n").encode()),
                unmapped_lines=anomalies, condition=condition, condition_sha256=_sha(condition.encode()), actions=actions,
                action_counts=dict(Counter(a["operation"] for a in actions)),
                end_set_flags=[v for a in actions if a["operation"] == "EndSetFlg" for v in a["operands"]],
                item_action_ids={k: [v for a in actions if a["operation"] == k for v in a["operands"]]
                                 for k in ("GetItem", "DelItem") if any(a["operation"] == k for a in actions)},
            ))
            start = anchor = None
    require(anchor is None and start is None, "unterminated event")
    return result


def _eval_atom(atom, state):
    atom = atom.strip()
    match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)(!=|>=|<=|=|>|<)(.+)", atom)
    if not match:
        return dict(result="UNKNOWN", reason="unparsed")
    field, operator, value = match.groups()
    if field == "ITEM":
        item_match = re.fullmatch(r"(\d+)(?:\*(\d+))?", value)
        if not item_match or int(item_match[1]) < 1 or int(item_match[2] or 1) < 1:
            return dict(result="UNKNOWN", reason="item operand format")
        item, quantity = int(item_match.group(1)), int(item_match.group(2) or 1)
        actual = sum(1 for _, item_id in state[0] if item_id == item) >= quantity
        passed = actual if operator == "=" else not actual if operator == "!=" else None
    elif field in ("NOWEV", "ENDEV"):
        if not value.isdigit() or operator not in ("=", "!="):
            return dict(result="UNKNOWN", reason="unsupported flag predicate")
        flags = state[1] if field == "NOWEV" else state[2]
        actual = int(value) in flags
        passed = actual if operator == "=" else not actual
    elif field in ("LV", "FIELD17"):
        if not value.isdigit():
            return dict(result="UNKNOWN", reason="non-numeric scalar")
        actual = state[3] if field == "LV" else state[4]
        expected = int(value)
        passed = {
            "=": actual == expected, "!=": actual != expected,
            ">": actual > expected, "<": actual < expected,
            ">=": actual >= expected, "<=": actual <= expected,
        }[operator]
    else:
        return dict(result="UNKNOWN", reason="unsupported field")
    if passed is None:
        return dict(result="UNKNOWN", reason="unsupported operator")
    return dict(result="PASS" if passed else "FAIL")


def evaluate_condition(expression, state, group):
    alternatives = [x.strip() for x in expression.split(",")]
    rows = []
    for index, alternative in enumerate(alternatives, 1):
        atoms = [_eval_atom(atom, state) for atom in alternative.split("&")]
        outcomes = [row["result"] for row in atoms]
        result = ("FAIL" if "FAIL" in outcomes else
                  "PASS" if outcomes and all(x == "PASS" for x in outcomes) else
                  "PARTIAL_UNKNOWN")
        rows.append(dict(index=index, result=result, atoms=atoms))
    selected = rows[group - 1]["result"] if 1 <= group <= len(rows) else "GROUP_OUT_OF_RANGE"
    return dict(alternative_count=len(rows), selected_group=group,
                selected_group_result=selected, alternatives=rows)


def _checked_file(archive, pins, path):
    raw = archive.read("npc/" + path)
    require([len(raw), _sha(raw)] == pins[path][1:3], "NPC file identity mismatch")
    return raw


def _fields(raw):
    fields = {}
    for line in raw.splitlines():
        key, sep, value = line.partition(b"=")
        if sep:
            key = key.strip().lower()
            require(key not in fields, "ambiguous binding")
            fields[key] = value.strip()
    return fields


def _check_binding(archive, binding, creates, pins, script, script_hash):
    """Validate the CREATE byte interval and unambiguous template, not just a path."""
    key = binding["create_path"], binding["create_ordinal"]
    row = creates[key]
    raw = _checked_file(archive, pins, key[0])
    block = raw[row[2]:row[3]]
    require(_sha(raw) == binding["source_create_file_sha256"] and _sha(block) == row[4]
            and binding["original_script_sha256"] == script_hash, "different CREATE source")
    fields = _fields(block)
    require(row[7] and row[7][:2] == row[7][2:] and not row[8], "unreviewed spawn geometry")
    expected = {b"floorid": str(row[5]), b"graphicname": str(row[6]),
                b"borncorner": ",".join(map(str, row[7])), b"createnum": str(row[9]),
                b"dir": str(row[10]), b"enemy": "changeevent|file:" + script}
    require(all(fields.get(k) == v.encode("ascii") for k, v in expected.items()), "CREATE field mismatch")
    template_path = binding["template_source_path"]
    require(template_path and binding["template_block_ordinal"] == 0, "ambiguous template")
    template = _checked_file(archive, pins, template_path)
    # The single block pin includes the trailing newline, excluding its preamble.
    template_block = template[template.index(b"{"):]
    require(_sha(template_block) == binding["template_block_sha256"], "different template block")
    tf = _fields(template_block)
    require(tf.get(b"templatename") == b"changeevent" and tf.get(b"functionset") == b"ExChangeMan"
            and binding["template_token"] == row[11] == "changeevent"
            and binding["template_functionset"] == "ExChangeMan", "different template identity")
    return dict(binding, status="BOUND", template_file_sha256=_sha(template))


def _reconcile(block, expected, target):
    require(block["raw_type"] == expected["raw_type"] == "ACCEPT"
            and block["event_number"] == expected["event_number"] == target["number"]
            and block["type_line"] == expected["source_type_line"]
            and block["start_line"] == expected["source_eventno_line"]
            and block["section_sha256"] == expected[SECTION] == target["section_expected"]
            and block["condition_sha256"] == expected["condition_expression_decoded_cp950_UTF8_sha256"],
            "different target section")
    counts = {k: v for k, v in expected["source_operations"].items() if k not in ("TYPE", "EventNo", "EVENT")}
    projected = {k: v for k, v in block["action_counts"].items() if k != "Charm"}
    require(counts == projected, "different action counts")
    ids = sorted({int(v) for v in re.findall(r"(?:^|[&,])ITEM!?=([0-9]+)", block["condition"])})
    refs = {k: sorted(set(v)) for k, v in block["item_action_ids"].items()}
    require(dict(refs, predicate_ITEM=ids) == expected["item_numeric_refs"], "different item references")
    flags = block["end_set_flags"]
    projection = expected["end_set_flags"]
    # The catalogue omits multi-operand flags. Keep the discrepancy explicit.
    multi = "EndSetFlg" in expected["has_noninteger_operation_arguments"]
    require((multi and len(flags) > 1 and not projection) or (not multi and flags == projection),
            "unexplained completion projection")
    return ids, projection


def replay_targets(npc_archive, targets, scope):
    raw = Path(npc_archive).read_bytes()
    require(len(raw) == NPC_PRIVATE_ZIP_BYTES and _sha(raw) == NPC_PRIVATE_ZIP_SHA256,
            "private NPC ZIP identity mismatch")
    catalogue, npc, manifest, scripts, blocks, items, item_pins = inventory.load_indexes()
    creates = {tuple(r[:2]): r for r in npc["create_rows"]}
    pins = {r[0]: r for r in npc["source_files"]}
    results, parsed, bindings = [], {}, {}
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        require(len(archive.infolist()) == len(set(archive.namelist())) == NPC_PRIVATE_ZIP_MEMBERS
                and sum(i.file_size for i in archive.infolist()) == NPC_PRIVATE_ZIP_UNCOMPRESSED
                and archive.testzip() is None, "private NPC ZIP integrity mismatch")
        for target in targets:
            path, ordinal = target["script"], target["ordinal"]
            expected = blocks[path, ordinal]
            require(scripts[path]["original_sha256"] == pins[path][2] == expected["source_file_sha"],
                    "different script origin")
            if path not in parsed:
                parsed[path] = parse_event_blocks(_checked_file(archive, pins, path))
                refs = inventory._npc_bindings(path, catalogue, npc, manifest)
                bindings[path] = [_check_binding(archive, b, creates, pins, path, pins[path][2]) for b in refs]
            require(0 <= ordinal < len(parsed[path]), "missing section")
            block = parsed[path][ordinal]
            ids, projection = _reconcile(block, expected, target)
            evaluation = evaluate_condition(block["condition"], target["before"], target["group"])
            results.append(dict(
                index=target["index"], number=target["number"], script=path, ordinal=ordinal,
                group=target["group"], header=target["header"], field30=target["field30"],
                before_sha256=digest(target["before"]), section_sha256=block["section_sha256"],
                source_sha256=pins[path][2], line_span=[block["start_line"], block["end_line"]],
                condition_sha256=block["condition_sha256"], condition_evaluation=evaluation,
                raw_actions=block["actions"], unmapped_lines=block["unmapped_lines"],
                raw_end_set_flags=block["end_set_flags"],
                catalogue_end_set_flags_projection=projection, condition_item_ids=ids,
                npc_bindings=bindings[path], item_crosswalk=inventory._item_crosswalk(target, expected, items)))
    bound = [b for refs in bindings.values() for b in refs]
    unique_ids = {i["item_id"] for r in results for i in r["item_crosswalk"]}
    summary = dict(
        target_count=len(results), unique_scripts=len(parsed),
        unique_sections=len({(r["script"], r["ordinal"]) for r in results}),
        selected_groups=dict(Counter(r["condition_evaluation"]["selected_group_result"] for r in results)),
        create_files=len({b["create_path"] for b in bound}),
        create_blocks=len({(b["create_path"], b["create_ordinal"]) for b in bound}),
        binding_references=sum(len(r["npc_bindings"]) for r in results),
        floors=len({b["floor_id"] for b in bound}),
        map_grid_outside=sum(not b["map_grid"]["coordinate_in_grid"] for b in bound),
        dat_dimension_gaps=sum(not b["dat"]["dimensions_match"] for b in bound),
        unique_items=len(unique_ids), in_both_itemsets=sum(bool(items.get(i) and all(items[i][1:3])) for i in unique_ids),
        unprojected_charm=[r["index"] for r in results if any(a["operation"] == "Charm" for a in r["raw_actions"])],
        unmapped_lines=[r["index"] for r in results if r["unmapped_lines"]],
        multi_flag_projection_differences=[r["index"] for r in results
                                           if r["catalogue_end_set_flags_projection"] != r["raw_end_set_flags"]])
    doc = dict(schema=f"stoneage.quest.{scope}.raw-source-replay.r1",
               sources=dict(npc_zip_sha256=_sha(raw), catalogue=inventory.CATALOGUE_BLOB,
                            npc_index=inventory.NPC_INDEX_BLOB, map_manifest=inventory.MAP_INDEX_BLOB,
                            dat_repair=inventory.REPAIR_BLOB, item_indexes=item_pins,
                            carrier_sha256=npc["original_rar_sha256"], carrier_bytes=npc["original_rar_bytes"]),
               summary=summary, targets=results, limits=limits())
    doc["sha256"] = digest(doc)
    return doc


def limits():
    return dict(community_archive_not_official_retail_authentication=True,
                unsupported_predicates_remain_unknown=True, native_dispatch_or_service_return_proven=False,
                npc_template_binding_is_not_historical_character_authentication=True,
                map_grid_is_not_terrain_or_collision_validation=True,
                itemset_presence_is_not_item_acquisition=True,
                player_save_read_or_write=False, gameplay_enabled=False)


def replay(npc_archive):
    return replay_targets(npc_archive, inventory.pending_targets(), "nonstation")


def main(run=replay):
    parser = argparse.ArgumentParser(description="Inspect the pinned local NPC ZIP without copying it.")
    parser.add_argument("--npc-archive", type=Path, required=True)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = run(args.npc_archive)
    print(json.dumps(result if args.details else {**result["summary"], "sha256": result["sha256"]},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
