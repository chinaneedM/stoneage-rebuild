"""Compare bounds and ordinary static terrain on six pinned PC targets.

Only four numeric readers run in an isolated CPU. Supply the two raw map
layers at the sampled points and their mapset fields in scratch. No map
initialization, character, dynamic objects, events, movement or services.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_clock as chart
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, Probe, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

home = chart.prior.home
MAP = ("jyaruga/jalga", 800, 1200, (0, 0, 799, 1199),
       "3172b0dc9619002016676fa6973f6f3865298e6ed7d0db5fd3903e628ffb5efc")
VALID, POINT = "_MAP_IsValidCoordinate", "_MAP_walkAbleFromPoint"
PAIR, IMAGE = "_MAP_getTileAndObjData", "_MAP_getImageInt"
OBS = "2aef6233b0e37501f879f4e1acba8235e00c5d6bb891ba7aa2957bf3b672158a"


def _targets():
    targets = [e for e, *_ in chart._sources() if 1081 <= e.ref <= 1086]
    require([(e.ref, e.source, e.destination, e.condition) for e in targets] ==
            [(1081+i, (3000, 73, 54+i), (200, 587, 313+i), None) for i in range(6)],
            "changed target sequence")
    return targets


class _Terrain(Probe):
    native_functions = frozenset((VALID, POINT, PAIR, IMAGE))

    def visit(self, cpu, pc, size, user):
        require(pc in self.allowed, "unexpected terrain call")
        if pc == self.entry[IMAGE]:
            image, field = struct.unpack("<2I", cpu.mem_read(cpu.reg_read(self.sp)+4, 8))
            require(field == 0 and image in self.images, "unexpected image lookup")
            self.lookups.append(image)
        super().visit(cpu, pc, size, user)

    def prepare(self, grid, images, cells):
        from unicorn import UC_PROT_READ
        self.reset(b"", {})
        self.images = images
        # The pinned mapset reader maps token four to integer field zero.
        require(struct.unpack("<2I", self.cpu.mem_read(0x587a80, 8)) == (0, 0), "mapset descriptor")
        floor, index, records = RAM+4096, RAM+8192, RAM+12288
        tile, part, heads = 0x21000000, 0x21200000, 0x21400000
        self.cpu.mem_map(tile, 0x800000, UC_PROT_READ)
        self.write(index, b"\xff"*800 + _words([0]))
        for address, values in ((0x616628, [index]), (0x616638, [200]), (0x6165f8, [floor]),
                                (floor, [200, MAP[1], MAP[2]]), (floor+0x4c, [tile, part, heads]),
                                (0x5d65d8, [records])):
            self.cpu.mem_write(address, _words(values))
        self.cpu.mem_write(0x5d65f8, b"\xff"*(4*65535))
        for i, (image, flag) in enumerate(sorted(images.items())):
            self.cpu.mem_write(0x5d65f8+image*4, _words([i]))
            self.write(records+68*i, _words([flag]))
        for (_, x, y), pair in cells.items():
            for plane, image in zip((tile, part), pair, strict=True):
                self.cpu.mem_write(plane+2*(y*grid.width+x), struct.pack("<H", image))
        self.cpu.mem_protect(RAM, 0x30000, UC_PROT_READ)

    def compare(self, edge, pair, model):
        self.lookups = []
        self.results = {PAIR: [], IMAGE: []}
        self.calls.clear()
        values = []
        for name, args in ((VALID, edge.destination), (POINT, (*edge.destination, 0))):
            self.boundary = None
            self.invoke(name, *args)
            require(self.boundary == "return", "incomplete terrain comparison")
            values.append(self.cpu.reg_read(self.ax))
        flags = [self.images[i] for i in pair]
        order = [pair[1], pair[0]] if flags[1] == 1 else [pair[1]]
        require(self.lookups == order and self.results[IMAGE] == [self.images[i] for i in order]
                and self.results[PAIR] == [1] and self.calls == {VALID: 1, POINT: 1, PAIR: 1, IMAGE: len(order)}
                and not self.hooks and values == [1, int(model)], "terrain lookup mismatch")
        return [edge.ref, list(edge.destination), pair, flags, self.lookups, *values, int(model)]


def _private(root, targets):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    table = checked(root, "data/map/mapwarp.txt", chart.prior.TABLE)
    chart.prior._rows([line.split(b":") for line in table.splitlines()],
                      [(n, "NULL", e, None, None) for n, e in enumerate(targets, 557)])
    config = checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET))
    profile = home.path.parse_mapset_collision_profile(config)
    grid = home.path._Grid(root, 200, profile.images, {}, spec=MAP)
    cells = {}
    for edge in targets:
        _, x, y = edge.destination
        pos = home.path.LS2MAP_HEADER_SIZE + 2*(grid.width*y+x)
        cells[edge.destination] = [struct.unpack_from(">H", grid.raw, pos+d)[0] for d in (0, grid.plane_bytes)]
    used = {image for pair in cells.values() for image in pair}
    flags = {}
    for line in config.splitlines():
        tokens = line.split()
        if tokens and tokens[0].isdigit() and (image := int(tokens[0])) in used:
            require(image not in flags and len(tokens) >= 4, "ambiguous terrain field")
            flags[image] = int(tokens[3])
    require(flags == {i: profile.images[i].walkable for i in used}, "mapset field mismatch")
    probe = _Terrain(raw, symbols(raw))
    probe.prepare(grid, flags, cells)
    return [probe.compare(e, cells[e.destination], grid.point(e.destination[1:])) for e in targets]


def _expected(targets):
    rows = []
    for e, tile in zip(targets, (404, 406, 407, 400, 2045, 2038), strict=True):
        ok = int(e.ref != 1086)
        obj = 0 if ok else 2
        rows.append([e.ref, list(e.destination), [tile, obj], [1, ok], [obj, tile] if ok else [obj], 1, ok, ok])
    return rows


def report(root=None):
    targets = _targets()
    expected = _expected(targets)
    rows = expected if root is None else _private(Path(root).resolve(), targets)
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "changed terrain evidence")
    fields = ("ref", "destination", "tile_part", "walkable_flags", "lookup_order", "valid", "ordinary", "model")
    return dict(schema="stoneage.quest.request-gate-terrain.r1", carrier_sha256=EXE_EXPECTED_SHA,
                observations_sha256=OBS, map_sha256=MAP[-1], mapset_sha256=home.walk.MAPSET,
                dimensions=list(MAP[1:3]), cells=[dict(zip(fields, r, strict=True)) for r in rows],
                limits=dict(full_map_initialization=False, dynamic_objects=False, character_check=False,
                            event_dispatch=False, movement=False, arrival=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
