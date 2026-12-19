"""Cross-check the pinned placement index against recovered PC test inputs.

Only numeric controls and identity evidence are reported. No predicate is
evaluated and neither coordinate representation is given native precedence.
"""
from collections import Counter
from hashlib import sha1, sha256
import json
import re

from tools.stoneage_map_world_airplane_approach import exact_field
from tools.stoneage_map_world_chatroom_approach import require
from tools.stoneage_map_world_regional_overlap import matched_rectangles, placement_rectangle
from tools.stoneage_map_world_regional_transport_frontier import ROOT, WARP, pinned_json
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets


CHAR = ROOT / "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
CHAR_BLOB = "a088b61a3212f7049e7793f587123ffb29bebad7"
EVENT_FOUR = b"LV>64&ENDEV=4"
PORU = ("poru/wpm_500_470_470", "poru/wpm_5509_35_35")


def char_index():
    raw = CHAR.read_bytes()
    require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == CHAR_BLOB, "CHAR01 index drift")
    return json.loads(raw)


def dual_records(index):
    """An index count is not an active NPC count."""
    return [r for r in index["create_rows"] if r[7] is not None and r[8] is not None]


def inspect_pairs(index, npc_dir):
    records = dual_records(index)
    paths = sorted({r[0] for r in records})
    digests = {r[0]: r[2] for r in index["source_files"]}
    checks = Counter()
    for path in paths:
        f = npc_dir / path
        raw = f.read_bytes()
        require(sha256(raw).hexdigest() == digests[path], "dual CREATE identity drift")
        blocks = list(iter_blocks(f))
        for name, ordinal, start, end, digest, floor, _, corner, center, *_ in records:
            if name != path:
                continue
            require(0 <= start < end <= len(raw) and sha256(raw[start:end]).hexdigest() == digest,
                    "dual CREATE byte range drift")
            checks["slice_verified"] += 1
            x, y, w, h = center
            if (w, h) != (1, 1) or corner != [x, y, x, y]:
                checks["index_disagreement"] += 1
                continue
            checks["index_same_point"] += 1
            if not 0 <= ordinal < len(blocks):
                continue
            block = blocks[ordinal]
            coords = [k for k, _ in block if k in (b"borncorner", b"borncenter")]
            if (len(coords) == 2 and placement_rectangle(block) == tuple(corner)
                    and [v for k, v in block if k == b"floorid"] == [str(floor).encode()]):
                checks["parsed_ordinal_same_point"] += 1
    return dict(index_rows=len(index["create_rows"]), dual_rows=len(records), unique_files=len(paths),
                template_counts=dict(Counter(r[11] for r in records)), **checks)


def strict_terms(value):
    """Recognize simple numeric literals only. Reject fragments and compound alternatives."""
    if not value:
        return None
    result = []
    for atom in value.split(b"&"):
        m = re.fullmatch(rb"\s*(LV|ITEM|ENDEV|NOWEV)\s*(!=|<=|>=|<|>|=)\s*([0-9]+)\s*", atom)
        if m is None:
            return None
        key, op, n = m.groups()
        result.append([key.decode("ascii"), op.decode("ascii"), int(n)])
    return result


def audit_gate_sources(npc_dir):
    index = char_index()
    dual = inspect_pairs(index, npc_dir)
    warp = pinned_json(WARP)
    functions = _template_functionsets(npc_dir)
    rows = []
    for seg in warp["source_control_segments"]:
        path = seg["script_path"]
        rule_hash = seg["original_FREE_decoded_cp950_utf8_sha256"]
        same = rule_hash == sha256(EVENT_FOUR).hexdigest()
        if path not in PORU and not same:
            continue
        ref, = (c for c in warp["source_create_references"] if c["original_source_script_path"] == path)
        row, = (r for r in index["create_rows"] if r[0] == ref["source_create_path"]
                and any(t[0] == path for t in r[15]))
        source, script = npc_dir / row[0], npc_dir / path
        raw = source.read_bytes()
        require(sha256(raw).hexdigest() == ref["source_create_sha256"]
                and sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                and sha256(script.read_bytes()).hexdigest() == seg["original_file_sha256"]
                == ref["original_source_script_sha256"]
                and row[5] == ref["floor_id"], "regional CREATE or script drift")
        matches = matched_rectangles(iter_blocks(source), functions, row[5], path)
        data = merge_file(script)
        free = exact_field(data, b"FREE")
        money = exact_field(data, b"MONEY")
        target, = seg["source_warp_coordinate_triples"]
        warp_raw = exact_field(data, b"WARP")
        matched_target = (warp_raw is not None and
                          [x.strip() for x in warp_raw.rstrip(b";").split(b",")] ==
                          [str(x).encode() for x in target])
        exact_free = free is not None and sha256(free).hexdigest() == rule_hash
        match = len(matches) == 1 and matches[0] == (row[1], tuple(row[7] or ()))
        rows.append(dict(script=path, floor=row[5], create=row[0], create_ordinal=row[1],
                         create_slice_sha256=row[4], create_sha256=ref["source_create_sha256"],
                         script_sha256=seg["original_file_sha256"], index_ordinal=ref["source_create_brace_ordinal"],
                         indexed_corner=row[7], indexed_center=row[8], indexed_target=target,
                         parsed_placement_match=match, parsed_target_match=matched_target,
                         exact_free_hash_match=exact_free, indexed_free_sha256=rule_hash,
                         numeric_terms=strict_terms(free) if exact_free else None,
                         literal_level_and_event_four=free == EVENT_FOUR, literal_negative_one=money == b"-1"))
    require(len(rows) == 9 and len({r["script"] for r in rows}) == 9, "gate inventory drift")
    return dict(schema="stoneage.map-world.gate-sources.r1", char_blob=CHAR_BLOB, dual=dual,
                rows=rows, native_coordinate_precedence_verified=False, original_admission_verified=False,
                raw_assets_published=False, new_active_edges=0, newly_verified_floor_ids=[])
