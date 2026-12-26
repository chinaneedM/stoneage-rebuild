"""Isolate the three template 40 placements and inspect generated slots.

Use fresh in-memory rooms, with one exact CREATE block per trial. Repeat
with a known speaking template loaded before the blank function set.
Observe the generated object and actor. Never run speech or a live service.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_room_approach as approach
from tools import stoneage_quest_request_room_occupants as occupants
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize

room = occupants.overlap
COPY, GET = occupants.listener.COPY, occupants.listener.order.GET
TEMPLATE_BYTES = 0x5a8
CASES = ((40,), (11, 40))
# Site, original CREATE ordinal, direction, terrain and object tiles.
SITES = [([3014, 13, 13], 18, 4, [5002, 0]), ([3014, 17, 13], 17, 4, [5001, 0]),
         ([4014, 18, 13], 24, 6, [5002, 0])]
INPUTS = "2ef2e7242b256ed6fba3be42881054356e703c400fad2ad5e4b6751630ae83c6"
OBS = "6f279298de8ebac3f94ea14444ea5c1988bd1e07f509bd6b9308f8045d7c16b2"


def _sources():
    rows, pins, footprint, _, templates, objects = approach._sources()
    found = [(list(site), key, pin) for site, owners in footprint for key, pin in owners
             if rows[key][13] == [[room.TEMPLATE, 40]]]
    require([(site, key[1], rows[key][10]) for site, key, _ in found] ==
            [(site, i, d) for site, i, d, _ in SITES] and all(not rows[k][15] for _, k, _ in found),
            "changed blank role placements")
    require(digest(approach.SAMPLES) == approach.OBS and approach.ROLES[40] == [-1, None, None],
            "changed approach basis")
    pin = digest([approach.INPUT, approach.OBS, occupants.INPUTS, occupants.OBS, EXE_EXPECTED_SHA,
                  CASES, SITES, found, room.timed.home.walk.MAPSET, COPY, GET, TEMPLATE_BYTES])
    require(pin == INPUTS, "changed generation input")
    return rows, pins, found, templates, objects


class _Blank(occupants._Room):
    native_functions = occupants._Room.native_functions | {GET}

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("_rgetFileName", "_memcpy", "_MAP_getTileAndObjData", "_MAP_getImageInt", COPY):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unverified room caller")
        if name == COPY:
            self.copy_indices.append(struct.unpack("<i", cpu.mem_read(sp+4, 4))[0])
            return super().visit(cpu, pc, size, user)
        if name == "_memcpy":
            if a != room.TABLE+TEMPLATE_BYTES:
                return super().visit(cpu, pc, size, user)
            require(self.case == (11, 40) and c == TEMPLATE_BYTES and sp < b <= STACK-c, "second template")
            self.write(a, bytes(cpu.mem_read(b, c)))
            value = a
        elif name == "_rgetFileName":
            require((a, b, c) == (RAM+512, RAM+1024, 3) and len(self.file) < 64, "source list")
            self.write(b, self.file.encode()+b"\0")
            value = 1
        elif name == "_MAP_getTileAndObjData":
            require((a, b, c) == self.site, "wrong placement")
            self.put(d, self.tiles[0])
            self.put(e, self.tiles[1])
            value = 1
        else:
            require(a in self.tiles and b == 0, "unexpected tile field")
            value = self.images[a].walkable
        self.hooks[name] += 1
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def load(self, files, order, rows):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.reset(b"", {})
        for addr in (room.COUNT, room.CURSOR):
            page = addr & ~4095
            require(not any(page <= pc < page+4096 for pc in self.allowed), "code page")
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        self.files, self.stream = files, None
        self.put(0x1ff68c0, room.TABLE)
        self.put(0x1ff68d0, len(self.case)+1)
        self.write(RAM+256, room.TEMPLATE.encode()+b"\0")
        require(self.call(room.TEMP, RAM+256) == 1 and self.get(0x1ff68e0) == len(self.case)
                and self.calls["_NPC_searchFunctionSet"] == len(self.case), "template count")
        self.sets = [struct.unpack("<i", self.cpu.mem_read(room.TABLE+i*TEMPLATE_BYTES+0x56c, 4))[0]
                     for i in range(len(self.case))]
        self.put(0x1ff68d0, len(self.case))
        require(self.call(room.READ, RAM+512, 16) == 1 and self.get(room.COUNT) == 1, "CREATE count")
        self.template_index = self.get(room.RECORDS+0x9c)
        v = struct.unpack("<19i", self.cpu.mem_read(room.RECORDS, 76))
        require(v[0] == self.site[0] and v[1:9] == self.site[1:]*4 and
                v[9:14] == (self.direction, 100355, 0, 1, 1) and v[16] == 1 and
                not self.string(room.RECORDS+0xbc), "wrong CREATE")
        return {self.key: (0, bytes(self.cpu.mem_read(room.RECORDS, room.STRIDE)))}

    def observe_blank(self, files, case, key, site, direction, tiles, images):
        self.case, self.key, self.file = case, key, key[0]
        self.site, self.direction, self.tiles, self.images = tuple(site), direction, tiles, images
        # The shared harness labels its test records by file arguments. This
        # one has no argument. The label is only bookkeeping, never copied to
        # the reader or the actor. The first pass must use exactly one row.
        self.prepare(files, (self.file,), {key: {15: [[""]]}}, (key,), self.site, {})
        self.put(room.COUNT, 1)
        self.copy_indices = []
        self.results.update({COPY: [], occupants.ACTIVATE: [], occupants.INIT: []})
        self.call(room.LOOP, 1)
        require(self.attempts == [[0, []]] and self.get(room.CURSOR) == self.get(room.RECORDS+0x8c) == 1
                and all(self.calls[n] == 1 for n in (room.WALK, occupants.DEFAULT, COPY, occupants.ACTIVATE,
                        occupants.INIT, room.APPEND, room.INC)) and not self.hooks[occupants.LOAD]
                and self.hooks["_MAP_getTileAndObjData"] == 1, "different generation")
        actor, = self.results[occupants.ACTIVATE]
        obj, = self.results[occupants.INIT]
        require((actor, obj) == (1, 0), "unexpected actor or object")
        node = self.call(room.HEAD, 0, 0, *site)
        require(self.live == {node} and node == occupants.NODES and self.get(node) == obj
                and not self.get(node+4), "map chain")
        ptr, base = occupants.O, occupants.A+occupants.STRIDE
        require(self.get(ptr) == self.get(ptr+0x114) == self.get(base) == 1 and
                [self.get(ptr+i) for i in (0x120, 0x118, 0x11c)] == site and
                [self.get(base+4+4*i) for i in (4, 5, 6, 7)] == site+[direction] and
                self.get(base+0x1f74+70*4) == obj and not self.string(base+0x27c), "wrong object links")
        slots = [self.call(GET, actor, j) for j in range(19)]
        require(slots == [self.get(base+0x2458+j*4) for j in range(19)], "getter disagreement")
        copied, = self.results[COPY]
        index, = self.copy_indices
        return [site, list(case), self.sets, self.template_index, index, copied, actor, obj,
                self.get(base+55*4), [n for n, v in enumerate(slots) if v]]


def _measure(root, sources):
    rows, pins, found, templates, _ = sources
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    lines = checked(root, "data/npc/"+room.TEMPLATE, pins[room.TEMPLATE]).splitlines(True)
    blocks = {11: b"".join(lines[110:118]), 40: b"".join(lines[387:394])}
    require(all(sha256(v).hexdigest() == templates[i][2] for i, v in blocks.items()), "template block")
    home = room.timed.home
    images = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET))).images
    result = []
    for (site, key, pin), (_, _, direction, expected_tiles) in zip(found, SITES, strict=True):
        f, x, y = site
        grid = home.path._Grid(root, f, images, set(), spec=room.crossing.MAPS[f])
        pos = 44+2*(y*grid.width+x)
        tiles = [struct.unpack_from(">H", grid.raw, i)[0] for i in (pos, pos+grid.plane_bytes)]
        require(tiles == expected_tiles and grid.point((x, y)) and grid.width == 30
                and grid.plane_bytes == 1800 and all(images[i].walkable == 1 for i in tiles), "placement tile")
        data = checked(root, "data/npc/"+key[0], pins[key[0]])
        block = data[rows[key][2]:rows[key][3]]
        require(sha256(block).hexdigest() == pin, "CREATE block")
        for case in CASES:
            files = {room.TEMPLATE: lines[0]+b"".join(blocks[i] for i in case),
                     key[0]: data.splitlines(True)[0]+block}
            probe = _Blank(raw, functions)
            result.append(probe.observe_blank(files, case, key, site, direction, tiles, images))
    return result


def _expected():
    return [[site, list(case), [approach.ROLES[i][0] for i in case], len(case)-1, -1, 0, 1, 0, 2, []]
            for site, *_ in SITES for case in CASES]


def _check(observed):
    require(digest(observed) == OBS and serialize(observed) == serialize(_expected()),
            "changed blank role registration or callback slots")
    return observed


def report(root=None):
    sources = _sources()
    rows = _check(_expected() if root is None else _measure(Path(root).resolve(), sources))
    touches = []
    for f, objects in sources[-1].items():
        for i, (_, xy, look, moves, *_) in enumerate(approach.SAMPLES[f][0]):
            for mode in ("area", "facing"):
                _, unknown = approach._scan(objects, xy, look, mode)
                if unknown:
                    touches.append([f, i, xy, look, bool(moves), mode, unknown])
    return dict(schema="stoneage.quest.request-room-blank.r1", inputs_sha256=INPUTS, observations_sha256=OBS,
                approach_sha256=approach.OBS, occupants_sha256=occupants.OBS, template=40, slots=19,
                talk_slot=8, rows=rows, row_columns=["site", "templates", "sets", "template_index",
                    "copy_argument", "copy_result", "actor", "object", "type54", "nonempty_slots"],
                touches=touches, touch_columns=["floor", "pose_zero_based", "xy", "look",
                    "walk_aligned", "scan", "blank_cells"], selected=None, initial_us=1, draw=0,
                limits=dict(full_room=False, actual_order=False, live_presence=False, service=False,
                            dispatch=False, speech=False, player_write=False, movement=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
