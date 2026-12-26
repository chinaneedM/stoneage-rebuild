"""Observe the first and periodic 3014/4014 generation passes in isolation.

Keep the discovery reader's twelve records in place. Clock, record occupancy,
tile response and failed draft requests are explicit inputs. A counter is
not an object on the map. No host directory, actual NPC or service is used.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_discovery as discovery
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize

room = discovery.overlap
DEC, INIT = "_NPC_createDecreaseEnemynum", "_NPC_createInitTime"
LAST, LIMIT = 0x5d62b8, 0x579960
ROWS, SECOND = 12, 1000000
INDICES = tuple(range(ROWS))
SIGNATURES = {
    "_mainloop": "43672a33a965d44ecc0717a17cf27ab25acd604695d8816a4bedba8d516d6be3",
    room.LOOP: "7690a7d9d09110365a87a985d2d7db8f5254506575b42cccc98b3693e4ff26ab",
    room.GATE: "ca10a297489c163527d9be52924f5573892bd2865a9e02e286562d73aa6aec2f",
    room.INC: "48b49a7a1cb6f07e628b66299db22cfdb844bb6529a2cd58d083628bcd9b506a",
    DEC: "2c7a05a95991af710f3ccc3a2818a8c6a3a81602891e4a7b1f74b753194e069e",
    INIT: "531a8b1204bf91ad18f3b157420100c523c114171cde01299d7901cc3d9345ad",
}
TIMES = (999999, SECOND, SECOND+1, 2*SECOND-1, *range(2*SECOND, 14*SECOND, SECOND))
CASES = ("both_free", "first_at_cap", "second_at_cap")
INPUT = "56a519687fadea78b66ee44b00f66e5e1c74fcb294e19f54e8edee5cc02c766e"
OBS = "89ea9f45834e6f54b3d419d77c1ea80a3981b10387302daf0e898bbda8eafc09"


def _verify(functions):
    code = {f["symbol"]: f["instructions"] for f in functions if f["symbol"] in SIGNATURES}
    require({n: digest(v) for n, v in code.items()} == SIGNATURES, "changed room scheduler")
    main, loop = code["_mainloop"], code[room.LOOP]
    require([i for i, (_, t) in enumerate(main) if t.endswith("<"+room.LOOP+">")] == [18, 157]
            and all(main[i][1].startswith("mov") and main[i][1].endswith("[esp],0x"+str(v))
                    for i, v in ((17, 1), (156, 0)))
            and main[280][1].split()[:2] == ["jmp", format(main[103][0], "x")], "first or repeating call")
    require(loop[20][1].endswith(hex(SECOND-1)) and loop[60][1].endswith(hex(LIMIT))
            and all(loop[i][1].split()[:2] == [op, format(loop[j][0], "x")] for i, op, j in (
                (11, "jne", 26), (21, "jbe", 66), (50, "je", 72), (58, "jne", 62),
                (61, "jge", 66), (65, "jl", 32), (263, "je", 51)))
            and all(loop[i][1].endswith("<"+fn+">") for i, fn in (
                (48, room.GATE), (75, INIT), (246, room.WALK), (261, "_CHAR_getDefaultChar"),
                (579, "__initObjectOne"), (627, room.INC))), "different scheduler branch")


def _schedule(indices, case):
    """Hold all unrelated rows at their per-record capacity, then vary the two."""
    a, b = indices
    require(type(a) is type(b) is int and 0 <= a < b < ROWS and case in CASES, "invalid room case")
    free = {"both_free": (a, b), "first_at_cap": (b,), "second_at_cap": (a,)}[case]
    return ((1, 0, free, True), (0, SECOND, free, case != "both_free"),
            (0, 2*SECOND, (a, b), True), (0, 3*SECOND, (), True),
            (0, 4*SECOND-1, (a, b), True), (0, 4*SECOND, (a, b), True),
            (0, 8*SECOND, (a, b), True))


def _orders(trial):
    results = []
    for index, order in enumerate(discovery._expected()["orders"]):
        rooms = order["room_indices"]
        early, periodic = trial(index, [(1, 1, INDICES, True)] + [(0, t, INDICES, True) for t in TIMES])
        pairs = []
        for floor, a, b in rooms:
            for case in CASES:
                first, later = trial(index, _schedule((a, b), case))
                pairs.append(dict(floor=floor, indices=[a, b], case=case, phases=[first, *later]))
        results.append(dict(labels=order["accepted_sources"], rooms=rooms, startup=early, periodic=periodic,
                            pairs=pairs))
    return results


def _reference(index, schedule):
    cursor, last, rows = 0, 0, []
    for first, timestamp, free, walkable in schedule:
        before, checked_rows, refreshed = cursor, [], []
        if first or timestamp-last >= SECOND:
            if not first:
                last = timestamp
            for _ in INDICES:
                i = cursor % ROWS
                cursor = i+1
                checked_rows.append(i)
                if timestamp > 0 and i in free:
                    refreshed.append(i)
                    if not first:
                        break
        rows.append([first, timestamp, list(free), walkable, before, cursor, checked_rows, refreshed,
                     refreshed if walkable else [], last])
    return rows[0], rows[1:]


class _Pass(discovery._Discovery):
    native_functions = discovery._Discovery.native_functions | {room.GATE, INIT, room.INC, DEC, room.LOOP, room.WALK}

    def _time(self, address):
        return self.get(address)*SECOND + self.get(address+4)

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if self.calls[room.LOOP] and name in (room.GATE, INIT, "_MAP_getTileAndObjData", "_CHAR_getDefaultChar"):
            i = self.get(room.CURSOR)
            require(i in INDICES, "outside CREATE list")
            sp = cpu.reg_read(self.sp)
            if name in (room.GATE, INIT):
                require(self.get(sp+4) == i, "unexpected generation record")
                (self.checked_rows if name == room.GATE else self.refreshed).append(i)
            elif name == "_MAP_getTileAndObjData":
                self.site = struct.unpack("<3I", cpu.mem_read(sp+4, 12))
                require(self.site == self.sites[i] and self.refreshed[-1] == i, "unbound tile")
                self.tiles.append(i)
            else:
                require(self.passable and self.tiles[-1] == i, "draft before tile")
        return super().visit(cpu, pc, size, user)

    def phase(self, first, timestamp, free, walkable):
        self.draw, self.passable = 0, walkable
        self.checked_rows, self.refreshed, self.tiles, self.attempts = [], [], [], []
        before = self.get(room.CURSOR)
        for i, address in enumerate(self.records):
            count = self.get(address+0x8c)
            require(count in (0, 1), "invalid record count")
            if count != int(i not in free):
                self.call(room.INC if not count else DEC, i)
        active = [i for i in INDICES if not self.get(self.records[i]+0x8c)]
        require(active == list(free), "wrong free records")
        self.put(room.CLOCK, timestamp//SECOND)
        self.put(room.CLOCK+4, timestamp % SECOND)
        self.call(room.LOOP, first)
        for i, address in enumerate(self.records):
            if i in self.refreshed:
                self.stamps[i] = timestamp
            require(self._time(address+0x90) == self.stamps[i] and self.get(address+0x8c) == int(i not in free),
                    "time or capacity drift")
        require(self.refreshed == self.tiles and self.attempts == (self.tiles if walkable else [])
                and self.get(room.COUNT) == ROWS and self.get(LIMIT) == 1, "unexpected creation request")
        return [first, timestamp, active, walkable, before, self.get(room.CURSOR), self.checked_rows,
                self.refreshed, self.attempts, self._time(LAST)]

    def examine(self, index, files, rows, pairs, schedule):
        keys = room.FILES_IN[::-1] if index else room.FILES_IN
        loaded = self.trial(files, rows, pairs, keys)
        require(loaded == discovery._expected()["orders"][index] and self.get(room.CURSOR) == self._time(LAST) == 0
                and self.get(LIMIT) == 1, "different reader or initial scheduler")
        self.records = [room.RECORDS+i*room.STRIDE for i in INDICES]
        self.sites, self.stamps = [], [0]*ROWS
        for ptr in self.records:
            values = struct.unpack("<14I", self.cpu.mem_read(ptr, 56))
            require(values[1:3]*4 == values[1:9] and values[11:14] == (0, 1, 1)
                    and not any(self.cpu.mem_read(ptr+0x8c, 16)), "different record bounds")
            self.sites.append(values[:3])
        for floor, a, b in loaded["room_indices"]:
            require(self.sites[a] == self.sites[b] == (floor, *room.crossing.ROOMS[floor]), "changed room")
        phases = [self.phase(*settings) for settings in schedule]
        return phases[0], phases[1:]


def _measure(root):
    rows, _, pairs, pins, pin = discovery._inputs()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    _verify(functions)
    template = checked(root, "data/npc/"+room.TEMPLATE, pins[room.TEMPLATE]).splitlines(True)
    block = b"".join(template[110:118])
    require(sha256(block).hexdigest() == pin, "different room template")
    files = {room.TEMPLATE: template[0]+block}
    for name, key in zip(room.FILES_IN, (discovery.FIRST, discovery.SECOND), strict=True):
        files[key.decode("ascii")] = checked(root, "data/npc/"+name, pins[name])

    def trial(index, schedule):
        probe = _Pass(raw, functions, bool(index), discovery.LIMITS[0])
        return probe.examine(index, files, rows, pairs, schedule)

    return _orders(trial)


def report(root=None):
    prior = discovery.report()
    require(prior["observations_sha256"] == discovery.OBS and prior["orders"] == discovery._expected()["orders"]
            and not any(prior["limits"].values()), "discovery mismatch")
    identity = digest([EXE_EXPECTED_SHA, discovery.INPUTS, discovery.OBS, SIGNATURES, ROWS, SECOND, CASES, TIMES])
    require(identity == INPUT, "unverified scheduler inputs")
    expected = _orders(_reference)
    orders = expected if root is None else _measure(Path(root).resolve())
    require(digest(orders) == OBS and serialize(orders) == serialize(expected), "changed scheduler observation")
    return dict(schema="stoneage.quest.request-room-creation.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                discovery_sha256=discovery.OBS, record_count=ROWS, initial_batch=1, interval_us=SECOND,
                labels=prior["source_labels"], row_index_base=0, selected=None, orders=orders,
                phase_columns=["first", "now_us", "below_cap", "tile_allowed", "cursor_before", "cursor_after",
                               "gate_checks", "time_updates", "failed_draft_requests", "last_periodic_us"],
                limits=dict(real_enumeration=False, world_order=False, live_clock=False, fixed_batch_proven=False,
                            character_created=False, object_appended=False, actual_listener=False,
                            service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
