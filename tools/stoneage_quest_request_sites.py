"""Match unique REQUEST/ACCEPT numbers to their original PC CREATE records.

Positions, earlier script sections and shared owners are source evidence.
They do not establish dialogue priority, a traversable route or a live NPC.
The optional private pass reads local files and emits numeric metadata only.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_character_npc_world_census import PINS as NPC_PINS
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import GENERATION, PINS, _load
from tools.stoneage_versioned_world_geometry_probe import _four_ints


GRAPHICS = "STONEAGE-CHARACTER-NPC-MODULE-04-SAME-CARRIER-GRAPHIC-FUNCTION-JOIN-R1.json"
ROLES = ("REQUEST", "ACCEPT")
SINK = ("giiru/event/sink/sink.create", 12)
FIXED = "fixed_reference"


def _groups(blocks):
    groups = defaultdict(lambda: defaultdict(list))
    for b in blocks:
        n = b["event_number"]
        if n is not None and n >= 0 and b["raw_type"] in ROLES:
            groups[n][b["raw_type"]].append(b)
    return {n: tuple(g[role][0] for role in ROLES) for n, g in sorted(groups.items())
            if all(len(g[role]) == 1 for role in ROLES)}


def _scripts(cat, groups):
    paths = {b["script_path"] for pair in groups.values() for b in pair}
    scripts = {s["path"]: s for s in cat["source_scripts"] if s["path"] in paths}
    sections = defaultdict(list)
    for b in cat["source_event_blocks"]:
        path = b["script_path"]
        if path not in paths:
            continue
        require(b["source_file_sha"] == scripts[path]["original_sha256"] and b["condition_present"]
                and b["script_block_ordinal"] == len(sections[path]), "script or scan order")
        if b["event_number"] is None:
            require(not b["event_number_literals"] and b["source_eventno_line"] is None,
                    "missing EventNo must not inherit another section's number")
        else:
            require(b["event_number_literals"] == [b["event_number"]]
                    and b["source_eventno_line"] < b["source_type_line"], "ambiguous event number")
        sections[path].append(b)
    require(len(groups) == 28 and len(scripts) == len(sections) == 36
            and sum(map(len, sections.values())) == 216, "unique request scope")
    for path, rows in sections.items():
        controls = scripts[path]["source_control_lines"]
        require(controls["TYPE"] == controls["EVENT"] == len(rows)
                and controls["EventEnd"] == sum(r["source_End_found"] for r in rows)
                and controls["EventNo"] == sum(r["event_number"] is not None for r in rows),
                "source control totals")
    return scripts, sections


def _geometry(row, generation, occupants):
    corner, center = row[7:9]
    key = tuple(row[:2])
    require((corner is None) != (center is None) and row[9] == 1, "birth fields")
    if center is not None:
        require(center[2:] == [1, 1], "non-unit center")
        rect, state = center[:2] * 2, "center_missing_time"
    elif corner[:2] != corner[2:]:
        rect, state = corner, "random_region"
    else:
        rect, state = corner, FIXED
    if state != FIXED:
        g = generation.get(key)
        delay = None if center else 0
        require(g and (g["block_sha256"], g["floor"], g["graphic"], g["direction"], g["role"]) ==
                (row[4], row[5], row[6], row[10], "ExChangeMan")
                and g["birth_rect"] == rect and g["population_cap"] == 1
                and g["time_status"] == ("MISSING" if center else "ZERO") and g["time_value"] == delay
                and g["retained_time_projection"] == delay, "generation projection")
    else:
        require(key not in generation, "unexpected generation source")
    if rect[:2] != rect[2:]:
        return rect, state, []
    others = sorted(k for k in occupants[row[5], *rect[:2]] if k != key)
    if others:
        state = "shared_cell"
    return rect, state, [list(k) for k in others]


def _sites(cat, scripts):
    npc, graphics = read(NPC), read(GRAPHICS)
    require(cat["source"]["original_RAR_sha256"] == npc["original_rar_sha256"] ==
            graphics["original_private_RAR_sha256"] == CARRIER, "carrier identity")
    files = {r[0]: r for r in npc["source_files"]}
    rows, joins = indexed(npc["create_rows"]), indexed(graphics["create_source_rows"])
    require(rows.keys() == joins.keys() and len(rows) == 4985, "graphic join denominator")
    templates = indexed(npc["template_rows"])
    refs = {(r["create_source_path"], r["create_brace_ordinal"]): r
            for r in cat["source_creation_references"] if r["original_script_path"] in scripts}
    generation = {tuple(r["key"]): r for r in _load(GENERATION)["result"]["source_rows"]}
    # Inspect all CREATE rows, including other functions at the same cell.
    occupants = defaultdict(list)
    for key, row in rows.items():
        if (row[7] and row[7][:2] == row[7][2:]) or (row[8] and row[8][2:] == [1, 1]):
            occupants[row[5], *(row[7] or row[8])[:2]].append(key)
    sites = []
    for key, row in sorted(rows.items()):
        if not any(r[0] in scripts for r in row[15]):
            continue
        require(row[11] == "changeevent" and len(row[13]) == len(row[15]) == 1, "ambiguous template")
        path, resolution, script_sha = row[15][0]
        template = tuple(row[13][0])
        require(templates[template][3:5] == ["changeevent", "ExChangeMan"]
                and files[template[0]][2] == cat["source"]["qualifying_template_source_sha256"]
                and resolution == "EXACT_SAME_NPC_SUBTREE_PATH"
                and files[path][2] == script_sha == scripts[path]["original_sha256"], "template or argument")
        # Two extra brace matches precede sink07. Only this exact indexed block
        # can join to brace 14. The private pass checks the byte boundaries.
        if key == SINK:
            require(path == "giiru/event/sink/sink07" and row[4] ==
                    "2fc872b921e1383964f4e1a06c85de9a1ab170933e707c48285d3011282b90ea", "sink07 block")
        raw = 14 if key == SINK else key[1]
        ref = refs.pop((key[0], raw), None)
        require(ref and ref["create_source_sha"] == files[key[0]][2]
                and (ref["original_script_path"], ref["original_script_sha"]) == (path, script_sha)
                and (ref["floorid"], ref["graphic_alias_numeric"], ref["borncenter_numeric"]) ==
                (row[5], row[6], row[8]), "catalogue CREATE linkage")
        join = joins[key]
        require(join[2:4] == ["ExChangeMan", row[6]] and row[6] > 0 and row[10] in range(8)
                and len(join[4]) <= 1, "same-carrier graphic join")
        rect, status, others = _geometry(row, generation, occupants)
        x, y = rect[:2] if rect[:2] == rect[2:] else (None, None)
        sites.append(dict(path=path, key=list(key), raw_brace_ordinal=raw,
                          floor=row[5], x=x, y=y, birth_rect=rect, graphic=row[6], direction=row[10],
                          spr_index_positions=join[4], block_sha256=row[4], script_sha256=script_sha,
                          create_sha256=files[key[0]][2], qualification=status, same_cell=others))
    require(not refs and len(sites) == 39 and Counter(s["path"] for s in sites) ==
            {p: s["create_source_references"] for p, s in scripts.items()}, "all source owners")
    return sites


def _endpoint(block, sections, owners):
    path, ordinal = block["script_path"], block["script_block_ordinal"]
    preceding = sections[path][:ordinal]
    return dict(path=path, ordinal=ordinal, keys=owners[path],
                section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                closed=block["source_End_found"], earlier=[
                    [b["script_block_ordinal"], b["event_number"], b["raw_type"], b["condition_keywords"]]
                    for b in preceding])


def site_report():
    cat = frozen_catalogue()
    groups = _groups(cat["source_event_blocks"])
    scripts, sections = _scripts(cat, groups)
    sites = _sites(cat, scripts)
    owners = defaultdict(list)
    by_key = {}
    for site in sites:
        owners[site["path"]].append(site["key"])
        by_key[tuple(site["key"])] = site["qualification"]
    pairs = []
    for n, pair in groups.items():
        req, acc = [_endpoint(b, sections, owners) for b in pair]
        states = {by_key[tuple(k)] for end in (req, acc) for k in end["keys"]}
        if states == {FIXED}:
            status = "unique_fixed" if len(req["keys"]) == len(acc["keys"]) == 1 else "multiple_fixed"
        else:
            status, = states - {FIXED}
        continuations = [m for m, other in groups.items()
                         if m != n and other[0]["script_path"] == acc["path"]]
        pairs.append(dict(number=n, request=req, accept=acc, qualification=status,
                          same_script=req["path"] == acc["path"], other_requests_at_accept=continuations))
    gaps = [[p, r["script_block_ordinal"], "EventEnd" if not r["source_End_found"] else "EventNo"]
            for p, blocks in sorted(sections.items()) for r in blocks
            if not r["source_End_found"] or r["event_number"] is None]
    summary = dict(numbers=len(pairs), scripts=len(scripts), sections=sum(map(len, sections.values())),
                   create_files=len({r["key"][0] for r in sites}), sites=len(sites),
                   site_states=dict(Counter(r["qualification"] for r in sites)),
                   pair_states=dict(Counter(r["qualification"] for r in pairs)),
                   same_script=sum(p["same_script"] for p in pairs),
                   floors=len({r["floor"] for r in sites}), graphics=len({r["graphic"] for r in sites}),
                   graphic_directions=len({(r["graphic"], r["direction"]) for r in sites}),
                   indexed_spr_sites=sum(bool(r["spr_index_positions"]) for r in sites))
    return dict(schema="stoneage.quest.request-sites.r1", carrier_sha256=CARRIER,
                blobs=dict(catalogue=CATALOGUE_BLOB, npc=NPC_PINS[NPC], graphics=NPC_PINS[GRAPHICS],
                           generation=PINS[GENERATION]), summary=summary, sites=sites, pairs=pairs,
                missing_controls=gaps, limits=dict(native_presence=False, routes=False,
                    unindexed_graphic_means_missing=False, source_order_proves_selection=False,
                    shared_script_proves_successor=False, production_write=False))


@cache
def _fixed_pairs():
    report = site_report()
    by_key = {tuple(s["key"]): s for s in report["sites"]}
    return {p["number"]: json.dumps([by_key[tuple(p[k]["keys"][0])] for k in ("request", "accept")])
            for p in report["pairs"] if p["qualification"] == "unique_fixed"}


def paired_sites(number):
    """Return independent copies in request then accept order, never choose among alternatives."""
    require(type(number) is int and number in _fixed_pairs(), "not a unique fixed pair")
    return tuple(json.loads(_fixed_pairs()[number]))


def _projection(report, rows):
    return dict(schema="stoneage.quest.request-create-checks.r1", sites_sha256=digest(report),
                verified_scripts=report["summary"]["scripts"], columns=[
                    "key", "raw_brace_ordinal", "floor", "birth_rect", "graphic", "direction",
                    "population_cap", "time", "block_sha256"], rows=rows)


def verify_private(data):
    """Check the pinned observation shape and numeric values against public identities."""
    report = site_report()
    # Explicit zeros are an observation on these 34 original records only.
    # Missing values on the five Poru centers must never inherit that zero.
    rows = [[r["key"], r["raw_brace_ordinal"], r["floor"], r["birth_rect"], r["graphic"], r["direction"],
             1, None if r["qualification"] == "center_missing_time" else 0, r["block_sha256"]]
            for r in report["sites"]]
    require(digest(data) == digest(_projection(report, rows)), "CREATE observations")
    return dict(blocks=len(rows), missing_time=sum(r[7] is None for r in rows),
                explicit_zero=sum(r[7] == 0 for r in rows), ordinal_drift=sum(r[0][1] != r[1] for r in rows))


def private_check(root):
    """Verify original argument and block hashes before projecting CREATE numeric fields."""
    root = Path(root).resolve()
    npc = read(NPC)
    index = indexed(npc["create_rows"])
    pins = {r[0]: (r[1], r[2]) for r in npc["source_files"]}
    report = site_report()
    sources, scripts, rows = {}, set(), []
    for site in report["sites"]:
        ref, ordinal = key = tuple(site["key"])
        path = site["path"]
        if path not in scripts:
            checked(root, "data/npc/" + path, pins[path])
            scripts.add(path)
        if ref not in sources:
            name = "data/npc/" + ref
            raw = checked(root, name, pins[ref])
            sources[ref] = raw, list(re.finditer(rb"\{[^{}]*\}", raw)), list(iter_blocks(root / name))
        raw, braces, blocks = sources[ref]
        start, end = index[key][2:4]
        brace = braces[site["raw_brace_ordinal"]]
        block_sha = sha256(raw[start:end]).hexdigest()
        require(brace.start() == start and brace.end() <= end and not raw[brace.end():end].strip()
                and block_sha == site["block_sha256"], "original brace boundaries")
        entries = blocks[ordinal]
        fields = dict(entries)
        require(len(entries) == len(fields) and fields[b"enemy"] == b"changeevent|file:" + path.encode("ascii")
                and (b"borncorner" in fields) != (b"borncenter" in fields), "original CREATE argument")
        if b"borncenter" in fields:
            center = list(_four_ints(fields[b"borncenter"]))
            require(center == index[key][8] and center[2:] == [1, 1], "original center")
            rect = center[:2] * 2
        else:
            rect = list(_four_ints(fields[b"borncorner"]))
        rows.append([list(key), site["raw_brace_ordinal"], int(fields[b"floorid"]), rect,
                     int(fields[b"graphicname"]), int(fields[b"dir"]), int(fields[b"createnum"]),
                     int(fields[b"time"]) if b"time" in fields else None, block_sha])
    require(len(scripts) == 36 and len(sources) == 19, "private source count")
    observed = _projection(report, rows)
    verify_private(observed)
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    data = private_check(args.root) if args.root else site_report()
    print(json.dumps(data if args.root or args.details else data["summary"], sort_keys=True))
