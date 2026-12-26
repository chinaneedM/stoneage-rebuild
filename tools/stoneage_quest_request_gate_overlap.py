"""Two same-position room records, with each input order tested separately.

Keep reader, generation eligibility, map list and interaction reach independent.
Use only supplied memory streams. Never create a character, choose a winner,
enter a service or open a game file inside the isolated checks.
"""
import argparse
from pathlib import Path
import struct
from hashlib import sha256

from tools import stoneage_quest_request_two_crossing as crossing
from tools import stoneage_quest_request_timed_crossing as timed
from tools.stoneage_quest_exchange_probe import Probe, RAM, STACK, NPC, PERSON, symbols, EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_exchange_audit import NPC as FILES, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_request_relay import serialize

TEMPLATE = "genout/npcgen.template"
FILES_IN = ("genout/newbie2.create", "sa60/newbie/newbie2.create")
READ, TEMP = "_NPC_readNPCCreateFiles", "_NPC_readTemplateFile"
GATE, INC = "_NPC_createCheckGenerateFromTime", "_NPC_createIncreaseEnemynum"
LOOP, WALK = "_NPC_generateLoop", "_MAP_walkAbleFromPoint"
TALK, MESSAGE = "_NPC_WarpManTalked", "_CheckWarpMsg"
APPEND, HEAD = "_MAP_addNewObj", "__MAP_getTopObj"
TABLE, RECORDS = RAM+0x2000, RAM+0x4000
COUNT, CLOCK, CURSOR = 0x1ff6900, 0x6bf390, 0x5d62a8
STRIDE = 0x2bc
# Initial microseconds, fixed draw, tile fixture and optional occupied row.
TRIALS = ((0, 0, True, None), (1, 0, True, None), (1, 32767, True, None),
          (1, 0, False, None), (1, 0, True, 0), (1, 0, True, 1))
INPUT_HASH = "97b97e564e99dd19dc1330c7b850a0e99e085957a4edae997236513095a517a2"
OBS = "3003351fe8b7b552a9425d7f12f62e091de8f7e48d9f53ed0f421eace2dd3d41"


def _word(x):
    return struct.pack("<I", x)


class _Create(Probe):
    native_functions = frozenset((READ, TEMP, GATE, INC, LOOP, WALK, APPEND, HEAD, "_NPC_IsNPCCreateFile",
        "_strcmptail", "_dchop", "_strcpysafe", "_getStringFromIndexWithDelim_body", "_getFourIntsFromString",
        "_NPC_searchFunctionSet", "_NPC_seekGraphicNumberFromString", "_CHAR_seekGraphicNumberFromString",
        "_strtolchecknum", "_hashpjw", "_NPC_templateGetTemplateIndex", "_NPC_createInitTime",
        "_NPC_CHECKCREATEINDEX", "_NPC_CHECKTEMPLATEINDEX", "_NPC_getCreateInt"))

    def get(self, addr):
        return int.from_bytes(self.cpu.mem_read(addr, 4), "little")

    def put(self, addr, value):
        self.cpu.mem_write(addr, _word(value))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name in ("___getreent", "_fprintf", "_fwrite", "_strlen", "_memset",
                                           "_strchr", "_strcmp", "_strcpy", "___chkstk", "_strstr"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected call")
        self.hooks[name] += 1
        value = 0
        if name == "_fopen":
            key = self.string(a).decode("ascii")
            require(self.stream is None and self.string(b) == b"r" and key in self.files, "stream")
            self.stream = iter(self.files[key].splitlines(True))
            value = 1
        elif name == "_fgets":
            require(c == 1 and b in (128, 512), "read")
            line = next(self.stream, None)
            if line is not None:
                require(len(line) < b and b"\0" not in line, "record extent")
                self.write(a, line+b"\0")
                value = a
        elif name == "_fclose":
            require(a == 1 and self.stream is not None, "close")
            self.stream = None
        elif name == "_getFilesearchnum":
            value = 3
        elif name == "_allocateMemory":
            if a == 8:
                require(self.nodes < 2, "unexpected list extension")
                value = RAM+0x18000+self.nodes*8
                self.nodes += 1
            else:
                value = {192: RAM+1024, 16*STRIDE: RECORDS}[a]
        elif name == "_freeMemory":
            require(a == RAM+1024, "file list")
        elif name == "_rgetFileName":
            require((a, b, c) == (RAM+512, RAM+1024, 3), "file list")
            for i, key in enumerate(self.order):
                self.write(b+i*64, key.encode()+b"\0")
            value = 2
        elif name == "_MAP_IsThereSpecificFloorid":
            require(a in (1014, 2014, 3014, 4014, 1011, 2011, 3011, 4011), "floor")
            value = 1
        elif name == "_memcpy":
            require((c == STRIDE and RECORDS <= a < RECORDS+16*STRIDE or c == 0x5a8 and a == TABLE)
                    and sp < b <= STACK-c, "row copy")
            self.write(a, bytes(cpu.mem_read(b, c)))
            value = a
        elif name == "_strcasecmp":
            x, y = self.string(a).lower(), self.string(b).lower()
            value = (x > y) - (x < y)
        elif name == "_strtol":
            data = self.string(a)
            require(c == 10 and data and (data.isdigit() or data[:1].isalpha()), "numeric projection")
            if data.isdigit():
                value = int(data)
            self.write(b, _word(a+(len(data) if data.isdigit() else 0)))
        elif name == "_atoi":
            value = int(self.string(a) or b"0")
        elif name == "_rand":
            value = self.draw
        elif name == "_MAP_getTileAndObjData":
            require((a, b, c) == self.site, "wrong coordinate")
            self.write(d, _word(5001))
            self.write(e, _word(0))
            value = 1
        elif name == "_MAP_getImageInt":
            require(a in (0, 5001) and b == 0, "collision query")
            value = int(self.passable)
        elif name == "_CHAR_getDefaultChar":
            # Record the request and return failure, so neither object is spawned.
            self.attempts.append(self.get(CURSOR))
        else:
            raise ValueError("unexpected room dependency " + str(name))
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def call(self, name, *args):
        self.boundary = None
        self.invoke(name, *args)
        return self.cpu.reg_read(self.ax)

    def load(self, files, order, rows):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.reset(b"", {})
        for addr in (COUNT, CURSOR):
            page = addr & ~4095
            require(not any(page <= p < page+4096 for p in self.allowed), "code page")
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        self.order, self.files, self.stream = order, files, None
        self.put(0x1ff68c0, TABLE)
        self.put(0x1ff68d0, 2)
        self.write(RAM+256, TEMPLATE.encode()+b"\0")
        require(self.call(TEMP, RAM+256) == 1 and self.get(0x1ff68e0) == 1
                and [self.get(TABLE+j) for j in (0x540, 0x544, 0x560, 0x56c)] == [1, 1, 0, 26],
                "template flags or function set")
        self.put(0x1ff68d0, 1)
        require(self.call(READ, RAM+512, 16) == 1 and self.get(COUNT) == 12
                and self.hooks["_fopen"] == self.hooks["_fclose"] == 5, "incomplete room files")
        records = {}
        keys = [(name, j) for name in order for j in range(4 if name == FILES_IN[0] else 8)]
        for i, key in enumerate(keys):
            ptr = RECORDS+STRIDE*i
            r = rows[key]
            require(self.get(ptr) == r[5] and self.get(ptr+0x9c) == 0
                    and self.string(ptr+0xbc) == b"file:"+r[15][0][0].encode(), "changed file order")
            if r[5] in crossing.ROOMS:
                v = struct.unpack("<19i", self.cpu.mem_read(ptr, 76))
                require(v[1:9] == crossing.ROOMS[r[5]]*4 and v[9:14] == (r[10], r[6], 0, 1, 1)
                        and v[16] == 1 and not any(self.cpu.mem_read(ptr+0x8c, 16)), "placement or delay")
                records[key] = i, bytes(self.cpu.mem_read(ptr, STRIDE))
        return records

    def trial(self, site, pair, micros, draw, passable, occupied):
        self.site, self.draw, self.passable = site, draw, passable
        self.write(RECORDS, b"".join(pair))
        self.put(COUNT, 2)
        self.put(CURSOR, 0)
        self.put(CLOCK, 0)
        self.put(CLOCK+4, micros)
        self.attempts = []
        self.calls.clear()
        self.hooks.clear()
        if occupied is not None:
            self.call(INC, occupied)
        self.call(LOOP, 1)
        require(self.calls[GATE] == 2 and self.calls[WALK] == self.hooks["_rand"]
                and self.hooks["_MAP_getTileAndObjData"] == self.calls[WALK], "generation coverage")
        return [self.calls[WALK], self.attempts]

    def objects(self, site, order):
        # Independent cell/list fixture. An object number is a label, never
        # the result of a creation call. Exercise a duplicate number too.
        floor = site[0]
        self.nodes = 0
        desc, index, cells = RAM+0x8000, RAM+0x9000, RAM+0x10000
        for addr, value in ((0x616638, floor), (0x616628, index), (0x6165f8, desc),
                            (index+floor*4, 0), (desc+4, 30), (desc+8, 30), (desc+0x54, cells)):
            self.put(addr, value)
        self.write(cells, bytes(30*30*4))
        rc = [self.call(APPEND, *site, n) for n in (*order, order[0])]
        ptr = self.call(HEAD, 0, 0, *site)
        seen = []
        while ptr:
            require(len(seen) < 2 and ptr == RAM+0x18000+len(seen)*8, "unexpected list")
            seen.append(self.get(ptr))
            ptr = self.get(ptr+4)
        return [rc, seen]


class _Reach(Probe):
    native_functions = frozenset({TALK, "_NPC_Util_isFaceToFace", "_NPC_Util_isFaceToChara",
                                  "_CHAR_getCoordinationDir"})

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("_CHAR_getInt", MESSAGE):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b = struct.unpack("<3I", cpu.mem_read(sp, 12))
        require(ret in self.allowed, "unknown caller")
        if name == MESSAGE:
            require((a, b) == (NPC, PERSON), "wrong pair")
            self.boundary = MESSAGE
            cpu.emu_stop()
            return
        cpu.reg_write(self.ax, self.coords[a][b])
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def check(self, arg, site, face, alternate):
        hits = []
        for distance in (1, 2):
            for i, (u, v) in enumerate(timed.home.walk.DIRECTIONS):
                player = site[0], site[1]+distance*u, site[2]+distance*v
                for look in range(8):
                    self.reset(arg, {})
                    if alternate:
                        self.work = {(NPC, 86): 1, (NPC, 88): 0}
                    self.coords = {NPC: dict(enumerate((*site, face), 4)),
                                   PERSON: {**dict(enumerate((*player, look), 4)), 54: 1}}
                    self.invoke(TALK, NPC, PERSON, RAM+32, 0, 0xffffffff)
                    if self.boundary != "return":
                        require(self.boundary == ("_getfdFromCharaIndex" if alternate else MESSAGE),
                                "changed pre-service stop")
                        hits.append([distance, i, look])
        return hits


def _sources():
    rows, actors, _, facts = crossing._sources()
    index = read(FILES)
    pins = {r[0]: tuple(r[1:3]) for r in index["source_files"]}
    template, = [r for r in index["template_rows"] if r[3] == "npcgen_warpman"]
    require(template[:2] == [TEMPLATE, 11] and template[4] == "WarpMan", "wrong template")
    pairs = {}
    for i, (f, xy) in enumerate(crossing.ROOMS.items()):
        pair = actors[f, *xy]
        conflict = facts["timed_conflicts"][i]
        require([k[0] for k in pair] == list(FILES_IN) and [rows[k][15][0][2] for k in pair] == conflict["pins"]
                and conflict["target"] == list(timed.LANDING) and conflict["competing_warp_triples"] == 0
                and all(rows[k][10] == (4, 7)[i] for k in pair), "different room bindings")
        pairs[f] = pair
    basis = [template, pins[TEMPLATE], [pins[n] for n in FILES_IN], facts["timed_conflicts"],
             [rows[k] for pair in pairs.values() for k in pair], [crossing.MAPS[f] for f in pairs],
             timed.home.walk.MAPSET, EXE_EXPECTED_SHA, timed.INPUT_HASH, TRIALS]
    require(digest(basis) == INPUT_HASH, "different overlap inputs")
    return rows, actors, pairs, pins, template[2]


def _dispatch(functions):
    # Static control-flow only. Neither top-level conversation dispatch nor
    # either interaction callback is executed through the list.
    fn = {f["symbol"]: f["instructions"] for f in functions}
    for name, i, target in ((LOOP, 579, "__initObjectOne"), ("__initObjectOne", 53, APPEND),
                            ("_rgetFileName", 12, "_rrd"), ("_rrd", 16, "_readdir")):
        require(fn[name][i][1].endswith("<"+target+">"), "changed discovery or object call")
    v = fn["_CHAR_Talk"]
    for head, check, callback, step, test in ((534, 634, 652, 546, 547), (942, 961, 979, 954, 944)):
        require(v[head][1].endswith("<"+HEAD+">") and v[check][1].endswith("<_CHAR_Talk_check>")
                and v[callback][1].split() == ["call", "eax"]
                and v[callback+4][1].endswith("<_CHAR_getInt>")
                and v[callback+6][1].split()[:2] == ["jne", format(v[step][0], "x")]
                and v[step][1] == v[callback+7][1] and v[step][1].endswith("[esi+0x4]")
                and v[callback+10][1].split()[:2] == ["jmp", format(v[test][0], "x")],
                "changed post-callback scan")


def _measure(root, sources):
    rows, actors, pairs, pins, pin = sources
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    _dispatch(functions)
    files = {n: checked(root, "data/npc/"+n, pins[n]) for n in (TEMPLATE, *FILES_IN)}
    # Pass the original header and the exact one referenced template, plus
    # two complete CREATE files. Host directory enumeration is never used.
    lines = files[TEMPLATE].splitlines(True)
    block = b"".join(lines[110:118])
    require(sha256(block).hexdigest() == pin, "template block")
    files[TEMPLATE] = lines[0] + block
    profile = timed.home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, timed.home.walk.MAPSET)))
    reach = _Reach(raw, functions)
    service = timed._Service(raw, functions)
    rooms = []
    for f, pair in pairs.items():
        x, y = crossing.ROOMS[f]
        site = f, x, y
        grid = timed.home.path._Grid(root, f, profile.images, actors, spec=crossing.MAPS[f])
        pos = 44+2*(y*grid.width+x)
        images = [struct.unpack_from(">H", grid.raw, i)[0] for i in (pos, pos+grid.plane_bytes)]
        require(images == [5001, 0] and grid.point((x, y)) and grid.width == 30 and grid.plane_bytes == 1800
                and all(profile.images[i].walkable == 1 for i in images), "placement tile")
        stand, facing = crossing.TRIPS["timed", 3 if f == 3014 else 4][1:]
        cells = timed.home._fill(grid, stand[1:])
        available = [[d, i, (i+4) % 8] for d in (1, 2) for i, (dx, dy) in enumerate(timed.home.walk.DIRECTIONS)
                     if (x+d*dx, y+d*dy) in cells]
        accepted = []
        for j, key in enumerate(pair):
            fields = dict(list(timed.iter_blocks(root / "data/npc" / key[0]))[key[1]])
            name = rows[key][15][0][0]
            checked(root, "data/npc/"+name, pins[name])
            arg = timed.merge_file(root / "data/npc" / name)
            require(b"time" not in fields and fields[b"createnum"] == fields[b"ignoreinvincible"] == b"1"
                    and fields[b"enemy"] == b"npcgen_warpman|file:"+name.encode(), "room record")
            service.inspect(fields[b"borncenter"], site, arg, j == 1)
            hits = reach.check(arg, site, rows[key][10], j == 1)
            require(hits == _hits(rows[key][10]), "changed orientation matrix")
            accepted.append([h for h in hits if h in available])
        require([1, (facing+4) % 8, facing] in accepted[0], "original approach not represented")
        rooms.append(dict(site=list(site), reachable_cells=len(cells), rays=available, passed=accepted))
    orders = []
    for order in (FILES_IN, FILES_IN[::-1]):
        probe = _Create(raw, functions)
        records = probe.load(files, order, rows)
        for f, pair in pairs.items():
            seq = sorted(pair, key=lambda k: records[k][0])
            site = (f, *crossing.ROOMS[f])
            tests = [probe.trial(site, [records[k][1] for k in seq], *t) for t in TRIALS]
            labels = [1+pair.index(k) for k in seq]
            orders.append(dict(floor=f, indices=[records[k][0] for k in seq], labels=labels,
                               trials=tests, list_fixture=probe.objects(site, labels)))
    return dict(rooms=rooms, orders=orders)


def _hits(face):
    return [[1, i, (i+4) % 8] for i in range(8)] + [[2, face, (face+4) % 8]]


def _expected():
    rooms, orders = [], []
    for f, count, face, second in ((3014, 13, 4, (4, 5)), (4014, 27, 7, (5, 6))):
        rays = [[1, 4, 0], [1, 5, 1], [1, 6, 2]] + [[2, i, (i+4) % 8] for i in second]
        passed = [[h for h in _hits(face) if h in rays] for _ in range(2)]
        rooms.append(dict(site=[f, *crossing.ROOMS[f]], reachable_cells=count, rays=rays, passed=passed))
    tests = [[0, []], [2, [0, 1]], [2, [0, 1]], [2, []], [1, [1]], [1, [0]]]
    for f, indices, labels in ((3014, [2, 8], [1, 2]), (4014, [3, 10], [1, 2]),
                               (3014, [4, 10], [2, 1]), (4014, [6, 11], [2, 1])):
        orders.append(dict(floor=f, indices=indices, labels=labels, trials=tests, list_fixture=[[1, 1, 0], labels]))
    return dict(rooms=rooms, orders=orders)


def _check(data):
    require(digest(data) == OBS and serialize(data) == serialize(_expected()), "different order, gate or reach")
    return data


def report(root=None):
    sources = _sources()
    data = _expected() if root is None else _measure(Path(root).resolve(), sources)
    return dict(schema="stoneage.quest.request-gate-overlap.r1", inputs_sha256=INPUT_HASH, observations_sha256=OBS,
                exe_sha256=EXE_EXPECTED_SHA, labels=["target_argument", "alternate_argument"], index_base=0,
                create_file_rows=12, delay=0, cap_per_record=1, cases=TRIALS,
                case_columns=["elapsed_us", "draw", "passable", "occupied_index"],
                trial_columns=["tile_checks", "draft_requests"], ray=["distance", "side", "player_facing"],
                tested_orientations=512, static_talk_loops=2, selected=None, **_check(data),
                limits=dict(directory_order=False, character_created=False, live_occupancy=False,
                            dispatcher_executed=False, window_sent=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
