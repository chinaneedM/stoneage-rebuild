"""Index explicit replies in derived PC receipts, separately from compact station cells."""
from collections import Counter
import json

from tools.stoneage_quest_nonstation_source_branch_inventory import (
    REC, digest, git_blob, pending_targets, require,
)

MANIFEST = "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
CURATED = "575adfb601ae45d92bc602a2459ae8580d0734801bcc43850ca9ba3585632263"
STATION = ([0, 1], [0, 12, 235])


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate receipt key")
    return obj


def _positions(node, path=()):
    if type(node) is dict:
        if "replies" in node:
            yield path, node
        for key, child in node.items():
            yield from _positions(child, (*path, key))
    elif type(node) is list:
        for i, child in enumerate(node):
            yield from _positions(child, (*path, i))


def _signature(selection, header):
    # Preserve bool/int, slot order and tuple position types across serialization.
    return json.dumps([selection, header], separators=(",", ":"))


def _describe(row, signatures):
    replies = row["replies"]
    if type(replies) is bool:
        return "boolean", False, False
    require(type(replies) is list, "unexpected reply value")
    if not all(k in row for k in ("headers", "selected", "stop")):
        return "nonstandard", False, False
    selected, headers = row["selected"], row["headers"]
    if not replies:
        return "empty", False, False
    require(selected and headers, "populated replies without selection or header")
    first = headers[0]
    key = _signature(selected[0], [0, *first] if len(first) == 2 else first)
    return "populated", key == _signature(*STATION), key in signatures


def inventory(paths, targets, expected=MANIFEST):
    signatures = {_signature([e["ordinal"], e["group"]], e["header"]) for e in targets}
    manifest, positions = {}, {}
    for file in sorted(paths):
        require(file.name not in manifest, "duplicate receipt file")
        data = file.read_bytes()
        manifest[file.name] = git_blob(data)
        doc = json.loads(data, object_pairs_hook=_unique)
        for path, row in _positions(doc):
            kind, station, other = _describe(row, signatures)
            positions[file.name, path] = dict(source=file.name, position=list(path),
                                               blob=manifest[file.name], trace=digest(row), kind=kind,
                                               station_signature=station, nonstation_signature=other)
    require(digest(manifest) == expected, "review changed receipt manifest")
    return manifest, positions


def _curated(manifest, positions):
    from tools import stoneage_quest_request_reply_sources as sources
    from tools import stoneage_quest_request_reply_gaps as gaps

    seen, loaded, pins = set(), {}, {}
    matrix = 0
    for script, module, path, before, field, row, label in sources.observations():
        ref = gaps._locate(loaded, module, path, row)
        key = (ref["source"], tuple(path))
        require(key not in seen and manifest.get(key[0]) == ref["blob"], "duplicate or unpinned observation")
        seen.add(key)
        pins[key[0]] = ref["blob"]
        if ref["kind"] == "matrix":
            gaps._check_station(loaded[module], path, script, before, field, row, label)
            require(key not in positions, "matrix also counted as explicit replies")
            matrix += 1
        else:
            require(ref["kind"] == "record" and key in positions
                    and positions[key]["trace"] == ref["trace"], "different observed source")
            positions[key]["curated"] = True
    require(len(seen) == 425 and matrix == 69 and digest(pins) == CURATED, "different curated scope")
    return matrix


def report():
    manifest, positions = inventory(REC.glob("STONEAGE-QUEST-REQUEST-*.json"), pending_targets())
    matrix = _curated(manifest, positions)
    explicit = [p for p in positions.values() if p["kind"] in ("empty", "populated")]
    remaining = [p for p in explicit if not p.get("curated")]
    require(len(explicit) - len(remaining) + matrix == 425, "curated scope overlaps exceptional positions")
    summary = dict(files=len(manifest), reply_keys=len(positions),
                   by_kind=dict(Counter(p["kind"] for p in positions.values())),
                   compact_matrix=matrix, curated_explicit=len(explicit)-len(remaining),
                   outside_explicit=len(remaining), outside_populated=sum(p["kind"] == "populated" for p in remaining),
                   station_signature=sum(p["station_signature"] for p in explicit),
                   nonstation_signature=sum(p["nonstation_signature"] for p in explicit),
                   outside_station_signature=sum(p["station_signature"] for p in remaining),
                   outside_nonstation_signature=sum(p["nonstation_signature"] for p in remaining))
    return dict(manifest_sha256=MANIFEST, curated_manifest_sha256=CURATED,
                positions_sha256=digest(list(positions.values())), summary=summary,
                positions=list(positions.values()), establishes_reply=False)


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in report().items() if k != "positions"}, sort_keys=True))
