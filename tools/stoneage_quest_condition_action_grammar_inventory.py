"""Inventory exact condition and action syntax across the preserved 1,349-section PC quest catalogue.

The report classifies source syntax only. It does not evaluate predicates, dispatch
NPC sections, execute services, infer NPC interaction order, or mutate player state.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import re

from tools import stoneage_quest_request_index as request_index
from tools import stoneage_quest_service_operand_crosswalk as service_crosswalk
from tools.stoneage_quest_exchange_audit import (
    CARRIER, REPORTS, detail_index, frozen_catalogue, require,
)
from tools.stoneage_quest32_module_audit import CATALOG_BLOB


CONDITION_ATOM = re.compile(
    r"(ITEM|LV|ENDEV|NOWEV|SP|PET)(!=|<=|>=|=|>|<)([0-9]+)(?:-([0-9]+))?(?:\*([0-9]+))?"
)
STRUCTURAL = {"TYPE", "EventNo", "EVENT"}


def _hash(value):
    return sha256(value.encode("utf-8")).hexdigest()


def _parse_condition(expression):
    """Parse only the established literal grammar; retain unsupported token hashes."""
    groups, fields, operators, unsupported = [], Counter(), Counter(), []
    if expression == "":
        return dict(status="empty", groups=[], fields={}, operators={}, unsupported=[])
    for branch_index, branch in enumerate(expression.split(",")):
        terms = []
        if branch == "":
            unsupported.append(dict(branch=branch_index, term=0, token_sha256=_hash(branch)))
            continue
        for term_index, token in enumerate(branch.split("&")):
            match = CONDITION_ATOM.fullmatch(token)
            if match is None or (match.group(4) is not None and match.group(1) != "PET"):
                unsupported.append(dict(branch=branch_index, term=term_index,
                                        token_sha256=_hash(token)))
                continue
            field, operator, primary, secondary, quantity = match.groups()
            fields[field] += 1
            operators[operator] += 1
            terms.append([field, operator, int(primary),
                          int(secondary) if secondary is not None else None,
                          int(quantity) if quantity is not None else None])
        groups.append(terms)
    status = "unsupported" if unsupported else (
        "supported_or" if len(groups) > 1 else "supported_and" if len(groups[0]) > 1 else "supported_atom"
    )
    return dict(status=status, groups=groups, fields=dict(fields),
                operators=dict(operators), unsupported=unsupported)


def _operand_shape(value):
    """Syntactic classification only; values are not interpreted as item/service results."""
    if not isinstance(value, str):
        return "non_text"
    if value == "":
        return "empty"
    if re.fullmatch(r"[0-9]+", value):
        return "integer"
    if re.fullmatch(r"[0-9]+\*[0-9]+", value):
        return "integer_quantity"
    if re.fullmatch(r"[0-9]+(?:,[0-9]+)+", value):
        return "integer_list"
    if re.fullmatch(r"[0-9]+\*[0-9]+(?:,[0-9]+\*[0-9]+)+", value):
        return "integer_quantity_list"
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:,[0-9]+\.[0-9]+\.[0-9]+)*", value):
        return "floor_coordinate_list"
    if "," in value:
        return "comma_delimited_opaque"
    if "&" in value:
        return "conjunctive_opaque"
    if "-" in value:
        return "range_or_hyphenated_opaque"
    return "opaque"


def report():
    catalogue = frozen_catalogue()
    scripts = {row["path"]: row["original_sha256"] for row in catalogue["source_scripts"]}
    blocks = {(row["script_path"], row["script_block_ordinal"]): row
              for row in catalogue["source_event_blocks"]}
    require(catalogue["source"]["original_RAR_sha256"] == CARRIER
            and len(scripts) == 295 and len(blocks) == 1349
            and all(block["source_file_sha"] == scripts[path]
                    for (path, _), block in blocks.items()), "quest catalogue identity changed")

    details, detail_coverage, extra = detail_index(blocks, scripts, include_world27=True)
    conditions = request_index._conditions(blocks, scripts)
    require(len(conditions) == len(set(conditions)) and set(conditions) <= set(blocks),
            "condition source map keys changed")

    condition_rows = []
    condition_status = Counter()
    condition_by_type = defaultdict(Counter)
    field_counts, operator_counts = Counter(), Counter()
    unsupported_examples = []
    for key, block in sorted(blocks.items()):
        detail_q, event, expression, source_report = details.get(key, (None, None, None, None))
        condition_q = None
        if key in conditions:
            condition_q, expression = conditions[key]
        family_binding = ("match" if detail_q == condition_q else
                          "condition_override" if detail_q is not None and condition_q is not None else
                          "condition_only" if condition_q is not None else "detail_only")
        q = condition_q if condition_q is not None else detail_q
        if expression is None:
            status = "missing_detail"
            parsed = dict(groups=[], fields={}, operators={}, unsupported=[])
        else:
            require(_hash(expression) == block["condition_expression_decoded_cp950_UTF8_sha256"],
                    "condition source hash mismatch")
            parsed = _parse_condition(expression)
            status = parsed["status"]
        condition_status[status] += 1
        condition_by_type[block["raw_type"]][status] += 1
        field_counts.update(parsed["fields"])
        operator_counts.update(parsed["operators"])
        if parsed["unsupported"]:
            unsupported_examples.append(dict(
                script=key[0], ordinal=key[1], event_type=block["raw_type"],
                event_number=block["event_number"],
                condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                unsupported=parsed["unsupported"],
            ))
        condition_rows.append(dict(
            script=key[0], ordinal=key[1], family=q, detail_family=detail_q,
            condition_family=condition_q, family_binding=family_binding,
            event_type=block["raw_type"], event_number=block["event_number"],
            condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
            status=status, group_count=len(parsed["groups"]),
            term_count=sum(len(group) for group in parsed["groups"]),
            fields=parsed["fields"], operators=parsed["operators"],
            unsupported_count=len(parsed["unsupported"]),
        ))

    action_rows = []
    action_commands = Counter()
    action_status = Counter()
    action_shapes = Counter()
    action_by_type = defaultdict(Counter)
    action_unparsed_examples = []
    for key, block in sorted(blocks.items()):
        q, event, condition, source_report = details.get(key, (None, None, None, None))
        operations = {name: count for name, count in block["source_operations"].items()
                      if name not in STRUCTURAL and count}
        for command, expected_count in sorted(operations.items()):
            action_commands[command] += expected_count
            operands = []
            status = "missing_detail"
            if q is not None and event is not None:
                try:
                    operands = service_crosswalk._action_operands(q, event, command)
                    status = "operand_found" if operands else "operand_missing"
                except (KeyError, StopIteration, TypeError, ValueError):
                    status = "unsupported_source_schema"
            shapes = [_operand_shape(value) for value in operands]
            shape_counts = Counter(shapes)
            action_shapes.update(shape_counts)
            action_status[status] += 1
            action_by_type[block["raw_type"]][status] += 1
            if status != "operand_found" or len(operands) != expected_count:
                action_unparsed_examples.append(dict(
                    script=key[0], ordinal=key[1], event_type=block["raw_type"],
                    event_number=block["event_number"], command=command,
                    expected_occurrences=expected_count, operand_records=len(operands),
                    status=status, section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                ))
            action_rows.append(dict(
                script=key[0], ordinal=key[1], family=q, event_type=block["raw_type"],
                event_number=block["event_number"], command=command,
                expected_occurrences=expected_count, operand_records=len(operands),
                status=status, operand_shapes=dict(shape_counts),
                section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
            ))

    event_types = dict(Counter(block["raw_type"] for block in blocks.values()))
    require(event_types == {"REQUEST": 81, "ACCEPT": 494, "MESSAGE": 769, "CLEAN": 5},
            "quest event type census changed")
    return dict(
        schema="stoneage.quest.condition-action-grammar-inventory.r1",
        source=dict(carrier_sha256=CARRIER, catalogue_blob=CATALOG_BLOB,
                    scripts=len(scripts), sections=len(blocks), event_types=event_types,
                    detail_sections=len(details), condition_sections=len(conditions),
                    detail_coverage=detail_coverage, additional_commands=extra,
                    report_blobs=REPORTS.copy()),
        condition_summary=dict(status=dict(condition_status),
                               family_binding=dict(Counter(row["family_binding"] for row in condition_rows)),
                               by_event_type={k: dict(v) for k, v in sorted(condition_by_type.items())},
                               fields=dict(field_counts), operators=dict(operator_counts),
                               unsupported_sections=len(unsupported_examples)),
        action_summary=dict(command_occurrences=dict(action_commands),
                            detail_status=dict(action_status),
                            by_event_type={k: dict(v) for k, v in sorted(action_by_type.items())},
                            operand_shapes=dict(action_shapes),
                            unparsed_or_cardinality_mismatch=len(action_unparsed_examples)),
        limits=dict(
            condition_parse_is_syntax_only=True,
            predicate_truth_evaluated=False,
            action_operand_shape_is_not_service_semantics=True,
            npc_dispatch_or_interaction_proven=False,
            service_returns_proven=0,
            player_state_writes_proven=0,
            save_reload_proven=0,
            task_completion_proven=0,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
        condition_rows=condition_rows,
        action_rows=action_rows,
        unsupported_condition_examples=unsupported_examples,
        action_unparsed_examples=action_unparsed_examples,
    )


if __name__ == "__main__":
    import json
    result = report()
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("condition_rows", "action_rows",
                                     "unsupported_condition_examples", "action_unparsed_examples")},
                     ensure_ascii=False, sort_keys=True, indent=2))
