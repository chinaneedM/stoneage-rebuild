"""Which integer does the supplied PC carrier put in a new actor's SP field?

Only evaluate the numeric draft up to the array insertion boundary. No
connection, pet, item grant, account, save or server process is started.
Configuration numbers are supplied from the matched setup, not a live loader.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_hometown as home
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, check_setup
from tools.stoneage_quest_exchange_probe import (
    EXE_EXPECTED_SHA, RAM, STACK, END, Probe, digest, symbols,
)
from tools.stoneage_quest_request_relay import serialize

CREATE = "_CHAR_createNewChar"
DEFAULT = "_CHAR_getDefaultChar"
ELDER = "_CHAR_getInitElderPosition"
ARRAY = "_CHAR_initCharOneArray"
GOLD = "_getNewplayergivegold"
GET = "_CHAR_getInt"
FIELDS = (4, 5, 6, 8, 9, 17, 30, 59)
SETTINGS = {"WALKINTERVAL": 2500, "TRANS": 0, "LV": 1, "GOLD": 10000000, "RIDEPETLEVEL": 200, "GIVEVIPPOINT": 0}
ACTOR = RAM + 4096
LIMIT = 1000000
# Short, carrier-specific observations. No assumptions about retail editions.
OBS = "7740483b6fbb71761597db684f5c92e8e9c46a928220a76b17cdb482deba868c"


def _values(raw, keys):
    values = {}
    for line in raw.splitlines():
        key, sep, value = line.partition(b"#")[0].partition(b"=")
        key = key.strip().upper()
        if sep and key in keys:
            require(key not in values and (value.strip().isdigit() or not value.strip()),
                    "duplicate or nonnumeric setting")
            values[key] = int(value.strip()) if value.strip() else None
    require(set(values) == set(keys), "missing setting")
    return values


def _words(values):
    return struct.pack("<" + "I"*len(values), *values)


class _Birth(Probe):
    native_functions = frozenset((CREATE, DEFAULT, ELDER, GET, GOLD, "_CHAR_checkPlayerImageNumber",
        "_CHAR_checkFaceImageNumber", "_getWalksendinterval", "_getRidePetLevel",
        "_CHAR_getNewImagenumberFromEquip", "_getNewplayertrans", "_getNewplayerlv",
        "_getNewplayergivevip", "_strcpysafe", "_NPC_SavePointCheck"))

    def read(self, ptr, n=1):
        return struct.unpack("<" + "I"*n, self.cpu.mem_read(ptr, n*4))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        sp = cpu.reg_read(self.sp)
        require(RAM + 0x4000 < sp <= STACK, "unexpected frame")
        if pc in self.allowed:
            if name in self.native_functions:
                self.calls.append(name)
                if name == ELDER:
                    _, char, home_id = self.read(sp, 3)
                    self.seed = self.read(char + 4 + 30*4)[0]
                    self.input_id = home_id
            return
        ret, a, b, c = self.read(sp, 4)
        require(ret in self.allowed, "unreviewed draft call")
        value = 0
        if name == ARRAY:
            require(RAM + 0x4000 < a and a + 0x24A4 <= STACK, "draft extent")
            self.draft = bytes(cpu.mem_read(a, 0x24A4))
            cpu.emu_stop()
            return
        if name == "___chkstk":
            length = cpu.reg_read(self.ax)
            require(length == 0x2E4C, "frame size")
            sp -= length
        elif name == "_memset":
            require(b == 0 and c in (0x24A4, 0x80, 0x48), "unexpected fill")
            self.write(a, bytes(c))
            value = a
        elif name == "_strcpy":
            require(not self.string(b), "only empty draft strings")
            self.write(a, bytes(1))
            value = a
        elif name == "_strlen":
            value = len(self.string(a))
        elif name == "_MAP_checkCoordinates":
            self.positions.append((a, b, c))
            value = int(self.valid and (a, b, c) in home.STARTS)
        else:
            raise ValueError("unreviewed draft dependency " + str(name))
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def call(self, name, *args, valid=True):
        self.calls, self.positions, self.draft = [], [], None
        self.valid = valid
        self.cpu.context_restore(self.saved)
        self.cpu.mem_write(STACK, _words((END, *args)))
        self.cpu.reg_write(self.sp, STACK)
        self.cpu.emu_start(self.entry[name], END, count=25000)
        require(self.cpu.reg_read(self.ip) == END or self.draft is not None, "incomplete probe")
        return self.cpu.reg_read(self.ax)

    def measure(self, i, image, face):
        self.call(CREATE, 0, 1, RAM, image, face, 5, 5, 5, 5, 5, 5, 0, 0, i, RAM)
        require(self.draft is not None and self.positions == [home.STARTS[i]] * 2
                and self.calls.count(DEFAULT) == self.calls.count(ELDER) == self.calls.count(GOLD) == 1
                and self.calls.index(DEFAULT) < self.calls.index(ELDER) < self.calls.index(GOLD)
                and self.input_id == i and self.seed == 0, "wrong draft history")
        self.write(ACTOR, self.draft)
        # Bind the isolated getter to just this private, in-memory draft.
        self.cpu.mem_write(0x6c63f0, _words((ACTOR,)))
        values = [self.call(GET, 0, n) for n in FIELDS]
        require(values == [self.read(ACTOR + 4 + n*4)[0] for n in FIELDS], "getter mismatch")
        bits = [self.call("_NPC_SavePointCheck", 0, 0, n, 0) for n in range(4)]
        return [*values, bits]


def _settings(probe, setup):
    check_setup(setup)
    expected = {k.encode(): v for k, v in SETTINGS.items()}
    settings = _values(setup, expected)
    require(settings == expected, "different setup values")
    bound = set()
    gold_address = None
    # Each 48-byte config descriptor has a 40-byte key, destination and type.
    for ptr in (0x55cad8, *range(0x55ce38, 0x55ce38 + 26*48, 48)):
        key = probe.string(ptr - 40).upper()
        if key in settings:
            dest, kind = probe.read(ptr, 2)
            require(key not in bound and kind == 2 and (dest == 0x61ce9c or 0x61cf20 <= dest <= 0x61cf84), "setting identity")
            bound.add(key)
            if key == b"GOLD":
                gold_address = dest
            probe.cpu.mem_write(dest, _words((settings[key],)))
    require(bound == settings.keys(), "unbound setup")
    # Do not confuse this creation getter with the live wallet ceiling.
    for raw in (0, 99, LIMIT-1, LIMIT, LIMIT+1, SETTINGS["GOLD"]):
        probe.cpu.mem_write(gold_address, _words((raw,)))
        require(probe.call(GOLD) == min(raw, LIMIT), "unexpected creation balance")
    require(probe.string(0x59e005) == b"SP", "different predicate")
    # Name / slot correspondence in both directions of the integer codec.
    keys = [probe.string(k) for k in probe.read(0x569900, 126)]
    require(keys.count(b"hl") == 1 and keys[30] == b"hl" and keys[59] == b"lte", "field names")


def _measure(root, observe=None):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    fn = symbols(raw)
    probe = _Birth(raw, fn)
    _settings(probe, checked(root, "setup.cf", EXPECTED["setup.cf"]))
    images = probe.read(0x5709a0, 48)
    defaults = [probe.read(0x570a60 + 16*i, 4) for i in range(53)]
    require(images == tuple(r[0] for r in defaults[:48]) and len(set(images)) == 48
            and len({r[1] for r in defaults}) == 1 and probe.read(defaults[0][1] + 124) == (0,),
            "default template source")
    # Input faces are representatives, not a complete appearance inventory.
    rows = []
    for j, image in enumerate(images):
        row = []
        for i in range(4):
            row.append(probe.measure(i, image, 30000 + 100*(j//4) + 25*(j%4)))
            if observe is not None and j == 0:
                observe(i, bytes(probe.cpu.mem_read(ACTOR, 0x24a4)))
        rows.append(row)
    require(all(row == rows[0] for row in rows), "image-dependent initialization")
    # Reject out-of-range origins, including slot 4 despite a fifth table entry.
    for origin in (4, 0xffffffff):
        probe.write(ACTOR, bytes(0x24a4))
        require(probe.call(ELDER, ACTOR, origin) == 0 and not probe.positions
                and not any(probe.read(ACTOR, 61)), "accepted foreign hometown")
    for i in range(4):
        probe.write(ACTOR, bytes(0x24a4))
        probe.write(ACTOR + 124, _words((16,)))
        require(probe.call(ELDER, ACTOR, i, valid=False) == 0 and probe.positions == [home.STARTS[i]]
                and probe.read(ACTOR + 124) == (16 | 1 << i,), "failed coordinate control")
    return rows[0]


def _check(rows):
    expected = [[*position, 1, LIMIT, 60, 1 << i, i, [int(i == j) for j in range(4)]]
                for i, position in enumerate(home.STARTS)]
    require(len(rows) == 4 and serialize(rows) == serialize(expected) and digest(rows) == OBS,
            "changed hometown, flag or actor data")
    return [dict(birth=i+1, start=row[:3], level=row[3], gold=row[4], field17=row[5],
                 field30=row[6], elder=row[7], bits=row[8]) for i, row in enumerate(rows)]


def report(root=None):
    rows = _measure(Path(root).resolve()) if root is not None else [
        [1006,15,22,1,1000000,60,1,0,[1,0,0,0]], [2006,20,16,1,1000000,60,2,1,[0,1,0,0]],
        [3006,21,16,1,1000000,60,4,2,[0,0,1,0]], [4006,14,20,1,1000000,60,8,3,[0,0,0,1]]]
    require(digest(SETTINGS) == "65082d21d110505fb0ccc5df1cf26d2afd8e30af07f72dc51a7470e03c36bf60", "changed config projection")
    return dict(schema="stoneage.quest.request-two-birth.r1", carrier_sha256=EXE_EXPECTED_SHA,
                setup_sha256=EXPECTED["setup.cf"][1], setup=SETTINGS.copy(), observations_sha256=OBS,
                inputs=48*4, drafts=_check(rows), rejected_origins=2, failed_coordinate_controls=4,
                limits=dict(config_loader=False, character_array_insert=False, item_grant=False,
                            live_save=False, player_write=False, real_login=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
