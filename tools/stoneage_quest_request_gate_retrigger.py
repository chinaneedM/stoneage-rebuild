"""Separate local walking from explicit map-event input at five return cells.

Each one-step contact test ends after the old-cell overlap loop. An
independent event comparison on the same coordinates stops before the map
handler. Only synthetic records change. No later walk effects, client
logic, service, actual transfer, or user record are run.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_handler as handler
from tools import stoneage_quest_request_gate_terrain as terrain
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import Probe, RAM, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

event = handler.event
WALK, SAME, MOVE = "_CHAR_walk", "_CHAR_getSameCoordinateObjects", "__MAP_objmove"
ABLE, SLOT, DEFAULT = "_MAP_walkAble", "_CHAR_getFunctionPointer", "_CHAR_getDefaultChar"
ACTOR, DESC, INDEX, TILE, PART, HEADS, OBJECTS, NODES, IMAGES, RECORDS = (
    RAM+n for n in (0x1000, 0x5000, 0x6000, 0xb000, 0xc000, 0xd000, 0xf000, 0xf800, 0x10000, 0x12000))
# Reference of the reverse record, its only unoccupied static cardinal
# neighbor, and direction from the record to that neighbor.
NEIGHBORS = ((4257, (3006, 20, 20), 0), (4271, (3014, 16, 20), 0), (4303, (4006, 11, 20), 2),
             (4305, (4006, 11, 21), 2), (4310, (4014, 16, 20), 0))
CALLERS = ("_CHAR_walk_start", "_CHAR_walkcall", WALK, SAME, ABLE, handler.MOVE, MOVE)
INPUTS = "a6c8248060844f73b563a6329ab66c407f67898ac0ef4d7f2d480ce890deeb01"
OBS = "ee0a4c59ee7247a646713c80bd97a723b5d8b59c753e86a88c8325c2aa19da49"


def _screen(functions):
    # Count only direct transfers among the named local routines. Indirect
    # calls and the origin of event input are deliberately separate.
    targets = (*CALLERS, event.ENTRY, handler.HANDLER)
    body = {f["symbol"]: f["instructions"] for f in functions if f["symbol"] in targets}
    links = []
    for i, name in enumerate(targets):
        for j, (_, op) in enumerate(body[name]):
            if op.startswith(("call", "jmp")):
                links.extend((i, j, k) for k, other in enumerate(targets) if op.endswith("<"+other+">"))
    expected = [(0, 72, 1), *((1, j, 2) for j in (53, 188, 293, 359)), (2, 277, 4), (2, 294, 3),
                (2, 457, 6), (2, 516, 3), *((2, j, 4) for j in (740, 842, 857, 871)), (5, 105, 6),
                (5, 401, 5), (7, 119, 8), (8, 36, 5), (8, 104, 5)]
    require(links == expected, "different local call edges")
    step = body[WALK]
    require(step[521][1].split()[:2] == ["jge", format(step[593][0], "x")]
            and step[524][1].endswith("<"+event.KIND+">")
            and body[event.ENTRY][119][1].startswith("call"), "changed contact boundary")
    return step[593][0], body[event.ENTRY][119][0]


class _Contacts(Probe):
    native_functions = frozenset((WALK, MOVE, SAME, ABLE, SLOT, DEFAULT, *event.READERS, event.ENTRY,
        terrain.PAIR, terrain.IMAGE, "__CHAR_CHECKINDEX", "__CHAR_setInt", "__CHAR_getWorkInt", "__CHAR_getFlg",
        "_CHAR_getCoordinationDir", "_CHAR_getDX", "_CHAR_getDY", "_OBJECT_setFloor", "_OBJECT_setX", "_OBJECT_setY"))

    def arm(self, functions):
        from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
        finish, dispatch = _screen(functions)

        def stop(cpu, pc, size, user):
            if pc == finish:
                require(self.phase == "step", "unexpected walk")
                self.boundary = "contacts_done"
            else:
                require(self.phase == "event" and self.expected is not None
                        and self.read(cpu.reg_read(self.sp), 5) == self.expected, "wrong map request")
                self.boundary = "before_handler"
            cpu.emu_stop()

        for pc in (finish, dispatch):
            self.cpu.hook_add(UC_HOOK_CODE, stop, begin=pc, end=pc)

        def reject_event_write(*_):
            require(self.phase != "event", "event modified a fixture")

        self.cpu.hook_add(UC_HOOK_MEM_WRITE, reject_event_write, begin=1, end=RAM+0x30000)

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        require(pc in self.allowed or (self.phase == "fixture" and name == "_memset"), "nonlocal dependency")
        if name == event.ENTRY:
            require(self.phase == "event", "unsolicited event")
        if name == event.TOP:
            self.cells.append(self.read(cpu.reg_read(self.sp)+12, 3))
        if name == SLOT:
            require(self.read(cpu.reg_read(self.sp)+4, 2) == (0, 1), "unexpected overlap callback")
        return super().visit(cpu, pc, size, user)

    def put(self, address, *values):
        self.cpu.mem_write(address, _words(values))

    def read(self, address, count):
        return struct.unpack("<"+"I"*count, self.cpu.mem_read(address, 4*count))

    def head(self, point):
        return HEADS+4*(self.width*point[2]+point[1])

    def setup(self, pair, heading, grid, flags, records):
        self.reset(b"", {})
        self.phase = "fixture"
        self.cells = []
        start, target = pair
        floor = start[0]
        self.width = grid.width
        require(grid.width <= 40 and grid.plane_bytes <= 2400 and target[0] == floor, "fixture size")
        for addr, n in ((0x6c63f0, ACTOR), (0x5ab500, 1), (0x5ab250, OBJECTS), (0x616628, INDEX),
                        (0x616638, floor), (0x6165f8, DESC), (0x5d65d8, IMAGES), (0x20303b0, RECORDS)):
            self.put(addr, n)
        self.cpu.mem_write(INDEX, b"\xff"*(floor*4))
        self.put(DESC, floor, grid.width, grid.plane_bytes//(2*grid.width))
        self.put(DESC+0x4c, TILE, PART, HEADS)
        self.cpu.mem_write(0x5d65f8, b"\xff"*(4*65535))
        self.invoke(DEFAULT, ACTOR, 1)
        require(self.cpu.reg_read(self.ax) == 1 and self.read(ACTOR+0xdc, 1) == (1,), "default actor")
        self.put(ACTOR+20, *start, heading)
        self.put(ACTOR+0x1f74+70*4, 1)
        self.put(OBJECTS+296, 1)
        self.put(OBJECTS+296+0x114, 0, start[1], start[2], floor)
        self.put(NODES, 1, 0)
        self.put(self.head(start), NODES)
        self.markers = {}
        # One active numeric map object for each checked reverse row on
        # this floor. Its list node precedes the actor when co-located.
        for i, e in enumerate(records):
            _, x, y = e.source
            self.markers[e.source] = i
            self.put(RECORDS+32*i, 1, *e.source, *e.destination, 0)
            obj = OBJECTS+296*(i+2)
            self.put(obj, 4)
            self.put(obj+0x110, 3, i, x, y, floor)
            node = NODES+8*(i+1)
            self.put(node, i+2, NODES if e.source == start else 0)
            self.put(self.head(e.source), node)
        for j, point in enumerate(pair):
            pos = point[2]*self.width+point[1]
            for k, out in enumerate((TILE, PART)):
                image, = struct.unpack_from(">H", grid.raw, 44+2*pos+k*grid.plane_bytes)
                require(flags[image].walkable == 1, "terrain not ordinary")
                self.cpu.mem_write(out+2*pos, struct.pack("<H", image))
                self.put(0x5d65f8+4*image, 2*j+k)
                self.put(IMAGES+68*(2*j+k), flags[image].walkable)
        self.occupancy(pair, start)

    def occupancy(self, pair, current):
        f, x, y = current
        require(self.read(ACTOR+20, 3) == current and self.read(OBJECTS+296+0x118, 3) == (x, y, f)
                and self.read(NODES, 2) == (1, 0), "coordinate mismatch")
        for point in pair:
            head = NODES if point == current else 0
            if point in self.markers:
                i = self.markers[point]
                node = NODES+8*(i+1)
                require(self.read(node, 2) == (i+2, head), "changed map list")
                head = node
            require(self.read(self.head(point), 1) == (head,), "unexpected cell head")

    def compare(self, point):
        # Fresh, explicit category inputs at the actor's current cell only.
        self.phase = "event"
        index = self.markers.get(point)
        self.expected = None if index is None else (0, index, *point)
        hits = []
        for code in event.CLASSES:
            self.results = {event.CODE: [], event.CHECK: []}
            self.boundary = None
            self.invoke(event.ENTRY, 0, code, *point[1:])
            require(self.results[event.CODE] == ([] if index is None else [3])
                    and self.results[event.CHECK] == ([] if index is None else [1]), "marker classification")
            if self.boundary == "before_handler":
                hits.append(code)
            else:
                require(self.boundary == "return" and self.cpu.reg_read(self.ax) == 0, "unexpected event return")
        return hits

    def step(self, pair, heading):
        start, target = pair
        self.phase = "step"
        self.cells.clear()
        self.calls.clear()
        self.results = {n: [] for n in (MOVE, SAME, ABLE, event.KIND, SLOT, terrain.IMAGE)}
        self.boundary = None
        self.invoke(WALK, 0, heading, 0)
        self.occupancy(pair, target)
        counts = [int(p in self.markers) for p in (target, start)]
        reads = 4*counts[0]+2*counts[1]
        require(self.boundary == "contacts_done" and self.cells == [target, start]
                and self.results == {MOVE: [1], ABLE: [1], SLOT: [0], SAME: counts,
                    event.KIND: [4]*reads, terrain.IMAGE: [1, 1]}
                and not any(self.calls[n] for n in (event.INDEX, event.CODE, event.CHECK, event.ENTRY)),
                "unexpected walk contact")
        return [self.results[SAME], len(self.results[event.KIND]), self.calls[event.CODE], self.calls[event.ENTRY]]


def _plans(reverse):
    sites = {e.ref: e.source for _, e, *_ in reverse}
    for ref, empty, direction in NEIGHBORS:
        yield sites[ref], empty, direction, ref, None
        yield empty, sites[ref], direction+4, None, ref
    for a, b, direction in ((4303, 4305, 4), (4305, 4303, 0)):
        yield sites[a], sites[b], direction, a, b


def _measure(root, reverse):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    probe = _Contacts(raw, funcs)
    probe.arm(funcs)
    fields = [line.split(b":") for line in checked(root, "data/map/mapwarp.txt", handler.chart.prior.TABLE).splitlines()]
    handler._check_returns(root, fields, reverse)
    grids = handler._grids(root)
    profile = terrain.home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, terrain.home.walk.MAPSET)))
    actors = handler.chart.prior.crossing._sources()[1]
    result = []
    for a, b, direction, left, right in _plans(reverse):
        f, x, y = a
        dx, dy = terrain.home.walk.DIRECTIONS[direction]
        require(b == (f, x+dx, y+dy) and all(grids[f].point(p[1:]) and len(actors.get(p, [])) == int(ref is not None)
                for p, ref in ((a, left), (b, right))), "different standing cells")
        if left and not right:
            empty = [(f, x+u, y+v) for u, v in terrain.home.walk.DIRECTIONS[::2]
                     if grids[f].point((x+u, y+v)) and not actors.get((f, x+u, y+v))]
            require(empty == [b], "different unoccupied cardinal neighbors")
        probe.setup((a, b), direction, grids[f], profile.images, [e for _, e, *_ in reverse if e.source[0] == f])
        before = probe.compare(a) if left and not right else None
        contact = probe.step((a, b), direction)
        result.append([list(a), list(b), left, right, before, *contact, probe.compare(b)])
    return result


def _expected(reverse):
    rows = []
    for a, b, _, left, right in _plans(reverse):
        hits = [3] if left and not right else None
        counts = [int(right is not None), int(left is not None)]
        rows.append([list(a), list(b), left, right, hits, counts, 4*counts[0]+2*counts[1], 0, 0, [3] if right else []])
    return rows


def _check(rows, reverse):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected(reverse)), "changed contact evidence")
    return rows


def report(root=None):
    reverse = handler._return_sites(handler.chart._sources())
    require(digest([reverse, handler.INPUT, EXE_EXPECTED_SHA, CALLERS, NEIGHBORS, event.CLASSES,
                    terrain.home.walk.DIRECTIONS]) == INPUTS, "changed return inputs")
    rows = _check(_expected(reverse) if root is None else _measure(Path(root).resolve(), reverse), reverse)
    comparisons = [v for row in rows for v in (row[4], row[-1]) if v is not None]
    return dict(schema="stoneage.quest.request-gate-retrigger.r1", inputs_sha256=INPUTS, observations_sha256=OBS,
                carrier_sha256=EXE_EXPECTED_SHA, local_routines=len(CALLERS), direct_event_calls=0,
                synthetic_actor_type=1, prewalk_slot_1_value=0, marker_type=4, marker_class=3,
                step_prefixes=len(rows), event_classes=event.CLASSES, explicit_cases=len(comparisons)*len(event.CLASSES),
                stopped_before_handler=sum(map(len, comparisons)), rows=rows,
                columns=["from", "to", "from_marker", "to_marker", "initial_matching_classes",
                         "object_counts_target_then_source", "type4_reads", "step_class_reads", "step_event_calls",
                         "final_matching_classes"],
                limits=dict(event_input_origin=False, live_callbacks=False, later_walk_effects=False,
                            handler_run=False, transfer=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
