"""Audit the two conditional room approaches without joining a service gap.

Record only numeric observations and digests from the supplied PC sample. The isolated
map loader receives in-memory rows and synthetic object receipts. No callback
moves a player or chooses which of two coincident services is present.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import struct

from tools import stoneage_quest_request_clock as clock
from tools import stoneage_quest_request_two_approaches as local
from tools import stoneage_quest_request_two_crossing as crossing
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC as ACTOR, Probe, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_transport_usage_probe import merge_file

home = crossing.home
TABLE = (110674, "b7b50f42efa8e5a3f740d49a8d0c01cbf994d1bb66151b16ff5b5e7c14e7595c")
LANDING = (2000, 65, 58)
# CREATE placement, one-based table row and time marker. These
# classes are not the phase numbers returned by the separate clock helper.
TIMED = ((1380, 1121, "N"), (2786, 2746, "A"), (2788, 2748, "M"), (2789, 2749, "M"),
         (2791, 2751, "M"), (2843, 2801, "N"), (4071, 1422, "M"), (4074, 1425, "A"),
         (4193, 1544, "M"), (4196, 1547, "A"), (4267, 640, "M"), (4270, 643, "A"),
         (4306, 679, "M"), (4309, 682, "A"))
PLAIN = ((856, 1324), (861, 1329), (866, 1334), (870, 1338), (4256, 629), (4257, 630),
         (4271, 644), (4272, 645), (4302, 675), (4303, 676), (4310, 683), (4311, 684))
CODES = {"NULL": 3, "M": 6, "A": 7, "N": 8}
INPUT_HASH = "7ec905a3eca5687547261d895d9be28ac628bf2e556a573867086a298bb21996"
SAMPLE_HASH = "a62e8fc329fc6401181d42303a89bc6b70f9348042dfd252bd1adffe5e794361"
SAMPLES = (
    (4, 4, '2f1c5a21c8b29b432b2b6593834069becb5b09334ea9d30d5d1bf7f3add82f19'),
    (18, 24, 'c01fa17fad79718a61b520995aa9261f53cdfe7310210fb868493f59b53adaea'),
    (5, 6, '7ca05a437e63e91d0ca2620abb191dd0ca760051ee9b36719935815bdfa742b7'),
    (4, 5, 'be001c24e55cd6d578e064be70eb7ab41c1e29b20dba63a0cb8bb7b3619ae07c'),
    (5, 7, 'd8d19caebfb9c78712002add9f6381d7910aa54732d4a891c7dfd706d9a1b0b0'),
    (24, 27, 'e40f7d5a71f039e845de5e06d916997a44241515ad5475e70d20858587652b65'),
    (4, 4, '9bb68a9aa6c9d8f60b4535539dff0650d9c8d9b6798694e2f1bae5b04b9085cb'),
    (5, 8, '9bc885d9eb779ad94b6a89f0d95c3883e21fe6170fbe1e10f94f67edba7f53cc'),
    (38, 45, 'd15193752de055dd2d8be5e955d4b17b07980981351717869bed1f4c45e50e67'),
    (28, 40, 'a749fc185a867e00d64834dab74f2d8567cd99b123004c5df635c16a0406c5b2'),
)


def _table(rows):
    plain, timed = home.access._classic()
    require([e.ref for e in timed] == [r for r, _, _ in TIMED], "time coverage")
    edges = {e.ref: e for e in timed + plain}
    sites = defaultdict(list)
    for key, r in rows.items():
        if r[11] == "npcgen_warp" and r[7]:
            sites[r[5], *r[7][:2]].append(key)
    result = []
    for ref, line, token in (*TIMED, *((k, i, "NULL") for k, i in PLAIN)):
        edge = edges[ref]
        key, = sites[edge.source]
        r = rows[key]
        require(r[7] == list(edge.source[1:])*2 and r[9] == 1
                and (token == "NULL") == (edge.condition is None), "changed table binding")
        result.append((line, token, edge, key, r[4]))
    require(len({r[0] for r in result}) == len({r[2].source for r in result}) == 26, "table reuse")
    return sorted(result)


def _rows(lines, table):
    require(len(lines) == 2981 and all(len(v) == 5 and v[0] == b"NONE" and v[-1] == b"NULL" for v in lines),
            "map table grammar")
    require({n for n, v in enumerate(lines, 1) if v[1] != b"NULL"} == {n for _, n, _ in TIMED},
            "unexpected conditional table row")
    counts = Counter(v[2] for v in lines)
    for n, token, edge, _, _ in table:
        _, code, start, end, _ = lines[n-1]
        require(code == token.encode() and counts[start] == 1
                and tuple(map(int, start.split(b","))) == edge.source
                and tuple(map(int, end.split(b","))) == edge.destination, "table identity")


class _Loader(Probe):
    native_functions = frozenset(("_MAPPOINT_loadMapWarpPoint", "_MAPPOINT_setMapWarpFrom",
                                  "_MAPPOINT_setMapWarpGoal", "_MAPPOINT_creatMapWarpObj",
                                  "_getStringFromIndexWithDelim_body"))
    RECORDS = RAM + 4096
    COUNTER = 0x61b5f8
    POINTER = 0x20303b0

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name in ("_strlen", "_atoi", "_memset", "_strcpy", "_strchr",
                                          "_strcmp", "___getreent", "_fprintf", "_fwrite"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c = struct.unpack("<4I", cpu.mem_read(sp, 16))
        require(ret in self.allowed, "outside table reader")
        self.hooks[name] += 1
        result = 0
        if name == "_fopen":
            require(a == self.POINTER-256 and self.string(b) == b"r", "map reader")
            result = RAM+520
        elif name == "_fgets":
            require(b == 255 and c == RAM+520, "input buffer")
            line = next(self.lines, None)
            if line is not None:
                require(len(line) < b and b"\0" not in line, "line extent")
                self.write(a, line+b"\0")
                result = a
        elif name == "__initObjectOne":
            require(int.from_bytes(cpu.mem_read(c, 4), "little") == 4, "object type")
            self.requests.append(struct.unpack("<5i", cpu.mem_read(c+0x110, 20)))
            result = len(self.requests)  # no object created
        else:
            require(name == "_fclose" and a == RAM+520, "unrecognized table callback")
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def load(self, lines, table):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE, UC_HOOK_MEM_WRITE

        self.reset(b"", {})
        self.lines = iter(lines)
        self.requests = []
        self.cpu.mem_write(self.POINTER, struct.pack("<I", self.RECORDS))
        page = self.COUNTER & ~4095
        self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)

        def update(cpu, access, address, size, value, user):
            require(address == self.COUNTER and size == 4 and value == len(self.requests), "counter")

        self.cpu.hook_add(UC_HOOK_MEM_WRITE, update, begin=page, end=page+4095)
        self.invoke("_MAPPOINT_loadMapWarpPoint")
        require(self.cpu.reg_read(self.ax) == 1 and self.hooks["_fgets"] == len(table)+1 and
                self.hooks["_fopen"] == self.hooks["_fclose"] == self.hooks["_fprintf"] == 1
                and self.calls["_MAPPOINT_setMapWarpGoal"] == len(table), "incomplete loader")
        for i, (request, (_, token, e, _, _)) in enumerate(zip(self.requests, table, strict=True)):
            f, x, y = e.source
            record = struct.unpack("<8i", self.cpu.mem_read(self.RECORDS+32*i, 32))
            require(request == (CODES[token], i, x, y, f) and
                    record == (1, *e.source, *e.destination, 0), "object request or landing drift")


class _Service(Probe):
    native_functions = frozenset(("_NPC_WarpManInit", "_NPC_Util_GetStrFromStrWithDelim",
                                  "_getStringFromIndexWithDelim_body", "_getFourIntsFromString", "_strcpysafe"))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("__CHAR_setInt", "_MAP_IsValidCoordinate", "_NPC_Util_CheckAssignArgFile"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "outside service initializer")
        result = 1
        if name == "__CHAR_setInt":
            require((c, d, e) == (ACTOR, 54, 28), "actor type")
        elif name == "_MAP_IsValidCoordinate":
            self.checked.append((a, b, c))
            result = int(self.valid)
        else:
            require(a == ACTOR and not self.valid and self.checked == [LANDING], "invalid diagnostic call")
            result = 0
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def inspect(self, center, site, argument, alternate):
        self.reset(b"", {})
        self.write(RAM+512, center+b"\0")
        self.write(RAM+1024, b"\xff"*16)
        self.invoke("_getFourIntsFromString", RAM+512, *(RAM+1024+i*4 for i in range(4)))
        require(struct.unpack("<4i", self.cpu.mem_read(RAM+1024, 16)) == (*site[1:], 0, 0), "center")
        for valid in (True, False):
            self.valid = valid
            self.reset(argument, {})
            self.invoke("_NPC_WarpManInit", ACTOR)
            require(self.checked == ([] if alternate else [LANDING])
                    and self.cpu.reg_read(self.ax) == int(alternate or valid)
                    and self.work == ({(ACTOR, 86): 1, (ACTOR, 88): 0} if alternate else {})
                    and self.hooks["_NPC_Util_GetArgStr"] == 1, "service initializer mismatch")


def _plans(sources, far):
    rows, actors, edges, facts = sources
    _, visitors, links, _ = far
    require(LANDING not in visitors and all(r["target"] == list(LANDING) for r in facts["timed_conflicts"]),
            "different or occupied candidate landing")
    routes = {}
    for b, facing in ((3, 4), (4, 7)):
        (departure, entrance), stand, look = crossing.TRIPS["timed", b]
        site = stand[0], *home.walk.front_cell(dict(xy=stand[1:], direction=look), 1)
        service = facts["timed_conflicts"][b-3]
        owners = actors.get(site, [])
        require(list(site) == service["source"] and len(owners) == 2 and stand not in actors
                and [rows[k][15][0][2] for k in owners] == service["pins"]
                and all(rows[k][10:12] == [facing, "npcgen_warpman"] for k in owners),
                "changed service pair")
        exits = [k for k, e in edges.items() if e.source[0] == stand[0]]
        require(sorted(exits) == [entrance+1, entrance+2] and edges[entrance].condition == "clock",
                "room coverage")
        for back in sorted(exits):
            origin, legs = stand, []
            for ref, forward in ((back, entrance), (departure-1, departure)):
                edge = edges[ref]
                require(edge.condition is None and origin[0] == edge.source[0] and origin != edge.source
                        and len(actors.get(edge.source, ())) == 1 and edge.destination == edges[forward].source,
                        "wrong or conditional return")
                legs.append((origin, edge.source, ref, edge.destination))
                origin = edge.destination
            end = home.STARTS[b-1]
            require(origin[0] == end[0] and end not in actors, "wrong home")
            routes[b, back] = [*legs, (origin, end, None, None)]
    # No link between the room and this independent hypothetical starting cell.
    leg = links[870]
    routes[3, 21] = [(LANDING, local.STANDS[21][0], None, None)]
    routes[4, 22] = [(LANDING, leg.source, leg.ref, leg.destination)]
    return routes


def _private(root, sources, far, table, legs):
    rows, actors, _, _ = sources
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    lines = checked(root, "data/map/mapwarp.txt", TABLE).splitlines(keepends=True)
    _rows([s.rstrip(b"\r\n").split(b":") for s in lines], table)
    funcs = symbols(raw)
    _Loader(raw, funcs).load([lines[n-1] for n, *_ in table], table)
    service = _Service(raw, funcs)
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    blocks = {}
    for name in {k[0] for keys in (*actors.values(), *far[1].values()) for k in keys} | {r[3][0] for r in table}:
        checked(root, "data/npc/" + name, pins[name])
    for _, token, edge, (file, ordinal), _ in table:
        if file not in blocks:
            blocks[file] = list(iter_blocks(root / "data/npc" / file))
        entries = blocks[file][ordinal]
        v = dict(entries)
        suffix = "" if token == "NULL" else "|" + token
        require(len(v) == len(entries) and int(v[b"floorid"]) == edge.source[0]
                and tuple(map(int, v[b"borncorner"].split(b","))) == edge.source[1:]*2
                and v[b"enemy"] == ("npcgen_warp|" + "|".join(map(str, edge.destination)) + suffix).encode(),
                "CREATE mismatch")
    for floor, xy in crossing.ROOMS.items():
        site = (floor, *xy)
        for j, key in enumerate(actors[site]):
            entry = list(iter_blocks(root / "data/npc" / key[0]))[key[1]]
            fields = dict(entry)
            path = "data/npc/" + rows[key][15][0][0]
            checked(root, path, pins[rows[key][15][0][0]])
            require(len(fields) == len(entry) and int(fields[b"floorid"]) == floor and b"time" not in fields
                    and fields[b"enemy"] == b"npcgen_warpman|file:" + rows[key][15][0][0].encode()
                    and b"borncorner" not in fields, "different room service")
            service.inspect(fields[b"borncenter"], site, merge_file(root / path), j == 1)
    profile = home.path.parse_mapset_collision_profile(checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, far[1] if f == 2000 else actors,
                                spec=local.MAPS[f] if f == 2000 else crossing.MAPS[f]) for f in {s[0][0] for s in legs}}
    require(grids[2000].free(LANDING[1:]), "candidate landing blocked")
    for floor, (x, y) in crossing.ROOMS.items():
        require([i for i, (dx, dy) in enumerate(home.walk.DIRECTIONS) if grids[floor].free((x+dx, y+dy))]
                == [4, 5, 6], "different facing cells")
    samples = []
    for leg in legs:
        pair = local.walk._sample(grids[leg[0][0]], leg)
        samples.append((pair[0][0], pair[1][0], digest(pair)))
    return samples


def _collect(table, plans, samples, near, far):
    require(digest(samples) == SAMPLE_HASH, "changed walks")
    legs = list(dict.fromkeys(leg for route in plans.values() for leg in route))
    distances = dict(zip(legs, samples, strict=True))
    require(all(0 < n <= m for n, m, _ in samples), "invalid walk")
    expected = [TABLE, EXE_EXPECTED_SHA, clock.BLOB, table, CODES, list(plans.items()), digest(near), digest(far)]
    require(digest(expected) == INPUT_HASH, "changed table or approaches")
    approaches = [r for r in near["routes"] if r["kind"] == "timed"]
    require(len(near["timed_conflicts"]) == 2 and [r["birth"] for r in approaches] == [3, 4]
            and all(r["requires_clock"] for r in approaches)
            and all(c["target"] == list(LANDING) and len(set(c["pins"])) == 2 and
                    c["competing_warp_triples"] == 0 for c in near["timed_conflicts"]), "entrance or service change")
    returns, detached = [], []
    for (birth, name), route in plans.items():
        first = route[0][0]
        values = [distances[s] for s in route]
        steps = [v[0] for v in values]
        axis = [v[1] for v in values]
        refs = [s[2] for s in route if s[2] is not None]
        if name in (21, 22):
            require(first == LANDING, "changed detached origin")
            if name == 22:
                link, = [r for r in far["routes"] if r["origin"] == 21 and r["to_site"] == 22]
                second, = [s for s in far["segments"] if s["ref"] == 856]
                require(link["refs"] == [870, 856] and refs == [870] and
                        list(route[0][3]) == second["start"], "broken onward walk")
                steps.extend(link["segment_steps"][1:])
                axis.extend(link["segment_cardinal"][1:])
                refs.append(856)
            detached.append(dict(site=name, start=list(first), stand=list(local.STANDS[name][0]), refs=refs,
                                 steps=sum(steps), cardinal_steps=sum(axis)))
        else:
            approach = approaches[birth-3]
            require(list(first) == approach["stand"] and list(route[-1][1]) == approach["start"],
                    "disconnected return")
            returns.append(dict(birth=birth, refs=refs, steps=sum(steps), cardinal_steps=sum(axis)))
    record = clock.load_report()
    clock.verify(record)
    phase = clock.LABELS.index("A")
    return dict(schema="stoneage.quest.request-timed-crossing.r1", inputs_sha256=INPUT_HASH,
                samples_sha256=SAMPLE_HASH, mapwarp_sha256=TABLE[1], exe_sha256=EXE_EXPECTED_SHA,
                source_counts=dict(Counter(code for _, code, *_ in table)), object_codes=dict(CODES),
                room_entries=[dict(ref=e.ref, line=n, code=CODES[token], target=list(e.destination))
                              for n, token, e, *_ in table if e.ref in (4270, 4309)],
                separate_clock_helper=dict(phase=phase, seconds=record["observation"]["helper"]["counts"][phase+1],
                                           period=clock.DAY, blob=clock.BLOB),
                room_sites=[dict(birth=r["birth"], stand=r["stand"], facing=r["facing"], steps=r["steps"],
                                 cardinal_steps=r["cardinal_steps"], adjacent_free_directions=[4, 5, 6],
                                 npc_facing=facing, missing_delay_fields=2, accepted_if_target_valid=[1, 1],
                                 accepted_if_target_invalid=[0, 1], target_checks=[1, 0], selected=None)
                            for r, facing in zip(approaches, (4, 7), strict=True)],
                return_paths=returns, detached_walks=detached,
                limits=dict(time_admission=False, object_created=False, active_service=False, dialogue=False,
                            return_verified_in_game=False, crossed=False, player_write=False, task_accepted=False))


def report(root=None):
    sources, far = crossing._sources(), local._sources()
    table, plans = _table(sources[0]), _plans(sources, far)
    legs = list(dict.fromkeys(leg for route in plans.values() for leg in route))
    samples = SAMPLES if root is None else _private(Path(root).resolve(), sources, far, table, legs)
    return _collect(table, plans, samples, crossing.report(), local._collect(far, local.SAMPLES))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
