"""Compare 23 unresolved openings to the pinned reply corpus and separate gap ledger.

Only observed source positions enter the scan. An equal state or a matching
sequence alone is never proof of a returned reply, grant, or session.
"""
from collections import Counter, defaultdict
import json

from tools import stoneage_quest_nonstation_source_branch_inventory as inventory
from tools import stoneage_quest_request_opening_outcomes as openings
from tools import stoneage_quest_request_reply_gaps as gaps
from tools import stoneage_quest_request_reply_sources as sources
from tools import stoneage_quest_request_multiple_status as multiple
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _pending(station):
    doc = openings.report(status="opening_only")
    rows = [e for e in doc["entries"] if ("site" in e) == station]
    require(len(doc["entries"]) == 72 and len(rows) == (45 if station else 27)
            and all(not e["witnesses"] and e["status"] == "opening_only" for e in rows),
            "opening-only scope drift")
    return doc, rows


def _gap_rows():
    doc, rows = _pending(False)
    table = {e["index"]: e for e in rows if e["index"] not in (11, 32, 53, 54)}
    targets = inventory.pending_targets()
    require(list(table) == [e["index"] for e in targets], "non-station pending indices")
    ledger = gaps.report()
    by_index = {e["index"]: e for e in ledger["entries"]}
    refs, counts, differences = [], Counter(), Counter()
    for t in targets:
        entry, gap = table[t["index"]], by_index[t["index"]]
        for key in ("index", "number", "script", "ordinal", "group", "before", "header", "field30", "section"):
            expected = t["section_expected" if key == "section" else key]
            require(_same(expected, entry[key]) and _same(expected, gap[key]), "target/gap drift: " + key)
        require(_same(gap["min_ordinary_fields"], t["min_ordinary_fields"]), "ordinary difference drift")
        links = []
        for kind in ("comparisons", "expectations", "other_selections"):
            require(len(gap[kind]) == t[kind], "gap coverage drift")
            counts[kind] += len(gap[kind])
            for row in gap[kind]:
                diff = row["differences"]
                require(set(diff) <= set(openings.FIELDS), "unexpected field")
                if kind != "other_selections":
                    require(diff, "exact input in comparison or expectation")
                    differences[str(len(diff))] += 1
                links.append(dict(kind=kind, source=row["source"], position=row["position"],
                                  trace=row["trace"], differences=diff))
        refs.extend(links)
        entry.update(source_references=links, comparison_count=t["comparisons"],
                     expectation_count=t["expectations"], other_selection_count=t["other_selections"],
                     direct_witness_count=len(entry["witnesses"]))
    unique = len({(r["source"], tuple(r["position"])) for r in refs})
    summary = dict(comparison_count=counts["comparisons"], expectation_count=counts["expectations"],
                   other_selection_count=counts["other_selections"], source_reference_occurrences=len(refs),
                   unique_source_positions=unique, repeated_source_position_occurrences=len(refs)-unique,
                   comparison_difference_field_counts=dict(differences))
    pins = dict(pending_targets_blob=inventory.TARGETS_BLOB, reply_gaps_sha256=ledger["sha256"],
                opening_outcomes_sha256=doc["scope_sha256"], unresolved_sha256=doc["sha256"])
    return list(table.values()), pins, summary


def _classify(target, path, before, field, row, section, label):
    selected, replies = row["selected"], row["replies"]
    first = selected[0] if selected else None
    pair = type(first) is list and len(first) == 2
    header = gaps._header(row)
    checks = dict(same_five_fields=_same(before, target["before"]), same_script=path == target["script"],
                  same_ordinal=pair and _same(first[0], target["ordinal"]),
                  same_group=pair and _same(first[1], target["group"]),
                  same_header=_same(header, target["header"]), same_field30=_same(field, target["field30"]),
                  same_section=section is not None and _same(section, target["section"]))
    identity = all(checks.values())
    if not replies:
        kind = "none"
    elif _same(replies, [4, 1]) or _same(replies, [32, 4, 1]):
        kind = "accepted_sequence"
    else:
        kind = "decline" if _same(replies, [8]) else "other"
    post = row.get("post")
    complete = (row.get("stop") == "return" and type(post) is list and len(post) == 5
                and len(selected)-1 == len(replies) == len(row["headers"]))
    direct = identity and complete and kind != "none" and label == ""
    return dict(**checks, exact_target_input_identity=identity, reply_class=kind,
                direct_input_response=direct, direct_accept_response=direct and kind == "accepted_sequence",
                direct_decline_response=direct and kind == "decline", source_label=label,
                source_script=path, source_selected=first, source_header=header, source_section=section,
                source_state_sha256=digest(before), source_field30=field, source_replies=replies,
                source_stop=row.get("stop"), source_post_sha256=digest(post) if post is not None else None)


def scan(cohort, targets, pins, summary):
    blocks = {multiple._key(b): b for b in frozen_catalogue()["source_event_blocks"]}
    by_state = defaultdict(list)
    for t in targets:
        block = blocks[t["script"], t["ordinal"]]
        require(block["raw_type"] == "ACCEPT" and _same(block["event_number"], t["number"])
                and _same(block[multiple.SECTION], t["section"]), "opening catalogue drift")
        by_state[serialize(t["before"])].append(t)

    loaded, seen, manifest, matches, kinds = {}, set(), {}, [], Counter()
    for path, module, position, before, field, row, label in sources.observations():
        ref = gaps._locate(loaded, module, position, row)
        if ref["kind"] == "matrix":
            gaps._check_station(loaded[module], position, path, before, field, row, label)
        require(ref["kind"] in ("matrix", "record"), "unexpected observation source")
        kinds[ref["kind"]] += 1
        key = (ref["source"], tuple(position))
        require(key not in seen, "duplicate reply source position")
        seen.add(key)
        require(ref["blob"] and manifest.setdefault(ref["source"], ref["blob"]) == ref["blob"],
                "conflicting source pin")
        for target in by_state[serialize(before)]:
            first = row["selected"][0] if row["selected"] else None
            section = None
            if type(first) is list and len(first) == 2 and type(first[0]) is int:
                section = blocks.get((path, first[0]), {}).get(multiple.SECTION)
            matches.append(dict(target_index=target["index"], target_number=target["number"],
                                target_script=target["script"], source=ref["source"], source_kind=ref["kind"],
                                source_blob=ref["blob"], source_position=position, source_trace_sha256=ref["trace"],
                                **_classify(target, path, before, field, row, section, label)))

    require(len(seen) == 425, "review changed reply corpus")
    matches.sort(key=lambda r: (r["target_index"], r["source"], serialize(r["source_position"])))
    identities = Counter(r["target_index"] for r in matches if r["exact_target_input_identity"])
    for target in targets:
        target["exact_input_identity_match_count"] = identities[target["index"]]
    summary.update(target_count=len(targets), opening_only_count=len(targets),
                   direct_witness_count=sum(len(t["witnesses"]) for t in targets),
                   exact_input_identity_match_count=sum(identities.values()),
                   curated_reply_source_positions=sum(kinds.values()), unique_reply_source_positions=len(seen),
                   source_kinds=dict(kinds), source_files=len(manifest), five_field_match_links=len(matches),
                   targets_with_five_field_matches=len({r["target_index"] for r in matches}),
                   cross_script_state_matches=sum(not r["same_script"] for r in matches),
                   same_script_matches=sum(r["same_script"] for r in matches),
                   same_section_matches=sum(r["same_section"] for r in matches),
                   field30_mismatches=sum(not r["same_field30"] for r in matches),
                   exact_target_input_identities=sum(identities.values()),
                   direct_input_responses=sum(r["direct_input_response"] for r in matches),
                   direct_accept_responses=sum(r["direct_accept_response"] for r in matches),
                   direct_decline_responses=sum(r["direct_decline_response"] for r in matches))
    require(not summary["direct_input_responses"], "new reply requires independent review")
    pins.update(quest_catalogue_blob=inventory.CATALOGUE_BLOB, reply_source_manifest=manifest,
                reply_source_manifest_sha256=digest(manifest))
    doc = dict(schema=f"stoneage.quest.{cohort}.exact-reply-matches.r1", sources=pins, summary=summary,
               targets=targets, matches=matches, limits=dict(
                   source_scope="curated observations only", comparison_is_direct_witness=False,
                   exact_identity_requires_script_block_group_header_and_all_six_state_fields=True,
                   expectation_is_observation=False, other_selection_is_target_reply=False,
                   service_stop_is_success=False, cross_trial_state_is_continuous_session=False,
                   native_dispatch_or_service_return_proven=False, player_save_read_or_write=False,
                   five_field_state_match_is_not_direct_reply=True, cross_script_state_match_is_not_direct_reply=True,
                   independent_trial_is_not_continuous_player_session=True, service_stop_is_not_successful_response=True,
                   direct_accept_response_created=False, service_return_inferred=False, player_write=False,
                   gameplay_enabled=False))
    doc["sha256"] = digest(doc)
    return doc


def report():
    targets, pins, summary = _gap_rows()
    summary["unresolved_targets"] = len(targets)
    return scan("nonstation", targets, pins, summary)


def checked(actual, document):
    if document is not None:
        require(serialize(actual) == serialize(document), "exact reply report drift")
    require(actual["sha256"] == digest({k: v for k, v in actual.items() if k != "sha256"}), "digest drift")
    return actual


def verify(document=None):
    return checked(report(), document)


def print_summary(doc):
    print(json.dumps(dict(summary=doc["summary"], sha256=doc["sha256"],
                          manifest_sha256=doc["sources"]["reply_source_manifest_sha256"]), sort_keys=True))


if __name__ == "__main__":
    print_summary(verify())
