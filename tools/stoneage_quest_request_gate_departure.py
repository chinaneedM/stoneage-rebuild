"""Inspect ordinary step requests from two isolated PC coordinate fixtures.

Start a numeric slot at each target independently. Stop the original caller
before its first destination object query or direction write. Never run the
query, write, movement, callbacks, encounter checks or any service.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_terrain as terrain
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, SIZE, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

WALK, TEST, COORD = "_CHAR_walk", "_MAP_walkAble", "_CHAR_getCoordinationDir"
CHECK, GET, WORK = "__CHAR_CHECKINDEX", "_CHAR_getInt", "__CHAR_getWorkInt"
DX, DY, FLAG, SLOT = "_CHAR_getDX", "_CHAR_getDY", "__CHAR_getFlg", "_CHAR_getFunctionPointer"
SCAN, WRITE = 0x4645f7, 0x464d85
ACTOR = RAM + 0x10000
PLANES = (0x21000000, 0x21200000)
# Receipts in direction order. The first return is for the destination.
RESULTS = {
    1085: ((1,), (1, 1, 1), (1,), (0,), (0,), (1, 1, 0), (1,), (1, 1, 1)),
    1086: ((1,), (1, 0, 1), (0,), (0,), (0,), (1, 1, 0), (1,), (1, 1, 1)),
}
OBS = "51fa9af4d9e88ef51c2ae9074d71354c008b9a2cf3ddeb1759aaaac6037b14a2"
LAYERS = "cb27019d8098930369328be3faa76dfac28c2273b38f44c815de5780fa1fe013"


def _expected(edges):
    rows = []
    for e in edges:
        _, x, y = e.destination
        for d, flags in enumerate(RESULTS[e.ref]):
            tx, ty = terrain.home.walk.front_cell(dict(xy=(x, y), direction=d), 1)
            points = [(tx, ty)]
            if len(flags) == 3:
                points.extend(((tx, y), (x, ty)))
            reads = [[px, py, v] for (px, py), v in zip(points, flags, strict=True)]
            rows.append([e.ref, d, reads, "before_overlap" if all(flags) else "before_direction_write"])
    return rows


class _Step(terrain._Terrain):
    native_functions = frozenset((WALK, TEST, COORD, CHECK, GET, WORK, DX, DY, FLAG, SLOT,
                                  terrain.PAIR, terrain.IMAGE))

    def arm(self, funcs):
        from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
        body, = [dict(r["instructions"]) for r in funcs if r["symbol"] == WALK]
        self.cpu.mem_write(0x6c63f0, _words([ACTOR]))
        self.cpu.mem_write(0x5ab500, _words([1]))
        self.write(ACTOR, _words([1]))
        self.write(ACTOR + 0xdc, _words([1]))

        def stop(cpu, pc, size, user):
            a, b, c, d, e = struct.unpack("<5I", cpu.mem_read(cpu.reg_read(self.sp), 20))
            require(self.boundary is None and self.points, "unbound walk stop")
            if pc == SCAN:
                require(RAM+0x30000 <= a <= STACK-512 and b == 128 and (c, d, e) == self.points[0],
                        "different object query")
                self.boundary = "before_overlap"
            else:
                require(pc == WRITE and (c, d, e) == (0, 7, self.direction), "different direction write")
                self.boundary = "before_direction_write"
            cpu.emu_stop()

        def read(cpu, access, addr, size, value, user):
            require(size == 2, "unexpected plane or object read")
            self.addresses.append(addr)

        self.cpu.hook_add(UC_HOOK_MEM_READ, read, begin=PLANES[0], end=PLANES[0]+0x800000-1)
        for pc, name in ((SCAN, "_CHAR_getSameCoordinateObjects"), (WRITE, "__CHAR_setInt")):
            require(body[pc].startswith("call") and body[pc].endswith("<"+name+">"), "walk stop changed")
            self.cpu.hook_add(UC_HOOK_CODE, stop, begin=pc, end=pc)

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name in self.native_functions:
            a, b, c, d = struct.unpack("<4I", cpu.mem_read(cpu.reg_read(self.sp)+4, 16))
            if name == TEST:
                require(a == 0, "different walking actor")
                self.points.append((b, c, d))
            elif name == terrain.PAIR:
                self.pairs.append((a, b, c))
            elif name in (FLAG, WORK, GET, SLOT):
                actor, field = (a, b) if name in (GET, SLOT) else (c, d)
                require(actor == 0, "different actor read")
                self.fields.append((name, field))
        super().visit(cpu, pc, size, user)

    def measure(self, e, direction, grid, cells):
        # Host initializes read-only inputs. Only the separate stack is writable by the CPU.
        self.cpu.mem_write(RAM+0x30000, bytes(SIZE-0x30000))
        self.write(ACTOR+20, _words(e.destination))
        self.direction, self.boundary = direction, None
        self.points, self.pairs, self.fields, self.lookups, self.addresses = [], [], [], [], []
        self.results = {name: [] for name in self.native_functions if name != WALK}
        self.calls.clear()
        self.invoke(WALK, 0, direction, 0)
        n, results = len(self.points), self.results
        require(self.boundary in ("before_overlap", "before_direction_write") and not self.hooks
                and n in (1, 3) and self.points == self.pairs and e.destination not in self.points
                and results[terrain.PAIR] == [1]*n, "unexpected walk boundary or point")
        _, x, y = e.destination
        require(self.fields == [(FLAG, 8), (SLOT, 1), (GET, 5), (GET, 6), (GET, 4), (GET, 54), (FLAG, 9)]
                + [(FLAG, 6), (GET, 54), (WORK, 63), (FLAG, 7), (WORK, 195)]*n
                and results[CHECK] == [1, 1] and results[GET] == [x, y, 200]+[1]*(1+n)
                and results[SLOT] == [0] and results[FLAG] == [0]*(2+2*n) and results[WORK] == [0]*(2*n)
                and self.calls[COORD] == self.calls[WALK] == 1, "different actor fixture")
        reads, lookups, addresses = [], [], []
        for p, value in zip(self.points, results[TEST], strict=True):
            require(p in cells and value == int(grid.point(p[1:])), "static point mismatch")
            _, px, py = p
            reads.append([px, py, value])
            tile, obj = cells[p]
            lookups.extend([obj, tile] if self.images[obj] == 1 else [obj])
            addresses.extend(base+2*(grid.width*py+px) for base in PLANES)
        require(self.addresses == addresses and self.lookups == lookups
                and results[terrain.IMAGE] == [self.images[i] for i in lookups], "different terrain reads")
        return [e.ref, direction, reads, self.boundary]


def _private(root, edges):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    config = checked(root, "data/map/mapset.txt", (898336, terrain.home.walk.MAPSET))
    path = terrain.home.path
    profile = path.parse_mapset_collision_profile(config)
    grid = path._Grid(root, 200, profile.images, {}, spec=terrain.MAP)
    cells = {}
    for y in range(316, 320):
        for x in range(586, 589):
            pos = path.LS2MAP_HEADER_SIZE + 2*(grid.width*y+x)
            cells[200, x, y] = [struct.unpack_from(">H", grid.raw, pos+d)[0] for d in (0, grid.plane_bytes)]
    flags = {i: profile.images[i].walkable for pair in cells.values() for i in pair}
    require(not set(flags).intersection(profile.duplicate_image_ids)
            and digest([list(cells.items()), sorted(flags.items())]) == LAYERS, "different local layers")
    funcs = symbols(raw)
    probe = _Step(raw, funcs)
    probe.prepare(grid, flags, cells)
    probe.arm(funcs)
    return [probe.measure(e, d, grid, cells) for e in edges for d in range(8)]


def report(root=None):
    history = terrain.report(root)
    edges = terrain._targets()[-2:]
    require([(r["ref"], r["ordinary"]) for r in history["cells"][-2:]] == [(1085, 1), (1086, 0)],
            "different origin comparison")
    expected = _expected(edges)
    rows = expected if root is None else _private(Path(root).resolve(), edges)
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "changed departure evidence")
    groups = []
    for e in edges:
        group = [r for r in rows if r[0] == e.ref]
        groups.append(dict(ref=e.ref, origin=list(e.destination),
                           before_overlap=[d for _, d, _, stop in group if stop == "before_overlap"],
                           target_rejected=[d for _, d, reads, _ in group if not reads[0][2]],
                           side_rejected=[d for _, d, reads, _ in group if any(not p[2] for p in reads[1:])],
                           checks_by_direction=[reads for _, _, reads, _ in group]))
    return dict(schema="stoneage.quest.request-gate-departure.r1", carrier_sha256=EXE_EXPECTED_SHA,
                terrain_sha256=history["observations_sha256"], observations_sha256=OBS, layers_sha256=LAYERS,
                cases=len(rows), terrain_queries=sum(len(r[2]) for r in rows), origin_queries=0, groups=groups,
                fixture=dict(actor=0, field_54=1, zero_flags=[8, 9, 6, 7], zero_work=[63, 195],
                             callback_slot_1=0, walk_argument_3=0),
                limits=dict(arrival=False, callback=False, occupancy_query=False, direction_write=False,
                            walk_return=False, movement=False, encounter=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
