"""Compare two pinned PC client clocks to the previous server clock samples.

Only local time arithmetic is read from the supplied images. The millisecond
timer is a controlled input. No system timer, UI, connection or session.
Public mode checks the numeric reference against private observation hashes.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_clock as chart
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

clock, conversion = chart.clock, chart.conversion
CLIENTS = {
    "sa_2903.exe": (561152, "ec678517f76564ebc9ab00cf3f66853ed9975ef6290eb48168b78909a68a5d16"),
    "sa_2903网通.exe": (561152, "79554dd8526cf30afc50575d178461338afd3c299bd959987390496f106cde50"),
}
TEXT = "0252f11587f3103193885d36d219fb6d12ba6a511fe9ab9d93e7cf0dbc8f21aa"
BASE, STACK, END = 0x400000, 0x18008000, 0x18000000
DATE, SYNC, SECONDS, EPOCH = 0x53e620, 0x53e62c, 0x53e638, 0x46b808
CONVERT, TIMER, PHASE = 0x4105d4, 0x4105d7, 0x410635
CLOCK = ((CONVERT, 0x410673),)
# Client codes come from the client function. The server comparison
# numbers use a distinct ordering and are never inputs to that function.
PHASES = ((0, 200, 0, 2), (201, 300, 1, 3), (301, 700, 2, 0),
          (701, 930, 3, 1), (931, 1023, 0, 2))
TICKS = (0, 1, 999, 1000, 1001, 1999, 2000, 5399999, 5400000)
MASK = (1 << 32)-1
INPUT = "aa11587f4c9f3e2922caf4ed9d2559b61c871d964af67ac76f6b7a492d32215b"
OBS = "16b1b3e132197f0fd0260ecfa7333af25b25ebbf2c60301346a4f6a845b61a18"


def _image(root, name):
    raw = checked(root, name, CLIENTS[name])
    import pefile
    pe = pefile.PE(data=raw)
    imports = [i.name for row in pe.DIRECTORY_ENTRY_IMPORT for i in row.imports if i.address == 0x463264]
    require(pe.OPTIONAL_HEADER.ImageBase == BASE and imports == [b"timeGetTime"]
            and all(s.PointerToRawData == s.VirtualAddress for s in pe.sections[:3])
            and pe.sections[0].VirtualAddress == 4096 and pe.sections[0].SizeOfRawData == 401408
            and sha256(raw[4096:4096+401408]).hexdigest() == TEXT
            and pe.get_dword_at_rva(EPOCH-BASE) == conversion.DESCENDANT_ERA, "different client clock")
    return raw


class _Local:
    """Load only explicit arithmetic ranges. No other executable pages."""
    def __init__(self, raw, ranges=CLOCK, extra=()):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
        from unicorn import x86_const as regs
        self.cpu = cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        self.reg = regs
        self.ax, self.ip, self.sp = regs.UC_X86_REG_EAX, regs.UC_X86_REG_EIP, regs.UC_X86_REG_ESP
        self.regions = ranges
        pages = {n for a, b in ranges for n in range(a & ~4095, b, 4096)}
        for page in pages:
            cpu.mem_map(page, 4096, UC_PROT_READ | UC_PROT_EXEC)
        for a, b in ranges:
            require(BASE+4096 <= a < b <= BASE+4096+401408, "invalid local extent")
            cpu.mem_write(a, raw[a-BASE:b-BASE])
        for a in {p & ~4095 for p in (DATE, *extra)}:
            cpu.mem_map(a, 4096, UC_PROT_READ | UC_PROT_WRITE)
        cpu.mem_map(EPOCH & ~4095, 4096, UC_PROT_READ)
        cpu.mem_write(EPOCH, raw[EPOCH-BASE:EPOCH-BASE+4])
        cpu.mem_map(END, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
        self.ticks = None
        self.timer_reads = 0
        self.stops = set()

        def observe(_cpu, pc, size, _):
            if pc in self.stops:
                cpu.emu_stop()
                return
            require(any(a <= pc and pc+size <= b for a, b in ranges), "unexpected local operation")
            if pc == TIMER:
                require(self.ticks is not None and size == 6, "unexpected timer read")
                cpu.reg_write(self.ax, self.ticks)
                cpu.reg_write(self.ip, pc+size)
                self.timer_reads += 1

        cpu.hook_add(UC_HOOK_CODE, observe)

    def put(self, addr, *words):
        self.cpu.mem_write(addr, struct.pack("<"+"I"*len(words), *words))

    def get(self, addr, n=1):
        return struct.unpack("<"+"I"*n, self.cpu.mem_read(addr, 4*n))

    def call(self, start, *args):
        self.put(STACK, END, *args)
        self.cpu.reg_write(self.sp, STACK)
        self.cpu.reg_write(self.ax, 0xdeadbeef)
        self.cpu.emu_start(start, END, count=180)
        require(self.cpu.reg_read(self.ip) == END and self.cpu.reg_read(self.sp) == STACK+4,
                "incomplete numeric call")
        return self.cpu.reg_read(self.ax)

    def sample(self, seconds, base_ms, now_ms):
        self.put(SECONDS, seconds)
        self.put(SYNC, base_ms)
        self.put(DATE, MASK, MASK, MASK)
        self.ticks = now_ms
        prior = self.timer_reads
        self.call(CONVERT, DATE)
        self.ticks = None
        require(self.timer_reads == prior+1 and self.get(SYNC) == (base_ms,) and self.get(SECONDS) == (seconds,),
                "timer boundary or source changed")
        return [*self.get(DATE, 3), self.call(PHASE, DATE)]

    def phase(self, unit):
        self.put(DATE+8, unit)
        return self.call(PHASE, DATE)


def _phase(unit):
    require(type(unit) is int and 0 <= unit < clock.UNITS, "invalid unit")
    return next(p for a, b, p, _ in PHASES if a <= unit <= b)


def _time(second):
    y, day, unit = conversion.descendant_clock(second)
    return [y, day, unit, _phase(unit)]


def _collect(probe=None):
    codes = [probe.phase(u) if probe else _phase(u) for u in range(clock.UNITS)]
    combined = [[codes[u], clock.phase(u)] for u in range(clock.UNITS)]
    require(combined == [[p, q] for a, b, p, q in PHASES for _ in range(a, b+1)], "phase partition changed")
    base = MASK-742
    series = []
    for i in range(2*clock.DAY):
        expected = _time(clock.START+i)
        row = probe.sample(clock.START, base, (base+i*1000) & MASK) if probe else expected
        require(row == expected, "different day, unit or phase")
        series.append(row)
    samples = []
    for start in (0x130000, MASK-742):
        for delta in TICKS:
            expected = _time(clock.START+delta//1000)
            measured = probe.sample(clock.START, start, (start+delta) & MASK) if probe else expected
            require(measured == expected, "millisecond interpolation changed")
            samples.append([start, delta, *measured])
    boundaries = [[i, *series[i]] for i in chart.OFFSETS]
    return dict(unit_phase_sha256=digest(combined), time_series_sha256=digest(series),
                per_phase=[sum(r[3] == i for r in series[:clock.DAY]) for i in range(4)],
                boundaries=boundaries, timer_samples=samples, seconds=len(series), units=len(codes))


def _identity():
    return digest([CLIENTS, TEXT, CLOCK, EPOCH, DATE, SYNC, SECONDS, clock.BLOB, clock.START,
                   chart.OFFSETS, clock.DAY, conversion.DESCENDANT_ERA, PHASES, TICKS])


def report(client_root=None):
    clock.verify(clock.load_report())
    require(_identity() == INPUT, "different source clocks")
    reference = _collect()
    require(digest(reference) == OBS, "different client reference")
    if client_root is not None:
        root = Path(client_root).resolve()
        for name in CLIENTS:
            data = _collect(_Local(_image(root, name)))
            require(serialize(data) == serialize(reference), "different clock sample")
    return dict(schema="stoneage.quest.request-gate-client-clock.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                clients=list(CLIENTS), phases=PHASES, columns=["first_unit", "last_unit", "client", "server"],
                anchor=clock.START, **reference,
                limits=dict(actual_sync=False, system_clock=False, event=False, connection=False, service=False,
                            movement=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-root", type=Path)
    print(serialize(report(parser.parse_args().client_root)))
