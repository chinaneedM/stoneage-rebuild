"""Observe two local speech scans of a synthetic same-cell list.

Both orderings come from the independent room-list checks. Each listener
uses a silent boundary at the talk callback address. No callback body runs.
No session, player file, message delivery, script choice or movement.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_overlap as overlap
from tools.stoneage_quest_exchange_probe import RAM, STACK, digest, symbols, EXE_EXPECTED_SHA
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

TALK, CHECK = "_CHAR_Talk", "_CHAR_Talk_check"
GET, INDEX = "_CHAR_getFunctionPointer", "_OBJECT_getIndex"
ACTORS, OBJECTS = RAM + 0x20000, RAM + 0x12000
MODES = {"area": b"a", "facing": b"..."}
CASES = ("both", "first_slot_empty", "first_work0_one", "look_away")
PREVIOUS = "c092b181623999a686ddcdeb3ccfb3fc3ff17b6a8c89f355ab68b6b6e481d94d"
INPUTS = "8d965ffae18cbc8b508f658121eb7f239d81a6a82e5dc672d1e25462f18b5940"
OBS = "bb035e10bc2ffdf77ab6ba94dd81bff5dd3fa53cee77e15f5181c342c2a25caf"


class _Dispatch(overlap._Create):
    native_functions = frozenset((overlap.APPEND, overlap.HEAD, TALK, CHECK, GET, INDEX, "_OBJECT_getType",
        "_CHAR_getInt", "__CHAR_getWorkInt", "__CHAR_getChar", "__CHAR_getFlg", "_CHAR_getDX", "_CHAR_getDY",
        "_strcpysafe", "_makeStringFromEscaped", "_TalkAction", "_getPMove", "_getPAnnounce", "_getCheckVip"))

    def __init__(self, raw, functions):
        from unicorn.x86_const import UC_X86_REG_EDX
        super().__init__(raw, functions)
        self.dx = UC_X86_REG_EDX
        self.callback, = [pc for pc, n in self.names.items() if n == overlap.TALK]
        require(self.callback not in self.allowed, "live callback")
        body, = [f["instructions"] for f in functions if f["symbol"] == TALK]
        self.origins = {body[653][0]: "area", body[980][0]: "facing"}

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        sp = cpu.reg_read(self.sp)
        if name == overlap.HEAD and self.calls[TALK]:
            self.cells.append(struct.unpack("<3I", cpu.mem_read(sp+12, 12)))
        elif name == INDEX:
            self.events.append(["object", self.get(sp+4)])
        elif name == CHECK:
            require(cpu.reg_read(self.ax) == 0, "different speaker")
            self.events.append(["check", cpu.reg_read(self.dx)])
        elif name == GET:
            require(self.get(sp+8) == 8, "different talk slot")
            self.events.append(["slot", self.get(sp+4)])
        if pc in self.allowed or name in ("_strlen", "_strcpy", "_strchr", "_strstr"):
            return super().visit(cpu, pc, size, user)
        if not self.calls[TALK] and name in ("_allocateMemory", "___getreent", "_fprintf"):
            return super().visit(cpu, pc, size, user)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected external call")
        if name == "_memcpy":
            require((b, c) == (0x5761e8, 156) and sp < a < STACK-c, "unexpected action table")
            self.write(a, bytes(cpu.mem_read(b, c)))
            value = a
        elif name == "_sprintf":
            require(self.string(b) == b"%d" and sp < a < STACK-16, "unexpected format")
            digits = str(c).encode("ascii")
            self.write(a, digits+b"\0")
            value = len(digits)
        elif pc == self.callback:
            require(self.origins.get(ret) == self.mode and a in (1, 2) and b == d == 0
                    and self.string(c) == MODES[self.mode] and e == 0xffffffff, "callback arguments")
            self.events.append(["boundary", a])
            value = 0
        else:
            raise ValueError("unexpected speech dependency " + str(name))
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def trial(self, site, labels, stand, mode, case):
        self.reset(b"", {})
        self.cells, self.events, self.mode = [], [], mode
        self.results[CHECK] = []
        require(self.objects(site, labels) == [[1, 1, 0], labels], "room list")
        floor, x, y = site
        u, v, look = stand
        if case == "look_away":
            look = (look+4) % 8
        # Only two labelled objects are in the room list. The synthetic
        # speaker has an empty self slot and no party or other listeners.
        self.put(0x6c63f0, ACTORS)
        self.put(0x5ab500, 3)
        self.put(0x5ab250, OBJECTS)
        for i in (0, 1, 2):
            base = ACTORS + i*0x24a4
            self.put(base, 1)
            self.put(base+4+4*54, 28 if i else 1)
            pose = (floor, x, y, 4 if floor == 3014 else 7) if i else (floor, u, v, look)
            for j, n in enumerate(pose, 4):
                self.put(base+4+4*j, n)
            for j in (98, 99, 100):
                self.put(base+0x1f74+4*j, 0xffffffff)
            if i:
                self.put(OBJECTS+296*i, 1)
                self.put(OBJECTS+296*i+0x114, i)
                if case == "first_work0_one" and i == labels[0]:
                    self.put(base+0x1f74, 1)
                if case != "first_slot_empty" or i != labels[0]:
                    self.put(base+0x2458+4*8, self.callback)
        self.write(RAM+512, b"P:"+MODES[mode]+b"\0")
        self.calls.clear()
        self.call(TALK, 0, 0, RAM+512, 0, 0)
        dx, dy = overlap.timed.home.walk.DIRECTIONS[look]
        expected = ([(floor, i, j) for i in range(u-3, u+4) for j in range(v-3, v+4)] if mode == "area"
                    else [(floor, u, v), (floor, u+dx, v+dy)])
        require(self.boundary == "return" and self.cells == expected and self.calls[TALK] == 1
                and self.calls[CHECK] == self.calls[INDEX] == self.calls["_OBJECT_getType"], "scan extent")
        return [len(self.cells), self.results[CHECK], self.events]


def _expected(labels, distance, mode, case):
    cells = 49 if mode == "area" else 2
    events = [["slot", 0]]
    checks = []
    if mode == "area" or (distance == 1 and case != "look_away"):
        for j, n in enumerate(labels):
            events.extend([["object", n], ["check", n]])
            passed = j != 0 or case != "first_work0_one"
            checks.append(int(passed))
            if passed:
                events.append(["slot", n])
                if j or case != "first_slot_empty":
                    events.append(["boundary", n])
    return [cells, checks, events]


def _matrix(prior, probe=None):
    rooms = {r["site"][0]: r for r in prior["rooms"]}
    rows = []
    for order in prior["orders"]:
        room = rooms[order["floor"]]
        site, labels = room["site"], order["labels"]
        require(room["passed"][0] == room["passed"][1], "different approach lists")
        for distance, side, look in room["passed"][0]:
            dx, dy = overlap.timed.home.walk.DIRECTIONS[side]
            stand = [site[1]+dx*distance, site[2]+dy*distance, look]
            cases = {}
            for mode in MODES:
                cases[mode] = [_expected(labels, distance, mode, case) if probe is None else
                               probe.trial(site, labels, stand, mode, case) for case in CASES]
            rows.append(dict(site=site, labels=labels, stand=stand, distance=distance, scans=cases))
    return rows


def _check(rows, prior):
    require(digest(rows) == OBS and serialize(rows) == serialize(_matrix(prior)), "changed speech order")
    return rows


def report(root=None):
    prior = overlap.report(root)
    require(digest(prior) == PREVIOUS and
            digest([PREVIOUS, EXE_EXPECTED_SHA, CASES, [[k, v.hex()] for k, v in MODES.items()],
                    overlap.timed.home.walk.DIRECTIONS]) == INPUTS, "different room inputs")
    probe = None
    if root is not None:
        raw = checked(Path(root).resolve(), "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
        probe = _Dispatch(raw, symbols(raw))
    rows = _check(_matrix(prior, probe), prior)
    scans = [scan for row in rows for mode in MODES for scan in row["scans"][mode]]
    checks = [rc for _, results, _ in scans for rc in results]
    hits = [sum(k == "boundary" for k, _ in events) for _, _, events in scans]
    return dict(schema="stoneage.quest.request-gate-order.r1", inputs_sha256=INPUTS, observations_sha256=OBS,
                overlap_sha256=PREVIOUS, exe_sha256=EXE_EXPECTED_SHA, cases=CASES, labels=prior["labels"],
                speaker=0, slot=8, boundary_reply=0, stand_columns=["x", "y", "direction"],
                trial_columns=["cells", "check_results", "events"], rows=rows, selected=None,
                trials=len(scans), checks=len(checks), passed=sum(checks), boundaries=sum(hits),
                trials_by_boundary_count=[hits.count(n) for n in range(3)],
                limits=dict(live_order=False, callback_body=False, message_sent=False, service=False,
                            movement=False, character_created=False, live_slot_binding=False, persistence=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
