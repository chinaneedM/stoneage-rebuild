"""Find explicit post-state candidates for the twelve unresolved multi-endpoint terminals.

Matches are five-field state equality only. A candidate post is not a reply,
a continuous session, a saved successor, or proof of item origin.
"""

from collections import Counter, defaultdict
import argparse
import json

from tools import stoneage_quest_request_multiple_gaps as gaps
from tools import stoneage_quest_request_post_matches as posts
from tools.stoneage_quest_exchange_audit import ROOT, REC, git_blob, require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _targets(gap_doc):
    result = []
    request_segments = []
    for owner in gap_doc["entries"]:
        for request in owner["requests"]:
            request_segments.append({
                "number": owner["number"],
                "key": request["key"],
                "section": request["section"],
                "sample_count": len(request["samples"]),
                "samples": [
                    {
                        key: sample.get(key)
                        for key in (
                            "source", "position", "trace", "field30", "before",
                            "replies", "after_take", "comparison_state", "following",
                            "event2_field30", "last_post",
                        )
                        if key in sample
                    }
                    for sample in request["samples"]
                ],
            })
        for terminal in owner["terminals"]:
            result.append({
                "number": owner["number"],
                "index": terminal["index"],
                "key": terminal["key"],
                "section": terminal["section"],
                "flags": terminal["flags"],
                "before": terminal["before"],
                "status": terminal["status"],
                "field30": None,
                "witness": terminal["witness"],
                "near_count": len(terminal["near"]),
                "other_selections": terminal["other_selections"],
                "matches": [],
            })

    require(len(request_segments) == 5, "request segment count changed")
    require(sum(row["sample_count"] for row in request_segments) == 16, "request sample count changed")
    require(len(result) == 12, "terminal count changed")
    require(
        Counter(row["status"] for row in result) == Counter(
            {"changed": 1, "service_stop": 7, "opening_only": 4}
        ),
        "terminal outcome classes changed",
    )
    require(len({row["index"] for row in result}) == 12, "duplicate terminal opening index")
    return result, request_segments


def _slot_map(state):
    require(isinstance(state, list) and len(state) == 5 and isinstance(state[0], list),
            "invalid five-field state")
    result = {}
    for pair in state[0]:
        require(isinstance(pair, (list, tuple)) and len(pair) == 2, "invalid inventory slot")
        slot, item = pair
        require(type(slot) is int and type(item) is int and slot not in result,
                "invalid or duplicate inventory slot")
        result[slot] = item
    return result


def _optional_before(row):
    before = row.get("before")
    if not (isinstance(before, list) and len(before) == 5 and isinstance(before[0], list)):
        return None
    return _slot_map(before)


def _classify(target, row):
    target_slots = _slot_map(target["before"])
    before_slots = _optional_before(row)
    requested = row.get("requested") or []
    inserted = row.get("inserted") or []
    cleared = row.get("cleared") or []
    require(isinstance(requested, list) and isinstance(inserted, list) and isinstance(cleared, list),
            "invalid transaction fields")
    if requested:
        require(len(inserted) <= len(requested), "more inserted slots than requested items")

    current_step = []
    for slot, item in zip(inserted, requested):
        require(type(slot) is int and type(item) is int, "invalid grant operand")
        if target_slots.get(slot) == item:
            current_step.append([slot, item])

    same_slot_preexisting = []
    if before_slots is not None:
        same_slot_preexisting = [
            [slot, item] for slot, item in target_slots.items()
            if before_slots.get(slot) == item
        ]

    accounted = {slot for slot, _ in current_step}
    accounted.update(slot for slot, _ in same_slot_preexisting)
    unclassified = [
        [slot, item] for slot, item in target_slots.items()
        if slot not in accounted
    ]

    return {
        "source_stop": row.get("stop"),
        "source_trace_sha256": digest(row),
        "post_sha256": digest(row["post"]),
        "requested": requested,
        "inserted": inserted,
        "cleared": cleared,
        "before_available": before_slots is not None,
        "same_slot_preexisting": same_slot_preexisting,
        "current_step_inserted": current_step,
        "unclassified_target_slots": unclassified,
    }


def _locate(filename, position, cache, pins):
    if filename not in cache:
        path = ROOT / REC / filename
        raw = path.read_bytes()
        require(git_blob(raw) == pins[filename], "source file changed after scan")
        cache[filename] = json.loads(raw, object_pairs_hook=posts._unique)
    row = cache[filename]
    for part in position:
        row = row[part]
    return row


def report():
    gap_doc = gaps.report()
    targets, request_segments = _targets(gap_doc)
    scan_targets = [{"index": row["index"], "before": row["before"]} for row in targets]
    pins, _, hits, total_posts = posts._scan(
        (ROOT / REC).glob("STONEAGE-QUEST-REQUEST-*.json"),
        scan_targets,
    )
    target_by_index = {row["index"]: row for row in targets}
    source_cache = {}
    source_targets = defaultdict(list)
    source_rows = {}

    for index, filename, position in hits:
        target = target_by_index[index]
        row = _locate(filename, position, source_cache, pins)
        require("post" in row and serialize(row["post"]) == serialize(target["before"]),
                "post-state candidate no longer matches terminal input")
        match = {
            "source_file": filename,
            "source_blob": pins[filename],
            "position": list(position),
            **_classify(target, row),
        }
        target["matches"].append(match)
        key = serialize([filename, position])
        source_targets[key].append(index)
        source_rows[key] = match

    unique_sources = []
    for key, indices in source_targets.items():
        filename, position = json.loads(key)
        match = source_rows[key]
        unique_sources.append({
            "source_file": filename,
            "source_blob": match["source_blob"],
            "position": position,
            "target_indices": sorted(set(indices)),
            "target_count": len(set(indices)),
            "source_stop": match["source_stop"],
            "source_trace_sha256": match["source_trace_sha256"],
            "before_available": match["before_available"],
            "same_slot_preexisting": match["same_slot_preexisting"],
            "current_step_inserted": match["current_step_inserted"],
            "unclassified_target_slots": match["unclassified_target_slots"],
        })
    unique_sources.sort(key=lambda row: serialize([row["source_file"], row["position"]]))

    match_counts = Counter(len(row["matches"]) for row in targets)
    source_target_counts = Counter(row["target_count"] for row in unique_sources)
    status_counts = Counter(row["status"] for row in targets)
    summary = {
        "request_segments": len(request_segments),
        "request_samples": sum(row["sample_count"] for row in request_segments),
        "terminal_inputs": len(targets),
        "terminal_statuses": {key: status_counts[key] for key in sorted(status_counts)},
        "source_files": len(pins),
        "explicit_post_rows": total_posts,
        "targets_with_post_matches": sum(bool(row["matches"]) for row in targets),
        "target_post_match_links": len(hits),
        "target_match_distribution": {str(key): match_counts[key] for key in sorted(match_counts)},
        "unique_source_positions": len(unique_sources),
        "shared_source_positions": sum(row["target_count"] > 1 for row in unique_sources),
        "source_target_distribution": {str(key): source_target_counts[key]
                                       for key in sorted(source_target_counts)},
        "source_positions_with_current_step_insertions": sum(
            bool(row["current_step_inserted"]) for row in unique_sources
        ),
        "source_positions_with_same_slot_preexisting": sum(
            bool(row["same_slot_preexisting"]) for row in unique_sources
        ),
        "source_positions_with_unclassified_slots": sum(
            bool(row["unclassified_target_slots"]) for row in unique_sources
        ),
        "new_direct_target_replies": 0,
    }

    document = {
        "schema": "stoneage.quest.request.terminal-post-origins.r1",
        "sources": {
            "multiple_gaps_sha256": gap_doc["sha256"],
            "post_manifest_sha256": digest(pins),
            "opening_outcomes_sha256": gaps.outcomes.ROWS_SHA256,
        },
        "summary": summary,
        "request_segments": request_segments,
        "terminal_inputs": targets,
        "unique_source_positions": unique_sources,
        "limits": {
            "exact_match_fields": ["slots", "now", "end", "level", "field17"],
            "field30_included_in_state_match": False,
            "explicit_post_only": True,
            "post_match_is_direct_reply": False,
            "continuous_player_session_proven": False,
            "source_save_readback_proven": False,
            "service_return_inferred": False,
            "new_direct_target_reply_created": False,
            "player_write": False,
            "gameplay_enabled": False,
        },
    }
    document["sha256"] = digest(document)
    return document


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    doc = report()
    output = doc if args.details else {
        "schema": doc["schema"],
        "sha256": doc["sha256"],
        "summary": doc["summary"],
        "limits": doc["limits"],
    }
    print(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
