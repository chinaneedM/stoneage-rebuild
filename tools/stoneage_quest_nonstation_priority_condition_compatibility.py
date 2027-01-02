"""Recompute abstract condition compatibility for ten pinned source pairs.

The witness is a constructed logical state. It assumes a successful REQUEST
GetItem operation and pre-existing ACCEPT flags; it is not an observed player
state, dispatch, or server return.
"""
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-NONSTATION-PRIORITY-CONDITION-COMPATIBILITY-20270102.json"
SOURCE_REPORT = "STONEAGE-QUEST-NONSTATION-PRIORITY-REQUEST-ACCEPT-RAW-CONDITIONS-20270102.json"
SOURCE_BLOB = "87c69ca409e2415e0cdb092c6b2bd915dce338c5"


def _read(name):
    return (REC / name).read_bytes()


def _parse(expression):
    groups = []
    for group in expression.split(","):
        terms = []
        for token in group.split("&"):
            import re
            match = re.fullmatch(r"(LV|ENDEV|NOWEV|ITEM|SP)(!=|=|>|<)([0-9]+)", token)
            require(match is not None, "unsupported condition token: " + token)
            terms.append((match.group(1), match.group(2), int(match.group(3))))
        groups.append(terms)
    return groups


def _items(operands):
    result = set()
    for operand in operands or []:
        import re
        match = re.fullmatch(r"([0-9]+)(?:\*([1-9][0-9]*))?", str(operand))
        require(match is not None, "unsupported GetItem operand")
        result.add(int(match.group(1)))
    return result


def _solve(request_expression, accept_expression, request_get):
    request_groups = _parse(request_expression)
    accept_groups = _parse(accept_expression)
    for request_index, request_terms in enumerate(request_groups, 1):
        for accept_index, accept_terms in enumerate(accept_groups, 1):
            lv_min, lv_max, lv_eq = 1, 999, None
            lv_not, sp_not, sp_eq = set(), set(), None
            flags = {"ENDEV": {"yes": set(), "no": set()},
                     "NOWEV": {"yes": set(), "no": set()}}
            request_items_yes, request_items_no = set(), set()
            accept_items_yes, accept_items_no = set(), set()
            conflict = False
            def apply(terms, role):
                nonlocal lv_min, lv_max, lv_eq, sp_eq, conflict
                for field, op, value in terms:
                    if field == "LV":
                        if op == ">":
                            lv_min = max(lv_min, value + 1)
                        elif op == "<":
                            lv_max = min(lv_max, value - 1)
                        elif op == "=":
                            if lv_eq is not None and lv_eq != value:
                                conflict = True
                            lv_eq = value
                        else:
                            lv_not.add(value)
                    elif field == "SP":
                        if op == "=":
                            if sp_eq is not None and sp_eq != value:
                                conflict = True
                            sp_eq = value
                        elif op == "!=":
                            sp_not.add(value)
                        else:
                            conflict = True
                    elif field in ("ENDEV", "NOWEV"):
                        if op == "=":
                            flags[field]["yes"].add(value)
                        elif op == "!=":
                            flags[field]["no"].add(value)
                        else:
                            conflict = True
                    elif field == "ITEM":
                        yes, no = ((request_items_yes, request_items_no)
                                   if role == "request" else
                                   (accept_items_yes, accept_items_no))
                        if op == "=":
                            yes.add(value)
                        elif op == "!=":
                            no.add(value)
                        else:
                            conflict = True
            apply(request_terms, "request")
            apply(accept_terms, "accept")
            if conflict:
                continue
            if lv_eq is not None:
                lv_min, lv_max = max(lv_min, lv_eq), min(lv_max, lv_eq)
            if lv_min > lv_max or any(lv_min <= v <= lv_max for v in lv_not):
                continue
            if sp_eq is not None and sp_eq in sp_not:
                continue
            if any(v in flags["ENDEV"]["no"] for v in flags["ENDEV"]["yes"]):
                continue
            if any(v in flags["NOWEV"]["no"] for v in flags["NOWEV"]["yes"]):
                continue

            # The request condition is checked before its hypothetical grant.
            initial = request_items_yes | (accept_items_yes - request_get)
            if initial & request_items_no:
                continue
            post = initial | request_get
            if post & accept_items_no:
                continue
            if not request_items_yes <= initial or not accept_items_yes <= post:
                continue
            level = lv_eq if lv_eq is not None else lv_min
            return dict(
                request_or_branch=request_index,
                accept_or_branch=accept_index,
                hypothetical_pre_request_state=dict(
                    level=level,
                    endev=sorted(flags["ENDEV"]["yes"]),
                    nowev=sorted(flags["NOWEV"]["yes"]),
                    sp=sp_eq,
                    inventory_item_ids=sorted(initial),
                ),
                assumed_successful_request_getitem_ids=sorted(request_get),
                hypothetical_post_request_inventory_item_ids=sorted(post),
                request_condition_satisfied_before_grant=True,
                accept_condition_satisfied_after_hypothetical_grant=True,
                accept_flags_are_preexisting_not_written_by_request=True,
            )
    return None


def verify():
    doc = json.loads(_read(REPORT))
    source_raw = _read(SOURCE_REPORT)
    require(git_blob(source_raw) == SOURCE_BLOB, "raw-condition source report blob changed")
    source = json.loads(source_raw)
    require(doc["schema"] == "stoneage.quest.nonstation.priority-condition-compatibility.r1"
            and doc["source_raw_condition_report_git_blob"] == SOURCE_BLOB,
            "condition compatibility source pin changed")
    require(len(doc["entries"]) == len(source["entries"]) == 10,
            "priority compatibility denominator changed")

    expected_entries = []
    for row in source["entries"]:
        request_get = _items(row["request"]["actions"].get("GetItem", []))
        witness = _solve(row["request"]["condition"], row["accept"]["condition"], request_get)
        require(witness is not None, "priority condition pair became unsatisfiable")
        predicate = set(row["accept"]["item_numeric_refs"].get("predicate_ITEM", []))
        debit = set(row["accept"]["item_numeric_refs"].get("DelItem", []))
        reward = set(row["accept"]["item_numeric_refs"].get("GetItem", []))
        expected_entries.append(dict(
            target_index=row["target_index"],
            request_script=row["request"]["script"],
            request_ordinal=row["request"]["ordinal"],
            accept_script=row["accept"]["script"],
            accept_ordinal=row["accept"]["ordinal"],
            relation=row["relation"],
            request_getitem_ids=sorted(request_get),
            accept_predicate_item_ids=sorted(predicate),
            accept_del_item_ids=sorted(debit),
            accept_reward_item_ids=sorted(reward),
            request_supplies_accept_predicate_item_ids=sorted(request_get & predicate),
            request_supplies_accept_debit_only_item_ids=sorted(request_get & (debit - predicate)),
            request_supplies_accept_reward_item_ids=sorted(request_get & reward),
            hypothetical_compatibility=witness,
        ))
    require(doc["entries"] == expected_entries, "abstract condition compatibility witnesses changed")
    summary = dict(
        priority_edges=len(expected_entries),
        abstractly_compatible_pairs=sum(
            row["hypothetical_compatibility"]["accept_condition_satisfied_after_hypothetical_grant"]
            for row in expected_entries
        ),
        request_supplies_accept_predicate_item=sum(
            bool(row["request_supplies_accept_predicate_item_ids"]) for row in expected_entries
        ),
        request_supplies_accept_debit_only_item=sum(
            bool(row["request_supplies_accept_debit_only_item_ids"]) for row in expected_entries
        ),
        request_supplies_accept_reward_item=sum(
            bool(row["request_supplies_accept_reward_item_ids"]) for row in expected_entries
        ),
        historical_dispatch_proven=0, service_returns=0, task_completions=0,
    )
    require(doc["summary"] == summary
            and summary == dict(priority_edges=10, abstractly_compatible_pairs=10,
                                request_supplies_accept_predicate_item=7,
                                request_supplies_accept_debit_only_item=2,
                                request_supplies_accept_reward_item=1,
                                historical_dispatch_proven=0, service_returns=0, task_completions=0),
            "condition compatibility summary changed")
    require(doc["limits"]["witness_is_abstract_state_not_observed_player_state"]
            and doc["limits"]["request_getitem_effect_is_assumed_not_verified"]
            and doc["limits"]["accept_required_flags_are_preexisting_not_set_by_request"]
            and doc["limits"]["no_service_dispatch_or_return_proven"]
            and doc["limits"]["no_historical_player_reply_proven"]
            and doc["limits"]["no_task_completion_proven"]
            and doc["limits"]["no_player_save_read_or_write"]
            and not doc["limits"]["gameplay_enabled"],
            "condition compatibility evidence limits changed")
    return doc


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
