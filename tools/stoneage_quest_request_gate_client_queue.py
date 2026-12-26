"""Check one proposed direction through the PC client's local event queue.

Supply a DAT window, one proposed step and two controlled progress values.
Stop before a non-warp follow-up or pending event handler. No session, UI,
input capture, request construction, encounter lookup or game startup.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_client_window as window
from tools import stoneage_quest_request_gate_reverse as rooms
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

client, clock = window.client, window.clock
PROPOSE, NEXT, DEFER, OTHER, READY = 0x429746, 0x4298ad, 0x4297f4, 0x429818, 0x429900
RANGES = (*window.LOCAL, (PROPOSE, DEFER), (0x42984b, 0x429866), (0x42988a, 0x4298ea),
          (0x429917, 0x42991b), (0x429b89, 0x429bbb), (0x42cc79, 0x42ccae),
          (0x42ccdf, 0x42ce1b), (0x457db8, 0x457ddf))
POINT, HEADINGS, COUNT, ADVANCE, QUEUE = 0x2ad2654, 0x2ab1388, 0x2ad32f0, 0x2ad3310, 0x2ad3314
VECTORS = ((-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1))
NORMAL = (4256, 4302, 4271, 4272, 4310, 4311)
INPUT = "a62ebcc7e31f41e047745d141842e38fd729f20ddaf5bf0ab3cfa5379422bbd7"
OBS = "ea1dfb756df4ac5e29ab1c4916b8aa540eeaddebd19396fc617070b468c1e802"


def _points():
    points = [(ref, p, code) for ref, _, p, _, _, code in window._sites()]
    controls = {e.ref: (e.source, token) for e, token, *_ in rooms._sources() if e.ref in NORMAL}
    require(len(controls) == 6 and all(t == "NULL" for _, t in controls.values()), "different controls")
    return points+[(ref, controls[ref][0], 3) for ref in NORMAL]


def _maps(root):
    maps = {k: (w, h, window.chart.CLIENT[k][0] if k in window.chart.CLIENT else "map/"+str(k)+".DAT", pin)
            for k, (w, h, pin) in window.DAT.items()}
    for k in (3014, 4014):
        name, pin = rooms.ROOMS[k]
        maps[k] = (30, 30, name, pin)
    out = {}
    for k, (w, h, name, pin) in maps.items():
        checked(root, name, (8+6*w*h, pin))
        width, height, _, _, events = parse_dat(root/name)
        require((width, height) == (w, h), "different DAT extent")
        out[k] = w, h, events
    return out


class _Queue(window._Window):
    def __init__(self, raw):
        from unicorn import UC_PROT_READ, UC_HOOK_CODE, UC_HOOK_MEM_READ
        super().__init__(raw, RANGES, (POINT, COUNT))
        self.stops = {DEFER, OTHER, READY}
        # Constants for the original numerical heading and angle computations.
        for a, b in ((0x4632f0, 0x463354), (0x476334, 0x476354), (0x4771b8, 0x4773c0)):
            self.cpu.mem_map(a & ~4095, 4096, UC_PROT_READ)
            self.cpu.mem_write(a, raw[a-client.BASE:b-client.BASE])
        self.cpu.mem_write(0x42ce1b, raw[0x2ce1b:0x2ce3b])
        require(tuple(struct.iter_unpack("<hh", raw[0x76334:0x76354])) == VECTORS, "heading vectors")
        self.cpu.reg_write(self.reg.UC_X86_REG_FPCW, 0x37f)
        self.lookups, self.checks = [], []

        def target(cpu, pc, size, user):
            self.checks.append(self.get(cpu.reg_read(self.sp)+4, 2))

        def index(cpu, access, addr, size, value, user):
            self.lookups.append((addr, size))

        self.cpu.hook_add(UC_HOOK_CODE, target, begin=window.CHECK, end=window.CHECK)
        for a, b in ((window.EVENTS, window.EVENTS+17), (client.DATE+8, client.DATE+11)):
            self.cpu.hook_add(UC_HOOK_MEM_READ, index, begin=a, end=b)

    def prepare(self, p, code, maps):
        f, x, y = p
        w, h, events = maps[f]
        require(1 <= x < w-1 and 1 <= y < h-1, "incomplete DAT window")
        block = [events[j*w+i] for j in range(y-1, y+2) for i in range(x-1, x+2)]
        require(block[4] == code | window.FLAGS, "different DAT code")
        self.put(window.LEFT, x-1)
        self.put(window.TOP, y-1)
        self.put(window.WIDTH, 3)
        self.cpu.mem_write(window.EVENTS, struct.pack("<9H", *block))

    def run(self, start):
        self.put(client.STACK, client.END)
        self.cpu.reg_write(self.sp, client.STACK)
        self.cpu.emu_start(start, client.END, count=700)
        return self.cpu.reg_read(self.ip)

    def observe(self, p, code, d, offset):
        _, x, y = p
        dx, dy = VECTORS[d]
        now = clock.START+offset
        self.sample(now, 0, 0)
        self.put(POINT, x-dx, y-dy)
        self.put(HEADINGS, d)
        self.put(COUNT, 1 << 16)
        self.put(ADVANCE, 0, 0, 0)
        self.put(window.LAST, 0xffff)
        self.lookups.clear()
        self.checks.clear()
        event = (window.EVENTS+8, 2)
        pc = self.run(PROPOSE)
        require(self.checks == [(x, y)] and self.lookups == [event, (client.DATE+8, 4), event]
                and self.get(window.LAST) == (code,)
                and self.get(POINT, 2) == (x-dx, y-dy), "different proposed cell or time reads")
        queued = self.get(QUEUE, 2)
        if pc == DEFER:
            require(queued == (0, 0), "unexpected pending movement")
            return [0, 0, 0, 0]
        require(pc == client.END and queued == (1, 65537), "unexpected event kind, delay or stop")
        # Hold for one local poll. Advance the controlled clock by one
        # second and then give the separate progress signal. Observe only
        # the call site before the event handler, never the handler itself.
        self.lookups.clear()
        self.checks.clear()
        require(self.run(NEXT) == client.END and self.cpu.reg_read(self.ax) == 0
                and self.get(QUEUE, 2) == queued and not self.lookups, "event did not wait")
        self.sample(now, 0, 1000)
        require(self.lookups == [(client.DATE+8, 4)] and not self.checks, "clock-only control")
        self.lookups.clear()
        self.put(ADVANCE, 1)
        require(self.run(NEXT) == READY and self.get(QUEUE, 2) == (1, 65536)
                and self.get(window.LAST) == (code,) and self.get(POINT, 2) == (x-dx, y-dy)
                and not self.lookups and not self.checks, "late predicate or event drift")
        return [1, 1, 1, 0]


def _collect(points, probe=None, maps=None):
    rows, counts = [], Counter()
    for ref, p, code in points:
        if probe:
            probe.prepare(p, code, maps)
        trials = []
        for offset in window.chart.OFFSETS:
            unit = client._time(clock.START+offset)[2]
            later = client._time(clock.START+offset+1)[2]
            accepted = window._model(code, unit)
            after = window._model(code, later)
            outcomes = [probe.observe(p, code, d, offset) if probe else [accepted]*3+[0] for d in range(8)]
            require(outcomes == [[accepted, accepted, accepted, 0]]*8, "different directional result")
            counts["pending"] += 8*accepted
            counts["other_branch"] += 8*(1-accepted)
            counts["next_second_outside"] += 8*int(accepted and not after)
            counts["extra_phase"] += 8*int(code == 7 and 201 <= unit <= 300 and accepted)
            trials.append([offset, unit, *outcomes[0], after])
        rows.append(dict(ref=ref, source=list(p), code=code, trials=trials))
    return dict(rows=rows, counts=dict(counts), headings_per_trial=len(VECTORS))


def _identity(points):
    return digest([points, window.INPUT, window.OBS, rooms.OBS, RANGES, VECTORS, NORMAL, window.chart.OFFSETS])


def report(client_root=None):
    points = _points()
    require(_identity(points) == INPUT, "different queue inputs")
    reference = _collect(points)
    require(digest(reference) == OBS, "different queue reference")
    if client_root is not None:
        root = Path(client_root).resolve()
        maps = _maps(root)
        for name in client.CLIENTS:
            actual = _collect(points, _Queue(client._image(root, name)), maps)
            require(serialize(actual) == serialize(reference), "different client queue readings")
    return dict(schema="stoneage.quest.request-gate-client-queue.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                columns=["offset", "unit", "queued", "held", "before_handler", "late_checks", "model_one_second_later"],
                **reference, limits=dict(physical_approach=False, progress_signal_source=False,
                                         handler_executed=False, actual_sync=False, admission=False,
                                         service=False, battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--client-root", type=Path)
    print(serialize(report(cli.parse_args().client_root)))
