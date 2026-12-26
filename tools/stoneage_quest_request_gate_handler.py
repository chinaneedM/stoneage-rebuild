"""Observe the first movement request, not a completed trip.

Use an independent village fixture with one destination descriptor at a time.
Only the measured event category is supplied. A second control omits that
descriptor. No service, real character, client, player write or warp runs.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_event as event
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

chart = event.chart
HANDLER = "_MAPPOINT_MapWarpHandle"
GOAL, VALID = "_MAPPOINT_getMapWarpGoal", "_MAP_IsValidCoordinate"
MOVE = "__CHAR_warpToSpecificPoint"
BACK = {4256: 4257, 4270: 4271, 4302: 4303, 4304: 4305, 4309: 4310}
INPUT = "a0c565051a7ce548f47cb64e3868bd4ea51a09b5d2b584c8b889d45e3607b2ce"
OBS = "3fc14e670fed53c0937ab33e2e33b847a2e94ed10edcb3d944f74119cc5e7972"
MAPS = {
    200: ("jyaruga/jalga", 800, 1200,
           "3172b0dc9619002016676fa6973f6f3865298e6ed7d0db5fd3903e628ffb5efc"),
    3001: ("jyaruga/jaja/3001", 30, 30,
           "281a88eeea19911726a7404219c7e201938763c5e4b65c55ce3259df93a3781e"),
    3002: ("jyaruga/jaja/3002", 30, 30,
           "e263c40735f50eccea05fa52eb8d5f8b2e9cdefd83ddf81abafd822b873d9ec3"),
    3003: ("jyaruga/jaja/3003", 30, 30,
           "4862b6a8e6357f86d17089902cf55a6eed97811be609e8e2f18d819a5a529022"),
    3004: ("jyaruga/jaja/3004", 30, 30,
           "964b9cbe985013abcecc12fa1530885bf10c7dbda1bf431d44501e17a434615c"),
    3005: ("jyaruga/jaja/3005", 30, 30,
           "e50d9ef98cffc3918304e80c50f96e828f9ca55957e7be07354ea2c60382159e"),
    3006: ("jyaruga/jaja/3006", 40, 30,
           "cb5c211b3ff924a6a7322d27667a5b734bf9a5ca746e1a5f02244859a5b9375b"),
    3009: ("jyaruga/jaja/3009", 40, 60,
           "976675452ffc54612cda77673b0e3793e008a4426aacf2c65ee397e72400b9e2"),
    3011: ("jyaruga/jaja/3011", 30, 30,
           "55f2c195c5397e3a0a700a4fca8147d971a0e32dde021fe7853a0eaed2dfcef3"),
    3012: ("jyaruga/jaja/3012", 30, 30,
           "ad9909f3deafab74b710094d5cae6175fe58b2c50d2227a90783cd18e38e63fb"),
    3014: ("jyaruga/jaja/3014", 30, 30,
           "e416348608a98dd6103630a5300be9f56688dd2620721787b08564aa3f77f035"),
    3020: ("jyaruga/jaja/3020", 25, 25,
           "4e72d3a93c272362e2703d21102543be3f74d07a35508681abd99cac14976070"),
    4001: ("jyaruga/karutana/4001", 30, 30,
           "94fd0a9df510df92fcaec8b82f7abc3f20be830829562a26d56bf79816ca624c"),
    4002: ("jyaruga/karutana/4002", 30, 30,
           "b8f25bca98617951b5846588af6b07f3ac8a2a052d9fc3fe1c63a71cb3153f14"),
    4003: ("jyaruga/karutana/4003", 30, 30,
           "58ebf1983add84f3ee2f44a18e0f4d6ea4ecd33d0db0880e9b30317ff58d848c"),
    4004: ("jyaruga/karutana/4004", 30, 30,
           "a1e4de546b782a4c95e41cfed01a412f641696966a7036cdb43b5bd09b9782c0"),
    4005: ("jyaruga/karutana/4005", 30, 30,
           "e003fe8a58e53ce5d4e5c66f5c7ab2f411bd22857d9f4c61e1ff3b3aa891838a"),
    4006: ("jyaruga/karutana/4006", 30, 40,
           "4c9e9f0e141ca89736bf2a1a1336671c1f582b79f48cbd3d2560e873a693d666"),
    4009: ("jyaruga/karutana/4009", 40, 60,
           "a0a79e80f0a3967bfd04d1f9c6494c7d1509429c1ef803dcfc7ef27086e42f81"),
    4011: ("jyaruga/karutana/4011", 30, 30,
           "ebc8e60eee5a35bf5237f992842f3d621472222434fe4cdf60303b786d20bf2a"),
    4012: ("jyaruga/karutana/4012", 30, 30,
           "9d0dd32d5d33fc54fd370f05b172c124cf76b0a2f06d4172d95766adadcc2ed2"),
    4014: ("jyaruga/karutana/4014", 30, 30,
           "7ad3b67b22c38135cce8480fbc264a5e14bee6f7a98728d4f157067f33a02b73"),
    4020: ("jyaruga/karutana/4020", 25, 25,
           "5a159321563d80a1f22a066dcdd8704f8b19b087522ba727bdfc0faa61f5c5fc"),
}


class _Handler(event._Dispatch):
    event_functions = event._Dispatch.event_functions | {HANDLER, GOAL, VALID}
    native_functions = event._Dispatch.native_functions | event_functions

    def arm(self, funcs):
        from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
        body, = [r["instructions"] for r in funcs if r["symbol"] == HANDLER]
        calls = [pc for pc, op in body if op.startswith("call") and op.endswith("<"+MOVE+">")]
        require(len(calls) == 2 and MOVE not in self.native_functions, "changed movement boundary")
        self.event_allowed = {pc for r in funcs if r["symbol"] in self.event_functions
                              for pc, _ in r["instructions"]}
        self.cpu.mem_write(0x6c63f0, _words([self.ACTOR]))
        self.cpu.mem_write(0x5ab500, _words([1]))
        self.write(self.ACTOR, _words([1]))
        self.write(self.ACTOR+0xdc, _words([1]))
        last = max(MAPS)
        require(self.floor < last and self.INDEX+4*(last+1) <= self.BLANK and
                self.MAP+192 <= self.INDEX, "descriptor extent")
        self.write(self.INDEX+(self.floor+1)*4, b"\xff"*(4*(last-self.floor)))
        self.cpu.mem_write(0x616638, _words([last]))

        def stop(cpu, pc, size, user):
            args = struct.unpack("<4I", cpu.mem_read(cpu.reg_read(self.sp)+8, 16))
            require(pc == calls[0] and self.armed and self.boundary is None
                    and args == (0, *self.edge.destination), "unexpected travel request")
            self.boundary = "before_move"
            cpu.emu_stop()

        def reject(*_):
            raise ValueError("write outside isolated handler stack")

        self.cpu.hook_add(UC_HOOK_CODE, stop, begin=calls[0], end=calls[0])
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, reject, begin=1, end=self.ACTOR+0x24a4)
        self.first = calls[0]
        self.armed = True

    def visit(self, cpu, pc, size, user):
        if getattr(self, "armed", False):
            name = self.names.get(pc)
            if name == HANDLER:
                args = struct.unpack("<5I", cpu.mem_read(cpu.reg_read(self.sp)+4, 20))
                require(args == self.request, "different source or index")
            elif name == VALID:
                args = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp)+4, 12))
                require(args == self.edge.destination, "different destination")
            elif name in ("___getreent", "_fprintf"):
                require(not self.present, "unexpected map diagnostic")
                return Probe.visit(self, cpu, pc, size, user)
        return super().visit(cpu, pc, size, user)

    def inspect(self, edge, index, code, offset, present):
        self.edge, self.present = edge, present
        f = edge.destination[0]
        require(f != self.floor and edge.source[0] == self.floor and offset in chart.OFFSETS,
                "wrong source or offset")
        slot = self.INDEX+4*f
        require(self.cpu.mem_read(slot, 4) == b"\xff"*4, "leftover floor index")
        if present:
            self.write(slot, _words([1]))
            self.write(self.MAP+96, _words([f, *MAPS[f][1:3]]))
        self.write(self.ACTOR+20, _words(edge.source))
        self.cpu.mem_write(0x6bf390, _words([chart.clock.START+offset]))
        self.request = (0, index, *edge.source)
        self.results = {v: [] for v in (*event.READERS, GOAL, VALID)}
        before = self.calls[HANDLER], self.hooks["_fprintf"]
        self.boundary = None
        self.invoke(event.ENTRY, 0, code, *edge.source[1:])
        readings = {event.GET: [self.floor], event.TOP: [self.NODES+8*index], event.KIND: [4, 4],
                    event.CHECK: [1], event.INDEX: [index, index], event.CODE: [code],
                    GOAL: [1 if present else -1], VALID: [int(present)]}
        require(self.results == readings and self.calls[HANDLER] == before[0]+1
                and self.hooks["_fprintf"]-before[1] == (0 if present else 2), "unexpected handler trace")
        reached = self.boundary == "before_move"
        rc = None if reached else self.cpu.reg_read(self.ax)
        require((present and reached and self.cpu.reg_read(self.ip) == self.first)
                or (not present and self.boundary == "return" and rc == 1), "unexpected stop")
        self.write(slot, b"\xff"*4)
        self.write(self.MAP+96, bytes(96))
        return [self.results[VALID][0], self.results[GOAL][0], int(reached), rc]


def _grids(root):
    home = chart.prior.home
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    # Only static tile/object passability here. CREATE blockers are separate.
    return {k: home.path._Grid(root, k, profile.images, {}, spec=(n, w, h, (0, 0, w-1, h-1), pin))
            for k, (n, w, h, pin) in MAPS.items()}


def _measure(root, sites):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    chart._screen(funcs)
    grids = _grids(root)
    lines = checked(root, "data/map/mapwarp.txt", chart.prior.TABLE).splitlines(keepends=True)
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    table = []
    by_source = {e.source: (token, e, key, pin) for e, token, key, pin in sites}
    for n, row in enumerate(fields, 1):
        point = tuple(map(int, row[2].split(b",")))
        if point[0] in chart.CLIENT:
            require(point in by_source, "unbound map source")
            table.append((n, *by_source.pop(point)))
    require(not by_source, "missing map source")
    chart.prior._rows(fields, table)
    _check_returns(root, fields, _return_sites(sites))
    results = []
    for floor in chart.CLIENT:
        village = [r for r in table if r[2].source[0] == floor]
        probe = _Handler(raw, funcs)
        codes = probe.observe(floor, lines, village)
        probe.arm(funcs)
        for index, (_, token, edge, _, _) in enumerate(village):
            free = grids[edge.destination[0]].point(edge.destination[1:])
            runs = []
            for offset, code in zip(chart.OFFSETS, codes[edge.ref], strict=True):
                require(code == chart.prior.CODES[token], "unmatched event")
                runs.append([probe.inspect(edge, index, code, offset, p) for p in (True, False)])
            results.append([edge.ref, free, runs])
    return sorted(results)


def _expected(sites):
    return [[e.ref, e.ref != 1086, [[[1, 1, 1, None], [0, -1, 0, 1]] for _ in chart.OFFSETS]]
            for e, *_ in sites]


def _return_sites(sites):
    rows, actors, edges, _ = chart.prior.crossing._sources()
    require(set(MAPS) == {e.destination[0] for e, *_ in sites} and len(MAPS) == 23,
            "different target maps")
    reverse = []
    for e, *_ in sites:
        f, x, y = e.destination
        require(0 <= x < MAPS[f][1] and 0 <= y < MAPS[f][2], "destination beyond map")
        if not actors.get(e.destination):
            continue
        key, = actors[e.destination]
        row = rows[key]
        r, = [v for v in edges.values() if v.source == e.destination]
        require(r.destination == e.source and r.condition is None and row[5] == f
                and row[7] == [x, y, x, y] and row[9] == 1 and row[11] == "npcgen_warp"
                and row[13] == [[chart.TEMPLATE, 21]], "changed return source")
        reverse.append((e.ref, r, key, row[4]))
    require({ref: r.ref for ref, r, *_ in reverse} == BACK, "changed return set")
    return reverse


def _check_returns(root, fields, reverse):
    from hashlib import sha256
    pins = {r[0]: tuple(r[1:3]) for r in event.read(event.NPC)["source_files"]}
    rows = chart.prior.crossing._sources()[0]
    originals = {}
    table = []
    for _, r, (name, ordinal), pin in reverse:
        if name not in originals:
            raw = checked(root, "data/npc/"+name, pins[name])
            originals[name] = raw, list(event.iter_blocks(root / "data/npc" / name))
        raw, blocks = originals[name]
        entry = dict(blocks[ordinal])
        row = rows[name, ordinal]
        require(sha256(raw[row[2]:row[3]]).hexdigest() == pin and int(entry[b"floorid"]) == r.source[0]
                and tuple(map(int, entry[b"borncorner"].split(b","))) == r.source[1:]*2
                and entry[b"enemy"] == ("npcgen_warp|"+"|".join(map(str, r.destination))).encode(),
                "different reverse CREATE")
        n, = [j for j, v in enumerate(fields, 1) if tuple(map(int, v[2].split(b","))) == r.source]
        table.append((n, "NULL", r, (name, ordinal), pin))
    chart.prior._rows(fields, table)


def _inputs(sites, reverse, dispatch):
    require(not any(dispatch["limits"].values()) and dispatch["stopped_before_handler"] == 40
            and dispatch["returned_zero"] == 320 and dispatch["offsets"] == list(chart.OFFSETS),
            "dispatch controls")
    return digest([sites, reverse, MAPS, EXE_EXPECTED_SHA, chart.prior.TABLE,
                   chart.prior.home.walk.MAPSET, dispatch])


def report(root=None):
    sites, dispatch = chart._sources(), event.report()
    reverse = _return_sites(sites)
    require(_inputs(sites, reverse, dispatch) == INPUT, "different handler inputs")
    reference = _expected(sites)
    actual = reference if root is None else _measure(Path(root).resolve(), sites)
    require(digest(actual) == OBS and serialize(actual) == serialize(reference), "different map outcome")
    rows = []
    for (edge, token, *_), (ref, free, checks) in zip(sites, actual, strict=True):
        require(ref == edge.ref and all(pair == checks[0] for pair in checks), "time or order drift")
        rows.append(dict(ref=ref, category=chart.prior.CODES[token], source=list(edge.source),
                         target=list(edge.destination), terrain_free=free, opposite=BACK.get(ref),
                         present=checks[0][0], absent=checks[0][1]))
    return dict(schema="stoneage.quest.request-gate-handler.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                dispatch_sha256=event.OBS, map_count=len(MAPS), offsets=dispatch["offsets"], phases=dispatch["phases"],
                columns=["coordinate_result", "goal_result", "before_first_move", "event_return"],
                trials=sum(2*len(v[2]) for v in actual), rows=rows, known_clock_reads=0,
                limits=dict(actor_moved=False, live_admission=False, client_trigger=False, room_open=False,
                            automatic_return=False, real_occupancy=False, player_write=False, service=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
