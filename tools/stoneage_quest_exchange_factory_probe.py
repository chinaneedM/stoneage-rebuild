"""Private PC item initialization checks. Only numeric observations leave the probe.

The table reader sees a memory stream of eleven verified lines or one marked
control. A fresh isolated array receives the records. No player, file, network,
item function, or gameplay process is available to the emulated code.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct

from tools.stoneage_quest_exchange_audit import REC, ROOT, git_blob, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, digest
from tools.stoneage_quest_exchange_probe import END, EXE_EXPECTED_SHA, Probe, RAM, STACK, symbols

LOADER = "_ITEM_readItemConfFile"
TABLE = "_ITEMTBL_getInt"
ARRAY = "_ITEM_initExistItemsArray"
FACTORY = "_ITEM_makeItemAndRegist"
REGISTER = "__ITEM_initExistItemsOne"
READBACK = "__ITEM_getInt"
FIELDS = (0, 8, 9)
ROLLS = (0, 32767)
PAIRS = ((None, None), (0, None), (7, None), (None, 1), (7, 1))
PRIOR = "a6ff4eac7a46b3353953d50b690956581073e43a"


def selected():
    source = (ROOT / REC / "STONEAGE-QUEST-EXCHANGE-BOUNDARIES-20261225.json").read_bytes()
    require(git_blob(source) == PRIOR, "previous evidence changed")
    inputs = json.loads(source)["inputs"]
    ids = set().union(*inputs["focus_item_ids"].values())
    rows = {r["id"]: r for r in inputs["table"]["items"] if r["id"] in ids}
    require(len(rows) == len(ids) == 11 and 2446 in rows, "item scope")
    return rows


def control(row, pair):
    cells = row.split(b",")
    require(pair in PAIRS and len(cells) >= 26 and cells[16] == b"2446"
            and cells[24:26] == [b"", b""], "unexpected control source")
    cells[24:26] = [b"" if v is None else str(v).encode("ascii") for v in pair]
    return b",".join(cells)


class ItemProbe(Probe):
    native_functions = frozenset({
        LOADER, TABLE, ARRAY, FACTORY, REGISTER, READBACK, "_getStringFromIndexWithDelim_body",
        "_strcpysafe", "_ITEM_getRandomValue", "_ITEM_isstring1or0", "_ITEM_checkString",
        "_isstring1or0", "_dchop", "_replaceString",
    })

    def __init__(self, raw, functions, rows):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        super().__init__(raw, functions)
        # Only the two data pages containing these routines' global stores
        # are mutable. Neither page can execute instructions.
        store = re.compile(r"(?:mov|inc)\s+(?:DWORD PTR )?ds:(0x[0-9a-f]+)")
        pages = {int(m[1], 16) & ~4095 for f in functions if f["symbol"] in (LOADER, ARRAY, REGISTER)
                 for _, ins in f["instructions"] if (m := store.match(ins))}
        require(len(pages) == 2 and not any((pc & ~4095) in pages for pc in self.allowed),
                "unexpected mutable pages")
        for page in pages:
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        self.pending, self.results, self.hooks, self.calls = {}, {}, Counter(), Counter()
        self.lines, self.pos, self.next_alloc = list(rows.values()), 0, RAM + 2048
        self.write(RAM + 100, b"items\0")
        self.roll, self.before = None, None

    def visit(self, cpu, pc, size, data):
        if pc == self.entry[REGISTER]:
            buf, = struct.unpack("<I", cpu.mem_read(cpu.reg_read(self.sp) + 12, 4))
            require(self.before is None and RAM <= buf <= STACK - 40, "registration boundary")
            self.before = [struct.unpack("<i", cpu.mem_read(buf + 4*i, 4))[0] for i in FIELDS]
        if pc in self.allowed:
            return
        name = self.names.get(pc)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c = struct.unpack("<4I", cpu.mem_read(sp, 16))
        require(ret in self.allowed, "unexpected external call site")
        value = 0
        if name == "_fopen":
            require(a == RAM + 100 and self.string(b) == b"r", "only memory stream")
            value = 1
        elif name == "_fgets":
            require(b == 512 and c == 1, "line read")
            if self.pos < len(self.lines):
                line = self.lines[self.pos] + b"\n\0"
                require(len(line) <= b, "line extent")
                self.write(a, line)
                self.pos += 1
                value = a
        elif name == "_fseek":
            require((a, b, c) == (1, 0, 0), "unexpected seek")
            self.pos = 0
        elif name == "_fclose":
            require(a == 1 and self.pos == len(self.lines), "incomplete stream")
        elif name == "_allocateMemory":
            value = self.next_alloc
            self.next_alloc += a
            require(a > 0 and self.next_alloc < RAM + 0x28000, "scratch allocator")
        elif name == "_memcpy":
            require(c == 1920 and RAM <= b <= STACK - c, "record copy")
            self.write(a, bytes(cpu.mem_read(b, c)))
            value = a
        elif name == "_memset":
            require(c <= 65536, "initialization size")
            self.write(a, bytes([b & 255]) * c)
            value = a
        elif name == "_strcasecmp":
            x, y = self.string(a).lower(), self.string(b).lower()
            value = (x > y) - (x < y)
        elif name == "_atoi":
            match = re.match(rb"\s*([+-]?[0-9]+)", self.string(a))
            value = int(match[1]) if match else 0
        elif name == "_rand":
            require(self.roll in ROLLS, "random outside factory")
            value = self.roll
        elif name == "_checkStringsUnique":
            value = 1
        elif name in ("__CHAR_CHECKINDEX", "_getFunctionPointerFromName"):
            # No live actors and no bound item functions.
            pass
        elif name in ("___getreent", "_fprintf", "_strlen", "_strcpy"):
            return super().visit(cpu, pc, size, data)
        else:
            raise ValueError("unmodeled item helper")
        self.hooks[name] += 1
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def invoke(self, name, *args):
        cpu = self.cpu
        cpu.context_restore(self.saved)
        cpu.mem_write(STACK, struct.pack("<" + "I" * (len(args) + 1), END, *args))
        cpu.reg_write(self.sp, STACK)
        cpu.emu_start(self.entry[name], END, count=4000000)
        require(cpu.reg_read(self.ip) == END, "incomplete initialization")
        return cpu.reg_read(self.ax)

    def measure(self, ids, *, array_size=24):
        require(type(array_size) is int and array_size in (4, 24, 25), "unreviewed item array")
        self.registration_slots = []
        require(self.invoke(LOADER, RAM + 100) == 1 and self.hooks["_fseek"] == 1
                and self.hooks["_fgets"] == 2 * (len(self.lines) + 1)
                and self.hooks["_fclose"] == 1, "item read passes")
        require(self.invoke(ARRAY, array_size) == 1, "item array initialization")
        used, records = set(), []
        for item in ids:
            table = [self.invoke(TABLE, item, j) for j in FIELDS]
            trials = []
            for roll in ROLLS:
                self.roll, self.before = roll, None
                slot = self.invoke(FACTORY, item)
                self.roll = None
                self.registration_slots.append(slot)
                require(slot < array_size and slot not in used and self.before is not None, "registration")
                used.add(slot)
                after = [self.invoke(READBACK, 0, 0, slot, j) for j in FIELDS]
                trials.append([self.before, after])
            records.append([item, table, trials])
        require(self.hooks["_rand"] == 66 * len(used), "factory draw count")
        return records


def run(root):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    lines = checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]).splitlines()
    rows = {}
    for item, ref in sorted(selected().items()):
        line = lines[ref["line"] - 1]
        require(digest(line) == ref["sha256"], "physical row identity")
        rows[item] = line
    functions = symbols(raw)

    def sample(items):
        return ItemProbe(raw, functions, items).measure(items)

    report = dict(schema="stoneage.quest.exchange.initialization.r1", previous_blob=PRIOR,
                  exe_sha256=EXE_EXPECTED_SHA, itemset_sha256=EXPECTED["data/itemset.txt"][1],
                  fields=list(FIELDS), random_stubs=list(ROLLS), row=["id", "table", "trials"],
                  trial=["before_registration", "registered_readback"], originals=sample(rows),
                  controls_columns_one_based=[25, 26],
                  controls=[[list(pair), sample({2446: control(rows[2446], pair)})[0]] for pair in PAIRS],
                  isolated_array=True, full_table_loaded=False, item_callbacks_bound=False,
                  actor_inventory=False, legal_stack_limit_verified=False)
    verify(report)
    return report


def verify(report):
    require(report["previous_blob"] == PRIOR and report["exe_sha256"] == EXE_EXPECTED_SHA
            and report["itemset_sha256"] == EXPECTED["data/itemset.txt"][1]
            and report["fields"] == list(FIELDS) and report["random_stubs"] == list(ROLLS)
            and report["isolated_array"] and not any(report[k] for k in
                ("full_table_loaded", "item_callbacks_bound", "actor_inventory", "legal_stack_limit_verified")),
            "factory scope")

    def expected(item, count, flag):
        values = [item, 1 if count is None else count, flag or 0]
        return [item, values, [[values, values] for _ in ROLLS]]

    require(report["originals"] == [expected(i, None, None) for i in sorted(selected())], "original readback")
    require(report["controls_columns_one_based"] == [25, 26] and report["controls"]
            == [[list(pair), expected(2446, *pair)] for pair in PAIRS], "control readback")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().root), sort_keys=True, indent=1))
