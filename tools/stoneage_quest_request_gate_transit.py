"""Local map event, original point movement and occupancy in the same draft.

Each run starts with one isolated, unconnected creation draft and a manually
registered actor object. Original map records are loaded into two sparse
floor descriptors. Test only the matched category when supplied. Never infer
a time, actual trip, client trigger, tax, admission or quest progression.
"""
import argparse
from array import array
from collections import Counter
import gc
from pathlib import Path
import struct
import sys

from tools import stoneage_quest_request_gate_handler as handler
from tools import stoneage_quest_request_gate_landing as land
from tools import stoneage_quest_request_gate_terrain as terrain
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

event, chart = handler.event, handler.chart
A, SELF = 1, 2
DRAFT = RAM+0x30000
TILE, PART, TARGET = 0x21000000, 0x21200000, 0x21400000
APPEND = "_MAP_addNewObj"
CONTROL = (1086, *handler.BACK)
INPUT = "1a407e8fac8704ae98274c0ef777728065b6daef038e0bcf29030b6e5ed2bcd6"
OBS = "2328a38f12a7350393f98011b87a638f6818f92aea1154d1d21ff566c32f81c7"


def _bind(root, lines, sites, reverse):
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    handler._check_returns(root, fields, reverse)
    src = {tuple(map(int, v[2].split(b","))): n for n, v in enumerate(fields, 1)}
    combined = [*sites, *((e, "NULL", key, pin) for _, e, key, pin in reverse)]
    table = {e.ref: (src[e.source], tag, e, k, pin) for e, tag, k, pin in combined}
    require(len(table) == len(combined) == 51, "duplicate binding")
    chart.prior._rows(fields, list(table.values()))
    return table


def _inputs(root):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    drafts = {}
    land.birth._check(land.birth._measure(root, lambda i, d: drafts.update({i+1: d})))
    lines = checked(root, "data/map/mapwarp.txt", chart.prior.TABLE).splitlines(keepends=True)
    return raw, functions, drafts, lines


def _surfaces(root):
    grids = handler._grids(root)
    images = grids[200].images
    for f in chart.CLIENT:
        grids[f] = terrain.home.path._Grid(root, f, images, {}, spec=chart.prior.crossing.MAPS[f])
    layers = {}
    for f, grid in grids.items():
        planes = array("H", grid.raw[terrain.home.path.LS2MAP_HEADER_SIZE:])
        if sys.byteorder == "little":
            planes.byteswap()
        split = grid.plane_bytes//2
        require(len(planes) == 2*split, "plane size")
        layers[f] = (planes[:split].tobytes(), planes[split:].tobytes())
    index = bytearray(b"\xff"*(4*65535))
    flags = bytearray(68*len(images))
    for i, (image, info) in enumerate(sorted(images.items())):
        struct.pack_into("<I", index, 4*image, i)
        struct.pack_into("<I", flags, 68*i, info.walkable)
    return layers, bytes(index), bytes(flags)


class _Scene(chart._Map):
    role_object = SELF
    native_functions = chart._Map.native_functions | handler._Handler.event_functions | terrain._Terrain.native_functions | {
        land.MOVE, land.WARP, land.WORK, land.FLAG, "__CHAR_setWorkInt", "__CHAR_setWorkChar",
        "__CHAR_setInt", "__CHAR_setFlg", "__CHAR_CHECKINDEX",
    } | {"_OBJECT_"+op+v for op in ("get", "set") for v in ("Floor", "X", "Y")}

    def reset(self, *args):
        super().reset(*args)
        f, w, h = self.dest_dim
        last = max(self.floor, f)
        require(f != self.floor and self.INDEX+4*(last+1) <= self.BLANK
                and self.MAP+192 <= self.INDEX and 4*w*h <= 0x400000, "descriptor extent")
        self.write(self.INDEX+4*(self.floor+1), b"\xff"*(4*(last-self.floor)))
        self.cpu.mem_write(0x616638, _words([last]))
        self.write(self.INDEX+4*f, _words([1]))
        self.write(self.MAP+96, _words([f, w, h]))
        self.write(self.MAP+96+0x4c, _words([TILE, PART, TARGET]))

    def surfaces(self, data):
        from unicorn import UC_PROT_READ
        layers, index, flags = data
        lookup, origin = 0x21800000, 0x21a00000
        require(lookup+len(flags) <= origin, "mapset scratch bound")
        self.cpu.mem_map(lookup, 0x240000, UC_PROT_READ)
        self.cpu.mem_write(0x5d65d8, _words([lookup]))
        self.cpu.mem_write(0x5d65f8, index)
        self.cpu.mem_write(lookup, flags)
        self.write(self.MAP+0x4c, _words([origin, origin+0x10000]))
        for f, a, b in ((self.floor, origin, origin+0x10000), (self.dest_dim[0], TILE, PART)):
            tile, part = layers[f]
            require(len(tile) == len(part) <= b-a, "plane extent")
            self.cpu.mem_write(a, tile)
            self.cpu.mem_write(b, part)
        self.cpu.mem_protect(TILE, TARGET-TILE, UC_PROT_READ)

    def visit(self, cpu, pc, size, user):
        if not getattr(self, "moving", False):
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        if pc == self.warp_return:
            self.warp_rc, self.warp_return = cpu.reg_read(self.ax), None
        if name:
            sp = cpu.reg_read(self.sp)
            ret, *args = struct.unpack("<10I", cpu.mem_read(sp, 40))
            if name == event.ENTRY:
                require(not self.tally[name] and args[:4] == [A, self.code, *self.start_cell[1:]],
                        "unexpected second event")
            elif name == handler.HANDLER:
                require(args[:5] == [A, self.index, *self.start_cell], "different event object")
            elif name == land.VALID:
                require(tuple(args[:3]) == self.goal, "unexpected coordinate check")
            elif name == land.WARP:
                require(ret in self.allowed and not self.tally[name] and args[2:6] == [A, *self.goal],
                        "unexpected warp")
                self.warp_return = ret
            elif name == land.MOVE:
                require(ret in self.allowed and args[2:] == [self.role_object, *self.start_cell, *self.goal], "map move")
                self.follow = ret
                self.tally[name] += 1
                return
            elif name in ("_CHAR_sendCDArroundChar_Main", "_CHAR_sendCToArroundCharacter"):
                # These two notifications use the object number, not the actor slot.
                expected = [*self.start_cell, self.role_object, 1] if name.endswith("_Main") else [self.role_object]
                require(ret in self.allowed and args[:len(expected)] == expected, "different notification")
                self.tally[name] += 1
                cpu.reg_write(self.ax, 0)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
        # Same no-encounter, empty-status and silent notification controls as 10202.
        return land._Movement.visit(self, cpu, pc, size, user)

    def get(self, name, *args):
        self.boundary = None
        self.invoke(name, *args)
        require(self.boundary == "return", "incomplete local observation")
        return self.cpu.reg_read(self.ax)

    def chain(self, pos):
        p = self.get(event.TOP, 0, 0, *pos)
        out = []
        while p:
            require(len(out) < 3 and self.NODES <= p < self.NODES+8*self.count
                    and (p-self.NODES) % 8 == 0, "invalid map list")
            n, p = struct.unpack("<2I", self.cpu.mem_read(p, 8))
            require(0 <= n <= self.role_object and n not in out, "unexpected object number")
            out.append(n)
        return out

    def coordinates(self):
        actor = [self.get(land.birth.GET, A, k) for k in (4, 5, 6)]
        obj = [self.get("_OBJECT_get"+field, self.role_object) for field in ("Floor", "X", "Y")]
        require(actor == obj and self.get(land.WORK, 0, 0, A, 70) == self.role_object, "different actor and object")
        return actor

    def start(self, table, draft, lines, mode, origin=0):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.cpu.mem_map(TILE, 0x800000, UC_PROT_READ | UC_PROT_WRITE)
        require((self.role_object == SELF and (len(table), origin) in ((1, 0), (2, 0), (2, 1))) or
                (self.role_object == 3 and len(table) == 3 and origin in (0, 2)), "unexpected marker index")
        e = table[origin][2]
        self.start_cell, self.goal = e.source, e.destination
        self.floor = e.source[0]
        self.dest_dim = (e.destination[0], *handler.MAPS[e.destination[0]][1:3])
        self.load([lines[r[0]-1] for r in table], table)
        require(self.count == len(table) <= self.role_object
                and len(draft) == 0x24a4 and mode in ("normal", "no_actor", "no_map"),
                "different scene")
        self.cpu.mem_write(0x6c63f0, _words([DRAFT-len(draft)]))
        self.cpu.mem_write(0x5ab500, _words([A+1]))
        self.write(DRAFT, draft)
        self.write(DRAFT+20, _words(e.source))
        self.write(DRAFT+0x1f74+70*4, _words([self.role_object]))
        obj = self.OBJECTS+296*self.role_object
        self.write(obj, _words([1]))
        self.write(obj+0x110, _words([0, A, *e.source[1:], self.floor]))
        opposite = [n for n, row in enumerate(table) if row[2].source == e.destination]
        require(self.coordinates() == list(e.source) and self.get(event.INDEX, self.role_object) == A
                and self.chain(e.source) == [origin]
                and self.chain(e.destination) == opposite,
                "initial actor or map objects")
        if mode != "no_actor":
            require(self.get(APPEND, *e.source, self.role_object) == 1
                    and self.chain(e.source) == [origin, self.role_object],
                    "actor not registered")
        if mode == "no_map":
            self.write(self.INDEX+4*e.destination[0], b"\xff"*4)

    def cross(self, row, index, mode):
        _, tag, edge, *_ = row
        self.start_cell, self.goal = edge.source, edge.destination
        self.code, self.index = chart.prior.CODES[tag], index
        before = bytes(self.cpu.mem_read(DRAFT, 0x24a4))
        self.follow = self.moved = self.warp_return = self.warp_rc = None
        self.tally, self.moving = Counter(), True
        try:
            rc = self.get(event.ENTRY, A, self.code, *self.start_cell[1:])
        finally:
            self.moving = False
        c = self.tally
        attempted = int(mode != "no_map")
        require(rc == c[event.ENTRY] == c[handler.HANDLER] == c[handler.GOAL] == c[event.CODE] == 1
                and c[land.VALID] == 1+attempted and c[land.WARP] == c[land.MOVE] == attempted
                and self.warp_return is None and self.follow is None, "unexpected event calls")
        now = bytes(self.cpu.mem_read(DRAFT, len(before)))
        expected = bytearray(before)
        if attempted:
            expected[20:32] = _words(self.goal)
            expected[0x4bd] |= 16
        else:
            # Restore only the diagnostic index so both cell lists can be inspected.
            self.write(self.INDEX+4*self.goal[0], _words([1]))
        require(now == expected and self.get(land.FLAG, 0, 0, A, 12) == (expected[0x4bd] >> 4) & 1,
                "unexpected draft mutation")
        return [rc, self.warp_rc, self.moved, self.coordinates(), self.chain(self.start_cell),
                self.chain(self.goal), c[event.ENTRY]]


def _modes(ref):
    return ("normal", "no_map", "no_actor") if ref in CONTROL else ("normal",)


def _expected(sites):
    rows = []
    for e, *_ in sites:
        start, end = list(e.source), list(e.destination)
        opposite = e.ref in handler.BACK
        for mode in _modes(e.ref):
            trigger = [1] if opposite else []
            back = None
            if mode == "normal":
                first = [1, 1, 1, end, [0], trigger+[2], 1]
                if opposite:
                    back = [1, 1, 1, start, [1], [0, 2], 1]
            elif mode == "no_map":
                first = [1, None, None, start, [0, 2], trigger, 1]
            else:
                first = [1, 1, 0, end, [0], trigger, 1]
            rows.append(dict(ref=e.ref, birth=start[0]//1000, mode=mode, start=start, target=end,
                             forward=first, reverse=back))
    return rows


def _measure(root, sites, reverse):
    raw, functions, drafts, lines = _inputs(root)
    table = _bind(root, lines, sites, reverse)
    surfaces = _surfaces(root)
    out = []
    for e, *_ in sites:
        origin = e.source[0]//1000
        records = [table[e.ref]]
        if e.ref in handler.BACK:
            records.append(table[handler.BACK[e.ref]])
        for mode in _modes(e.ref):
            scene = _Scene(raw, functions)
            scene.start(records, drafts[origin], lines, mode)
            scene.surfaces(surfaces)
            if mode != "no_map":
                require(scene.get(terrain.POINT, *e.destination, 0) == int(e.ref != 1086),
                        "unexpected ordinary point condition")
            first = scene.cross(records[0], 0, mode)
            # The original first call has fully returned. A new, independent
            # event is required in this experiment to request the opposite leg.
            back = scene.cross(records[1], 1, mode) if mode == "normal" and len(records) == 2 else None
            out.append(dict(ref=e.ref, birth=origin, mode=mode, start=list(e.source),
                            target=list(e.destination), forward=first, reverse=back))
            del scene
            if len(out) % 4 == 0:
                gc.collect()
    return out


def _identity(sites, reverse):
    earlier = handler.report()
    require(not any(earlier["limits"].values()) and len(earlier["rows"]) == len(sites), "handler boundary")
    return digest([sites, reverse, earlier["observations_sha256"], earlier["inputs_sha256"],
                   {k: chart.prior.crossing.MAPS[k] for k in chart.CLIENT},
                   land.birth.OBS, terrain.OBS, land.OBS, CONTROL, SELF, A])


def report(root=None):
    sites = chart._sources()
    reverse = handler._return_sites(sites)
    require(_identity(sites, reverse) == INPUT, "changed transit inputs")
    reference = _expected(sites)
    rows = reference if root is None else _measure(Path(root).resolve(), sites, reverse)
    require(digest(rows) == OBS and serialize(rows) == serialize(reference), "different transit evidence")
    return dict(schema="stoneage.quest.request-gate-transit.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                handler_sha256=handler.OBS, terrain_sha256=terrain.OBS, rows=rows,
                columns=["event", "warp", "object_move", "role_and_object", "old_list", "new_list", "events"],
                objects=["village_trigger", "reverse_trigger_if_present", "isolated_role"],
                limits=dict(live_character=False, admission=False, client_event_source=False, elapsed_time=False,
                            automatic_return=False, service=False, battle=False, actual_save=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
