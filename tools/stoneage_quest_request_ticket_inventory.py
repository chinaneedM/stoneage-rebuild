"""Isolated item requests after the six starter records.

The two extra IDs are independent test inputs. No offer, service response,
payment, quest, gate, live inventory or save is supplied or inferred.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_birth_readback as codec
from tools import stoneage_quest_exchange_factory_probe as factory
from tools import stoneage_quest_request_two_inputs as task
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import RAM, STACK, digest
from tools.stoneage_quest_request_birth_inventory import ACTOR, EMPTY, GET, SET, _words, starter
from tools.stoneage_quest_request_relay import serialize

ADD = "_CHAR_addItemSpecificItemIndex"
PINS = {2427: "a7540afb17e213907d619270ccbc36dfd4e50f8f7ca9d6310149793aef7eb5a6",
        2422: "767015293a683310f47cd1581ed16a1c71382ab363d74ae9e280723b72424aa7"}
IDS = (*task.PRESENT, 2427, 2422)
CASES = ((3, "normal"), (4, "normal"), (3, "short_array"), (3, "full"))
OBS = "5387a5b8f5c044cce825191aa08079681bdd32e210b6211fceea5c3150247955"


class _Sender(codec._Codec):
    native_functions = codec._Codec.native_functions | {ADD, "__ITEM_CHECKINDEX"}

    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) != "_CHAR_sendItemData":
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, actor, ptr, count = struct.unpack("<4I", cpu.mem_read(sp, 16))
        require(ret in self.allowed and actor == ACTOR and count == 1 and sp < ptr <= STACK-4,
                "unexpected slot notification")
        self.notices.append(struct.unpack("<I", cpu.mem_read(ptr, 4))[0])
        cpu.reg_write(self.ax, 0)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def start(self, draft, capacity):
        require(len(draft) == 0x24a4 and draft[:4] == _words([1])
                and draft[0x4c0:0x510] == b"\xff"*80, "unexpected starter draft")
        self.capacity = capacity
        require(self.invoke(factory.LOADER, RAM+100) == 1 and self.hooks["_fgets"] == 18
                and self.hooks["_fclose"] == self.hooks["_fseek"] == 1
                and self.invoke(factory.ARRAY, self.capacity) == 1
                and self.next_alloc < starter.OBJ-len(draft), "eight-row initialization")
        self.cpu.mem_write(0x6c63f0, _words([starter.OBJ-len(draft)]))
        self.cpu.mem_write(0x5ab500, _words([ACTOR+1]))
        self.cpu.mem_write(0x61cf3c, _words([n or 0 for n in task.CONFIGURED]))
        self.write(starter.OBJ, draft)
        self.results = {n: [] for n in (starter.MAKE, factory.REGISTER, SET)}
        self.writes, self.staged, self.requests, self.notices = [], [], [], []
        self.roll, self.stop = 0, None
        self.invoke(starter.ADD, ACTOR)
        require(self.stop == "end" and self.results.pop(starter.MAKE) == [-1]*7 + list(range(2, 8))
                and self.writes == [[i, i-3] for i in range(5, 11)], "starter discrepancy")

    def grants(self, draft, mode):
        self.start(draft, 8 if mode == "short_array" else 24)
        extra = []
        for item in (2427, 2422):
            if mode == "full" and item == 2422:
                self.write(starter.BAG+4*12, _words([0]*8))  # occupancy only
            previous = bytes(self.cpu.mem_read(starter.BAG, 80))
            handle = self.invoke(factory.FACTORY, item)
            slot = None if handle == EMPTY else self.invoke(ADD, ACTOR, handle)
            extra.append([item, codec._signed(handle), slot])
            if slot in (None, 20):
                require(previous == bytes(self.cpu.mem_read(starter.BAG, 80)), "failed grant changed bag")
        self.roll = None
        require(not self.pending and self.staged == [[i, 1, 0] for i in IDS]
                and self.results[SET] == [-1]*len(self.writes)
                and self.results[factory.REGISTER] == [*range(2, 8), *[r[1] for r in extra]]
                and self.hooks["_rand"] == 8*66, "registration history")
        bag = []
        for slot in range(20):
            h = self.invoke(GET, 0, 0, ACTOR, slot)
            if mode == "full" and slot >= 12:
                require(h == 0, "occupancy changed")
            elif h != EMPTY:
                require(0 < h < self.capacity, "invalid bag handle")
                bag.append([slot, h, self.invoke(factory.READBACK, 0, 0, h, 0)])
        require([r[:2] for r in bag] == self.writes and self.notices == [r[0] for r in bag[6:]],
                "slot disagreement")
        return dict(extra=extra, bag=bag, reads=[])

    def roundtrip(self, raw, functions, rows, draft, record):
        self.prepare(starter.OBJ)
        require(self.invoke(codec.ENC, self.address) == codec.OUT and self.counts[codec.PACK] == 8
                and self.counts["_fopen"] == 1, "unexpected writer")
        lines = self.string(codec.OUT).splitlines(keepends=True)
        require(len(lines) == 148 and [r.partition(b"=")[0] for r in lines[-8:]] ==
                [b"item%d" % i for i in range(5, 13)], "item keys")
        before = self.items_at_slots()
        for mode in ("original", "no_last_item"):
            receiver = codec._Codec(raw, functions, rows)
            data, bag = receiver.decode(lines, mode)
            require(data[:0x1fc] == draft[:0x1fc] and len(bag) == receiver.counts[codec.UNPACK]
                    == receiver.counts[factory.REGISTER], "actor or read count")
            items = []
            for slot, (_, values) in bag.items():
                require(slot in before, "unrequested item")
                diff = [[i, a, b] for i, (a, b) in enumerate(zip(before[slot][1], values, strict=True)) if a != b]
                require(diff == [[59, 1, 0]], "unexpected integer difference")
                items.append([slot, values[0]])
            record["reads"].append([mode, items])


def _sources(root):
    raw, functions, rows, drafts = codec.inv._sources(root)
    table = task.parse_items(task.checked(root, "data/itemset.txt", task.EXPECTED["data/itemset.txt"]))[0]
    for n, pin in PINS.items():
        _, _, line, cells = table[n]
        require(factory.digest(line) == pin and not any(cells[6:16]), "extra row or callback")
        rows[n] = line
    return raw, functions, rows, drafts


def _measure(root):
    raw, functions, rows, drafts = _sources(root)
    observations = []
    for birth, mode in CASES:
        sender = _Sender(raw, functions, rows)
        record = sender.grants(drafts[birth], mode)
        if mode == "normal":
            sender.roundtrip(raw, functions, rows, drafts[birth], record)
        observations.append(dict(birth=birth, mode=mode, **record))
    return observations


def _expected():
    ids = [[s, n] for s, n in enumerate(IDS, 5)]
    result = []
    for birth, mode in CASES:
        normal = mode == "normal"
        short = mode == "short_array"
        handles = [*range(2, 8), 1 if short else 8] + ([9] if normal else [])
        extra = [[2427, handles[6], 11], [2422, -1 if short else 9, None if short else 12 if normal else 20]]
        bag = [[i+5, h, IDS[i]] for i, h in enumerate(handles)]
        reads = [["original", ids], ["no_last_item", ids[:-1]]] if normal else []
        result.append(dict(birth=birth, mode=mode, extra=extra, bag=bag, reads=reads))
    return result


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "different ticket evidence")
    return rows


def report(root=None):
    prior = codec.inv.report()
    rows = _expected() if root is None else _measure(Path(root).resolve())
    return dict(schema="stoneage.quest.request-ticket-inventory.r1", starter_sha256=prior["observations_sha256"],
                source_sha256=prior["source_sha256"], table_sha256=prior["table_sha256"], extra_rows=PINS,
                observations_sha256=OBS, extra=["item", "registration", "slot_return"],
                bag=["slot", "handle", "id"], reader_return=1, item_change=[59, 1, 0], rows=_check(rows),
                limits=dict(shop=False, payment=False, reward=False, service=False, exact_item_identity=False,
                            item_callbacks=False, unique_code=False, native_save=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
