"""Check ordinary static entry conditions for six adjacent village exits.

Compare both endpoints with the matching client sample. Only the original
coordinate, terrain and image readers run. Counts use a conservative static
component beside the village reference. No actor, movement or event call.
"""
import argparse
from pathlib import Path
import struct
from types import SimpleNamespace

from tools import stoneage_quest_request_gate_departure as departure
from tools import stoneage_quest_request_gate_reverse as reverse
from tools import stoneage_quest_request_gate_terrain as terrain
from tools.stoneage_dat_probe import EVENT_MASK, MAP_READ_FLAG, MAP_SEE_FLAG, parse_dat
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

home, chart = terrain.home, terrain.chart
birth = chart.prior.crossing.birth
VILLAGE = birth.MAPS[3000]
CLIENT = {3000: chart.CLIENT[3000],
          200: ("map/200.dat", "c578faf5cab7bc5033accdb7ec98dcf4f0e8945910f5815f25e75dcff9d83f3d")}
TILES = (400, 404, 405, 406, 2061, 2018)
COUNTS = ((5, 4, 2, 2, 1), (8, 6, 3, 3, 1), (8, 6, 3, 3, 1),
          (8, 6, 3, 3, 1), (6, 5, 3, 2, 1), (4, 3, 2, 0, 0))
COMPONENT = "dd285dd84df459ab164355fb5092d10a0d0812782d544d7ba9892eb9a7a7f63e"
PATCH = "a0b58a1031629cbaebf900cf700aaeef4de4094e38f012ab2704745db2734bb8"
INPUT = "aade37b26b3f34bdf4636a65ba36635dd23c528bd12d2635c82fcb2fba0f3d15"
OBS = "3522003811e46feca80446cb6bc2dbb45eb60acfe70f7f9d715afecf76e88f98"


def _inputs(edges, sources):
    rows, actors, links = sources
    require(edges == [links[n] for n in range(1081, 1087)] and links[4257].destination == links[4256].source,
            "changed reference exits")
    footprint = [(p, [(key, rows[key][4]) for key in keys])
                 for p, keys in sorted(actors.items()) if p[0] == 3000]
    require(len(footprint) == 55 and sum(len(v) for _, v in footprint) == 56, "changed CREATE footprint")
    previous = reverse.report()
    anchor, = [r for r in previous["rows"] if r["ref"] == 4257]
    village, = [r for r in previous["profiles"] if r["floor"] == 3000]
    require(anchor["target"] == list(links[4257].destination) and village["static_blocked_exits"] == [1086]
            and not village["changed_exit_tiles"] and not village["changed_exit_parts"],
            "different static village comparison")
    history = departure.report()
    require(history["terrain_sha256"] == terrain.OBS and history["origin_queries"] == 0
            and all(len(reads) in (1, 3) for g in history["groups"] for reads in g["checks_by_direction"]),
            "different ordinary step controls")
    return digest([edges, VILLAGE, terrain.MAP, CLIENT, EXE_EXPECTED_SHA, home.walk.MAPSET, chart.prior.TABLE,
                   footprint, links[4257], previous["observations_sha256"], history, terrain.OBS,
                   EVENT_MASK, MAP_READ_FLAG, MAP_SEE_FLAG])


class _Village(terrain._Terrain):
    def prepare(self, grid, images, cells):
        # Floor 3000 has its own index extent and the village's actual stride.
        from unicorn import UC_PROT_READ
        self.reset(b"", {})
        self.images = images
        floor, index, records = RAM+4096, RAM+8192, RAM+24576
        layers = (0x21000000, 0x21010000, 0x21020000)
        require(index+4*3001 <= records and grid.plane_bytes <= 65536 and len(images) < 32
                and self.cpu.mem_read(0x587a80, 8) == bytes(8), "village descriptor")
        self.cpu.mem_map(layers[0], 0x40000, UC_PROT_READ)
        self.write(index, b"\xff"*12000 + _words([0]))
        for addr, words in ((0x616628, [index]), (0x616638, [3000]), (0x6165f8, [floor]),
                            (floor, [3000, *VILLAGE[1:3]]), (floor+0x4c, layers), (0x5d65d8, [records])):
            self.cpu.mem_write(addr, _words(words))
        self.cpu.mem_write(0x5d65f8, b"\xff"*(4*65535))
        for i, (image, flag) in enumerate(sorted(images.items())):
            self.cpu.mem_write(0x5d65f8+4*image, _words([i]))
            self.write(records+68*i, _words([flag]))
        for (f, x, y), pair in cells.items():
            require(f == 3000 and 0 <= x < grid.width and 0 <= y < VILLAGE[2], "outside source sample")
            for addr, image in zip(layers[:2], pair, strict=True):
                self.cpu.mem_write(addr+2*(grid.width*y+x), struct.pack("<H", image))
        self.cpu.mem_protect(RAM, 0x30000, UC_PROT_READ)


def _client(root, floor, shape, pairs, exits):
    name, pin = CLIENT[floor]
    w, h = shape
    checked(root, name, (8+6*w*h, pin))
    width, height, tiles, parts, events = parse_dat(root/name)
    require((w, h) == (width, height), "different client dimensions")
    samples = []
    for p, pair in pairs.items():
        f, x, y = p
        require(f == floor and 0 <= x < w and 0 <= y < h, "client point")
        i = y*w+x
        code = 3 if p in exits else 0
        require([tiles[i], parts[i]] == pair and events[i] == (MAP_READ_FLAG | MAP_SEE_FLAG | code),
                "different client tile, part, flags or event")
        samples.append([list(p), events[i] & EVENT_MASK])
    return samples


def _counts(edge, allowed, blocked, component):
    x, y = edge.source[1:]
    rows = []
    for d in range(8):
        q = home.walk.front_cell(dict(xy=(x, y), direction=d), 1)
        u, v = q
        sides = ((u, y), (x, v)) if u != x and v != y else ()
        clear = allowed[q] and q not in blocked
        near = q in component
        require(not near or clear, "inconsistent static component")
        # Orthogonal sides must also pass for a diagonal. The final column
        # additionally excludes CREATE placements from both side cells.
        ordinary = near and allowed[x, y] and all(allowed[p] for p in sides)
        strict = ordinary and all(p not in blocked for p in sides)
        rows.append((allowed[q], clear, near, ordinary, strict))
    return [sum(column) for column in zip(*rows, strict=True)]


def _measure(root, client, edges, sources, targets):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    rows, actors, links = sources
    pins = {r[0]: tuple(r[1:3]) for r in birth.read(birth.NPC)["source_files"]}
    for name in {k[0] for k, row in rows.items() if row[5] == 3000}:
        checked(root, "data/npc/"+name, pins[name])
    birth._check_files(root, sources)
    config = checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET))
    profile = home.path.parse_mapset_collision_profile(config)
    grid = home.path._Grid(root, 3000, profile.images, actors, spec=VILLAGE)
    cells = {}
    for y in range(53, 61):
        for x in range(72, 75):
            pos = home.path.LS2MAP_HEADER_SIZE + 2*(grid.width*y+x)
            cells[3000, x, y] = [struct.unpack_from(">H", grid.raw, pos+d)[0] for d in (0, grid.plane_bytes)]
    used = {image for pair in cells.values() for image in pair}
    flags = {}
    for line in config.splitlines():
        tokens = line.split()
        if tokens and tokens[0].isdigit() and (image := int(tokens[0])) in used:
            require(image not in flags and len(tokens) >= 4, "ambiguous mapset flag")
            flags[image] = int(tokens[3])
    require(flags == {i: profile.images[i].walkable for i in used}, "mapset flag")
    probe = _Village(raw, symbols(raw))
    probe.prepare(grid, flags, cells)
    reads = {p: probe.compare(SimpleNamespace(ref=i, destination=p), pair, grid.point(p[1:]))
             for i, (p, pair) in enumerate(cells.items())}
    allowed = {p[1:]: bool(v[6]) for p, v in reads.items()}
    exits = {e.source for e in edges}
    destinations = {tuple(r["destination"]): r["tile_part"] for r in targets}
    require({e.destination for e in edges} == set(destinations)
            and not any(e.source in destinations for e in links.values()), "destination event scope")
    village = _client(client, 3000, VILLAGE[1:3], cells, exits)
    field = _client(client, 200, terrain.MAP[1:3], destinations, set())
    anchor = links[4257].destination[1:]
    adj = [p for p in home._neighbors(anchor) if grid.free(p)]
    require(anchor in grid.blocked and grid.point(anchor) and len(adj) == 1, "village component anchor")
    component = home._fill(grid, adj[0])
    require(len(component) == 2534 and digest(sorted(component)) == COMPONENT, "village component")
    patch = digest([list(reads.values()), village, field])
    result = []
    for e in edges:
        _, _, pair, marks, lookups, valid, ordinary, model = reads[e.source]
        require(e.source[1:] in grid.blocked and valid == 1 and ordinary == model, "source point")
        result.append([e.ref, pair, marks, lookups, ordinary, _counts(e, allowed, grid.blocked, component)])
    return [patch, result]


def _expected(edges):
    result = []
    for e, tile, counts in zip(edges, TILES, COUNTS, strict=True):
        ok = int(e.ref != 1086)
        obj = 0 if ok else 2
        result.append([e.ref, [tile, obj], [1, ok], [obj, tile] if ok else [obj], ok, list(counts)])
    return [PATCH, result]


def report(root=None, client_root=None):
    require((root is None) == (client_root is None), "pair the server and client roots")
    edges, sources = terrain._targets(), birth._sources()
    require(_inputs(edges, sources) == INPUT, "changed origin inputs")
    targets = terrain.report(root)["cells"]
    expected = _expected(edges)
    sample = expected if root is None else _measure(Path(root).resolve(), Path(client_root).resolve(),
                                                    edges, sources, targets)
    require(digest(sample) == OBS and serialize(sample) == serialize(expected), "changed origin evidence")
    rows = []
    for e, source, target in zip(edges, sample[1], targets, strict=True):
        ref, pair, flags, order, ok, counts = source
        require(ref == e.ref == target["ref"] and target["destination"] == list(e.destination)
                and target["ordinary"] == ok and target["valid"] == 1, "different paired points")
        rows.append(dict(ref=ref, source=list(e.source), source_tile_part=pair, source_flags=flags,
                         source_lookup_order=order, source_ordinary=ok, target=list(e.destination),
                         target_tile_part=target["tile_part"], target_flags=target["walkable_flags"],
                         target_lookup_order=target["lookup_order"], target_ordinary=target["ordinary"],
                         neighbor_counts=counts))
    return dict(schema="stoneage.quest.request-gate-origin.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                patch_sha256=sample[0], terrain_sha256=terrain.OBS, reverse_sha256=reverse.OBS,
                departure_sha256=departure.OBS, mapset_sha256=home.walk.MAPSET,
                client_sha256={str(f): pin for f, (_, pin) in CLIENT.items()},
                client_comparison=dict(village_cells=24, field_cells=6, tile_differences=0, part_differences=0,
                                       source_event=3, target_event=0, other_village_events=0),
                component=dict(adjacent_to_ref=4257, cells=2534, cells_sha256=COMPONENT,
                               excluded_create_cells=55, free_cardinal_neighbors_at_reference=1),
                neighbor_columns=["ordinary_neighbor", "without_create", "in_component",
                                  "source_and_sides_ordinary", "also_no_side_create"],
                directions_per_source=8, rows=rows,
                limits=dict(actor_check=False, actual_access=False, movement=False, event_dispatch=False,
                            automatic_return=False, dynamic_occupancy=False, client_collision=False,
                            service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
