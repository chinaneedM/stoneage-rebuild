"""Compare a fresh PC draft, its isolated array slot and a separate work initializer.

Only the two local initialization steps run after the existing birth probe.
The second step reuses the draft's unbound work field 80. No login, connection
table, player files, map object, speech delivery or service is involved.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_two_birth as birth
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize

INIT = "_CHAR_LoginBesideSetWorkInt"
TABLE, FIND = "_initFunctionTable", "_getFunctionPointerFromName"
WRITE, READ = "__CHAR_setWorkInt", "__CHAR_getWorkInt"
SOURCE, SLOT, SIZE = RAM+0x10000, RAM+0x20000, 0x24a4
WORK, CLOCK = 0x1f74, 0x6bf390
TARGETS = (98, 99, 100)
SECONDS = (0, 1234)
WRITES = (63, 65, 66, 67, 68, 69, 64, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107,
          108, 109, 110, 111, 112, 79, 91, 80, 113, 114, 115, 116, 183, 184, 192, 194, 183, 184)
MINUS_ONE = (65, 66, 67, 68, 69, 79, 80, 91, 98, 99, 100, 101, 103, 104, 105, 106, 107, 116, 192)
SIGNATURES = {
    birth.ARRAY: "b01ffbe8adc707f7fab76f767d3f402416f5aef32e37f770361da555d931a789",
    INIT: "1a1ce0001cb240c6b0ed799e04ba769ec77ed2336803b59b0b180fa83c5a6a42",
}
INPUTS = "1b0ade5b3da3cb8835faf54c6b3cb37b71cf4aefd5bf5eca95af42da027082d7"
OBS = "e57fce206dd1833c796f73eebeafc8b9ef5eb6722515e6503ae218639c15da97"


def _verify(functions):
    code = {f["symbol"]: f["instructions"] for f in functions if f["symbol"] in SIGNATURES}
    require({key: digest(v) for key, v in code.items()} == SIGNATURES, "changed initialization code")
    # The caller is a static reference only. It is never in the CPU allowlist.
    sites = [(f["symbol"], i) for f in functions for i, (_, text) in enumerate(f["instructions"])
             if text.startswith("call") and text.endswith("<"+INIT+">")]
    require(sites == [("_CHAR_login", 418)], "unexpected work initializer caller")


def _work(data, indices):
    return [struct.unpack_from("<i", data, WORK+n*4)[0] for n in indices]


def _trace(seconds):
    return [[n, -1 if n in MINUS_ONE else seconds if n in (113, 115) else 0] for n in WRITES]


def _check_bytes(draft, staged, fields, seconds):
    require(type(seconds) is int and seconds in SECONDS and len(draft) == len(fields) == SIZE
            and staged == draft and _work(draft, (80, *TARGETS)) == [-1, 0, 0, 0],
            "changed array copy or input state")
    expected = bytearray(staged)
    for n, value in _trace(seconds):
        struct.pack_into("<i", expected, WORK+n*4, value)
    require(expected == fields and _work(fields, (80, *TARGETS)) == [-1]*4, "unexpected work changes")


class _Speaker(Probe):
    native_functions = frozenset((birth.ARRAY, INIT, TABLE, FIND, WRITE, READ, birth.GET,
                                  "_checkStringsUnique", "_hashpjw"))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed:
            if name == WRITE:
                actor, n, value = struct.unpack("<iIi", cpu.mem_read(cpu.reg_read(self.sp)+12, 12))
                require(actor == 0, "foreign work write")
                self.writes.append([n, value])
            elif name == birth.GET:
                actor, n = struct.unpack("<2I", cpu.mem_read(cpu.reg_read(self.sp)+4, 8))
                require(actor == 0, "foreign integer read")
                self.reads.append(n)
            return super().visit(cpu, pc, size, user)
        if name == "_strcmp":
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, dst, src, length = struct.unpack("<4I", cpu.mem_read(sp, 16))
        require(ret in self.allowed and dst == SLOT and length == SIZE, "unexpected draft operation")
        if name == "_memset":
            require(src == 0 and not self.copies, "unexpected slot clear")
            self.copies.append(name)
            return super().visit(cpu, pc, size, user)
        require(name == "_memcpy" and src == SOURCE and self.copies == ["_memset"], "unexpected copy")
        self.copies.append(name)
        self.write(dst, bytes(cpu.mem_read(src, length)))
        cpu.reg_write(self.ax, dst)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def call(self, symbol, *args):
        self.boundary = None
        self.invoke(symbol, *args)
        require(self.boundary == "return", "incomplete local call")
        return self.cpu.reg_read(self.ax)

    def prepare(self):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.reset(b"", {})
        for page in (0x55e000, 0x55f000, 0x560000, 0x569000, 0x5ab000):
            require(not any(page <= p < page+4096 for p in self.allowed), "writable routine")
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        require(self.call(TABLE) == 1 and self.calls["_checkStringsUnique"] == 1, "registry initialization")

    def trial(self, draft, seconds):
        self.reset(b"", {})
        self.writes, self.reads, self.copies = [], [], []
        self.write(SOURCE, draft)
        # One empty, private player slot. There is no associated map object.
        for p, value in ((0x6c63f0, SLOT), (0x5ab500, 1), (0x5ab510, 1), (0x5ab520, 0), (CLOCK, seconds)):
            self.cpu.mem_write(p, struct.pack("<I", value))
        require(self.call(birth.ARRAY, SOURCE) == 0 and self.copies == ["_memset", "_memcpy"]
                and self.calls[FIND] == 20 and not self.writes and not self.reads, "array initialization")
        staged = bytes(self.cpu.mem_read(SLOT, SIZE))
        before = [self.call(READ, 0, 0, 0, n) for n in (80, *TARGETS)]
        require(staged == draft and before == [0xffffffff, 0, 0, 0], "bound or changed draft")
        self.call(INIT, 0, before[0])
        after = [self.call(READ, 0, 0, 0, n) for n in (80, *TARGETS)]
        fields = bytes(self.cpu.mem_read(SLOT, SIZE))
        require(self.calls[INIT] == 1 and self.writes == _trace(seconds) and self.reads == [82, 117, 118]
                and after == [0xffffffff]*4 and self.cpu.mem_read(SOURCE, SIZE) == draft, "work trace")
        _check_bytes(draft, staged, fields, seconds)
        return staged, fields


def _row(i, seconds, draft, staged, fields):
    states = (draft, staged, fields)
    return [i, seconds, *[_work(data, TARGETS) for data in states],
            [_work(data, (80,))[0] for data in states], _work(fields, (113, 115))]


def _expected():
    return [[i, t, [0]*3, [0]*3, [-1]*3, [-1]*3, [t, t]] for i in range(4) for t in SECONDS]


def _measure(root, observe=None):
    root = Path(root).resolve()
    source = {}
    birth._check(birth._measure(root, lambda i, data: source.update({i: data})))
    require(list(source) == list(range(4)), "missing birth control")
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    _verify(functions)
    rows, snapshots = [], []
    for i, draft in source.items():
        for seconds in SECONDS:
            # Start a new slot generation counter for each independent first insertion.
            speaker = _Speaker(raw, functions)
            speaker.prepare()
            staged, fields = speaker.trial(draft, seconds)
            rows.append(_row(i, seconds, draft, staged, fields))
            if seconds == 0:
                snapshots.append((i, draft, staged, fields))
    _check(rows)
    if observe is not None:
        for snapshot in snapshots:
            observe(*snapshot)
    return rows


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed speaker initialization")
    return rows


def _inputs():
    return digest([EXE_EXPECTED_SHA, birth.OBS, birth.EXPECTED["setup.cf"][1], SIGNATURES,
                   SECONDS, TARGETS, [_trace(t) for t in SECONDS]])


def report(root=None):
    prior = birth.report()
    require(prior["observations_sha256"] == birth.OBS and not any(prior["limits"].values())
            and _inputs() == INPUTS, "different draft inputs")
    rows = _check(_expected() if root is None else _measure(root))
    return dict(schema="stoneage.quest.request-room-speaker.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, birth_sha256=birth.OBS, exe_sha256=EXE_EXPECTED_SHA,
                origin_index_base=0, trials=len(rows), work_indices=TARGETS, slot=0, array_copy_identical=True,
                work_writes_per_trial=len(WRITES), integer_reads=[82, 117, 118],
                columns=["origin", "seconds", "draft", "array", "separate_initializer", "work80_by_stage",
                         "final_work113_115"], rows=rows, selected=None,
                limits=dict(login=False, connection=False, service=False, player_write=False,
                            live_clock=False, map_object=False, speech_sent=False, actual_listener=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
