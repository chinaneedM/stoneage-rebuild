"""Join WarpMan CREATE references to the public NPC block index.

Brace ordinals and parsed indices are distinct. The local pass checks all
CREATE file and block digests, then reads only five referenced parameters
for their file hashes. No script text, callbacks or travel are exposed.
"""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from tools import stoneage_quest_request_access as access
from tools.stoneage_character_npc_world_census import PINS as NPC_PINS
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_probe import digest


SHOP = "genout/shop_m.create"
FOCUS = {
    "king/event69_9": [40, 10, 9],
    "genout/wpm_117_6_5": [117, 6, 5],
    "genout/wpm_40_1_8": [40, 1, 8],
    "genout/wpm_40_13_1": [40, 13, 1],
    "genout/wpm_40_12_18": [40, 12, 18],
}
# Local projection of file, parsed index, nullable time, createnum count
# and raw brace end. The public reference has only the brace ordinal.
OBSERVED = "ae227f834ab086857b134d006afcfc06c888b5eb4549cc8e8adb744d70cdd13e"
COUNTS = dict(raw_braces=1669, parsed_blocks=1668, early_brace_ends=7,
              explicit_zero_time=185, missing_time=17, repeated_identical_cap=4, parameter_files=5)


def _data():
    refs = access._load(access.WARP, access.WARP_PIN)["source_create_references"]
    return refs, read(NPC)["create_rows"]


def _join(refs, rows):
    index = indexed(rows)
    owners = {k for k, r in index.items() if r[11] == "npcgen_warpman"}
    require(len(index) == len(rows) and len(owners) == len(refs) == 202, "WarpMan denominator")
    require(index[SHOP, 16][11] == "npcgen_signboard", "shop neighbor")
    joined, pins, scripts, kinds = {}, {}, {}, Counter()
    for ref in refs:
        path, brace = ref["source_create_path"], ref["source_create_brace_ordinal"]
        key = (SHOP, 15) if (path, brace) == (SHOP, 16) else (path, brace)
        require(key in owners and key not in joined, "duplicate or unbound WarpMan reference")
        row = index[key]
        script, sha = ref["original_source_script_path"], ref["original_source_script_sha256"]
        pin = ref["source_create_sha256"]
        require(pins.setdefault(path, pin) == pin and scripts.setdefault(script, sha) == sha
                and row[5:7] == [ref["floor_id"], ref["graphic_alias_numeric"]]
                and row[9] == 1 and row[13] == [["genout/npcgen.template", 11]]
                and row[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", sha]], "WarpMan identity")
        corner, center = row[7:9]
        values = ref["source_borncenter_numbers"]
        if corner:
            require(corner[:2] == corner[2:] and (not center or center == corner[:2] + [1, 1]),
                    "fixed corner")
        require((center is None and (not values if corner else len(values) == 2)) or
                (center and center == values and center[2:] == [1, 1]), "center projection")
        kind = ("corner_and_center" if center else "corner_only") if corner else (
            "unit_center_only" if center else "short_center")
        kinds[kind] += 1
        joined[key] = (ref, row)
    require(set(joined) == owners and len(pins) == 42 and len(scripts) == 188, "owner coverage")
    require(joined[SHOP, 15][0]["source_create_brace_ordinal"] == 16, "shop ordinal")
    return index, joined, pins, dict(kinds)


def _focus(index, joined, frequencies):
    points = []
    for script, position in FOCUS.items():
        require(frequencies[script] == 1, "shared focus script")
        (ref, row), = [v for v in joined.values() if v[0]["original_source_script_path"] == script]
        occupants = []
        for other in index.values():
            if other[5] == position[0]:
                require(other[7] and other[7][:2] == other[7][2:], "unknown focus occupancy")
                if other[7][:2] == position[1:]:
                    occupants.append(other[:2])
        require(occupants == [row[:2]] and row[5] == position[0] and row[7] == position[1:] * 2,
                "focus coordinate conflict")
        points.append(dict(path=script, key=row[:2], brace_ordinal=ref["source_create_brace_ordinal"],
                           source=position.copy(), graphic=row[6], direction=row[10], block_sha256=row[4],
                           script_sha256=ref["original_source_script_sha256"], create_sha256=ref["source_create_sha256"],
                           script_owners=frequencies[script], coordinate_owners=len(occupants)))
    return points


def _spans(raw):
    """Use line delimiters, not an embedded closing byte, for the full block."""
    stream = BytesIO(raw)
    stream.readline()
    start = None
    while line := stream.readline():
        if line.startswith(b"{"):
            start = stream.tell() - len(line)
        elif line.startswith(b"}") and start is not None:
            yield start, stream.tell()
            start = None


def _fields(entries, ref, row):
    fields = dict(entries)
    caps = [int(v) for k, v in entries if k == b"createnum"]
    require(caps in ([1], [1, 1]) and len(entries) - len(fields) == len(caps) - 1, "ambiguous fields")
    center = list(map(int, fields[b"borncenter"].split(b","))) if b"borncenter" in fields else []
    corner = list(map(int, fields[b"borncorner"].split(b","))) if b"borncorner" in fields else None
    require(fields[b"enemy"] == b"npcgen_warpman|file:" + ref["original_source_script_path"].encode()
            and int(fields[b"floorid"]) == row[5] and int(fields[b"graphicname"]) == row[6]
            and int(fields[b"dir"]) == row[10] and corner == row[7]
            and center == ref["source_borncenter_numbers"], "original owner fields")
    return int(fields[b"time"]) if b"time" in fields else None, len(caps)


def _file(root, path, pin):
    source = (root / "data/npc" / path).resolve()
    require(source.is_relative_to(root) and source.is_file(), "missing or external owner source")
    raw = source.read_bytes()
    require(sha256(raw).hexdigest() == pin, "owner source identity")
    return source, raw


def _check(root, index, joined, pins, focus):
    observations, counts = [], Counter()
    for path, pin in sorted(pins.items()):
        file, raw = _file(root, path, pin)
        braces = list(re.finditer(rb"\{[^{}]*\}", raw))
        blocks, spans = list(iter_blocks(file)), list(_spans(raw))
        counts.update(raw_braces=len(braces), parsed_blocks=len(blocks))
        require(len(blocks) == sum(k[0] == path for k in index) and
                ((len(braces), len(blocks)) == (120, 119) if path == SHOP else len(braces) == len(blocks)),
                "CREATE block counts")
        for i, (entries, (start, end)) in enumerate(zip(blocks, spans, strict=True)):
            key = path, i
            row = index[key]
            require(row[2:4] == [start, end] and sha256(raw[start:end]).hexdigest() == row[4],
                    "CREATE block identity")
            if key not in joined:
                continue
            ref = joined[key][0]
            brace = braces[ref["source_create_brace_ordinal"]]
            require(brace.start() == start and brace.end() <= end, "brace and block start")
            time, cap_count = _fields(entries, ref, row)
            counts["early_brace_ends"] += int(bool(raw[brace.end():end].strip()))
            counts["explicit_zero_time"] += int(time == 0)
            counts["missing_time"] += int(time is None)
            counts["repeated_identical_cap"] += int(cap_count == 2)
            observations.append([path, i, time, cap_count, brace.end()])
    for site in focus:
        _file(root, site["path"], site["script_sha256"])
        counts["parameter_files"] += 1
    require(len(observations) == len(joined) and dict(counts) == COUNTS and digest(observations) == OBSERVED,
            "original owner projection")


def _scope(refs, rows, root=None):
    index, joined, pins, kinds = _join(refs, rows)
    frequencies = Counter(r["original_source_script_path"] for r in refs)
    focus = _focus(index, joined, frequencies)
    if root is not None:
        _check(Path(root).resolve(), index, joined, pins, focus)
    changes = [[k[0], ref["source_create_brace_ordinal"], k[1]] for k, (ref, _) in joined.items()
               if ref["source_create_brace_ordinal"] != k[1]]
    summary = dict(owners=len(joined), create_files=len(pins), scripts=len(frequencies),
                   shared_scripts=sum(n > 1 for n in frequencies.values()), floors=len({r["floor_id"] for r in refs}),
                   matching_ordinals=len(joined) - len(changes), ordinal_drift=len(changes), geometry=kinds, **COUNTS)
    return dict(schema="stoneage.quest.request-warp-owners.r1", npc_blob=NPC_PINS[NPC], warp_blob=access.WARP_PIN,
                summary=summary, focus=focus, ordinal_changes=changes, private_projection_sha256=OBSERVED,
                owners_sha256=digest([joined[k] for k in sorted(joined)]),
                limits=dict(all_parameter_files_checked=False, live_presence=False, conditions_evaluated=False,
                            travel_verified=False, topology_changed=False))


def source_scope():
    return _scope(*_data())


def private_check(root):
    return _scope(*_data(), root=root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="optional mixed25 root for read-only CREATE verification")
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
