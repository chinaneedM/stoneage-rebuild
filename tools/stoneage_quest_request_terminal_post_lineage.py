"""Reconstruct known input/within-trial origins for terminal post-state matches.

The earlier post scan found exact five-field matches, but many receipt rows do
not serialize their pre-state. This module binds only the specific matches
whose source probe inputs or preceding rows are pinned and reconstructible.
"""

from collections import Counter, defaultdict
import json

from tools import stoneage_quest_request_branching as branching
from tools import stoneage_quest_request_message_flags as message_flags
from tools import stoneage_quest_request_terminal_post_origins as origins
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _slots(state):
    require(isinstance(state, list) and len(state) == 5 and isinstance(state[0], list),
            "invalid five-field state")
    result = {}
    for pair in state[0]:
        require(isinstance(pair, (list, tuple)) and len(pair) == 2, "invalid slot pair")
        slot, item = pair
        require(type(slot) is int and type(item) is int and slot not in result,
                "invalid or duplicate slot")
        result[slot] = item
    return result


def _branch_context(position, observations, one_input):
    route = observations["6"]["route"]
    held = observations["6"]["held"]
    offers = observations["6"]["offers"]
    cross = observations["cross"]

    if position == ("observations", "6", "controls", "one"):
        row = observations["6"]["controls"]["one"]
        return _post(one_input), row, "branching:6:one-control", "initial_input"

    if position == ("observations", "6", "route", 1):
        row = route[1]
        require(len(route) == 2 and route[0]["stop"] == "return"
                and not route[0]["post"][0] and _same(route[0]["post"][1], [6]),
                "unexpected six-route prefix")
        return route[0]["post"], row, "branching:6:route", "current_contact"

    if position == ("observations", "6", "held"):
        row = held
        require(_same(route[-1]["post"], held["post"])
                and _same(held["post"], offers["2"]["post"]),
                "held/offer is not the same six-route trial")
        return route[-1]["post"], row, "branching:6:route", "same_trial_after_grant"

    if position == ("observations", "6", "offers", "2"):
        row = offers["2"]
        require(_same(route[-1]["post"], row["post"])
                and _same(held["post"], row["post"]),
                "two-item offer does not follow the same route")
        return held["post"], row, "branching:6:route", "same_trial_after_grant"

    if position == ("observations", "6", "offers", "1"):
        row = offers["1"]
        require(_same(_post(one_input), row["post"]), "one-item offer input changed")
        return _post(one_input), row, "branching:6:offer-one", "initial_input"

    if position in (
        ("observations", "cross", "1-6", "rows", 1),
        ("observations", "cross", "2-6", "rows", 1),
    ):
        label = position[2]
        rows = cross[label]["rows"]
        require(len(rows) >= 2 and _same(cross[label]["order"][:2], [61, 62])
                and rows[0]["stop"] == rows[1]["stop"] == "return",
                "unexpected cross route")
        return rows[0]["post"], rows[1], f"branching:cross:{label}", "current_contact"

    raise ValueError(f"unbound branching source position: {position!r}")


def _message_flag_context(position, flags_doc, flag_cases):
    require(len(position) == 2 and position[0] == "observations"
            and type(position[1]) is int, "invalid message-flags position")
    index = position[1]
    require(index < len(flag_cases) and index < len(flags_doc["observations"]),
            "message-flags index outside pinned cases")
    key, tag, state, _party = flag_cases[index]
    row = flags_doc["observations"][index]
    before = _post(state)
    require(_same(before, row["post"]) and not row.get("requested", [])
            and not row.get("inserted", []) and not row.get("cleared", []),
            "message-flags row is not an unchanged preloaded input")
    group = f"message-flags:{key[0]}:{key[1]}:{tag}"
    return before, row, group, "initial_input"


def _lineage(match, target, context):
    before, row, trial_group, relation = context
    require(isinstance(row.get("post"), list) and len(row["post"]) == 5,
            "missing source post state")
    require(_same(row["post"], target["before"]), "source post differs from terminal input")
    require(_same(row.get("requested", []), match["requested"])
            and _same(row.get("inserted", []), match["inserted"])
            and _same(row.get("cleared", []), match["cleared"]),
            "source transaction differs from pinned post scan")
    before_slots = _slots(before)
    after_slots = _slots(target["before"])
    inserted_slots = match["inserted"]
    requested = match["requested"]
    require(len(inserted_slots) <= len(requested), "inserted slots exceed request list")
    inserted = {slot: item for slot, item in zip(inserted_slots, requested)}
    require(len(inserted) == len(inserted_slots), "duplicate inserted slot")
    origins_by_slot = []
    for slot, item in sorted(after_slots.items()):
        if inserted.get(slot) == item:
            origin = "current_step_inserted"
        elif before_slots.get(slot) == item:
            origin = ("prior_step_same_trial" if relation == "same_trial_after_grant"
                      else "preloaded_input")
        else:
            origin = "unclassified"
        origins_by_slot.append(dict(slot=slot, item=item, origin=origin))
    return dict(
        source_file=match["source_file"],
        source_blob=match["source_blob"],
        position=match["position"],
        source_stop=match["source_stop"],
        source_trace_sha256=match["source_trace_sha256"],
        post_sha256=match["post_sha256"],
        target_index=target["index"],
        target_number=target["number"],
        trial_group=trial_group,
        relation=relation,
        before=before,
        after=target["before"],
        requested=requested,
        inserted=inserted_slots,
        cleared=match["cleared"],
        item_origins=origins_by_slot,
        before_reconstructed=True,
    )


def report():
    base = origins.report()
    branch_doc = branching.load_report()
    branch_obs = branch_doc["observations"]
    one_input, = (actor for tag, _site, actor, _field, _opts in branching.controls(6)
                  if tag == "one")
    flags_doc = message_flags.collect()
    flag_cases = list(message_flags._cases(message_flags._targets(), flags_doc["inputs"]))

    rows = []
    empty_matches = []
    for target in base["terminal_inputs"]:
        for match in target["matches"]:
            filename = match["source_file"]
            position = tuple(match["position"])
            if filename == branching.NAME:
                context = _branch_context(position, branch_obs, one_input)
                rows.append(_lineage(match, target, context))
            elif filename == message_flags.NAME:
                context = _message_flag_context(position, flags_doc, flag_cases)
                rows.append(_lineage(match, target, context))
            else:
                require(not target["before"][0] and not match["requested"]
                        and not match["inserted"] and not match["cleared"]
                        and match["source_stop"] == "_rand",
                        "non-branch match is not an empty-inventory random-stop control")
                empty_matches.append(dict(
                    source_file=filename,
                    source_blob=match["source_blob"],
                    position=match["position"],
                    source_stop=match["source_stop"],
                    source_trace_sha256=match["source_trace_sha256"],
                    post_sha256=match["post_sha256"],
                    target_index=target["index"],
                    target_number=target["number"],
                    trial_group=f"empty-control:{filename}:{serialize(match['position'])}",
                    relation="empty_inventory_state_only",
                    before=None,
                    after=target["before"],
                    requested=[],
                    inserted=[],
                    cleared=[],
                    item_origins=[],
                    before_reconstructed=False,
                ))

    rows.extend(empty_matches)
    rows.sort(key=lambda row: (row["target_index"], row["source_file"], serialize(row["position"])))
    require(len(rows) == 14 and len({(r["source_file"], serialize(r["position"])) for r in rows}) == 14,
            "terminal source-position count changed")

    trial_groups = defaultdict(list)
    item_counts = Counter()
    for row in rows:
        trial_groups[row["trial_group"]].append(row)
        item_counts.update(item["origin"] for item in row["item_origins"])
    group_rows = [
        dict(
            trial_group=key,
            source_positions=len(items),
            target_indices=sorted({r["target_index"] for r in items}),
            positions=[dict(source_file=r["source_file"], position=r["position"],
                            target_index=r["target_index"]) for r in items],
        )
        for key, items in sorted(trial_groups.items())
    ]
    require(len(group_rows) == 12, "trial grouping changed")
    require(item_counts == Counter(
        current_step_inserted=7,
        prior_step_same_trial=4,
        preloaded_input=6,
    ), "item lineage totals changed")
    require(len([g for g in group_rows if g["source_positions"] > 1]) == 1
            and next(g for g in group_rows if g["trial_group"] == "branching:6:route")["source_positions"] == 3,
            "six-route positions were not grouped")

    by_target = defaultdict(Counter)
    for row in rows:
        by_target[row["target_index"]].update(item["origin"] for item in row["item_origins"])
    summary = dict(
        terminal_inputs=base["summary"]["terminal_inputs"],
        matched_terminal_inputs=base["summary"]["targets_with_post_matches"],
        target_post_match_links=len(rows),
        unique_source_positions=len(rows),
        trial_groups=len(group_rows),
        multi_position_trial_groups=sum(g["source_positions"] > 1 for g in group_rows),
        positions_in_multi_position_trial_groups=sum(
            g["source_positions"] for g in group_rows if g["source_positions"] > 1
        ),
        empty_inventory_state_matches=len(empty_matches),
        item_slot_occurrences=sum(item_counts.values()),
        item_origins={key: item_counts[key] for key in sorted(item_counts)},
        source_positions_with_current_step_insertions=sum(
            any(x["origin"] == "current_step_inserted" for x in row["item_origins"])
            for row in rows
        ),
        source_positions_with_prior_step_items=sum(
            any(x["origin"] == "prior_step_same_trial" for x in row["item_origins"])
            for row in rows
        ),
        source_positions_with_preloaded_items=sum(
            any(x["origin"] == "preloaded_input" for x in row["item_origins"])
            for row in rows
        ),
        unclassified_item_slots=item_counts.get("unclassified", 0),
        direct_target_replies=0,
    )
    document = dict(
        schema="stoneage.quest.request.terminal-post-lineage.r1",
        sources=dict(
            terminal_post_origins_sha256=base["sha256"],
            branching_blob=branching.BLOB,
            message_flags_blob=message_flags.BLOB,
        ),
        summary=summary,
        source_positions=rows,
        trial_groups=group_rows,
        target_item_origin_counts={str(k): dict(v) for k, v in sorted(by_target.items())},
        limits=dict(
            post_match_is_direct_reply=False,
            continuous_player_session_proven=False,
            source_save_readback_proven=False,
            service_return_inferred=False,
            unclassified_slots_are_not_guessed=True,
            player_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
