"""Evaluate the local PC map predicate at all 14 conditional event cells.

Compare client output and the independent NPC time helper on shared units.
Inputs are DAT event words copied into small map windows. No map loading,
actual clock sync, request dispatch, session, server execution or game edits.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_client_clock as client
from tools.stoneage_dat_probe import EVENT_MASK, MAP_READ_FLAG, MAP_SEE_FLAG, parse_dat
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

chart, clock = client.chart, client.clock
DAT = {
    400: (150, 149, "f579e8605d7dba878de3bf68279e8b98a8f36c0d3ec53e1350ea65281bcb88b4"),
    500: (800, 800, "19888b5456d4124bd03eddbc30cf30b050286a8761d1477c324fb3435ef4b09c"),
    1000: (160, 160, "94b19cb59d72b7b48da70d2741ba68516caad970297fd48ed11ef720fa3ea97e"),
    2000: (150, 150, "d75231434c69118a518a8d5dd34f266264b8551fe4f2d55a20cdfa11b46584b3"),
    3000: (150, 150, chart.CLIENT[3000][1]),
    4000: (150, 150, chart.CLIENT[4000][1]),
}
WIDTH, TOP, LEFT, EVENTS, LAST = 0x2ab1398, 0x2ab1f24, 0x2ab1f2c, 0x2ad1b98, 0x2ab13a4
CHECK = 0x429a76
LOCAL = (*client.CLOCK, (CHECK, 0x429aea))
WINDOW = (WIDTH, TOP, LEFT, EVENTS, LAST)
FLAGS = MAP_READ_FLAG | MAP_SEE_FLAG
ALLOWED = {3: (0, 1, 2, 3), 6: (3,), 7: (0, 1), 8: (2,)}
INPUT = "1bb1aac354e16241cdc9f895938c00763076e335774ddb939c3b17dcba40f268"
OBS = "a7339c713ee0caaccd9cc5294033a31981663cbdde916018229e1e88a977fc65"


def _sites():
    table = chart.prior._table(chart.prior.crossing._sources()[0])
    rows = sorted((e.ref, n, e.source, e.destination, tok, chart.prior.CODES[tok])
                  for n, tok, e, *_ in table if tok != "NULL")
    require([(r, n, t) for r, n, _, _, t, _ in rows] == list(chart.prior.TIMED)
            and {p[0] for _, _, p, *_ in rows} == set(DAT), "different timed table")
    return rows


def _planes(root, sites):
    planes = {}
    for f, (w, h, pin) in DAT.items():
        name = chart.CLIENT[f][0] if f in chart.CLIENT else "map/"+str(f)+".DAT"
        checked(root, name, (8+6*w*h, pin))
        width, height, _, _, values = parse_dat(root/name)
        matches = {(f, i % w, i//w): v for i, v in enumerate(values) if (v & EVENT_MASK) in (6, 7, 8)}
        require((width, height) == (w, h) and matches == {p: FLAGS | code for _, _, p, _, _, code in sites
                if p[0] == f}, "timed event cells")
        planes[f] = values
    return planes


class _Window(client._Local):
    def __init__(self, raw, ranges=LOCAL, extras=()):
        super().__init__(raw, ranges, (*WINDOW, *extras))

    def window(self, point, planes, corner=(1, 1)):
        f, x, y = point
        w, h, _ = DAT[f]
        left, top = x-corner[0], y-corner[1]
        require(0 <= left <= w-3 and 0 <= top <= h-3 and all(0 <= i < 3 for i in corner), "window extent")
        words = [planes[f][i+j*w] for j in range(top, top+3) for i in range(left, left+3)]
        self.put(LEFT, left)
        self.put(TOP, top)
        self.put(WIDTH, 3)
        self.cpu.mem_write(EVENTS, struct.pack("<9H", *words))
        return words[corner[1]*3+corner[0]]

    def check(self, point, unit, code):
        self.put(client.DATE+8, unit)
        self.cpu.mem_write(LAST, b"\xff\xff")
        result = self.call(CHECK, *point[1:])
        require(result in (0, 1) and self.cpu.mem_read(LAST, 2) == struct.pack("<H", code)
                and self.get(client.DATE+8) == (unit,), "wrong event code or clock write")
        return result


def _runs(values):
    edges = [i for i, v in enumerate(values) if i == 0 or v != values[i-1]]
    return [[a, b-1] for a, b in zip(edges, edges[1:]+[len(values)], strict=True) if values[a]]


def _model(code, unit):
    return int(client._phase(unit) in ALLOWED.get(code, ()))


def _collect(sites, local=None, planes=None):
    units = [client._time(clock.START+i)[2] for i in range(clock.DAY)]
    results = []
    for ref, line, p, q, label, code in sites:
        if local:
            require(local.window(p, planes) == FLAGS | code, "event word")
        trace = [local.check(p, u, code) if local else _model(code, u) for u in range(clock.UNITS)]
        if local:
            # Change window origin and tick anchor independently. Both
            # coordinates are used and the DAT word comes from another index.
            require(local.window(p, planes, (2, 0)) == FLAGS | code, "alternate event word")
            for offset in chart.OFFSETS:
                date = local.sample(clock.START, 1300, 1300+1000*offset)
                require(date[2] == units[offset] and local.check(p, date[2], code) == trace[date[2]],
                        "alternate coordinate or timing")
        primary = [trace[u] for u in units]
        helper = [int(clock.phase(u) == clock.LABELS.index(label)) for u in units]
        results.append(dict(ref=ref, line=line, source=list(p), target=list(q), marker=label, code=code,
                            accepted_units=_runs(trace), trace_sha256=digest(trace), seconds=sum(primary),
                            helper_seconds=sum(helper), helper_only=sum(a < b for a, b in zip(primary, helper)),
                            client_only=sum(a > b for a, b in zip(primary, helper)),
                            sampled=[primary[i] for i in chart.OFFSETS]))
    controls = []
    for code in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, EVENT_MASK):
        for high in (0, MAP_SEE_FLAG, MAP_READ_FLAG, FLAGS, 0xf000):
            # Synthetic event words here are separate from all original cells.
            if local:
                local.put(LEFT, 1)
                local.put(TOP, 1)
                local.put(WIDTH, 1)
                local.cpu.mem_write(EVENTS, struct.pack("<H", code | high))
            for unit in (0, 200, 201, 300, 301, 700, 701, 930, 931, 1023):
                value = local.check((0, 1, 1), unit, code) if local else _model(code, unit)
                controls.append([code, high, unit, value])
    return dict(rows=results, control_count=len(controls), controls_sha256=digest(controls),
                units_per_site=clock.UNITS, offsets=list(chart.OFFSETS), comparison_period=clock.DAY)


def _identity(sites):
    return digest([sites, chart.prior.TABLE, DAT, EVENT_MASK, FLAGS, client.INPUT, client.OBS, clock.BLOB,
                   ALLOWED, LOCAL, WINDOW, chart.OFFSETS])


def report(root=None, client_root=None):
    sites = _sites()
    clock.verify(clock.load_report())
    require(_identity(sites) == INPUT, "different timed inputs")
    reference = _collect(sites)
    require(digest(reference) == OBS, "different timed results")
    if root is not None:
        table = checked(Path(root).resolve(), "data/map/mapwarp.txt", chart.prior.TABLE)
        chart.prior._rows([s.split(b":") for s in table.splitlines()],
                          [(n, tag, e, k, pin) for n, tag, e, k, pin in
                           chart.prior._table(chart.prior.crossing._sources()[0]) if tag != "NULL"])
    if client_root is not None:
        folder = Path(client_root).resolve()
        planes = _planes(folder, sites)
        for name in client.CLIENTS:
            data = _collect(sites, _Window(client._image(folder, name)), planes)
            require(serialize(data) == serialize(reference), "different local time predicate")
    return dict(schema="stoneage.quest.request-gate-client-window.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                **reference, limits=dict(live_clock=False, map_loading=False, queued=False, dispatch=False,
                                         session=False, admission=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
