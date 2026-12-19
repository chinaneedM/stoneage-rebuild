"""Read-only location checks for the previously counted conditional map groups.

A script, an indexed spawn, a walked approach and an item grant are different
observations. An approach never executes the script or modifies quest state.
"""
from collections import defaultdict
from hashlib import sha1, sha256
import json

from tools.stoneage_map_world_airplane_approach import exact_field
from tools.stoneage_map_world_chatroom_approach import require, position
from tools.stoneage_map_world_gate_sources import char_index, strict_terms
from tools.stoneage_map_world_priority_ingress_walk import ordinary_reachable
from tools.stoneage_map_world_regional_overlap import placement_rectangle
from tools.stoneage_map_world_regional_transport_frontier import ROOT, WARP, pinned_json
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets

EXCHANGE = ROOT / "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
EXCHANGE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
ITEMS = frozenset((2414, 2417, 2527, 2549, 19621))
EXTRA_WARPS = (
    "genout/wpm_10202_31_13", "poru/wpm_1000_71_49",
    "genout/wpm_200_358_671", "genout/wpm_200_359_671", "genout/wpm_200_73_696",
    "genout/wpm_10913_37_11", "genout/wpm_200_337_653", "genout/wpm_200_316_711",
    "genout/wpm_100_278_325", "genout/wpm_120_19_15", "genout/wpm_811_28_20",
)


# Keep the prior 21201 replay and apply the same finite geometry budget to two
# independently archived PLANNING_BOUND_REACHED sites. This never opens a gate.
BOUNDED_RETRY_WARPS = frozenset((
    "genout/wpm_200_73_696", "genout/wpm_200_316_711", "genout/wpm_100_278_325",
))


def exchange_index():
    raw = EXCHANGE.read_bytes()
    require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == EXCHANGE_BLOB,
            "ExChangeMan catalog drift")
    return json.loads(raw)


def related_blocks(index):
    grouped = defaultdict(list)
    excluded = []
    for row in index["source_event_blocks"]:
        items = ITEMS.intersection(row["item_numeric_refs"].get("GetItem", []))
        end = 4 in row["end_set_flags"]
        if not items and not end:
            continue
        if row["script_path"].startswith("my/"):
            excluded.append(dict(reason="CUSTOM_SCOPE", event_four_literal=end))
            continue
        grouped[row["script_path"]].append(row)
    return grouped, excluded


def event_evidence(raw, row):
    """Match the cataloged EVENT hash within its own physical section."""
    lines = raw.splitlines()
    first = row["source_type_line"] - 1
    require(0 <= first < len(lines), "TYPE line absent")
    label, sep, value = lines[first].strip().partition(b":")
    require(label == b"TYPE" and sep and value.strip() == row["raw_type"].encode(), "TYPE line drift")
    conditions = []
    for line in lines[first + 1:]:
        token = line.strip()
        if token == b"EventEnd" or token.startswith((b"TYPE:", b"EventNo:")):
            break
        if token.startswith(b"EVENT:"):
            conditions.append(line.lstrip()[len(b"EVENT:"):])
    digest = row["condition_expression_decoded_cp950_UTF8_sha256"]
    matched = len(conditions) == 1 and sha256(conditions[0]).hexdigest() == digest
    return dict(ordinal=row["script_block_ordinal"], type=row["raw_type"],
                condition_sha256=digest, condition_hash_matched=matched,
                numeric_terms=strict_terms(conditions[0]) if matched else None,
                relevant_getitem=sorted(ITEMS.intersection(row["item_numeric_refs"].get("GetItem", []))),
                event_four_literal=4 in row["end_set_flags"])


def active_point(blocks, functions, record, script, family):
    hits = []
    for ordinal, block in enumerate(blocks):
        if [v for k,v in block if k == b"floorid"] != [str(record[5]).encode()]:
            continue
        rect = placement_rectangle(block)
        if rect is None or rect[:2] != rect[2:]:
            continue
        for k, value in block:
            if k != b"enemy":
                continue
            name, sep, params = value.partition(b"|")
            template = name.strip().lower()
            if not sep or template != record[11].lower().encode() or functions.get(template) != family:
                continue
            refs = [v.strip() for k, delim, v in (t.partition(b":") for t in params.split(b"|"))
                    if delim and k.strip().lower() == b"file"]
            if refs == [script.encode()]:
                hits.append((ordinal, rect))
    if len(hits) != 1 or hits[0][0] != record[1]:
        return None
    expected = [(k, ",".join(map(str, values)).encode()) for k, values in
                ((b"borncorner", record[7]), (b"borncenter", record[8])) if values is not None]
    if hits[0][1] != placement_rectangle(expected):
        return None
    return MapPosition(record[5], *hits[0][1][:2])


def sources(npc_dir):
    char = char_index()
    index = exchange_index()
    scripts, excluded = related_blocks(index)
    warp = pinned_json(WARP)
    digests = {r[0]: r[2] for r in char["source_files"]}
    functions = _template_functionsets(npc_dir)
    checks = []
    for script in sorted(set(scripts) | set(EXTRA_WARPS)):
        row, = (c for c in char["create_rows"] if any(t[0] == script for t in c[15]))
        ref, = (t for t in row[15] if t[0] == script)
        f = npc_dir / row[0]
        raw = f.read_bytes()
        file = npc_dir / script
        data = file.read_bytes()
        require(sha256(raw).hexdigest() == digests[row[0]] and sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                and sha256(data).hexdigest() == digests[script] == ref[2], "site source identity drift")
        is_warp = script in EXTRA_WARPS
        family = b"warpman" if is_warp else b"exchangeman"
        point = active_point(iter_blocks(f), functions, row, script, family)
        item = dict(script=script, floor=row[5], source_ordinal=row[1], create=row[0],
                    create_sha256=digests[row[0]], create_slice_sha256=row[4], script_sha256=ref[2],
                    placement_verified=point is not None, point=position(point) if point else None)
        if is_warp:
            seg, = (s for s in warp["source_control_segments"] if s["script_path"] == script)
            merged = merge_file(file)
            control = exact_field(merged, b"FREE")
            digest = seg["original_FREE_decoded_cp950_utf8_sha256"]
            target, = seg["source_warp_coordinate_triples"]
            require(seg["original_file_sha256"] == ref[2] and control and sha256(control).hexdigest() == digest,
                    "gate control mismatch")
            actual = exact_field(merged, b"WARP")
            require(actual is not None and [v.strip() for v in actual.rstrip(b";").split(b",")] ==
                    [str(v).encode() for v in target], "gate target mismatch")
            item.update(indexed_target=target, parsed_target_match=True, free_sha256=digest,
                        numeric_terms=strict_terms(control),
                        money_is_negative_one=exact_field(merged, b"MONEY") == b"-1")
        else:
            blocks = scripts[script]
            require(all(r["source_file_sha"] == ref[2] for r in blocks), "event script drift")
            item["blocks"] = [event_evidence(data, r) for r in blocks]
        checks.append(item)
    return checks, excluded


def graph_screen(topology):
    excluded = ordinary_reachable(topology, {5100,1006,2006,3006,4006})
    groups = {k: sorted(ordinary_reachable(topology, {k}) - excluded)
              for k in (500, 5510, 10204, 21001, 21201, 30001, 30015)}
    require(groups[30001] == groups[30015] == list(range(30001, 30017)), "paired region graph drift")
    shared = set(groups[21001]) & set(groups[21201]) & set(groups[5510])
    event_four = set(groups[21001]) | set(groups[21201]) | set(groups[30001]) | set(groups[30015])
    return dict(ordinary_only_outside_birth_and_region=groups,
                shared_across_5510_21001_21201=sorted(shared),
                unique_event_four_candidates=sorted(event_four),
                paired_unique_count=len(groups[30001]), actual_arrival_verified=False)


def bounded_retry_keys(attempts, starts):
    """Retry only exhausted geometry searches, once per physical start."""
    candidates = {}
    for attempt in attempts:
        if attempt["origin_scope"] != "ORDINARY":
            continue
        for detail in attempt["attempts"]:
            if detail["status"] == "PLANNING_BOUND_REACHED":
                key = detail["origin_save"]
                candidates.setdefault(starts[key], key)
    return list(candidates.values())


def verify_control_approaches(facade, independent, ordinary, regional, paid_root, npc_dir, blocked):
    from tools.stoneage_map_world_regional_access import approach
    sites, excluded = sources(npc_dir)
    obstacles = set(blocked)
    obstacles.update(MapPosition(*r["point"]) for r in sites if r["point"])
    for i, row in enumerate(sites):
        row["status"] = "UNRESOLVED_PLACEMENT"
        if not row["placement_verified"]:
            continue
        floor = row["floor"]
        p = MapPosition(*row["point"])
        require(facade.coordinator.topology.is_valid_position(p), "site outside map")
        reg = {k:v for k,v in regional.items() if v.floor_id == floor}
        base = {k:v for k,v in ordinary.items() if v.floor_id == floor}
        require(not (reg and base), "mixed origin scopes")
        row["status"] = "NO_VERIFIED_ORIGIN"
        if not (reg or base):
            continue
        # Different ordinary saves may represent different characters.
        # Never share their state or carry a paid fixture into a village.
        choices = [("REGIONAL_REFERENCE", reg, paid_root)] if reg else [
            ("ORDINARY", {k:base[k]}, facade.continue_game(k)) for k in sorted(
                base, key=lambda k: (max(abs(base[k].x-p.x), abs(base[k].y-p.y)), k))]
        row["approaches"] = []
        for j, (scope, starts, root) in enumerate(choices):
            attempt = approach(facade, independent, starts, root, p, obstacles, f"control-site-{i}-{j}")
            row["approaches"].append(dict(attempt, origin_scope=scope))
            row["status"] = attempt["status"]
            if attempt["status"] in ("ADJACENT_REACHED", "ALREADY_ADJACENT"):
                break
        if row["status"] == "NO_VERIFIED_APPROACH" and row["script"] in BOUNDED_RETRY_WARPS:
            # Keep the initial attempts. No teleport, coordinate substitution, or collision fallback.
            for j, key in enumerate(bounded_retry_keys(row["approaches"], base)):
                attempt = approach(facade, independent, {key:base[key]}, facade.continue_game(key),
                                   p, obstacles, f"control-retry-{i}-{j}", search_limit=131072)
                row["approaches"].append(dict(attempt, origin_scope="ORDINARY", retry_limit=131072))
                row["status"] = attempt["status"]
                if attempt["status"] in ("ADJACENT_REACHED", "ALREADY_ADJACENT"):
                    break
    return dict(schema="stoneage.map-world.gate-approaches.r1", sites=sites, excluded=excluded,
                graph=graph_screen(facade.coordinator.topology), native_execution=False, event_effects_applied=False,
                dialogue_dispatched=False, items_granted=False, new_active_edges=0, newly_verified_floor_ids=[])
