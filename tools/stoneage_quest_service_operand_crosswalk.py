"""Join the 241 observed service stops to exact original ACCEPT sections.

This is a source/operand crosswalk only. It never invokes a service or infers
its return, player state, inventory state, or task completion.
"""
from collections import Counter
from hashlib import sha256
import re
import base64
import lzma

from tools import stoneage_quest_delivery_service_evidence as delivery
from tools import stoneage_quest_exchange_audit as audit
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_transfer_evidence as transfers
from tools.stoneage_quest_request_probe import digest as trace_digest

SERVICE_COMMAND = {
    "roster_check": "DelPet",
    "random_item": "GetRandItem",
    "transfer": "NpcWarp",
    "add_pet": "GetPet",
}


def _sha(text):
    return sha256(text.encode("utf-8")).hexdigest()


def _numbers(text):
    return [int(x) for x in re.findall(r"(?<![A-Za-z])\d+", text)]


def _action_operands(q, event, name):
    """Read all source-recorded operands across the original report schemas."""
    if q == "08":
        return [str(cmd["item_id"]) + (f"*{cmd['explicit_quantity']}"
                if cmd.get("explicit_quantity") is not None else "")
                for cmd in next(event[k] for k in ("commands", "actions") if k in event) if cmd["name"] == name]
    if q == "11":
        return [cmd["raw_operand"] for cmd in next(event[k] for k in ("commands", "actions") if k in event) if cmd["name"] == name]
    found = []
    for field in ("commands", "actions", "controls", "extra_controls"):
        if field not in event:
            continue
        raw = event[field]
        if isinstance(raw, dict):
            values = raw.get(name, [])
            found.extend(values if isinstance(values, list) else ([values] if values != [] else []))
            continue
        if not isinstance(raw, list):
            continue
        matched = [row for row in raw if isinstance(row, dict)
                   and row.get("name", row.get("key", row.get("command", row.get("op", row.get("field"))))) == name]
        if not matched:
            continue
        # QUEST09 extra_controls preserve one multi-value service argument as an
        # ordered list; keep that source representation as one JSON operand.
        if field == "extra_controls" and q == "09" and name in ("GetRandItem", "EndSetFlg"):
            values = [value for row in matched for value in row.get("values_in_source_order", [])]
            found.append(",".join(str(value) for value in values))
            continue
        for row in matched:
            if "values_in_source_order" in row:
                found.extend(row["values_in_source_order"])
            elif "raw_operand" in row:
                found.append(row["raw_operand"])
            elif "item_id" in row:
                value = str(row["item_id"])
                if row.get("explicit_quantity") is not None:
                    value += f"*{row['explicit_quantity']}"
                found.append(value)
            elif "value" in row:
                found.append(str(row["value"]))
            elif "numeric_literal" in row:
                found.append(str(row["numeric_literal"]))
            else:
                raise ValueError("unrecognized source operand row: " + repr(row))
    return [str(value) for value in found]


def _comma_ids(operands):
    result = []
    for value in operands:
        tokens = value.split(",")
        if not tokens or any(not re.fullmatch(r"[0-9]+", token) for token in tokens):
            return None
        result.append([int(token) for token in tokens])
    return result


def _warp_points(operands):
    result = []
    for value in operands:
        points = []
        for token in value.split(","):
            match = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", token)
            if not match:
                return None
            points.append([int(match[1]), int(match[2]), int(match[3])])
        result.append(points)
    return result


def _pet_instance_template_index():
    path = audit.ROOT / audit.REC / "STONEAGE-PET-MODULE-10-ORIGINAL-MIXED25-SERVER-TABLES-R1.json"
    raw = path.read_bytes()
    audit.require(audit.git_blob(raw) == "25a37aeb134fb180e322e7dc335029b7374452d8",
                  "PET10 source table receipt changed")
    doc = __import__("json").loads(raw)
    instances = {int(row[1]): dict(line=row[0], instance_id=row[1],
                                  template_id=row[2], pet_flag=row[3], row_sha256=row[4])
                 for row in doc["source_rows"]["enemy.txt"]}
    templates = {int(row[1]): dict(line=row[0], template_id=row[1],
                                  pet_id=row[2], pet_flag=row[3], row_sha256=row[-1])
                 for row in doc["source_rows"]["enemybase.txt"]}
    audit.require(len(instances) == len(doc["source_rows"]["enemy.txt"])
                  and len(templates) == len(doc["source_rows"]["enemybase.txt"]),
                  "duplicate PET10 table key")
    return instances, templates


def _operand_inventory(rows):
    result = {}
    for service in ("add_pet", "random_item"):
        groups = [r for r in rows if r["service"] == service
                  and r["operand_shape"] in ("NUMERIC_ID_SINGLE", "COMMA_NUMERIC_ID_LIST")]
        ids = [n for r in groups for values in r["candidate_id_lists"] for n in values]
        unique = sorted(set(ids))
        result[service] = dict(parseable_groups=len(groups), groups=len([r for r in rows if r["service"] == service]),
                               candidate_occurrences=len(ids), unique_candidate_ids=len(unique),
                               candidate_ids_sha256=trace_digest(unique))
    transfer = [r for r in rows if r["service"] == "transfer"]
    groups = [r for r in transfer if r["operand_shape"] == "FLOOR_X_Y_LIST"]
    points = [p for r in groups for values in r["warp_candidate_points"] for p in values]
    result["transfer"] = dict(parseable_groups=len(groups), groups=len(transfer),
                              point_occurrences=len(points), unique_floor_ids=sorted({p[0] for p in points}),
                              points_sha256=trace_digest(points))
    return result


def _getranditem_source_census():
    path = audit.ROOT / audit.REC / "STONEAGE-QUEST-GETRANDITEM-ITEMSET-JOIN-20270101.json"
    raw = path.read_bytes()
    audit.require(audit.git_blob(raw) == "ddeefea0a7e55c3457bda84edd66b9ec44697de6",
                  "GetRandItem itemset source census changed")
    doc = __import__("json").loads(raw)
    rows = doc["source_sections"]
    index = {(r[0], r[1]): r for r in rows}
    json_module = __import__("json")
    actual_sections_sha = sha256(json_module.dumps(
        rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    candidate_section_shas = {
        str(width): sha256(json_module.dumps(
            [row[:width] for row in rows], ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest()
        for width in range(4, max(len(row) for row in rows) + 1)
    }
    checks = {
        "row_count": len(rows) == 55,
        "unique_source_sections": len(index) == 55,
        "type_counts": Counter(r[2] for r in rows) == Counter({"ACCEPT": 51, "MESSAGE": 4}),
        "matched_numeric_occurrences": doc["census"]["matched_numeric_occurrences"] == 1040,
        "unmatched_numeric_occurrences": doc["census"]["unmatched_numeric_occurrences"] == 0,
        "source_sections_sha256": actual_sections_sha == doc["census"]["source_sections_sha256"],
    }
    audit.require(all(checks.values()), "GetRandItem source census mismatch: " + repr({
        "checks": checks, "actual_rows": len(rows), "unique_rows": len(index),
        "type_counts": dict(Counter(r[2] for r in rows)),
        "matched": doc["census"].get("matched_numeric_occurrences"),
        "unmatched": doc["census"].get("unmatched_numeric_occurrences"),
        "actual_sections_sha256": actual_sections_sha,
        "expected_sections_sha256": doc["census"].get("source_sections_sha256"),
        "candidate_prefix_hashes": candidate_section_shas,
    }))
    return doc, index


def _message_getpet_receipt():
    path = audit.ROOT / audit.REC / "STONEAGE-QUEST-MESSAGE-GETPET-SERVICE-STOPS-20270101.json"
    raw = path.read_bytes()
    audit.require(audit.git_blob(raw) == "29a4ec5efa8833ab81dbf61d21848b3cd380d90d",
                  "MESSAGE GetPet stop receipt changed")
    doc = __import__("json").loads(raw)
    rows = doc["entries"]
    audit.require(len(rows) == 4 and doc["summary"]["primary_service_stops"] == 4
                  and doc["summary"]["service_returns"] == 0
                  and all(r["kind"] == "MESSAGE" and r["primary_stop"] == "_NPC_EventAddPet"
                          and r["service_return_observed"] is False for r in rows)
                  and doc["caller_binding"]["message_stop_to_caller_mapping_verified"] is False
                  and doc["caller_binding"]["message_mode_values_verified"] is False
                  and doc["compiled_candidate_selection"]["out_of_range_possible_for_these_four_lists"] is False
                  and doc["compiled_candidate_selection"]["first_candidate_excluded"] is True,
                  "MESSAGE GetPet stop scope changed")
    return dict(summary=doc["summary"], entries=rows,
                receipt_git_blob=audit.git_blob(raw))


def _o70_delpet_details(blocks, scripts, existing):
    """Add exact DelPet source details from the already accepted O70 pet-handover audit."""
    path = audit.ROOT / audit.REC / "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-27-PET-HANDOVER-QUEST-BRANCHES-R1.json"
    raw = path.read_bytes()
    expected_blob = "0a058e859d08c2a3ee72933193e2983cdf7fec4e"
    audit.require(audit.git_blob(raw) == expected_blob, "O70 DelPet source report changed")
    doc = __import__("json").loads(raw)
    supplemental, overlap = {}, 0
    seen_lines = set()
    for source in doc["source_scripts"]:
        script = source["path"]
        if not script.startswith("extra/event/M_"):
            continue
        audit.require(script in scripts and source["source_sha256"] == scripts[script],
                      "O70 source script identity mismatch")
        for branch in source["branches"]:
            command = branch["command"]
            if command["key"] != "DelPet":
                continue
            type_line = branch["type_line"]
            matches = [(key, block) for key, block in blocks.items()
                       if key[0] == script and block["source_type_line"] == type_line]
            audit.require(len(matches) == 1, "O70 DelPet section is not uniquely keyed")
            key, block = matches[0]
            audit.require(key not in seen_lines, "duplicate O70 DelPet source line")
            seen_lines.add(key)
            condition = branch["event_predicate_literal"]
            audit.require(branch["type_literal"] == block["raw_type"] == "ACCEPT"
                          and branch["source_EventEnd_found"] is True == block["source_End_found"]
                          and sha256(condition.encode("ascii")).hexdigest()
                              == block["condition_expression_decoded_cp950_UTF8_sha256"]
                          and branch["command"]["line"] > type_line
                          and branch["command"]["source_line_sha256"]
                              == next(field["source_line_sha256"] for field in branch["ordered_control_fields"]
                                      if field["key"] == "DelPet"),
                          "O70 DelPet line or predicate identity mismatch")
            controls, source_lines = {}, {}
            for field in branch["ordered_control_fields"]:
                if field["key"] in ("EventNo", "TYPE", "EVENT"):
                    continue
                controls.setdefault(field["key"], []).append(field["value"])
                source_lines[field["key"]] = dict(line=field["line"],
                                                  sha256=field["source_line_sha256"])
            for name, count in block["source_operations"].items():
                if name not in ("EventNo", "TYPE", "EVENT"):
                    audit.require(len(controls.get(name, [])) == count,
                                  "O70 ordered control-field count mismatch")
            audit.require(controls.get("DelPet") == [command["value"]]
                          and source_lines.get("DelPet") == dict(
                              line=command["line"], sha256=command["source_line_sha256"]),
                          "O70 DelPet command and ordered field differ")
            event = dict(type="ACCEPT", event_number=block["event_number"],
                         section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                         controls=controls, operand_source_lines=source_lines)
            detail = ("O70", event, condition, doc)
            if key in existing:
                q, prior_event, prior_condition, _ = existing[key]
                audit.require(prior_condition == condition
                              and _action_operands(q, prior_event, "DelPet") == [command["value"]],
                              "O70 DelPet supplement conflicts with existing detail")
                overlap += 1
            else:
                supplemental[key] = detail
    audit.require(len(seen_lines) == 23, "O70 DelPet source denominator changed")
    return supplemental, dict(source_sections=len(seen_lines), added=len(supplemental),
                              independently_overlapped=overlap, report_git_blob=expected_blob)


def _hougyoku_warp_detail(blocks, scripts, existing):
    """Join the single positive-EventNo WarpNpc section to its accepted original source bridge."""
    path = audit.ROOT / audit.REC / "STONEAGE-INTEGRATION64-HOUGYOKU-SIX-ITEMS-ORIGINAL-SOURCE-R1.json"
    raw = path.read_bytes()
    expected_blob = "e30d42ef610f76b427777318bdc41261e663f7a7"
    audit.require(audit.git_blob(raw) == expected_blob, "Hougyoku original source bridge changed")
    doc = __import__("json").loads(raw)
    source = doc["source"]
    audit.require(source["original_event_script_path"] == "npc/extra/event/hougyoku"
                  and source["original_event_script_sha256"] == scripts["extra/event/hougyoku"]
                  and source["source_NPC_private_archive_sha256"]
                      == "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f",
                  "Hougyoku original script or carrier identity mismatch")
    candidates = [row for row in doc["four_original_TYPE_blocks"]
                  if row["ordinal"] == 0 and row["type"] == "ACCEPT"
                  and row["event_number_literal"] == "45"]
    audit.require(len(candidates) == 1, "Hougyoku positive ACCEPT source is ambiguous")
    source_row = candidates[0]
    matches = [(key, block) for key, block in blocks.items()
               if key == ("extra/event/hougyoku", 0)]
    audit.require(len(matches) == 1, "Hougyoku catalogue section is missing")
    key, block = matches[0]
    audit.require(block["source_type_line"] == source_row["source_TYPE_line"]
                  and block["event_number"] == int(source_row["event_number_literal"])
                  and block["raw_type"] == source_row["type"]
                  and block["condition_expression_decoded_cp950_UTF8_sha256"]
                      == __import__("hashlib").sha256(next(
                          cmd["numeric_literal"] for cmd in source_row["commands"]
                          if cmd["op"] == "EVENT").encode("ascii")).hexdigest(),
                  "Hougyoku TYPE, EventNo or condition identity mismatch")
    commands, source_lines = [], {}
    for row in source_row["commands"]:
        commands.append(dict(name=row["op"], raw_operand=row["numeric_literal"]))
        source_lines[row["op"]] = dict(line=row["line"], sha256=row["source_line_utf8_sha256"])
    counts = Counter(row["name"] for row in commands)
    expected_operations = {name: count for name, count in block["source_operations"].items()
                           if name not in ("EventNo", "TYPE")}
    audit.require(dict(counts) == expected_operations
                  and source_lines["NpcWarp"]["line"] == 14
                  and source_lines["NpcWarp"]["sha256"] == "36deac718930bbdd9d1a82ada81999ff4ea5317906e134838af46d0cf400446f",
                  "Hougyoku original command or NpcWarp line identity mismatch")
    detail = ("11", dict(type="ACCEPT", event_number=45, commands=commands,
                         operand_source_lines=source_lines, detail_source_label="INTEGRATION64"),
              next(cmd["numeric_literal"] for cmd in source_row["commands"] if cmd["op"] == "EVENT"),
              doc)
    if key in existing:
        audit.require(existing[key][2] == detail[2]
                      and _action_operands(existing[key][0], existing[key][1], "NpcWarp")
                          == _action_operands(detail[0], detail[1], "NpcWarp"),
                      "Hougyoku source detail conflicts with existing report")
        return {}, dict(source_sections=1, added=0, independently_overlapped=1,
                        report_git_blob=expected_blob)
    return {key: detail}, dict(source_sections=1, added=1, independently_overlapped=0,
                               report_git_blob=expected_blob)



def _original_source_replay_details(blocks, scripts, existing):
    """Join 77 independently replayed private source sections to the frozen catalogue."""
    path = audit.ROOT / audit.REC / "STONEAGE-QUEST-SERVICE-OPERAND-ORIGINAL-SOURCE-REPLAY-20270102-R1.lzma.b64"
    raw = path.read_bytes()
    expected_blob = "7bae275df3aaadd800e56f27e3abc755b007a220"
    audit.require(audit.git_blob(raw) == expected_blob,
                  "original service source replay receipt changed")
    compact = lzma.decompress(base64.b64decode(raw, validate=True))
    audit.require(sha256(compact).hexdigest()
                  == "6953fcf072a944bfe622de2ca1b604d5d38116cc36e013d64cc3db0b90646c83",
                  "original service source replay payload digest changed")
    doc = __import__("json").loads(compact)
    audit.require(doc["v"] == 1
                  and doc["a"] == [995176,
                      "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f", 2205]
                  and len(doc["f"]) == 32 and len(doc["s"]) == 77,
                  "original service source replay scope changed")
    file_paths = {}
    for row in doc["f"]:
        audit.require(len(row) == 2 and row[0] in scripts
                      and row[0] not in file_paths and row[1] == scripts[row[0]],
                      "original service source file identity mismatch")
        file_paths[row[0]] = row[1]
    command_names = {"R": "GetRandItem", "P": "GetPet", "D": "DelPet", "W": "NpcWarp"}
    supplemental, seen, overlap = {}, set(), 0
    for row in doc["s"]:
        audit.require(len(row) == 5, "malformed original source replay section")
        file_index, ordinal, condition, section_sha, raw_commands = row
        audit.require(type(file_index) is int and 0 <= file_index < len(doc["f"]),
                      "original source replay file index")
        script = doc["f"][file_index][0]
        key = (script, ordinal)
        audit.require(key not in seen and key in blocks, "missing or duplicate replay section")
        seen.add(key)
        block = blocks[key]
        audit.require(block["raw_type"] == "ACCEPT" and block["source_End_found"]
                      and block["source_file_sha"] == scripts[script]
                      and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == section_sha
                      and _sha(condition) == block["condition_expression_decoded_cp950_UTF8_sha256"],
                      "original replay section does not match frozen source catalogue")
        commands, source_lines = [], {}
        counts = Counter()
        for command in raw_commands:
            audit.require(len(command) == 4 and command[0] in command_names,
                          "unqualified original replay operation")
            name, line, operand, line_sha = command_names[command[0]], command[1], command[2], command[3]
            audit.require(type(line) is int and line > block["source_type_line"]
                          and type(operand) is str and operand
                          and re.fullmatch(r"[0-9a-f]{64}", line_sha),
                          "malformed original replay operand row")
            commands.append(dict(name=name, raw_operand=operand))
            source_lines[name] = dict(line=line, sha256=line_sha)
            counts[name] += 1
        expected_service_ops = {name: count for name, count in block["source_operations"].items()
                                if name in SERVICE_COMMAND.values()}
        audit.require(commands and dict(counts) == expected_service_ops
                      and [x["line"] for x in source_lines.values()]
                          == sorted(x["line"] for x in source_lines.values()),
                      "original replay operation cardinality or order mismatch")
        event = dict(type="ACCEPT", event_number=block["event_number"],
                     section_sha256=section_sha, commands=commands,
                     operand_source_lines=source_lines,
                     detail_source_label="ORIGINAL-SOURCE-REPLAY-R1")
        detail = ("11", event, condition, doc)
        if key in existing:
            prior_q, prior_event, prior_condition, _ = existing[key]
            audit.require(prior_condition == condition
                          and all(_action_operands(prior_q, prior_event, name)
                                  == _action_operands("11", event, name)
                                  for name in counts),
                          "original replay conflicts with an existing detail")
            overlap += 1
        else:
            supplemental[key] = detail
    audit.require(len(seen) == 77, "original replay section denominator changed")
    return supplemental, dict(source_sections=len(seen), added=len(supplemental),
                               independently_overlapped=overlap,
                               report_git_blob=expected_blob)

def report():
    cat = audit.frozen_catalogue()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in cat["source_event_blocks"]}
    scripts = {r["path"]: r["original_sha256"] for r in cat["source_scripts"]}
    details, coverage, extra = audit.detail_index(blocks, scripts)
    supplemental, o70_coverage = _o70_delpet_details(blocks, scripts, details)
    details.update(supplemental)
    hougyoku, hougyoku_coverage = _hougyoku_warp_detail(blocks, scripts, details)
    details.update(hougyoku)
    original_replay, replay_coverage = _original_source_replay_details(blocks, scripts, details)
    details.update(original_replay)
    coverage = dict(coverage, o70_delpet_source_sections=o70_coverage["source_sections"],
                   o70_delpet_details_added=o70_coverage["added"],
                   o70_delpet_details_overlapped=o70_coverage["independently_overlapped"],
                   hougyoku_warp_source_sections=hougyoku_coverage["source_sections"],
                   hougyoku_warp_details_added=hougyoku_coverage["added"],
                   hougyoku_warp_details_overlapped=hougyoku_coverage["independently_overlapped"],
                   original_replay_source_sections=replay_coverage["source_sections"],
                   original_replay_details_added=replay_coverage["added"],
                   original_replay_details_overlapped=replay_coverage["independently_overlapped"])
    evidence = delivery.report()
    missing_details = [
        (stop["script"], stop["ordinal"], stop["group"], stop["service"])
        for stop in evidence["entries"]
        if (stop["script"], stop["ordinal"]) not in details
    ]
    audit.require(not missing_details,
                  "missing exact source sections for service groups: " + repr(missing_details))
    rows = []
    seen = set()
    for stop in evidence["entries"]:
        key = (stop["script"], stop["ordinal"])
        group_key = (*key, stop["group"])
        audit.require(group_key not in seen, "duplicate service target group")
        seen.add(group_key)
        block = blocks.get(key)
        detail = details.get(key)
        audit.require(block is not None and detail is not None,
                      f"missing exact source section: {key}; block={block is not None}; detail={detail is not None}; service={stop['service']}")
        q, event, condition, source_report = detail
        command = SERVICE_COMMAND[stop["service"]]
        operands = _action_operands(q, event, command)
        operand_line = event.get("operand_source_lines", {}).get(command)
        if operand_line is None and "operand_source_line" in event:
            operand_line = dict(line=event["operand_source_line"],
                                sha256=event["operand_source_line_sha256"])
        audit.require(event["type"] == "ACCEPT"
                      and event.get("event_number", event.get("event_no")) == block["event_number"]
                      and block["source_End_found"]
                      and block["source_file_sha"] == scripts[stop["script"]]
                      and event.get("section_sha256", block["source_section_decoded_cp950_normalized_UTF8_sha256"])
                          == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                      and _sha(condition) == block["condition_expression_decoded_cp950_UTF8_sha256"],
                      "source section identity mismatch")
        audit.require(operands and block["source_operations"].get(command) == len(operands),
                      "service command absent or operand count differs")
        audit.require(all(type(v) is str and v != "" for v in operands),
                      "empty or non-text operand")
        comma_ids = _comma_ids(operands) if stop["service"] in ("random_item", "add_pet") else None
        warp_points = _warp_points(operands) if stop["service"] == "transfer" else None
        if stop["service"] == "transfer":
            operand_shape = "FLOOR_X_Y_LIST" if warp_points is not None else "UNPARSED"
        elif stop["service"] in ("random_item", "add_pet"):
            operand_shape = ("UNPARSED" if comma_ids is None else
                             "NUMERIC_ID_SINGLE" if all(len(values) == 1 and "," not in value
                                                         for value, values in zip(operands, comma_ids, strict=True))
                             else "COMMA_NUMERIC_ID_LIST")
        else:
            operand_shape = "PET_CONDITION_OPERAND"
        rows.append(dict(
            script=stop["script"], ordinal=stop["ordinal"], group=stop["group"],
            section_sha256=stop["section"],
            source_file_sha256=block["source_file_sha"],
            detail_source=event.get("detail_source_label", q),
            operand_source_line=operand_line["line"] if operand_line else None,
            operand_source_line_sha256=operand_line["sha256"] if operand_line else None,
            event_number=block["event_number"], event_type=event["type"],
            condition_sha256=_sha(condition),
            condition_numeric_literals=_numbers(condition),
            service=stop["service"], command=command,
            command_occurrences=block["source_operations"][command],
            operand_sha256=_sha("\n".join(operands)),
            operand_utf8_bytes=sum(len(v.encode("utf-8")) for v in operands),
            operand_count=len(operands), operand_shape=operand_shape,
            candidate_id_lists=comma_ids, warp_candidate_points=warp_points,
            player_destination_verified=False, npc_position_effect_verified=False,
            operand_numeric_literals=[n for v in operands for n in _numbers(v)],
            prior_observation_count=len(stop["observations"]),
            observation_sources=[v["source"] for v in stop["observations"]],
            service_return_observed=False, destination_observed=False,
            player_write=False, task_completion=False,
        ))
    rand_census, rand_sections = _getranditem_source_census()
    rand_section_keys = set()
    for row in rows:
        if row["service"] != "random_item":
            continue
        source = rand_sections.get((row["script"], row["ordinal"]))
        source_match = (source is not None and source[2] == "ACCEPT"
                        and source[3] == row["event_number"]
                        and source[4] == row["condition_sha256"])
        operand_match = source is not None and source[5] == row["operand_sha256"]
        audit.require(source_match and operand_match,
                      "GetRandItem source section or operand mismatch: " + repr({
                          "key": (row["script"], row["ordinal"], row["group"]),
                          "source_present": source is not None,
                          "source_type": source[2] if source else None,
                          "source_event_number": source[3] if source else None,
                          "row_event_number": row["event_number"],
                          "source_condition_sha256": source[4] if source else None,
                          "row_condition_sha256": row["condition_sha256"],
                          "source_operand_sha256": source[5] if source else None,
                          "row_operand_sha256": row["operand_sha256"],
                          "operand_shape": row["operand_shape"],
                      }))
        audit.require(source[7] == 0 or row["operand_shape"] == "UNPARSED",
                      "malformed GetRandItem source token was silently normalized")
        row["itemset_candidate_source_verified"] = True
        row["itemset_source_table_sha256"] = rand_census["source"]["selected_item_table"]["sha256"]
        row["itemset_source_section_candidate_occurrences"] = source[6]
        rand_section_keys.add((row["script"], row["ordinal"]))
    random_rows = [r for r in rows if r["service"] == "random_item"]
    random_candidate_sum = sum(rand_sections[k][6] for k in rand_section_keys)
    all_accept_sections = {key for key, value in rand_sections.items() if value[2] == "ACCEPT"}
    message_sections = {key for key, value in rand_sections.items() if value[2] == "MESSAGE"}
    unmatched_accept_sections = all_accept_sections - rand_section_keys
    unmatched_accept_candidate_occurrences = sum(rand_sections[k][6] for k in unmatched_accept_sections)
    message_candidate_occurrences = sum(rand_sections[k][6] for k in message_sections)
    source_row_candidate_occurrences = sum(value[6] for value in rand_sections.values())
    census_candidate_occurrences = rand_census["census"]["numeric_candidate_occurrences"]
    candidate_occurrence_delta = source_row_candidate_occurrences - census_candidate_occurrences
    audit.require(len(random_rows) == 76 and len(rand_section_keys) == 39
                  and random_candidate_sum == 859
                  and len(all_accept_sections) == 51 and len(unmatched_accept_sections) == 12
                  and unmatched_accept_candidate_occurrences == 154
                  and len(message_sections) == 4 and message_candidate_occurrences == 40
                  and source_row_candidate_occurrences == 1053
                  and census_candidate_occurrences == 1040
                  and candidate_occurrence_delta == 13,
                  "GetRandItem service/source coverage or census row-sum discrepancy changed: " + repr({
                      "service_groups": len(random_rows),
                      "matched_accept_sections": len(rand_section_keys),
                      "matched_candidate_occurrences": random_candidate_sum,
                      "unmatched_accept_sections": sorted(unmatched_accept_sections),
                      "unmatched_accept_candidate_occurrences": unmatched_accept_candidate_occurrences,
                      "message_sections": sorted(message_sections),
                      "message_candidate_occurrences": message_candidate_occurrences,
                      "source_row_candidate_occurrences": source_row_candidate_occurrences,
                      "census_candidate_occurrences": census_candidate_occurrences,
                      "candidate_occurrence_delta": candidate_occurrence_delta,
                      "unexpected_sections": sorted(rand_section_keys - all_accept_sections),
                  }))
    instances, templates = _pet_instance_template_index()
    for row in rows:
        if row["service"] != "add_pet":
            row["pet_instance_candidates"] = []
            continue
        candidates = []
        for group in row["candidate_id_lists"] or []:
            mapped = []
            for instance_id in group:
                instance = instances.get(instance_id)
                template = templates.get(instance["template_id"]) if instance else None
                mapped.append(dict(instance_id=instance_id,
                                   instance_line=instance["line"] if instance else None,
                                   instance_row_sha256=instance["row_sha256"] if instance else None,
                                   template_id=instance["template_id"] if instance else None,
                                   template_line=template["line"] if template else None,
                                   template_row_sha256=template["row_sha256"] if template else None,
                                   resolved=bool(instance and template)))
            candidates.append(mapped)
        row["pet_instance_candidates"] = candidates
    prior_rows = decisions.report()["entries"]
    prior_by_key = {(r["script"], r["ordinal"], r["group"]): r for r in prior_rows}
    audit.require(len(prior_rows) == len(prior_by_key) == 63, "prior service decision scope changed")
    expected_stops = {
        "roster_check": "_NPC_PetLvCheckType2",
        "random_item": "_NPC_RandItemGet",
        "add_pet": "_NPC_EventAddPet",
    }
    overlap = Counter()
    prior_debits = Counter()
    for row in rows:
        key = (row["script"], row["ordinal"], row["group"])
        prior = prior_by_key.get(key)
        if prior is None:
            row["prior_compiled_stop"] = None
            continue
        audit.require(prior["section"] == row["section_sha256"]
                      and prior["stop"] == expected_stops[row["service"]]
                      and prior["status"] in ("team_stop", "service_stop")
                      and prior["debit"] in ("not_entered", "returned_without_clear", "slot_cleared"),
                      "prior compiled stop does not match exact service group")
        row["prior_compiled_stop"] = dict(
            stop=prior["stop"], status=prior["status"], debit=prior["debit"],
            phase_count=len(prior["scans"]), scans_sha256=trace_digest(prior["scans"]),
            service_return_observed=False, post_state_observed=False,
        )
        overlap[row["service"]] += 1
        prior_debits[prior["debit"]] += 1
    audit.require(overlap == Counter({"roster_check": 12, "random_item": 34, "add_pet": 17})
                  and len(prior_by_key.keys() & seen) == 63
                  and prior_debits == Counter({"not_entered": 32, "slot_cleared": 26,
                                               "returned_without_clear": 5}),
                  "prior compiled-stop overlap changed")
    transfer_rows = transfers.report()["entries"]
    transfer_by_key = {(r["script"], r["ordinal"], r["group"]): r for r in transfer_rows}
    audit.require(len(transfer_rows) == len(transfer_by_key) == 69
                  and all(r["service"] == "transfer" for r in rows if
                          (r["script"], r["ordinal"], r["group"]) in transfer_by_key),
                  "transfer-prefix crosswalk scope changed")
    transfer_keys = {(r["script"], r["ordinal"], r["group"]) for r in rows if r["service"] == "transfer"}
    audit.require(set(transfer_by_key) <= transfer_keys, "unmatched prior transfer-prefix group")
    transfer_overlap = 0
    for row in rows:
        key = (row["script"], row["ordinal"], row["group"])
        prior_transfer = transfer_by_key.get(key)
        if row["service"] == "transfer":
            row["transfer_prefix"] = None if prior_transfer is None else dict(
                section=prior_transfer["section"], prior=prior_transfer["prior"],
                requested=prior_transfer["requested"], stop=prior_transfer["stop"],
                cleared_count=sum(len(v["removed"]) for v in prior_transfer["results"].values()),
                result_tags=sorted(prior_transfer["results"]))
            if prior_transfer is not None:
                audit.require(prior_transfer["section"] == row["section_sha256"]
                              and prior_transfer["stop"] == transfers.inputs.SERVICE
                              and prior_transfer["results"].keys() == {"ordinary", "factory", "insert"},
                              "transfer-prefix section or stop mismatch")
                transfer_overlap += 1
        else:
            row["transfer_prefix"] = None
    transfer_unmatched = [r for r in rows if r["service"] == "transfer" and r["transfer_prefix"] is None]
    audit.require(transfer_overlap + len(transfer_unmatched) == 70,
                  "transfer-prefix join denominator changed")
    counts = dict(Counter(r["service"] for r in rows))
    audit.require(len(rows) == len(seen) == 241
                  and counts == {"roster_check": 78, "random_item": 76,
                                 "transfer": 70, "add_pet": 17},
                  "service crosswalk scope changed")
    message_stops = _message_getpet_receipt()
    return dict(schema="stoneage.quest.service-operand-crosswalk.r1",
                message_getpet_summary=message_stops["summary"],
                message_getpet_entries=message_stops["entries"],
                message_getpet_receipt_git_blob=message_stops["receipt_git_blob"],
                source_evidence_sha256=evidence["sha256"],
                catalogue_scripts=len(scripts), catalogue_sections=len(blocks),
                matched_source_sections=len(details), detail_coverage=coverage,
                additional_command_counts=extra, target_groups=len(rows),
                services=counts, getranditem_source_join=dict(
                    service_groups=len(random_rows), source_sections=len(rand_section_keys),
                    source_census_sections=len(rand_sections), source_census_accept_sections=len(all_accept_sections),
                    source_census_message_sections=len(message_sections),
                    unrepresented_accept_sections=len(unmatched_accept_sections),
                    unrepresented_accept_section_keys=sorted(unmatched_accept_sections),
                    unmatched_accept_candidate_occurrences=unmatched_accept_candidate_occurrences,
                    message_source_sections=len(message_sections),
                    message_candidate_occurrences=message_candidate_occurrences,
                    source_candidate_occurrences=random_candidate_sum,
                    source_row_candidate_occurrences=source_row_candidate_occurrences,
                    census_candidate_occurrences=census_candidate_occurrences,
                    candidate_occurrence_delta=candidate_occurrence_delta,
                    source_itemset_table_sha256=rand_census["source"]["selected_item_table"]["sha256"],
                    source_candidate_ids_sha256=rand_census["census"]["candidate_ids_sha256"],
                    source_sections_sha256=rand_census["census"]["source_sections_sha256"],
                    itemset_source_verified_groups=sum(r["service"] == "random_item" and r.get("itemset_candidate_source_verified", False) for r in rows)),
                transfer_prefix_overlap=transfer_overlap,
                transfer_prefix_unmatched=[dict(script=r["script"], ordinal=r["ordinal"], group=r["group"], event_number=r["event_number"], section=r["section_sha256"]) for r in transfer_unmatched],
                prior_compiled_stop_overlap=dict(overlap),
                operand_shapes=dict(Counter(r["operand_shape"] for r in rows)),
                operand_inventory=_operand_inventory(rows),
                warp_point_candidates=sum(len(points) for r in rows for points in (r["warp_candidate_points"] or [])),
                prior_debit_observations=dict(prior_debits), rows_sha256=delivery.digest(rows),
                limits=dict(service_returns=0, destinations=0, player_writes=0,
                            completed_tasks=0, original_native_runtime=False),
                rows=rows)


if __name__ == "__main__":
    import json
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
