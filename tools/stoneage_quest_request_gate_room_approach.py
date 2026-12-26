"""Compare eight room exits from two birth cells and two conditional stands.

Keep each static approach separate from the last-step fixture. Both door
objects remain present. Stop the local walk at contact completion or before
a rejected step writes direction. Never submit an event or use a service.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_departure as departure
from tools import stoneage_quest_request_gate_retrigger as contact
from tools import stoneage_quest_request_gate_reverse as reverse
from tools import stoneage_quest_request_jaruga_walk as path
from tools import stoneage_quest_request_two_birth as birth
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize

chart, event = reverse.chart, reverse.event
home, crossing = chart.prior.home, chart.prior.crossing
PAIRS = {3006: (4257, 4258), 3014: (4271, 4272), 4006: (4303, 4305), 4014: (4310, 4311)}
INPUTS = "cf12f9bc2dc82d5915629b2db69aebeb092e3e2ab7ebd954159cfcc80518739e"
OBS = "47d6a10b8bfe33ac867ffc82227e6a0131db3dd26e9ac35d19b5bef86c5422ed"
# Table line, component size, path lengths, then per-stand results.
SAMPLES = {
    4257: [630, 121, [5, 6],
           [[3, 4, 6, [1, 1, 0], None, 0], [4, 4, 5, [1], None, 1], [5, 4, 4, [1, 1, 1], 4258, 1]]],
    4258: [631, 121, [5, 5],
           [[3, 4, 5, [1, 1, 1], 4257, 1], [4, 4, 4, [1], None, 1], [5, 4, 5, [1, 1, 0], None, 0]]],
    4271: [644, 13, [4, 4], [[3, 3, 4, [1, 1, 1], 4272, 1], [4, 3, 3, [1], None, 1]]],
    4272: [645, 13, [4, 5],
           [[3, 3, 5, [1, 1, 0], None, 0], [4, 3, 4, [1], None, 1], [5, 3, 3, [1, 1, 1], 4271, 1]]],
    4303: [676, 113, [4, 4],
           [[5, 3, 4, [1, 0, 1], None, 0], [6, 3, 3, [1], None, 1], [7, 3, 4, [1, 1, 1], 4305, 1]]],
    4305: [678, 113, [4, 5],
           [[5, 3, 3, [1, 1, 1], 4303, 1], [6, 3, 4, [1], None, 1], [7, 3, 5, [1, 0, 1], None, 0]]],
    4310: [683, 27, [5, 7],
           [[3, 4, 7, [1, 1, 1], 4311, 1], [4, 4, 6, [1], None, 1], [5, 5, 7, [1, 1, 0], None, 0]]],
    4311: [684, 27, [5, 8],
           [[3, 4, 8, [1, 1, 0], None, 0], [4, 4, 7, [1], None, 1], [5, 4, 6, [1, 1, 1], 4310, 1]]],
}


def _inputs():
    rows, actors, edges, _ = crossing._sources()
    origins = [tuple(r["start"]) for r in birth.report()["drafts"][2:]]
    stands = [crossing.TRIPS["timed", n][1] for n in (3, 4)]
    starts = {p[0]: p for p in origins+stands}
    require(origins == list(home.STARTS[2:]) and starts.keys() == PAIRS.keys()
            and all(p not in actors for p in starts.values()), "room starts")
    sites = [(e, token, key, pin) for e, token, key, pin in reverse._sources() if e.source[0] in PAIRS]
    require([e.ref for e, *_ in sites] == [n for refs in PAIRS.values() for n in refs]
            and all(token == "NULL" and e == edges[e.ref] and actors[e.source] == [key]
                    for e, token, key, _ in sites), "exit identity")
    footprint = [(p, [(k, rows[k][4]) for k in keys]) for p, keys in sorted(actors.items()) if p[0] in PAIRS]
    pin = digest([sites, starts, footprint, {f: reverse.MAPS[f] for f in PAIRS}, birth.OBS, reverse.OBS,
                  contact.OBS, chart.prior.TABLE, home.walk.MAPSET, home.walk.DIRECTIONS, EXE_EXPECTED_SHA])
    require(pin == INPUTS, "different room inputs")
    return starts, sites, footprint, rows


class _Registry(reverse._Room):
    native_functions = chart._Map.native_functions

    def read_pair(self, floor, table, lines):
        self.floor = floor
        self.load([lines[n-1] for n, *_ in table], table)
        require(self.count == self.calls["__initObjectOne"] == self.calls["_MAP_addNewObj"] == 2, "door count")
        bindings = []
        for i, (_, _, e, *_) in enumerate(table):
            _, x, y = e.source
            cell = y*reverse.MAPS[floor][1]+x
            node = self.NODES+8*i
            require(struct.unpack("<I", self.cpu.mem_read(self.OBJECTS+296*i, 4)) == (4,)
                    and struct.unpack("<I", self.cpu.mem_read(self.HEAD+4*cell, 4)) == (node,)
                    and struct.unpack("<2I", self.cpu.mem_read(node, 8)) == (i, 0), "room object owner")
            bindings.append((bytes(self.cpu.mem_read(self.OBJECTS+296*i+0x110, 20)),
                             bytes(self.cpu.mem_read(self.RECORDS+32*i, 32))))
        return bindings


class _Last(contact._Contacts):
    # No event reader or entry point is available to this walk.
    native_functions = contact._Contacts.native_functions - {event.ENTRY, event.CODE, event.CHECK, event.INDEX}

    def arm(self, functions):
        from unicorn import UC_HOOK_CODE
        super().arm(functions)
        body, = [dict(r["instructions"]) for r in functions if r["symbol"] == contact.WALK]
        require(body[departure.WRITE].endswith("<__CHAR_setInt>"), "direction boundary")

        def reject(cpu, pc, size, user):
            require(self.phase == "step" and self.read(cpu.reg_read(self.sp)+8, 3) == (0, 7, self.heading),
                    "wrong rejected step")
            self.boundary = "before_direction_write"
            cpu.emu_stop()

        self.cpu.hook_add(UC_HOOK_CODE, reject, begin=departure.WRITE, end=departure.WRITE)

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name == event.KIND:
            self.owners.append(self.read(cpu.reg_read(self.sp)+4, 1)[0])
        elif name == contact.ABLE:
            self.tests.append(self.read(cpu.reg_read(self.sp)+8, 3))
        super().visit(cpu, pc, size, user)

    def inspect(self, grid, records, bindings, target, stand, direction):
        self.heading = direction
        self.owners, self.tests = [], []
        pair = (stand, target)
        self.setup(pair, direction, grid, grid.images, records)
        # The walking fixture reserves object 1 for the actor. Its two
        # marker handles are 2 and 3. Their map-record indices remain 0, 1.
        for i, (obj, record) in enumerate(bindings):
            require(self.cpu.mem_read(contact.OBJECTS+296*(i+2)+0x110, 20) == obj
                    and self.cpu.mem_read(contact.RECORDS+32*i, 32) == record, "wrong door binding")
        f, x, y = target
        _, u, v = stand
        sides = [(f, x, v), (f, u, y)] if x != u and y != v else []
        for j, (_, sx, sy) in enumerate(sides):
            pos = grid.width*sy+sx
            for k, layer in enumerate((contact.TILE, contact.PART)):
                image, = struct.unpack_from(">H", grid.raw, home.path.LS2MAP_HEADER_SIZE+2*pos+k*grid.plane_bytes)
                slot = 4+2*j+k
                self.cpu.mem_write(layer+2*pos, struct.pack("<H", image))
                self.put(0x5d65f8+4*image, slot)
                self.put(contact.IMAGES+68*slot, grid.images[image].walkable)
        if not sides:
            self.step(pair, direction)
        else:
            self.phase = "step"
            self.calls.clear()
            self.results = {n: [] for n in (contact.MOVE, contact.SAME, contact.ABLE, contact.SLOT)}
            self.boundary = None
            self.invoke(contact.WALK, 0, direction, 0)
        passed = self.boundary == "contacts_done"
        current = target if passed else stand
        other = next(e.source for e in records if e.source != target)
        self.occupancy((*pair, other), current)
        flags = self.results[contact.ABLE]
        require(self.tests == [target, *sides] and flags == [int(grid.point(p[1:])) for p in self.tests]
                and passed == all(flags) and (passed or self.boundary == "before_direction_write")
                and self.results[contact.MOVE] == ([1] if passed else [])
                and self.results[contact.SAME] == ([1, 0] if passed else [])
                and self.results[contact.SLOT] == [0] and self.cells == ([target, stand] if passed else [])
                and self.owners == ([2+self.markers[target]]*4 if passed else []), "different door contact")
        return [flags, next((e.ref for e in records if e.source in sides), None), int(passed)]


def _measure(root, sources):
    starts, sites, footprint, rows = sources
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    probe = _Last(raw, funcs)
    probe.arm(funcs)
    pins = {r[0]: tuple(r[1:3]) for r in crossing.read(crossing.NPC)["source_files"]}
    names = {key[0] for _, group in footprint for key, _ in group}
    data = {name: checked(root, "data/npc/"+name, pins[name]) for name in names}
    for p, group in footprint:
        for k, pin in group:
            row = rows[k]
            require(row[5] == p[0] and sha256(data[k[0]][row[2]:row[3]]).hexdigest() == pin, "CREATE footprint")
    lines = checked(root, "data/map/mapwarp.txt", chart.prior.TABLE).splitlines(keepends=True)
    fields = [line.rstrip(b"\r\n").split(b":") for line in lines]
    reverse.handler._check_returns(root, fields, [(None, e, k, pin) for e, _, k, pin in sites])
    table, by_point = [], {e.source: (token, e, key, pin) for e, token, key, pin in sites}
    for n, row in enumerate(fields, 1):
        point = tuple(map(int, row[2].split(b",")))
        if point[0] in PAIRS:
            require(point in by_point, "unexpected room record")
            table.append((n, *by_point.pop(point)))
    require(not by_point, "missing room record")
    chart.prior._rows(fields, table)
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    output = {}
    for floor, refs in PAIRS.items():
        group = sorted(v for v in table if v[2].source[0] == floor)
        records = [v[2] for v in group]
        require(tuple(e.ref for e in records) == refs, "changed local table order")
        bindings = _Registry(raw, funcs).read_pair(floor, group, lines)
        grid = home.path._Grid(root, floor, profile.images, {p for p, _ in footprint}, spec=reverse.MAPS[floor])
        start = starts[floor]
        region = home._fill(grid, start[1:])
        for n, _, e, *_ in group:
            _, x, y = e.source
            approaches = []
            for direction, (dx, dy) in enumerate(home.walk.DIRECTIONS):
                stand = floor, x-dx, y-dy
                if stand[1:] not in region:
                    continue
                prefix = path._sample(grid, (start, stand, None, None))
                trial = probe.inspect(grid, records, bindings, e.source, stand, direction)
                approaches.append([direction, *[length for length, _ in prefix], *trial])
            straight, = [r for r in approaches if r[0] % 2 == 0 and r[-1]]
            lengths = []
            for diagonal in (True, False):
                moves = home.path._find(grid, start[1:], e.source[1:], diagonal)
                home.path._replay(grid, start[1:], e.source[1:], moves, diagonal)
                require(moves[-1] == straight[0], "changed conservative approach")
                lengths.append(len(moves))
            require(lengths == [straight[1]+1, straight[2]+1], "disconnected final step")
            output[e.ref] = [n, len(region), lengths, approaches]
    return output


def _check(result):
    require(digest(result) == OBS and serialize(result) == serialize(SAMPLES), "changed room approaches")
    return result


def report(root=None):
    sources = _inputs()
    starts, sites, *_ = sources
    data = _check(deepcopy(SAMPLES) if root is None else _measure(Path(root).resolve(), sources))
    exits = []
    for e, *_ in sites:
        floor, x, y = e.source
        n, count, lengths, rows = data[e.ref]
        samples = []
        for direction, *values in rows:
            dx, dy = home.walk.DIRECTIONS[direction]
            samples.append([[x-dx, y-dy], direction, *values])
        exits.append(dict(ref=e.ref, table_line=n, start=list(starts[floor]), component=count,
                          source=list(e.source), destination=list(e.destination), strict_steps=lengths, samples=samples))
    traces = [s for r in exits for s in r["samples"]]
    return dict(schema="stoneage.quest.request-gate-room-approach.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, exits=exits,
                length_order=["diagonal_allowed", "cardinal_only"], marker_type=4, marker_class=3,
                terrain_order=["target", "x_side_if_diagonal", "y_side_if_diagonal"],
                sample_columns=["stand", "heading", "prefix_diagonal_allowed", "prefix_cardinal_only",
                                "terrain_checks", "side_exit", "occupancy_updated"],
                trials=len(traces), entered=sum(s[-1] for s in traces),
                entered_beside_other_exit=sum(bool(s[-2]) and s[-1] for s in traces),
                limits=dict(prefix_executed=False, room_admission=False, live_occupancy=False, event_input=False,
                            transfer=False, service=False, later_walk_effects=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
