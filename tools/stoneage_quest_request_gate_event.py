"""Read-only type comparison at four village cells in the supplied PC sample.

Use the original object reader on the same isolated map fixtures, with a
single numeric actor record per village. Stop on the *calling instruction*,
before the map handler. No client input, script action, movement or service.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_clock as chart
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

ENTRY, GET, TOP = "_EVENT_main", "_CHAR_getInt", "__MAP_getTopObj"
KIND, INDEX = "_OBJECT_getType", "_OBJECT_getIndex"
CHECK, CODE = "_MAPPOINT_CHECKINDEX", "_OBJECT_getchartype"
READERS = (GET, TOP, KIND, INDEX, CHECK, CODE)
REFS = (4267, 4270, 4306, 4309)
CLASSES = tuple(range(9))
OBS = "81988eb3e90f5b735f3ca73eb9680727d32bba4a21d14095a0ed986ecec94d7a"


class _Dispatch(chart._Map):
    event_functions = frozenset((ENTRY, *READERS))
    native_functions = chart._Map.native_functions | event_functions
    ACTOR = RAM + 0x30000

    def visit(self, cpu, pc, size, user):
        if getattr(self, "armed", False):
            require(pc in self.event_allowed, "unexpected dispatch call")
            if pc == self.entry[GET]:
                require(cpu.mem_read(cpu.reg_read(self.sp)+4, 8) == _words([0, 4]), "non-floor actor read")
        super().visit(cpu, pc, size, user)

    def arm(self, funcs):
        from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
        event, = [r["instructions"] for r in funcs if r["symbol"] == ENTRY]
        self.event_allowed = {pc for r in funcs if r["symbol"] in self.event_functions
                              for pc, _ in r["instructions"]}
        call, = [pc for pc, op in event if op.startswith("call") and op.endswith("<_MAPPOINT_MapWarpHandle>")]

        def stop(cpu, pc, size, user):
            require(pc == call and self.armed and self.boundary is None, "unexpected stop")
            args = struct.unpack("<5I", cpu.mem_read(cpu.reg_read(self.sp), 20))
            require(args == self.request, "different object index or source")
            self.boundary = "before_call"
            cpu.emu_stop()

        def reject(*_):
            raise ValueError("unexpected write outside dispatch stack")

        self.cpu.hook_add(UC_HOOK_CODE, stop, begin=call, end=call)
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, reject, begin=1, end=self.ACTOR + 0x24a4)
        self.cpu.mem_write(0x6c63f0, _words([self.ACTOR]))
        self.cpu.mem_write(0x5ab500, _words([1]))
        self.write(self.ACTOR, _words([1]))
        self.write(self.ACTOR+0xdc, _words([1]))
        self.call_site = call
        self.armed = True

    def compare(self, edge, index, code, offset, category):
        require(edge.ref in REFS and edge.source[0] == self.floor and category in CLASSES
                and offset in chart.OFFSETS and code in (6, 7), "unreviewed event fixture")
        self.write(self.ACTOR+20, _words(edge.source))
        self.cpu.mem_write(0x6bf390, _words([chart.clock.START+offset]))
        self.request = (0, index, *edge.source)
        self.results = {n: [] for n in READERS}
        self.boundary = None
        self.invoke(ENTRY, 0, category, *edge.source[1:])
        hit = self.boundary == "before_call"
        require((hit and self.cpu.reg_read(self.ip) == self.call_site)
                or (self.boundary == "return" and self.cpu.reg_read(self.ax) == 0),
                "incomplete dispatch")
        require(self.results == {
            GET: [self.floor], TOP: [self.NODES+8*index], KIND: [4, 4], CHECK: [1],
            INDEX: [index]*(2 if hit else 1), CODE: [code],
        }, "wrong map reader sequence")
        return int(hit)


def _private(root, sites):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    chart._screen(funcs)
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
    # Keep event reads and independent phase observations in separate CPUs.
    helper = chart._Clock(raw, funcs)
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    rows = []
    for floor in chart.CLIENT:
        village = [r for r in table if r[2].source[0] == floor]
        probe = _Dispatch(raw, funcs)
        codes = probe.observe(floor, lines, village)
        probe.arm(funcs)
        for i, (_, marker, e, (name, ordinal), _) in enumerate(village):
            if e.ref not in REFS:
                continue
            checked(root, "data/npc/" + name, pins[name])
            entry = dict(list(iter_blocks(root / "data/npc" / name))[ordinal])
            kind, _, suffix = entry[b"enemy"].partition(b"|")
            require(kind == b"npcgen_warp" and int(entry[b"floorid"]) == floor
                    and tuple(map(int, entry[b"borncorner"].split(b","))) == e.source[1:]*2
                    and suffix == ("|".join(map(str, e.destination)) + "|" + marker).encode(),
                    "different event input")
            pairs = helper.measure(suffix)
            for off, (phase, label), code in zip(chart.OFFSETS, pairs, codes[e.ref], strict=True):
                outcomes = [probe.compare(e, i, code, off, category) for category in CLASSES]
                rows.append([e.ref, off, phase, label, code, outcomes])
    return sorted(rows)


def _expected(history):
    cells = [row for floor in history["profiles"] for row in floor["conditional"]]
    require([r["ref"] for r in cells] == list(REFS) and history["observations_sha256"] == chart.OBS
            and history["offsets"] == list(chart.OFFSETS), "changed clock evidence")
    return [[r["ref"], off, phase, r["helper_code"], r["map_class"],
             [int(n == r["map_class"]) for n in CLASSES]]
            for r in cells for off, phase in zip(history["offsets"], history["phases"], strict=True)]


def _collect(rows, history):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected(history)), "changed dispatch results")
    cells = []
    for ref in REFS:
        group = [r for r in rows if r[0] == ref]
        reached = Counter(r[2] for r in group if sum(r[-1]) == 1)
        require(sorted(reached) == [0, 1, 2, 3], "phase coverage")
        cells.append(dict(ref=ref, map_class=group[0][4], helper_code=group[0][3],
                          first_call_class=group[0][-1].index(1),
                          by_phase=[reached[p] for p in range(4)]))
    count = sum(len(r[-1]) for r in rows)
    stops = sum(sum(r[-1]) for r in rows)
    return dict(schema="stoneage.quest.request-gate-event.r1", carrier_sha256=EXE_EXPECTED_SHA,
                clock_sha256=history["observations_sha256"], observations_sha256=OBS,
                cells=cells, offsets=history["offsets"], phases=history["phases"], classes=list(CLASSES),
                cases=count, stopped_before_handler=stops, returned_zero=count-stops,
                actor_fields_read=[4], dispatch_clock_reads=0,
                limits=dict(handler_called=False, client_decision=False, live_admission=False,
                            actual_trigger=False, npc_service=False, movement=False, player_write=False))


def report(root=None, client_root=None):
    history = chart.report(client_root=client_root)
    rows = _expected(history) if root is None else _private(Path(root).resolve(), chart._sources())
    return _collect(rows, history)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path, help="optional same-sample root with both village DATs")
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
