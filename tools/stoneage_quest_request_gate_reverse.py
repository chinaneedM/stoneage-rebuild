"""Compare six pinned map pairs and observe five independent return events.

The map fixture contains warp objects only. It never receives an arriving
character. Stop at the first movement request or at event return. Supply both
private roots to repeat the observations, or neither for the public baseline.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_handler as handler
from tools.stoneage_dat_probe import EVENT_MASK, MAP_READ_FLAG, MAP_SEE_FLAG, parse_dat
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

chart, event = handler.chart, handler.event
ROOMS = {
    3006: ("map/3006.dat", "09db068a0aa8015744955d5f66aa805da2edd2a46d72ff33f928c1cff53c963b"),
    3014: ("map/3014.DAT", "b9345e02dabdfa5182d216308f8d51a5c3e0cb6c95e46a13dce5cbdd19080e2a"),
    4006: ("map/4006.DAT", "a060686d0694939832a75fcb1b6e6204edf63d4ff74eea948f33b9fb75b72729"),
    4014: ("map/4014.DAT", "f7a4ad041cc0efb0a637ebb5e3db837a5a0a144546f3f6991194e5337aa67a6a"),
}
MAPS = chart.prior.crossing.MAPS
# All cells: tile, part and union differences. Then READ flags, READ subset
# differences in the same order, changed exit refs and blocked static exits.
DIFF = {
    3000: [170, 845, 1014, 14063, 10, 28, 37, [], [], [1086]],
    3006: [0, 0, 0, 1118, 0, 0, 0, [], [], []],
    3014: [0, 117, 117, 781, 0, 0, 0, [], [], []],
    4000: [2748, 35, 2762, 8149, 2372, 19, 2386, [3216, 4309], [], []],
    4006: [0, 67, 67, 1133, 0, 0, 0, [], [], []],
    4014: [0, 151, 151, 749, 0, 0, 0, [], [], []],
}
INPUT = "b398511188a30605f89f2af2a04abf13c476a4f318d97f9fee6ca7d532ffb7d4"
OBS = "83ad2ae1ed13260e91059f3645372be45abf454427b460c0f5f4165bd866ebb8"


def _sources():
    rows, actors, edges, _ = chart.prior.crossing._sources()
    sites = chart._sources()
    for edge in sorted(edges.values(), key=lambda r: r.ref):
        if edge.source[0] not in ROOMS:
            continue
        key, = actors[edge.source]
        r = rows[key]
        require(r[7] == list(edge.source[1:])*2 and r[9] == 1 and r[11] == "npcgen_warp"
                and r[13] == [[chart.TEMPLATE, 21]] and edge.condition is None
                and edge.destination[0] in chart.CLIENT, "unexpected room exit")
        sites.append((edge, "NULL", key, r[4]))
    require(len(sites) == len({e.source for e, *_ in sites}) == 54
            and set(chart.CLIENT) | set(ROOMS) == set(DIFF), "different six-map coverage")
    return sites


def _inputs(sites, forward):
    require(forward["observations_sha256"] == handler.OBS and not any(forward["limits"].values())
            and forward["offsets"] == list(chart.OFFSETS), "forward fixture")
    incoming = {r["opposite"]: r for r in forward["rows"] if r["opposite"] is not None}
    exact = {e.ref: (list(e.source), list(e.destination)) for e, *_ in sites
             if e.source[0] in ROOMS and any(r["target"] == list(e.source) for r in forward["rows"])}
    require(len(exact) == 5 and exact == {k: (r["target"], r["source"]) for k, r in incoming.items()}
            and {r["ref"]: k for k, r in incoming.items()} == handler.BACK, "different return pairing")
    return digest([sites, forward, chart.CLIENT, ROOMS, {f: MAPS[f] for f in DIFF},
                   EXE_EXPECTED_SHA, chart.prior.TABLE, chart.prior.CODES, chart.prior.home.walk.MAPSET,
                   EVENT_MASK, MAP_READ_FLAG, MAP_SEE_FLAG])


class _Room(handler._Handler):
    def reset(self, *args):
        # The existing _Map.reset fixes the source to a 150 by 150 village.
        chart.prior._Loader.reset(self, *args)
        chart._pages(self, 0x5ab000, 0x616000, 0x619000)
        require(self.floor in ROOMS, "unexpected room")
        width, height = MAPS[self.floor][1:3]
        for addr, values in ((0x5ab240, [0]), (0x5ab250, [self.OBJECTS]), (0x5ab260, [32]),
                             (0x616628, [self.INDEX]), (0x616638, [self.floor]), (0x6165f8, [self.MAP]),
                             (self.MAP, [self.floor, width, height]),
                             (self.MAP+0x4c, [self.BLANK, self.BLANK, self.HEAD])):
            self.cpu.mem_write(addr, _words(values))
        self.write(self.INDEX, b"\xff"*(4*self.floor) + _words([0]))
        self.count = 0

    def inspect(self, edge, index, code, offset, present):
        # Use the previous handler's stop and write guards. The destination
        # descriptor now belongs to one of the two villages.
        f = edge.destination[0]
        require(edge.source[0] == self.floor and f in chart.CLIENT and code == 3
                and edge.ref in handler.BACK.values() and offset in chart.OFFSETS, "return fixture")
        slot = self.INDEX+4*f
        require(self.cpu.mem_read(slot, 4) == b"\xff"*4, "leftover village index")
        if present:
            self.write(slot, _words([1]))
            self.write(self.MAP+96, _words([f, *MAPS[f][1:3]]))
        self.write(self.ACTOR+20, _words(edge.source))
        self.cpu.mem_write(0x6bf390, _words([chart.clock.START+offset]))
        self.edge, self.present = edge, present
        self.request = (0, index, *edge.source)
        self.results = {k: [] for k in (*event.READERS, handler.GOAL, handler.VALID)}
        before = self.calls[handler.HANDLER], self.hooks["_fprintf"]
        self.boundary = None
        self.invoke(event.ENTRY, 0, code, *edge.source[1:])
        reached = self.boundary == "before_move"
        require((present and reached and self.cpu.reg_read(self.ip) == self.first) or
                (not present and self.boundary == "return" and self.cpu.reg_read(self.ax) == 1),
                "unexpected return boundary")
        require(self.calls[handler.HANDLER] == before[0]+1 and
                self.hooks["_fprintf"]-before[1] == (0 if present else 2) and self.results == {
                    event.GET: [self.floor], event.TOP: [self.NODES+8*index], event.KIND: [4, 4],
                    event.CHECK: [1], event.INDEX: [index, index], event.CODE: [code],
                    handler.GOAL: [1 if present else -1], handler.VALID: [int(present)],
                }, "return handler trace")
        self.write(slot, b"\xff"*4)
        self.write(self.MAP+96, bytes(96))
        return [self.results[handler.VALID][0], self.results[handler.GOAL][0], int(reached),
                None if reached else self.cpu.reg_read(self.ax)]


def _compare(root, client, floor, group, probe, codes, images):
    home = chart.prior.home
    spec = MAPS[floor]
    width, height = spec[1:3]
    size = width * height
    grid = home.path._Grid(root, floor, images, {}, spec=spec)
    name, pin = (chart.CLIENT | ROOMS)[floor]
    checked(client, name, (8+6*size, pin))
    w, h, tile, part, plane = parse_dat(client/name)
    require((w, h) == (width, height), "map dimensions")
    heads = struct.unpack(f"<{size}I", probe.cpu.mem_read(probe.HEAD, size*4))
    occupied = {}
    for index, (_, token, e, *_rest) in enumerate(group):
        _, x, y = e.source
        require(0 <= x < w and 0 <= y < h and heads[y*w+x] == probe.NODES+8*index
                and codes[e.ref] == [chart.prior.CODES[token]]*len(chart.OFFSETS), "exit registration")
        occupied[y*w+x] = e
    require(sum(bool(v) for v in heads) == len(occupied) == len(group), "extra or missing map object")
    # All blank heads here are for this warp-only fixture, not live occupancy.
    expected = {i: codes[e.ref][0] | MAP_READ_FLAG | MAP_SEE_FLAG for i, e in occupied.items()}
    require({i: v for i, v in enumerate(plane) if v & EVENT_MASK} == expected, "client exits")
    base = home.path.LS2MAP_HEADER_SIZE
    a, b = (struct.unpack_from(f">{size}H", grid.raw, base+2*size*j) for j in (0, 1))
    dt = {i for i, v in enumerate(tile) if v != a[i]}
    dp = {i for i, v in enumerate(part) if v != b[i]}
    read = {i for i, v in enumerate(plane) if v & MAP_READ_FLAG}
    groups = dt, dp, dt | dp
    return [*map(len, groups), len(read), *(len(g & read) for g in groups),
            *(sorted(occupied[i].ref for i in g & occupied.keys()) for g in (dt, dp)),
            sorted(e.ref for e in occupied.values() if not grid.point(e.source[1:]))]


def _measure(root, client, sites):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    chart._screen(funcs)
    home = chart.prior.home
    images = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET))).images
    lines = checked(root, "data/map/mapwarp.txt", chart.prior.TABLE).splitlines(keepends=True)
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    table = []
    by_source = {e.source: (token, e, key, pin) for e, token, key, pin in sites}
    for n, row in enumerate(fields, 1):
        p = tuple(map(int, row[2].split(b",")))
        if p[0] in DIFF:
            require(p in by_source, "unbound map source")
            table.append((n, *by_source.pop(p)))
    require(not by_source, "missing warp")
    chart.prior._rows(fields, table)
    handler._check_returns(root, fields, [(None, e, key, pin) for e, _, key, pin in sites if e.source[0] in ROOMS])
    diffs, events, results = {}, [], []
    for floor in sorted(DIFF):
        group = [v for v in table if v[2].source[0] == floor]
        probe = (_Room if floor in ROOMS else chart._Map)(raw, funcs)
        codes = probe.observe(floor, lines, group)
        diffs[floor] = _compare(root, client, floor, group, probe, codes, images)
        events.extend([ref, values] for ref, values in codes.items())
        if floor in ROOMS:
            probe.arm(funcs)
            for i, (_, _, e, *_) in enumerate(group):
                if e.ref in handler.BACK.values():
                    checks = [[probe.inspect(e, i, code, off, present) for present in (True, False)]
                              for off, code in zip(chart.OFFSETS, codes[e.ref], strict=True)]
                    results.append([e.ref, checks])
    return [diffs, sorted(events), sorted(results)]


def _expected(sites):
    return [deepcopy(DIFF), sorted([e.ref, [chart.prior.CODES[t]]*len(chart.OFFSETS)] for e, t, *_ in sites),
            [[r, [[[1, 1, 1, None], [0, -1, 0, 1]] for _ in chart.OFFSETS]] for r in sorted(handler.BACK.values())]]


def report(root=None, client_root=None):
    require((root is None) == (client_root is None), "supply both roots for the paired comparison")
    sites, forward = _sources(), handler.report()
    require(_inputs(sites, forward) == INPUT, "changed return inputs")
    expected = _expected(sites)
    measured = expected if root is None else _measure(Path(root).resolve(), Path(client_root).resolve(), sites)
    require(digest(measured) == OBS and serialize(measured) == serialize(expected), "changed return observations")
    diffs, events, results = measured
    codes, runs = dict(events), dict(results)
    profiles = []
    for f in sorted(diffs):
        w, h = MAPS[f][1:3]
        counts = Counter(codes[e.ref][0] for e, *_ in sites if e.source[0] == f)
        d = diffs[f]
        profiles.append(dict(floor=f, dimensions=[w, h], cells=w*h, exits=sum(counts.values()),
                             class_counts={str(k): v for k, v in counts.items()},
                             differences=d[:3], read_cells=d[3], read_differences=d[4:7],
                             changed_exit_tiles=d[7], changed_exit_parts=d[8], static_blocked_exits=d[9]))
    incoming = {r["opposite"]: r for r in forward["rows"] if r["opposite"] is not None}
    rows, neighbors = [], []
    for e, *_ in sites:
        if e.source[0] not in ROOMS:
            continue
        row = dict(ref=e.ref, source=list(e.source), target=list(e.destination), category=codes[e.ref][0])
        if e.ref not in runs:
            neighbors.append(row)
            continue
        other = incoming[e.ref]
        rows.append(dict(**row, opposite=other["ref"], forward_category=other["category"],
                         present=runs[e.ref][0][0], absent=runs[e.ref][0][1]))
    return dict(schema="stoneage.quest.request-gate-reverse.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                handler_sha256=handler.OBS, offsets=forward["offsets"], phases=forward["phases"],
                difference_columns=["tile", "part", "either"], profiles=profiles,
                cells=sum(p["cells"] for p in profiles), registrations=len(events),
                event_reads=sum(len(v) for _, v in events), blank_controls=len(profiles),
                columns=forward["columns"], trials=sum(len(pair) for _, checks in results for pair in checks),
                rows=rows, other_room_exits=neighbors, known_clock_reads=0,
                limits=dict(actor_moved=False, automatic_return=False, client_trigger=False, live_admission=False,
                            real_occupancy=False, client_collision=False, room_open=False, service=False,
                            player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
