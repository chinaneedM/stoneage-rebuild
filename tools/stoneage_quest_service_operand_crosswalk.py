"""Join the 241 observed service stops to exact original ACCEPT sections.

This is a source/operand crosswalk only. It never invokes a service or infers
its return, player state, inventory state, or task completion.
"""
from collections import Counter
from hashlib import sha256
import json
import re

from tools import stoneage_quest_delivery_service_evidence as delivery
from tools import stoneage_quest_exchange_audit as audit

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
    """Read all source-recorded operands without collapsing repeated commands."""
    if q == "08":
        return [str(cmd["item_id"]) + (f"*{cmd['explicit_quantity']}"
                if cmd.get("explicit_quantity") is not None else "")
                for cmd in event["commands"] if cmd["name"] == name]
    if q == "09":
        if name in ("GetRandItem", "EndSetFlg"):
            rows = [row for row in event.get("extra_controls", [])
                    if row.get("name") == name]
            if not rows:
                return []
            values = [value for row in rows for value in row.get("values_in_source_order", [])]
            return [__import__("json").dumps(values, separators=(",", ":"))]
        return [cmd["raw_operand"] for cmd in event.get("commands", [])
                if cmd["name"] == name]
    if q == "11":
        return [cmd["raw_operand"] for cmd in event["commands"] if cmd["name"] == name]
    if q == "WORLD09":
        raw = event["commands"]
        values = raw.get(name, [])
        return list(values) if isinstance(values, list) else [values]
    raw = next((event[k] for k in ("commands", "actions", "controls") if k in event), None)
    if isinstance(raw, dict):
        values = raw.get(name, [])
        return list(values) if isinstance(values, list) else [values]
    if isinstance(raw, list):
        values = []
        for row in raw:
            command_name = row.get("name", row.get("command", row.get("op", row.get("field"))))
            if command_name == name:
                operand = row.get("raw_operand", row.get("operand", row.get("value", row.get("numeric_literal"))))
                if operand is not None:
                    values.append(str(operand))
        return values
    raise ValueError("source report has no recognized command collection: " + q + " keys=" + repr(sorted(event)))


def _operand_shape(value):
    """Describe syntax only; never interpret a value as a successful service result."""
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        parsed = None
        valid_json = False
    else:
        valid_json = True
    if valid_json and isinstance(parsed, list):
        return "json_nested_array" if any(isinstance(x, (list, dict)) for x in parsed) else "json_array"
    if valid_json and isinstance(parsed, dict):
        return "json_object"
    if re.fullmatch(r"-?\d+", value):
        return "integer_literal"
    if "," in value:
        return "comma_delimited"
    return "opaque_literal"


def report():
    cat = audit.frozen_catalogue()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in cat["source_event_blocks"]}
    scripts = {r["path"]: r["original_sha256"] for r in cat["source_scripts"]}
    details, coverage, extra = audit.detail_index(blocks, scripts, include_world27=True)
    evidence = delivery.report()
    rows = []
    seen = set()
    for stop in evidence["entries"]:
        key = (stop["script"], stop["ordinal"])
        group_key = (*key, stop["group"])
        audit.require(group_key not in seen, "duplicate service target group")
        seen.add(group_key)
        block = blocks.get(key)
        detail = details.get(key)
        audit.require(block is not None and detail is not None, f"missing exact source section: script={key[0]} ordinal={key[1]} block={block is not None} detail={detail is not None}")
        q, event, condition, source_report = detail
        command = SERVICE_COMMAND[stop["service"]]
        operands = _action_operands(q, event, command)
        condition_sha = (event.get("condition_sha256") if condition is None else _sha(condition))
        audit.require(event["type"] == "ACCEPT"
                      and event.get("event_number", event.get("event_no")) == block["event_number"]
                      and block["source_End_found"]
                      and block["source_file_sha"] == scripts[stop["script"]]
                      and event.get("section_sha256", block["source_section_decoded_cp950_normalized_UTF8_sha256"])
                          == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                      and condition_sha == block["condition_expression_decoded_cp950_UTF8_sha256"],
                      "source section identity mismatch")
        audit.require(operands and len(operands) == 1
                      and block["source_operations"].get(command) == 1,
                      "service command occurrence differs: "
                      + stop["script"] + "#" + str(stop["ordinal"])
                      + " service=" + stop["service"] + " command=" + command
                      + " operand_records=" + str(len(operands))
                      + " catalogue_occurrences=" + str(block["source_operations"].get(command))
                      + " source=" + q)
        audit.require(all(type(v) is str and v != "" for v in operands),
                      "empty or non-text operand")
        rows.append(dict(
            script=stop["script"], ordinal=stop["ordinal"], group=stop["group"],
            section_sha256=stop["section"],
            source_file_sha256=block["source_file_sha"],
            event_number=block["event_number"], event_type=event["type"],
            condition_sha256=condition_sha,
            condition_numeric_literals=_numbers(condition) if condition is not None else [],
            service=stop["service"], command=command,
            command_occurrences=block["source_operations"][command],
            operand_sha256=_sha("\\n".join(operands)),
            operand_utf8_bytes=sum(len(v.encode("utf-8")) for v in operands),
            operand_count=len(operands),
            operand_numeric_literals=[n for v in operands for n in _numbers(v)],
            operand_shape=_operand_shape(operands[0]),
            prior_observation_count=len(stop["observations"]),
            observation_sources=[v["source"] for v in stop["observations"]],
            service_return_observed=False, destination_observed=False,
            player_write=False, task_completion=False,
        ))
    counts = dict(Counter(r["service"] for r in rows))
    operand_shapes = dict(Counter(r["operand_shape"] for r in rows))
    service_operand_shapes = {service: dict(Counter(r["operand_shape"] for r in rows if r["service"] == service))
                              for service in sorted(counts)}
    observation_sources = dict(Counter(source for row in rows for source in row["observation_sources"]))
    service_observation_sources = {
        service: dict(Counter(source for row in rows if row["service"] == service
                              for source in row["observation_sources"]))
        for service in sorted(counts)
    }
    audit.require(len(rows) == len(seen) == 241
                  and counts == {"roster_check": 78, "random_item": 76,
                                 "transfer": 70, "add_pet": 17},
                  "service crosswalk scope changed")
    return dict(schema="stoneage.quest.service-operand-crosswalk.r1",
                source_evidence_sha256=evidence["sha256"],
                catalogue_scripts=len(scripts), catalogue_sections=len(blocks),
                matched_source_sections=len(details), detail_coverage=coverage,
                additional_command_counts=extra, target_groups=len(rows),
                services=counts, operand_shapes=operand_shapes,
                service_operand_shapes=service_operand_shapes,
                observation_sources=observation_sources,
                service_observation_sources=service_observation_sources,
                rows_sha256=delivery.digest(rows),
                limits=dict(service_returns=0, destinations=0, player_writes=0,
                            completed_tasks=0, original_native_runtime=False),
                rows=rows)


if __name__ == "__main__":
    import json
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
