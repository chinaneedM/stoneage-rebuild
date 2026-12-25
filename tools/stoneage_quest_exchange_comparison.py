"""Compare pinned section predicates with the descendant exchange models.

Every section sees the same synthetic state. A branch number is local to a
single expression. No section is selected, no inventory is changed and no
native dispatcher, asset or save is used.
"""
from collections import Counter
from itertools import product
import json

from tools.stoneage_exchangeman_condition_model import (
    ExchangeState, ItemState, PetState, evaluate_event_expression,
)
from tools.stoneage_exchangeman_mutation_model import (
    accept_del_trace, event_add_trace, item_capacity_projection,
)
from tools.stoneage_quest_exchange_audit import (
    amounts, classify_block, detail_index, frozen_catalogue, operands, require,
)

PATHS = {
    "08": tuple(f"sainasu/event/nevent03_{i}" for i in (1, 2, 3)),
    "17": tuple(f"jaruga/event/bait_03{i}2" for i in "abc"),
    "28": ("sainasu/event/nevent02_2",),
}
ORDINALS = {"08": 5, "17": 10, "28": 3}
GROUPS = ("all", "accept", "explicit_item", "omitted_item", "message")


def _load():
    catalogue = frozen_catalogue()
    selected = {(path, i): q for q, paths in PATHS.items() for path in paths
                for i in range(ORDINALS[q])}
    paths = {p for p, _ in selected}
    scripts = {r["path"]: r["original_sha256"] for r in catalogue["source_scripts"]
               if r["path"] in paths}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in catalogue["source_event_blocks"] if b["script_path"] in paths}
    require(scripts.keys() == paths and blocks.keys() == selected.keys(), "script coverage")
    index, _, _ = detail_index(blocks, scripts)
    require(index.keys() == selected.keys(), "section coverage")
    groups = {}
    for key, q in selected.items():
        source, event, _, _ = index[key]
        block = blocks[key]
        require(q == source and block["source_file_sha"] == scripts[key[0]]
                and block["source_End_found"] and event["type"] in ("ACCEPT", "MESSAGE"),
                "comparison source mismatch")
        labels = ["all", event["type"].lower()]
        if classify_block(block) == "ITEM_ONLY_ACCEPT_REVIEW":
            deletion = operands(q, event)["DelItem"].split(",")
            require(amounts(deletion), "unsupported debit")
            labels.append("explicit_item" if amounts(deletion, explicit=True) else "omitted_item")
        groups[key] = labels
    return index, groups


def _state(ids):
    return ExchangeState(level=1, items=tuple(ItemState(i) for i in ids))


def _base(q, i):
    # Independent expectations for each section, including held ones.
    if q == "08":
        thresholds = ((14,), (11, 12, 13), (9, 8, 10), (7, 6, 5), (4, 3, 2, 1))
        for n in range(16):
            expected = [next((j for j, t in enumerate(row, 1) if n >= t), -1)
                        for row in thresholds]
            yield _state([2469 + i] * n), expected
    elif q == "17":
        for x in range(16):
            for y in range(16 - x):
                hits = (x >= 2, x >= 1 and y >= 2, y >= 4)
                yield _state([2591] * x + [2590] * y), [-1] * 6 + [1 if h else -1 for h in hits] + [-1]
    else:
        for n in range(16):
            yield _state([2446] * n), [1 if n >= 10 else -1, 1 if n else -1, 1]


def _branches(expressions, state):
    return [evaluate_event_expression(expr, state) for expr in expressions]


def _base_summary(index, groups):
    totals = {k: Counter() for k in GROUPS}
    reports = {}
    for q, paths in PATHS.items():
        sections = [0] * ORDINALS[q]
        branches, overlaps = Counter(), Counter()
        for i, path in enumerate(paths):
            keys = [(path, n) for n in range(len(sections))]
            expressions = [index[k][2] for k in keys]
            checks = Counter(label for k in keys for label in groups[k])
            for state, expected in _base(q, i):
                values = _branches(expressions, state)
                require(values == expected, f"Q{q} section or expression branch mismatch")
                matched = [n for n, branch in enumerate(values) if branch > 0]
                overlaps[",".join(map(str, matched)) or "none"] += 1
                for n in matched:
                    sections[n] += 1
                    branches[values[n]] += 1
                hits = Counter(label for n in matched for label in groups[keys[n]])
                for label, summary in totals.items():
                    summary.update(checks=checks[label], true=hits[label],
                                   any_states=int(hits[label] > 0), multi_states=int(hits[label] > 1))
        reports["Q" + q] = dict(states=sum(overlaps.values()), by_ordinal=sections,
                                hit_sets=dict(overlaps), first_branch_counts=[
                                    branches[b] for b in range(1, max(branches) + 1)])
    return dict(states=sum(r["states"] for r in reports.values()),
                groups={k: dict(v) for k, v in totals.items()}, reports=reports)


def _certificate_examples(index):
    # One matching certificate, none, or one other certificate. Cap inputs
    # at the largest threshold. These are not frequencies of player states.
    counts = [0] * 10
    sizes = [0] * 11
    for i, path in enumerate(PATHS["17"]):
        expressions = [index[path, j][2] for j in range(10)]
        for x, y, z, cert, p in product(range(3), range(5), range(5), range(3), range(6)):
            token = [] if not cert else [2594 + (i + cert - 1) % 3]
            items = _state([2591] * x + [2590] * y + [2589] * z + token).items
            state = ExchangeState(level=1, items=items, pets=(PetState(560 - i, 1),) * p)
            combo = cert == 1 and p > 0 and p + z >= 5
            expected = [combo and y >= 1, combo, *(cert == 1 and p >= k for k in (4, 3, 2, 1)),
                        x >= 2, x >= 1 and y >= 2, y >= 4, bool(cert)]
            actual = [branch > 0 for branch in _branches(expressions, state)]
            require(actual == expected, "Q17 synthetic certificate or pet overlap")
            sizes[sum(actual)] += 1
            for n, hit in enumerate(actual):
                counts[n] += hit
    return dict(states=sum(sizes), by_ordinal=counts, by_hit_count=sizes)


def _arguments(detail):
    q, event, condition, _ = detail
    actions = operands(q, event)
    require(set(actions) == {"DelItem", "GetItem"}, "unexpected comparison action")
    return f"EVENT:{condition}|DelItem:{actions['DelItem']}|GetItem:{actions['GetItem']}"


def _counterexamples(index):
    path = PATHS["28"][0]
    detail = index[path, 0]
    threshold = int(detail[2].rsplit("*", 1)[1])
    require(operands("28", detail[1]) == {"DelItem": "2446", "GetItem": "2449"}
            and threshold == 10
            and detail[3]["bone_recipe_quantity_mismatch"]["omitted_DelItem_quantity_not_replaced_with_ten"],
            "Q28 omitted quantity drift")
    args = _arguments(detail)
    conditions = [index[path, n][2] for n in range(3)]
    examples = {}
    for label, items in (("single_units", [ItemState(2446)] * 11),
                         ("stack", [ItemState(2446, pile=11)]),
                         ("noncarried", [ItemState(2446, pile=11, carried=False)])):
        carried = [item.item_id for item in items if item.carried]
        padding = [0] * (15 - len(carried))
        state = ExchangeState(level=1, items=tuple(items) + _state(padding).items)
        projected = item_capacity_projection(args, mode=0, event_branch_index=1,
                                             carried_item_ids=carried + padding)
        examples[label] = dict(branches=_branches(conditions, state),
                               net_slots=projected.projected_net_slots, allowed=projected.allowed)
    # The post-delete capacity is an explicit input. No trace reports the
    # actual count removed, successful delivery or rollback.
    common = dict(mode=0, event_branch_index=1, level=1, gold=99,
                  carried_item_ids=[2446] * 11 + [0] * 4, outcomes={"add_item": False})
    checked = event_add_trace(args, **common, post_delete_empty_slots=1)
    ignored = accept_del_trace(args, **common, max_gold=1000000)
    # A starred quantity can exceed the number of occupied slots. Here
    # only one slot would become free even if the entire pile were removed.
    mining = index[PATHS["08"][0], 0]
    packed = ExchangeState(items=(ItemState(2469, pile=14),) + _state([0] * 14).items)
    require(evaluate_event_expression(mining[2], packed) == 1, "Q08 stack predicate")
    full = event_add_trace(_arguments(mining), mode=0, level=1, gold=99, event_branch_index=1,
                           carried_item_ids=[2469] + [0] * 14, post_delete_empty_slots=1)
    traces = {name: dict(success=t["success"], reason=t["reason"], steps=list(t["trace"]))
              for name, t in (("Q28_event_add", checked), ("Q28_accept_del", ignored),
                              ("Q08_one_freed_slot", full))}
    return dict(Q28_eleven_units=examples,
                hypothetical_remaining={rule: 11 - n for rule, n in
                                        (("one", 1), ("threshold", threshold), ("all", 11))},
                traces=traces)


def compare():
    index, groups = _load()
    return dict(scope="descendant_models_synthetic_only",
                base=_base_summary(index, groups), Q17_extended=_certificate_examples(index),
                counterexamples=_counterexamples(index),
                unresolved=["native_section_priority", "native_callback", "implicit_debit_quantity",
                            "actual_delivery", "rollback", "official_deployment"])


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, sort_keys=True))
