"""Inspect isolated starter registration and bag readback on four creation drafts.

Only the six matched rows reach the in-memory reader. Character array placement,
clock, unique-code side effects, client notifications and I/O are fixtures.
No item callbacks, live session, process entry, save, pet or battle.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_exchange_factory_probe as factory
from tools import stoneage_quest_request_two_inputs as q
from tools import stoneage_quest_request_two_starter as starter
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import Probe, RAM, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

SET, GET = "__CHAR_setItemIndex", "__CHAR_getItemIndex"
WORK = "_ITEM_getWorkInt"
CODE, NOTICE = "_ITEM_setItemUniCode", "_CHAR_sendItemDataOne"
ACTOR, EMPTY = 1, 0xffffffff
CASES = [(i, roll, 7, None) for i in range(1, 5) for roll in factory.ROLLS] + [
    (1, 0, 4, None), (1, 0, 6, None), (1, 0, 24, None),
    (1, 0, 7, []), (1, 0, 7, [5, 12, 19]),
]
OBS = "bc54c575069aa608aa288349e973a2c7c267e6bbf528a010394b1fb994540613"


class _Inventory(factory.ItemProbe):
    native_functions = factory.ItemProbe.native_functions | {
        starter.ADD, starter.LOOKUP, starter.FIND, SET, GET, WORK, "_ITEM_setWorkInt",
        "__CHAR_CHECKINDEX", "_CHAR_getCharPointer", "_ITEM_getChar",
    }

    def visit(self, cpu, pc, size, data):
        if self.roll is None:
            return super().visit(cpu, pc, size, data)
        if pc in self.pending:
            name = self.pending.pop(pc)
            value = cpu.reg_read(self.ax)
            self.results[name].append(-1 if value == EMPTY else value)
        name = self.names.get(pc)
        if pc in self.allowed and name is None:
            return
        sp = cpu.reg_read(self.sp)
        require(RAM + 0x33000 < sp <= STACK, "starter frame")
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        if name in self.results:
            require(ret in self.allowed and ret not in self.pending, "unbalanced starter call")
            self.pending[ret] = name
            if name == starter.MAKE:
                self.requests.append(a)
            elif name == factory.REGISTER:
                self.before = None
                super().visit(cpu, pc, size, data)
                self.staged.append(self.before)
                return
            elif name == SET:
                require(c == ACTOR and 5 <= d < 20 and 0 < e < self.capacity, "invalid grant")
                self.writes.append([d, e])
        if name == "_strstr":
            return Probe.visit(self, cpu, pc, size, data)
        if name not in (CODE, NOTICE, "_time", "_fwrite", "_CHAR_talkToCli"):
            return super().visit(cpu, pc, size, data)
        require(ret in self.allowed, "unexpected side effect")
        self.hooks[name] += 1
        result = 0
        if name == CODE:
            require(a == self.writes[-1][1], "unexpected code target")
        elif name == NOTICE:
            require([a, b] == [ACTOR, self.writes[-1][0]], "unexpected notification")
        elif name == "_time":
            require(sp < a <= STACK - 4, "unexpected clock destination")
            result = 1
            self.write(a, _words([result]))
        else:
            require(self.stop is None, "duplicate stop")
            self.stop = "end" if name == "_fwrite" else "no_space"
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def observe(self, draft, case):
        origin, roll, capacity, free = case
        require(case in CASES and len(draft) == 0x24a4 and draft[:4] == _words([1])
                and draft[124:128] == _words([1 << (origin-1)])
                and draft[0x4c0:0x510] == b"\xff"*80, "unexpected initial draft")
        require(self.invoke(factory.LOADER, RAM+100) == 1 and self.hooks["_fseek"] == 1
                and self.hooks["_fgets"] == 14 and self.hooks["_fclose"] == 1, "row passes")
        require(self.invoke(factory.ARRAY, capacity) == 1, "array initialization")
        table = [[self.invoke(factory.TABLE, n, f) for f in factory.FIELDS] for n in q.PRESENT]
        # Index 0 stays inactive. The isolated array is disjoint from item memory and stack.
        base = starter.OBJ - len(draft)
        require(self.next_alloc < base and starter.OBJ + len(draft) < RAM + 0x33000, "actor bounds")
        self.cpu.mem_write(0x6c63f0, _words([base]))
        self.cpu.mem_write(0x5ab500, _words([ACTOR+1]))
        self.cpu.mem_write(0x61cf3c, _words([n or 0 for n in q.CONFIGURED]))
        self.write(starter.OBJ, draft)
        # Zero is an occupancy sentinel in two negative controls, never an item to read.
        blocked = set() if free is None else set(range(5, 20)) - set(free)
        for slot in blocked:
            self.write(starter.BAG + 4*slot, _words([0]))
        self.results = {n: [] for n in (starter.MAKE, factory.REGISTER, SET, starter.FIND, starter.LOOKUP)}
        self.writes, self.staged, self.requests = [], [], []
        self.capacity, self.roll, self.stop = capacity, roll, None
        self.invoke(starter.ADD, ACTOR)
        self.roll = None
        require(not self.pending and self.stop and all(self.hooks[n] == len(self.writes)
                for n in (CODE, NOTICE, "_time")), "grant boundary")
        bag = []
        for slot in range(20):
            handle = self.invoke(GET, 0, 0, ACTOR, slot)
            if slot in blocked:
                require(handle == 0, "occupied slot replaced")
            elif handle != EMPTY:
                require(0 < handle < capacity, "unknown item")
                fields = [self.invoke(factory.READBACK, 0, 0, handle, f) for f in factory.FIELDS]
                require([self.invoke(WORK, handle, f) for f in (0, 1)] == [EMPTY, ACTOR], "work owner")
                bag.append([slot, handle, *fields])
        after = bytes(self.cpu.mem_read(starter.OBJ, len(draft)))
        require(draft[:0x4c0] == after[:0x4c0] and draft[0x510:] == after[0x510:]
                and self.writes == [r[:2] for r in bag], "draft or slot discrepancy")
        return dict(case=case, table=table, requests=self.requests, staged=self.staged,
                    created=self.results[starter.MAKE], registered=self.results[factory.REGISTER],
                    previous=self.results[SET], empty=self.results[starter.FIND],
                    lookup=self.results[starter.LOOKUP], draws=self.hooks["_rand"], bag=bag, stop=self.stop)


def _sources(root):
    require(q._stock(root) == q.DEFINED, "different template evidence")
    raw = q.checked(root, "gmsv.exe", (1897867, factory.EXE_EXPECTED_SHA))
    lines = q.checked(root, "data/itemset.txt", q.EXPECTED["data/itemset.txt"]).splitlines()
    rows = {n: lines[line-1] for n, line, _ in q.DEFINED}
    require(all(factory.digest(rows[n]) == pin and not any(rows[n].split(b",")[6:16])
                for n, _, pin in q.DEFINED), "template row or callback")
    drafts = {}

    def capture(i, data):
        drafts[i+1] = data

    q.birth._check(q.birth._measure(root, capture))
    return raw, symbols(raw), rows, drafts


def _measure(root):
    raw, functions, rows, drafts = _sources(root)
    return [_Inventory(raw, functions, rows).observe(drafts[case[0]], case) for case in CASES]


def _expected(case):
    _, _, capacity, free = case
    table = [[n, 1, 0] for n in q.PRESENT]
    # Only pinned fixtures. No statement about a general allocation algorithm.
    handles = {4: [2, 3, 1, -1, -1, -1], 6: [2, 3, 4, 5, 1, -1],
               7: [2, 3, 4, 5, 6, 1], 24: [2, 3, 4, 5, 6, 7]}[capacity]
    if free is None:
        slots = list(range(5, 5+sum(h > 0 for h in handles)))
        stop, lookup_tail = "end", [-1, -1]
        empty = [5]*7 + slots + [5+len(slots)]*(8-len(slots))
    else:
        handles, slots = handles[:len(free)], free
        stop, lookup_tail = "no_space", []
        empty = ([free[0]]*7 if free else []) + free + [-1]
    missing = 7 if handles else 0
    req = list(q.CONFIGURED[:missing + len(handles)])
    return dict(case=case, table=table, requests=req, staged=table[:len(handles)],
                created=[-1]*missing + handles, registered=handles, previous=[-1]*len(slots),
                empty=empty, lookup=[n for n in req for _ in range(2)] + lookup_tail,
                draws=66*len(handles), bag=[[s, h, *r] for s, h, r in zip(slots, handles, table)], stop=stop)


def _check(rows):
    expected = [_expected(case) for case in CASES]
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "inventory chronology changed")
    require([[r[0], r[2]] for r in rows[0]["bag"]] == starter.report()["all_six_slots"],
            "different prior inventory projection")
    return rows


def report(root=None):
    prior = q.report()
    rows = _measure(Path(root).resolve()) if root is not None else [_expected(case) for case in CASES]
    return dict(schema="stoneage.quest.request-birth-inventory.r1", source_sha256=factory.EXE_EXPECTED_SHA,
                draft_sha256=q.birth.OBS, settings_sha256=prior["settings_sha256"], loop_sha256=starter.LOOP,
                table_sha256=prior["table_sha256"], observations_sha256=OBS, templates=list(q.PRESENT),
                case=["birth", "fixed_random", "array_size", "free_slots_control"],
                bag=["slot", "handle", "field0", "field8", "field9"], owner_fields=[-1, ACTOR],
                rows=_check(rows), limits=dict(full_table=False, live_array=False, item_callbacks=False,
                    unique_code=False, actual_clock=False, client_send=False, login=False, pet=False,
                    native_save=False, player_write=False, battle=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
