"""Census the same cell and its eight neighbors at every village target.

Keep all source placements, including competing records. The old five
opposite pairs are a checked subset only. DAT event bits identify a cell,
never its destination. No character, movement, event or service runs.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_gate_handler as handler
from tools.stoneage_dat_probe import EVENT_MASK, MAP_READ_FLAG, MAP_SEE_FLAG, parse_dat
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

chart = handler.chart
FLOORS = handler.MAPS
CLIENT = "4488175a7332831df4c22c43c31af95aa21e93bd928957c535bb5d6edc2089a8"
TABLE_ONLY = "913d81d5fec0d6b7eb227f5c306b879b976a7f1643aa936e0475c54bd5a7e1da"
INPUT = "179c21bde66768f2575224c514a0fd75df9b6de3ff15ab58bf7164059fe19240"
OBS = "bdf38dd28b603660194ee6e71d4e9727e57bd83202c6cc8e19b54db6c0ac1c26"


def _sources():
    sites = chart._sources()
    require(len(sites) == 46 and {e.destination[0] for e, *_ in sites} == set(FLOORS), "village scope")
    # Parse before the classic graph chooses a winner at competing origins.
    access = chart.prior.home.access
    text = access._text(access.GEOMETRY_REPORT_REF, "41d900714e2b302e4563ed7399fa7b20d7ad9a7b")
    exits = defaultdict(list)
    for line in text.splitlines():
        if line.startswith("MATERIALIZABLE_WARP|"):
            fields = access._fields(line, "MATERIALIZABLE_WARP")
            p, q = (access._point(access._position(fields[k])) for k in ("source", "destination"))
            if p[0] in FLOORS:
                require(fields["conditional_time"] == "0", "unexpected conditional exit")
                exits[p].append((int(fields["placement"]), q))
    rows = chart.prior.crossing._sources()[0]
    keys = {k for _, _, k, _ in sites}
    selection = {k: r for k, r in rows.items() if r[5] in FLOORS or k in keys}
    counts = Counter()
    for r in selection.values():
        require(r[9] == 1, "unresolved CREATE count")
        if r[11] == "npcgen_warp":
            require(r[7] and r[7][:2] == r[7][2:] and r[13] == [[chart.TEMPLATE, 21]],
                    "unbound warp placement")
            if r[5] in FLOORS:
                counts[r[5], *r[7][:2]] += 1
    require(len(selection) == 300 and len(keys) == 46 and len(exits) == 107
            and counts == {p: len(v) for p, v in exits.items()}
            and len({n for v in exits.values() for n, _ in v}) == sum(counts.values()) == 111,
            "incomplete CREATE census")
    return sites, dict(exits), selection


def _window(p):
    floor, x, y = p
    return {(floor, x+dx, y+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


def _private(root, sites, exits, selection, window):
    handler._grids(root)
    fields = [line.split(b":") for line in checked(root, "data/map/mapwarp.txt", chart.prior.TABLE).splitlines()]
    chart.prior._rows(fields, [])
    table = Counter()
    extra = []
    for line, (_, tag, source, target, _) in enumerate(fields, 1):
        p, q = (tuple(map(int, raw.split(b","))) for raw in (source, target))
        code = chart.prior.CODES[tag.decode("ascii")]
        if p[0] in FLOORS and p not in exits:
            extra.append((line, p, q, code))
        elif p[0] in FLOORS or p[0] in chart.CLIENT:
            table[p, q, code] += 1
    expected = Counter((p, q, 3) for p, matches in exits.items() for _, q in matches)
    expected.update((e.source, e.destination, chart.prior.CODES[tag]) for e, tag, *_ in sites)
    require(table == expected and digest(extra) == TABLE_ONLY and len({p for _, p, *_ in extra}) == 5
            and [n for n, *_ in extra] == list(range(2930, 2935))
            and all(p[0] == 200 and p not in window and code == 3 for _, p, _, code in extra),
            "different table coverage")
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    files, placements, anchors = {}, Counter(), Counter()
    for (name, index), row in selection.items():
        if name not in files:
            raw = checked(root, "data/npc/"+name, pins[name])
            files[name] = (raw, list(iter_blocks(root/"data/npc"/name)))
        raw, blocks = files[name]
        entry = dict(blocks[index])
        require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and int(entry[b"floorid"]) == row[5],
                "CREATE block mismatch")
        key = b"borncorner" if row[7] else b"borncenter"
        box = list(map(int, entry[key].split(b",")))
        if row[7]:
            require(box == row[7] and box[:2] == box[2:], "non-point corner")
        else:
            require((row[8] == box and box[2:] == [1, 1]) or (not row[8] and len(box) == 2),
                    "unresolved CREATE center")
        p = row[5], *box[:2]
        if p[0] in FLOORS:
            anchors[p] += 1
        parts = entry[b"enemy"].split(b"|")
        require((parts[0] == b"npcgen_warp") == (row[11] == "npcgen_warp"), "CREATE kind")
        if row[11] == "npcgen_warp":
            require(len(parts) in (4, 5), "unexpected warp arguments")
            code = 3 if len(parts) == 4 else chart.prior.CODES[parts[4].decode("ascii")]
            placements[p, tuple(map(int, parts[1:4])), code] += 1
    require(placements == table and len(files) == 35 and sum(anchors.values()) == 254
            and all(anchors[p] == int(p in exits) for p in window)
            and anchors[200, 479, 507] == 1, "changed CREATE anchors")


def _client(root, exits, window):
    paths, pins = {}, []
    for floor, (_, width, height, _) in sorted(FLOORS.items()):
        names = [root/"map"/f"{floor}.{suffix}" for suffix in ("dat", "DAT")]
        present = [p for p in names if p.is_file()]
        require(len(present) == 1 and present[0].resolve().is_relative_to(root), "missing or ambiguous DAT")
        path = paths[floor] = present[0]
        data = path.read_bytes()
        require(len(data) == 8+6*width*height, "DAT extent")
        pins.append([floor, path.name, sha256(data).hexdigest()])
    require(digest(pins) == CLIENT, "different client sample")
    events = {}
    for floor, path in paths.items():
        w, h, _, _, plane = parse_dat(path)
        require((w, h) == FLOORS[floor][1:3], "different DAT dimensions")
        events.update({(floor, i % w, i // w): value & EVENT_MASK
                       for i, value in enumerate(plane) if value & EVENT_MASK})
        for f, x, y in window:
            if f == floor:
                require(plane[w*y+x] == (MAP_READ_FLAG | MAP_SEE_FLAG | (3 if (f, x, y) in exits else 0)),
                        "changed local event bits")
    # The five table-only positions have no DAT exit. Preserve the unrelated
    # non-warp event on floor 200 instead of counting it as another return.
    require(events == {p: 3 for p in exits} | {(200, 479, 507): 5}, "different DAT event plane")


def _collect(sites, exits):
    require(len(sites) == len({e.ref for e, *_ in sites}) == 46, "missing entrance")
    targets = {e.destination for e, *_ in sites}
    window = set().union(*map(_window, targets))
    competing = {p for p, v in exits.items() if len(v) > 1}
    require(len(competing) == 4 and not competing & window
            and all(len({q for _, q in exits[p]}) == len(exits[p]) == 2 for p in competing),
            "changed competing exits")
    rows, exact = [], {}
    for e, *_ in sites:
        points = _window(e.destination)
        f, x, y = e.destination
        require(all(0 <= px < FLOORS[f][1] and 0 <= py < FLOORS[f][2] for _, px, py in points),
                "partial neighborhood")
        near, same = [], None
        for p in sorted(points & exits.keys()):
            (ref, q), = exits[p]
            require(q[0] == e.source[0] and q in _window(e.source), "different return village or range")
            record = dict(ref=ref, cell=list(p[1:]), village_cell=list(q[1:]), exact=q == e.source)
            if p == e.destination:
                same = record
                if record["exact"]:
                    exact[e.ref] = ref
            else:
                near.append(record)
        require(not any(q == e.source for p, v in exits.items() if p[0] == f and p not in points
                        for _, q in v), "unreported remote return")
        rows.append(dict(ref=e.ref, source=list(e.source), target=list(e.destination),
                         target_event=3 if same else 0, same=same, neighbors=near))
    require(handler.BACK.items() <= exact.items(), "lost earlier return control")
    summary = dict(entrances=len(rows), floors=len(FLOORS), unique_targets=len(targets),
                   distinct_cells=len(window), local_exits=len(window & exits.keys()),
                   same_cell=sum(r["same"] is not None for r in rows), exact_same=len(exact),
                   previously_checked=len(handler.BACK), additional_exact=len(exact)-len(handler.BACK),
                   with_neighbor=sum(bool(r["neighbors"]) for r in rows),
                   neighbor_matches=sum(len(r["neighbors"]) for r in rows),
                   exact_neighbors=sum(n["exact"] for r in rows for n in r["neighbors"]))
    conflicts = [sorted(ref for ref, _ in exits[p]) for p in sorted(competing)]
    maps = dict(scanned_table_rows=2981, table_rows=116, table_cells=112, create_rows=254,
                create_warps=sum(map(len, exits.values())), create_warp_cells=len(exits),
                client_warp_cells=107, local_other_anchors=0, local_event_flags=MAP_READ_FLAG | MAP_SEE_FLAG,
                table_only_lines=[2930, 2931, 2932, 2933, 2934], nonwarp_client_event=[200, 479, 507, 5])
    return dict(summary=summary, rows=rows, competing_outside_windows=conflicts, target_maps=maps)


def report(root=None, client_root=None):
    sites, exits, selection = _sources()
    require(digest([sites, sorted(exits.items()), sorted(selection.items()), handler.MAPS, chart.prior.TABLE,
                    CLIENT, TABLE_ONLY, handler.BACK]) == INPUT, "changed return inputs")
    doc = _collect(sites, exits)
    require(digest(doc) == OBS, "changed return scope")
    window = set().union(*(_window(e.destination) for e, *_ in sites))
    if root is not None:
        _private(Path(root).resolve(), sites, exits, selection, window)
    if client_root is not None:
        _client(Path(client_root).resolve(), exits, window)
    return dict(schema="stoneage.quest.request-gate-return-scope.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, client_sha256=CLIENT, **doc,
                limits=dict(actual_trigger=False, timed_admission=False, live_occupancy=False,
                            movement=False, automatic_return=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
