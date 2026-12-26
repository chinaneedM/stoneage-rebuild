"""Distinguish a map event class from a time-of-day admission rule.

Inspect 46 PC village source cells. The isolated map branch uses blank tile
planes, original object insertion and one-cell reads. The separate NPC branch
uses a one-slot draft and the original callback registry. No dispatch,
movement, service, player record, network, or clock change outside scratch.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_timed_crossing as prior
from tools import stoneage_recovered25_clock_phase_replay as conversion
from tools.stoneage_dat_probe import EVENT_MASK, parse_dat
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, Probe, RAM, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

clock = prior.clock
TEMPLATE = "genout/npcgen.template"
CLIENT = {
    3000: ("map/3000.dat", "3337fb536f3e0938527ac3f6a650427424c20e3a824aae0eb17192fdd177013e"),
    4000: ("map/4000.DAT", "9d327505c74ccb27b62bcce7259be246c9c4a0477c6ee0fceb78f921e7a0dfa5"),
}
OFFSETS = (0, 1068, 1069, 1596, 1597, 3705, 3706, 4918, 4919, 5399)
INPUTS = "8419bf3573cc830df842a74fdf44147ce154010636a0e871c0a9bb5a3cb97e15"
OBS = "de089afdf73930d2398348b971f16d9eea5306db6b88df44add6ac7cfec8e7e6"


def _sources():
    rows, actors, edges, _ = prior.crossing._sources()
    sites = []
    for e in sorted(edges.values(), key=lambda x: x.ref):
        if e.source[0] not in CLIENT:
            continue
        key, = actors[e.source]
        r = rows[key]
        token = prior.crossing.birth.CLOCK.get(e.ref, "NULL")
        require(r[7] == list(e.source[1:])*2 and r[9] == 1 and r[11] == "npcgen_warp"
                and r[13] == [[TEMPLATE, 21]] and e.condition == (None if token == "NULL" else "clock"),
                "unbound CREATE placement")
        sites.append((e, token, key, r[4]))
    require(len(sites) == len({e.source for e, *_ in sites}) == 46 and
            digest([sites, CLIENT, prior.TABLE, prior.CODES, EXE_EXPECTED_SHA, clock.BLOB, OFFSETS]) == INPUTS,
            "village evidence changed")
    return sites


def _client(root, sites):
    for floor, (name, pin) in CLIENT.items():
        checked(root, name, (135008, pin))
        w, h, _, _, plane = parse_dat(root / name)
        events = {(i % w, i // w): v & EVENT_MASK for i, v in enumerate(plane) if v & EVENT_MASK}
        expected = {e.source[1:]: prior.CODES[token] for e, token, *_ in sites if e.source[0] == floor}
        require((w, h) == (150, 150) and expected == events, "different client event plane")


def _pages(probe, *pages):
    from unicorn import UC_PROT_READ, UC_PROT_WRITE, UC_HOOK_MEM_READ
    for p in pages:
        require(not any(p <= pc < p+4096 for pc in probe.allowed), "overlapping code")
        probe.cpu.mem_protect(p, 4096, UC_PROT_READ | UC_PROT_WRITE)

    def unexpected(*_):
        raise ValueError("unexpected time read in map or NPC branch")

    probe.cpu.hook_add(UC_HOOK_MEM_READ, unexpected, begin=0x6bf390, end=0x6bf397)


class _Map(prior._Loader):
    # Exercise the real object path instead of the earlier object receipt.
    native_functions = prior._Loader.native_functions | {
        "__initObjectOne", "_MAP_addNewObj", "_MAP_getdataFromRECT", "_OBJECT_getType",
        "_OBJECT_getchartype", "_strcpysafe", "_makeEscapeString", "_clipRect", "_cnv10to62", "_dchop"}
    MAP, INDEX, BLANK, HEAD, OBJECTS, NODES = (RAM+n for n in (12288, 16384, 32768, 81920, 180000, 190000))

    def reset(self, *args):
        super().reset(*args)
        _pages(self, 0x5ab000, 0x616000, 0x619000)
        require(self.floor in CLIENT, "unexpected floor")
        for addr, fields in ((0x5ab240, [0]), (0x5ab250, [self.OBJECTS]), (0x5ab260, [32]),
                             (0x616628, [self.INDEX]), (0x616638, [self.floor]), (0x6165f8, [self.MAP]),
                             (self.MAP, [self.floor, 150, 150]), (self.MAP+0x4c, [self.BLANK, self.BLANK, self.HEAD])):
            self.cpu.mem_write(addr, _words(fields))
        self.write(self.INDEX, b"\xff"*(4*self.floor))
        self.write(self.INDEX+4*self.floor, _words([0]))
        self.count = 0

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("__initObjectOne", "_allocateMemory", "_memcpy", "_snprintf", "_strcpy"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d = struct.unpack("<5I", cpu.mem_read(sp, 20))
        require(ret in self.allowed, "map caller")
        if name == "__initObjectOne":
            require(pc in self.allowed and cpu.mem_read(c, 4) == _words([4]), "map object")
            self.requests.append(struct.unpack("<5i", cpu.mem_read(c+0x110, 20)))
            return super().visit(cpu, pc, size, user)
        if name == "_allocateMemory":
            require(a == 8 and self.count < 32, "node extent")
            result = self.NODES + 8*self.count
            self.count += 1
        elif name == "_memcpy":
            require(c == 296 and a == self.OBJECTS + 296*(self.count-1) and RAM <= b <= STACK-c,
                    "object copy")
            self.write(a, bytes(cpu.mem_read(b, c)))
            result = a
        elif name == "_strcpy":
            if RAM <= a <= STACK:
                return super().visit(cpu, pc, size, user)
            data = self.string(b) + b"\0"
            require(0x616648 <= a and a+len(data) < 0x616700, "map text bound")
            cpu.mem_write(a, data)
            result = a
        else:
            fmt = self.string(c)
            require(b == 128 and fmt in (b"%s|", b"%s,"), "map format")
            data = fmt % self.string(d)
            require(len(data) < b, "map field extent")
            self.write(a, data + b"\0")
            result = len(data)
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def event(self, xy, offset):
        rect = _words([*xy, 1, 1])
        self.cpu.mem_write(0x6bf390, _words([clock.START+offset]))
        self.write(RAM+2048, rect)
        self.boundary = None
        self.invoke("_MAP_getdataFromRECT", self.floor, RAM+2048, RAM+2100)
        require(self.cpu.reg_read(self.ax) == 0x616648 and self.cpu.mem_read(RAM+2100, 16) == rect,
                "one-cell map read")
        head, _, val = self.string(0x616648).rpartition(b"|")
        require(head == b"|0|" and val in (b"", b"3", b"6", b"7"), "unexpected event")
        return int(val or b"0")

    def observe(self, floor, lines, table):
        self.floor = floor
        self.load([lines[n-1] for n, *_ in table], table)
        require(self.count == self.calls["__initObjectOne"] == self.calls["_MAP_addNewObj"] == len(table),
                "registration coverage")
        events = {e.ref: [self.event(e.source[1:], off) for off in OFFSETS] for _, _, e, *_ in table}
        require(self.calls["_OBJECT_getchartype"] == len(table)*len(OFFSETS)
                and self.event((0, 0), OFFSETS[0]) == 0, "unreviewed class or blank cell")
        return events


class _Role(Probe):
    native_functions = frozenset((
        "_NPC_searchFunctionSet", "_NPC_copyFunctionSetToChar", "_CHAR_getDefaultChar", "_initFunctionTable",
        "_checkStringsUnique", "_hashpjw", "_getFunctionPointerFromName", "_CHAR_initCharOneArray",
        "_NPC_WarpInit", "__CHAR_getChar", "__CHAR_setInt", "_NPC_Util_GetArgStr",
        "_NPC_Util_CheckAssignArgFile", "_getStringFromIndexWithDelim_body", "_strcpysafe"))
    ACTOR, DRAFT, ROLE = RAM+4096, RAM+20480, RAM+32000

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name in ("_strlen", "_strcmp", "_memset", "_strcpy", "___chkstk", "_strstr"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c = struct.unpack("<4I", cpu.mem_read(sp, 16))
        require(ret in self.allowed, "role caller")
        if name == "_strcasecmp":
            x, y = self.string(a).lower(), self.string(b).lower()
            result = (x > y) - (x < y)
        else:
            require(name == "_memcpy" and c == 0x24a4 and a == self.ACTOR and b == self.DRAFT, "actor copy")
            self.write(a, bytes(cpu.mem_read(b, c)))
            result = a
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def call(self, name, *args):
        self.boundary = None
        self.invoke(name, *args)
        return self.cpu.reg_read(self.ax)

    def prepare(self, role):
        self.reset(b"", {})
        _pages(self, 0x55e000, 0x55f000, 0x560000, 0x569000)
        require(role == b"Warp" and self.call("_initFunctionTable") == 1, "role registry")
        for addr, val in ((0x6c63f0, self.ACTOR), (0x5ab500, 1), (0x5ab510, 0), (0x5ab520, 0)):
            self.cpu.mem_write(addr, _words([val]))
        self.write(self.ROLE, role+b"\0")
        self.role = self.call("_NPC_searchFunctionSet", self.ROLE)
        require(self.role == 4, "different function set")

    def observe(self, suffix, source):
        # Same plain data suffix as the CREATE record, no rewriting into a
        # file or another argument form. This is not the full generator.
        require(0 < len(suffix) < 64 and b"\0" not in suffix, "argument size")
        require(self.call("_CHAR_getDefaultChar", self.DRAFT, 0xffffffff) == 1
                and self.call("_NPC_copyFunctionSetToChar", self.role, self.DRAFT) == 1
                and self.call("_getFunctionPointerFromName", self.DRAFT+0x1d14) == self.entry["_NPC_WarpInit"],
                "wrong init callback")
        self.write(self.DRAFT+0x27c, suffix+b"\0")
        self.write(self.DRAFT+0xdc, _words([2]))
        self.write(self.DRAFT+20, _words(source))
        self.calls.clear()
        self.results["_NPC_WarpInit"] = []
        rc = self.call("_CHAR_initCharOneArray", self.DRAFT)
        require(self.calls["_NPC_Util_GetArgStr"] == 1 and self.string(self.ACTOR+0x27c) == suffix
                and self.cpu.mem_read(self.ACTOR+0xdc, 4) == _words([7]), "initializer was not reached")
        value, = self.results["_NPC_WarpInit"]
        return [value, -1 if rc == 0xffffffff else rc, int.from_bytes(self.cpu.mem_read(self.ACTOR, 4), "little")]


class _Clock(Probe):
    native_functions = frozenset(("_NPC_TimeWarpCheck", "_RealTimeToLSTime", "_getLSTime"))

    def measure(self, suffix):
        self.reset(b"", {})
        self.write(RAM+1024, suffix+b"\0")
        pairs = []
        for off in OFFSETS:
            self.cpu.mem_write(0x6bf390, _words([clock.START+off]))
            self.results["_getLSTime"] = []
            self.boundary = None
            self.invoke("_NPC_TimeWarpCheck", 0, RAM+1024, 0)
            phase, = self.results["_getLSTime"]
            code = self.cpu.reg_read(self.ax)
            pairs.append([phase, -1 if code == 0xffffffff else code])
        require(self.calls["_RealTimeToLSTime"] == len(OFFSETS) and not self.hooks["__CHAR_getWorkInt"],
                "unexpected mode")
        return pairs


def _screen(funcs):
    # Read only the type comparison. Never invoke event dispatch.
    calls = [t for r in funcs for _, t in r["instructions"] if t.startswith(("call", "jmp"))
             and t.endswith("<_NPC_TimeWarpCheck>")]
    event, = [r["instructions"] for r in funcs if r["symbol"] == "_EVENT_main"]
    require(not calls and digest(event) == "dcfe5260ce5feb34b4e547fb068035f73990b51e06e6d73e63958065959b10b7"
            and event[106][1].endswith("<_OBJECT_getchartype>") and event[107][1].startswith("cmp")
            and event[108][1].startswith("jne") and event[119][1].endswith("<_MAPPOINT_MapWarpHandle>"),
            "review class comparison and clock references")


def _private(root, sites):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    _screen(funcs)
    lines = checked(root, "data/map/mapwarp.txt", prior.TABLE).splitlines(keepends=True)
    data = [s.rstrip(b"\r\n").split(b":") for s in lines]
    table = []
    by_source = {e.source: (token, e, key, pin) for e, token, key, pin in sites}
    for n, row in enumerate(data, 1):
        point = tuple(map(int, row[2].split(b",")))
        if point[0] in CLIENT:
            require(point in by_source, "unmatched map row")
            table.append((n, *by_source.pop(point)))
    require(not by_source, "missing map record")
    prior._rows(data, table)
    events = {}
    for floor in CLIENT:
        group = [r for r in table if r[2].source[0] == floor]
        events.update(_Map(raw, funcs).observe(floor, lines, group))
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    blocks = {}
    for name in {k[0] for _, _, k, _ in sites} | {TEMPLATE}:
        checked(root, "data/npc/" + name, pins[name])
        blocks[name] = list(iter_blocks(root / "data/npc" / name))
    template = dict(blocks[TEMPLATE][21])
    npc, helper = _Role(raw, funcs), _Clock(raw, funcs)
    npc.prepare(template[b"functionset"])
    observed = []
    for edge, token, (name, ordinal), _ in sites:
        entries = blocks[name][ordinal]
        fields = dict(entries)
        kind, _, suffix = fields[b"enemy"].partition(b"|")
        target = "|".join(map(str, edge.destination)).encode()
        require(len(fields) == len(entries) and kind == template[b"templatename"] == b"npcgen_warp"
                and int(fields[b"floorid"]) == edge.source[0] and fields[b"time"] == b"0"
                and tuple(map(int, fields[b"borncorner"].split(b","))) == edge.source[1:]*2
                and suffix == target + (b"" if token == "NULL" else b"|" + token.encode()), "changed CREATE input")
        observed.append([edge.ref, events[edge.ref], npc.observe(suffix, edge.source), helper.measure(suffix)])
    return observed


def _expected(sites):
    phases = [clock.phase(conversion.descendant_clock(clock.START+i)[2]) for i in OFFSETS]
    return [[e.ref, [prior.CODES[token]] * len(OFFSETS), [0, -1, 0],
             [[p, -1 if token == "NULL" else clock.LABELS.index(token)] for p in phases]]
            for e, token, *_ in sites]


def _collect(sites, observed):
    require(digest(observed) == OBS and serialize(observed) == serialize(_expected(sites)),
            "event class, time, or registration drift")
    profiles = []
    for floor, (_, pin) in CLIENT.items():
        values = [(e, token, row) for (e, token, *_), row in zip(sites, observed, strict=True)
                  if e.source[0] == floor]
        codes = Counter(row[1][0] for _, _, row in values)
        special = [dict(ref=e.ref, source=list(e.source), destination=list(e.destination),
                        marker=token, map_class=r[1][0], helper_code=r[3][0][1])
                   for e, token, r in values if token != "NULL"]
        profiles.append(dict(floor=floor, client_sha256=pin, cells=len(values),
                             class_counts={str(k): v for k, v in codes.items()}, conditional=special))
    return dict(schema="stoneage.quest.request-gate-clock.r1", source_sha256=INPUTS,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, mapwarp_sha256=prior.TABLE[1],
                clock_blob=clock.BLOB, profiles=profiles, offsets=list(OFFSETS),
                phases=[p for p, _ in observed[0][3]], map_registrations=len(observed),
                event_reads=sum(len(row[1]) for row in observed), blank_controls=2,
                marker_decodes=sum(len(row[3]) for row in observed), map_and_initialization_clock_reads=0,
                simple_init_zero=sum(row[2][0] == 0 for row in observed),
                array_negative_inactive=sum(row[2][1:] == [-1, 0] for row in observed),
                direct_clock_helper_references=0, static_event_type_comparison=True,
                limits=dict(full_generation=False, event_executed=False, client_logic=False,
                            admission_verified=False, service_chosen=False, player_write=False, movement=False))


def report(root=None, client_root=None):
    clock.verify(clock.load_report())
    sites = _sources()
    if client_root is not None:
        _client(Path(client_root).resolve(), sites)
    rows = _expected(sites) if root is None else _private(Path(root).resolve(), sites)
    return _collect(sites, rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path, help="optional same-sample root with the two village DAT files")
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
