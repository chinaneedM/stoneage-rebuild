"""Read-only comparison of the regional WarpMan and ordinary Warp evidence.

Only matched source rectangles count as spatial evidence. A shared source or
target never establishes priority, predicate satisfaction, or native passage.
"""
from hashlib import sha256

from tools.stoneage_map_world_chatroom_approach import require, position
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields, _template_functionsets


def placement_rectangle(block):
    """Accept two distinct position fields only if both specify exactly one identical cell."""
    pairs = [(k, v) for k, v in block if k in (b"borncorner", b"borncenter")]
    fields = dict(pairs)
    if not pairs or len(pairs) != len(fields):
        return None
    values = {}
    for k, raw in fields.items():
        parts = [v.strip() for v in raw.split(b",")]
        if len(parts) != 4 or not all(v.isdigit() for v in parts):
            return None
        values[k] = tuple(map(int, parts))
    if len(fields) == 2:
        x, y, w, h = values[b"borncenter"]
        if (w, h) != (1, 1) or values[b"borncorner"] != (x, y, x, y):
            return None
        return x, y, x, y
    return _rect_from_fields(fields, center_key=b"borncenter", corner_key=b"borncorner")


def matched_rectangles(blocks, functions, floor, script):
    """Use the actual CREATE placement. Numeric filename suffixes are insufficient."""
    matches = []
    for ordinal, block in enumerate(blocks):
        if [v for k, v in block if k == b"floorid"] != [str(floor).encode()]:
            continue
        for key, value in block:
            if key != b"enemy":
                continue
            name, delim, args = value.partition(b"|")
            if not delim or functions.get(name.strip().lower()) != b"warpman":
                continue
            refs = [v.strip() for k, sep, v in (token.partition(b":") for token in args.split(b"|"))
                    if sep and k.strip().lower() == b"file"]
            if refs != [script.encode()]:
                continue
            rect = placement_rectangle(block)
            if rect is not None:
                matches.append((ordinal, rect))
    return matches


def overlaps(edges, floor, rect, target):
    x1, y1, x2, y2 = rect
    found = []
    for edge in edges:
        p = edge.source
        if not edge.active or edge.time_token is not None or p.floor_id != floor:
            continue
        if x1 <= p.x <= x2 and y1 <= p.y <= y2:
            dest = position(edge.destination)
            found.append(dict(source=position(p), destination=dest, same_target=dest == target))
    return found


def screen_region(npc_dir, topology, region):
    data = pinned_json(WARP)
    refs = [c for c in data["source_create_references"] if c["floor_id"] in region]
    functions = _template_functionsets(npc_dir)
    rows = []
    for ref in refs:
        script = ref["original_source_script_path"]
        create = ref["source_create_path"]
        floor = ref["floor_id"]
        create_file, script_file = npc_dir / create, npc_dir / script
        segments = [r for r in data["source_control_segments"] if r["script_path"] == script]
        row = dict(floor=floor, create=create, script=script, index_ordinal=ref["source_create_brace_ordinal"],
                   source_verified=False, active_ordinary_overlaps=[])
        rows.append(row)
        if not create_file.is_file() or not script_file.is_file():
            row["status"] = "SOURCE_ABSENT"
            continue
        require(sha256(create_file.read_bytes()).hexdigest() == ref["source_create_sha256"]
                and sha256(script_file.read_bytes()).hexdigest() == ref["original_source_script_sha256"]
                and all(r["original_file_sha256"] == ref["original_source_script_sha256"] for r in segments),
                "regional source identity drift")
        matches = matched_rectangles(iter_blocks(create_file), functions, floor, script)
        row["matched_rectangles"] = len(matches)
        if len(matches) != 1 or len(segments) != 1 or len(segments[0]["source_warp_coordinate_triples"]) != 1:
            row["status"] = "AMBIGUOUS_OR_UNRESOLVED_BINDING"
            continue
        ordinal, rect = matches[0]
        segment = segments[0]
        target = segment["source_warp_coordinate_triples"][0]
        values = [v.strip() for k, sep, v in (part.partition(b":") for part in merge_file(script_file).split(b"|"))
                  if sep and k.strip() == b"WARP"]
        if len(values) != 1 or [x.strip() for x in values[0].rstrip(b";").split(b",")] != [
                str(n).encode() for n in target]:
            row["status"] = "NON_SINGLE_OR_UNRESOLVED_TARGET"
            continue
        row.update(status="SOURCE_RECT_AND_TARGET_MATCHED", source_verified=True, parsed_ordinal=ordinal,
                   source_rect=rect, target=target, condition_keywords=sorted(segment["source_condition_keywords"]),
                   active_ordinary_overlaps=overlaps(topology.legacy_warps, floor, rect, target))
    return dict(schema="stoneage.map-world.regional-overlap.r1", rows=rows,
                verified_sources=sum(r["source_verified"] for r in rows),
                shared_source_rows=sum(bool(r["active_ordinary_overlaps"]) for r in rows),
                predicates_evaluated=False, native_precedence_verified=False, new_active_edges=0,
                newly_verified_floor_ids=[], raw_assets_published=False)
