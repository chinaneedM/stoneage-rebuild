"""Second courier delivery items at the original ingredient-cache boundary.

Feed six pinned item rows and all 83 atom rows to isolated table readers.
Read each material flag and cache entry. Two bounded comparison windows
stop before any matching or candidate insertion. Hit and size inputs are
independent controls on copies. No recipe, combination, player or reward.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from tools import stoneage_quest_courier_later_sources as later
from tools import stoneage_quest_exchange_factory_probe as factory
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize

WORLD = "STONEAGE-STAGE-A-WORLD30-COOKING-SOURCE-R1.json"
PRIOR = "STONEAGE-QUEST-COURIER-LATER-ACQUISITION-CI-20261225.json"
PINS = {
    WORLD: "0312f4f1f60c88c775a5a4cdd4d6d56a46cb83d099bc1e606a9eacab3cf7f4d5",
    PRIOR: "825ef79fbbb3dbbacc4a276071a5bc0d5b83d791a88f544c3ccec3dae6b4f41a",
}
ATOM, INIT = "_ITEM_initItemAtom", "_ITEM_initItemIngCache"
FROM = "_ITEM_getmergeItemFromFromITEMtabl"
CACHE = RAM + 0x100000
EXTENT = 12880
# Each block has just two exits. The second includes the validity and
# output-flag checks immediately preceding the WORLD30 count comparison.
GATES = ((0x5105f8, 0x51060f, 0x5107a7), (0x51098a, 0x5109ab, 0x51097e))
COUNT_BLOCK = "86a8a7aeac20c6a1371f61e75038e3e4fbf4f22dd4e804fddb8a252c2d1ae505"
INPUT_CALL = "18b2f80d53961f8a6262bf25df8938fdc761ee1e911b2e03422a1e76fd59e2b8"
COUNTS = (2, 3, 4)
# Physical row, type, two flags, zero-based source slots and compact
# dictionary index / value / dictionary flag. Last two rows are controls.
SOURCE = {
    4212: (2991, 3, 1, 1, [0, 1, 4], [[62, 10, 0], [34, 10, 0], [29, 10, 1]]),
    4224: (3003, 3, 1, 1, [0, 1, 4], [[62, 10, 0], [34, 10, 0], [58, 10, 1]]),
    12874: (7607, 20, 0, 1, [0, 1, 2], [[52, 69, 0], [79, 69, 0], [71, 69, 0]]),
    12879: (7612, 20, 0, 1, [0, 1, 2], [[52, 69, 0], [79, 69, 0], [69, 69, 0]]),
    1: (2, 1, 1, 0, [0, 1, 3], [[34, 10, 0], [62, 10, 0], [49, 10, 1]]),
    1287: (1282, 11, 0, 0, [0, 1, 2], [[77, 350, 0], [7, 350, 1], [30, 350, 0]]),
}
CONTROL_PINS = {
    1: "f96680e7376825e97f9530b22c97bda1569d35651e0860252120d556ec781afe",
    1287: "ba9e8d6fda15b159c8c9cc927aa710f976737a3e3803898232145b4efcba41d4",
}
INPUT = "eb236bb0a3f030de1389dd1c388bb4aab9e35d59905654c11469bccf81663132"
OBS = "f0c4849cbdc34c8e2dcd83ac558172eee14035bc5d3d7c1b9463296821289465"


def _read(name):
    raw = (later.ROOT/name).read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], "different source receipt")
    return json.loads(raw)


def _sources():
    world = _read(WORLD)
    prior = _read(PRIOR)["result"]
    files = {r["target"][5:]: (r["unpacked_bytes"], r["member_sha256"])
             for r in world["archive_witness"]["members"] if r["target"].startswith("gmsv/")}
    require(files["gmsv.exe"] == (1897867, EXE_EXPECTED_SHA)
            and files["data/itemset.txt"] == EXPECTED["data/itemset.txt"]
            and world["configured_paths"]["itematomfile"] == "./data/itematom.txt"
            and world["configured_paths"]["itemset6file"] == "data/itemset.txt"
            and world["atom_dictionary_rows"] == 83 and world["item_physical_rows"] == 13254
            and not prior["atom_values_are_proven_recipe_quantities"] and not prior["craft_executed"],
            "changed archive or prior scope")
    rows = prior["items"]
    require(tuple(r["item"] for r in rows) == later.ITEMS == tuple(SOURCE)[:4], "different delivery targets")
    for r in rows:
        vector = r["source_atom_vector"]
        require([[v["source_value"], int(v["source_atom_flag"])] for v in vector]
                == [v[1:] for v in SOURCE[r["item"]][-1]], "changed atom values")
    return files, {r["item"]: r for r in rows}, world["compiled"]


def _identity():
    return digest([PINS, list(SOURCE.items()), CONTROL_PINS, GATES, COUNTS, COUNT_BLOCK, INPUT_CALL])


def _inputs(root, files, prior):
    raw = checked(root, "gmsv.exe", files["gmsv.exe"])
    lines = checked(root, "data/itemset.txt", files["data/itemset.txt"])
    table = parse_items(lines)[0]
    atoms = checked(root, "data/itematom.txt", files["data/itematom.txt"]).splitlines()
    cells = [row.split(b",") for row in atoms]
    require(len(atoms) == len({row[0] for row in cells}) == 83 and len(lines.splitlines()) == 13254
            and len(table) == 13252 and all(row[1] in (b"0", b"1") for row in cells),
            "different source table extent")
    rows = {}
    for item, (line, kind, start, end, slots, vector) in SOURCE.items():
        actual, _, data, fields = table[item]
        pin = prior[item]["source_row_sha256"] if item in prior else CONTROL_PINS[item]
        require(actual == line and sha256(data).hexdigest() == pin
                and [int(fields[k]) for k in (16, 19, 82, 83)] == [item, kind, start, end]
                and [i for i in range(5) if fields[84+2*i]] == slots
                and later.atom_vector(fields) == [(cells[i][0], value) for i, value, _ in vector],
                "changed item source")
        if item in prior:
            require([cells[i][0] for i, _, _ in vector] ==
                    [v["atom"].encode("cp950") for v in prior[item]["source_atom_vector"]],
                    "different dictionary references")
        rows[item] = data
    return raw, rows, atoms


class _Cache(factory.ItemProbe):
    native_functions = (factory.ItemProbe.native_functions - {factory.FACTORY, factory.ARRAY, factory.READBACK}) | {
        ATOM, INIT, FROM, "_ITEM_getItemMaxIdNum", "_hashpjw"}

    def __init__(self, raw, funcs, rows):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        super().__init__(raw, funcs, rows)
        for page in (0x2030000, 0x61c000):
            require(not any(page <= pc < page+4096 for pc in self.allowed), "code on data page")
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        self.cpu.mem_map(CACHE, (60*EXTENT+4095) & ~4095, UC_PROT_READ | UC_PROT_WRITE)
        self.gate = None

    def visit(self, cpu, pc, size, user):
        if self.gate is not None:
            start, yes, no = self.gate
            if pc in (yes, no):
                cpu.emu_stop()
                return
            require(start <= pc < pc+size <= yes, "unexpected gate branch")
            return
        require(pc != self.entry[factory.REGISTER], "unexpected item creation")
        if pc in self.allowed:
            return
        name = self.names.get(pc)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d = struct.unpack("<5I", cpu.mem_read(sp, 20))
        require(ret in self.allowed, "outside loader")
        if name in ("___chkstk", "_strcmp"):
            return Probe.visit(self, cpu, pc, size, user)
        if name == "_fgets" and b == 0x4000:
            require(c == 1, "not the atom memory stream")
            value = 0
            if self.pos < len(self.lines):
                line = self.lines[self.pos]+b"\n\0"
                self.pos += 1
                require(len(line) <= b, "atom extent")
                self.write(a, line)
                value = a
        elif name == "_snprintf":
            require(b == 32 and self.string(c) == b"%s", "unexpected atom format")
            data = self.string(d)
            require(0 < len(data) < b, "atom name extent")
            self.write(a, data+b"\0")
            value = len(data)
        elif name == "_calloc":
            require((a, b) == (1, 60*EXTENT), "unexpected cache size")
            value = CACHE
        else:
            return super().visit(cpu, pc, size, user)
        self.hooks[name] += 1
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def word(self, addr):
        return struct.unpack("<I", self.cpu.mem_read(addr, 4))[0]

    def check(self, item, hits=None, size=None):
        from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_ECX, UC_X86_REG_EDX
        cpu = self.cpu
        cpu.context_restore(self.saved)
        self.gate = GATES[int(hits is not None)]
        start, yes, no = self.gate
        base, offset = CACHE, 60*item
        if hits is not None:
            # Supply the pair only to the second local comparison on a copy.
            base, offset = 0, RAM+1280
            self.write(offset, bytes(cpu.mem_read(CACHE+60*item, 60)))
            self.write(offset+16, struct.pack("<i", hits))
            cpu.reg_write(UC_X86_REG_EBP, RAM+1024+0x23608)
            self.write(RAM+1024, struct.pack("<i", size))
        cpu.reg_write(UC_X86_REG_ECX, base)
        cpu.reg_write(UC_X86_REG_EDX, offset)
        cpu.emu_start(start, yes, count=12)
        self.gate = None
        pc = cpu.reg_read(self.ip)
        require(pc in (yes, no), "gate did not stop")
        return int(pc == yes)

    def verify_windows(self, compiled, funcs):
        require(all(self.entry[k] == compiled["symbols"][k] for k in (ATOM, INIT, FROM, factory.LOADER)),
                "different original reader")
        for key in ("candidate_cache_and_output_flag_gates", "candidate_hit_and_size_equality"):
            witness = compiled["instruction_windows"][key]
            data = self.cpu.mem_read(witness["address"], witness["bytes"])
            require(sha256(data).hexdigest() == witness["sha256"], "different WORLD30 block")
        for (start, yes, _), pin in zip(GATES, (compiled["instruction_windows"][
                "candidate_cache_and_output_flag_gates"]["sha256"], COUNT_BLOCK), strict=True):
            require(sha256(self.cpu.mem_read(start, yes-start)).hexdigest() == pin, "different candidate window")
        # The material reader's caller compares the returned value to one.
        # Only verify its pinned call and branch. The caller never runs.
        caller, = [f["instructions"] for f in funcs if f["symbol"] == "_ITEM_mergeItem_merge"]
        require(digest(caller[90:93]) == INPUT_CALL and caller[90][0] == 0x511dbb, "different material check")

    def load(self, atoms):
        require(self.invoke(factory.LOADER, RAM+100) == 1 and self.word(0x61b610) == EXTENT,
                "item table failed")
        self.lines, self.pos = atoms, 0
        require(self.invoke(ATOM, RAM+100) == 1 and self.word(0x20303c0) == len(atoms)
                and self.hooks["_fgets"] == 2*(len(SOURCE)+len(atoms)+2)
                and self.hooks["_fclose"] == 2 and self.hooks["_fseek"] == 3, "atom table failed")
        dictionary = self.word(0x20303e0)
        for i, row in enumerate(atoms):
            name, flag = row.split(b",")[:2]
            require(self.string(dictionary+i*40) == name and self.word(dictionary+i*40+36) == int(flag),
                    "wrong dictionary entry")
        require(self.invoke(INIT) == 1 and self.word(0x20303d0) == EXTENT and self.word(0x61c870) == CACHE
                and self.hooks["_calloc"] == 1 and not self.hooks["_rand"], "cache initialization")
        require([i for i in range(EXTENT) if self.word(CACHE+i*60)] == sorted(SOURCE), "different active cache")
        return dictionary

    def inspect(self, item, dictionary):
        line, _, _, _, slots, _ = SOURCE[item]
        table = [self.invoke(factory.TABLE, item, key) for key in (0, 3, 51, 52, 53, 54, 55, 56, 57)]
        record = self.cpu.mem_read(CACHE+60*item, 60)
        words = list(struct.unpack("<15i", record))
        require(table[0] == item and words[:5] == [1, len(slots), *table[2:4], 0]
                and words[10:13] == [table[4+i] for i in slots] and words[8:10] == words[13:] == [0, 0]
                and all(0 <= k < 83 for k in words[5:8]), "wrong compact cache")
        atoms = [[k, words[10+i], self.word(dictionary+40*k+36)] for i, k in enumerate(words[5:8])]
        read = self.invoke(FROM, item)
        first = self.check(item)
        counts = [[self.check(item, hits, size) for size in COUNTS] for hits in COUNTS]
        require(record == self.cpu.mem_read(CACHE+60*item, 60), "changed source cache")
        return dict(item=item, line=line, type=table[1], canmergefrom=table[2], canmergeto=table[3],
                    source_slots=list(slots), atoms=atoms, cached=words[0], input_read=read,
                    output_gate=first, count_controls=counts)


def _measure(root, files, prior, compiled):
    raw, rows, atoms = _inputs(root, files, prior)
    funcs = symbols(raw)
    probe = _Cache(raw, funcs, rows)
    probe.verify_windows(compiled, funcs)
    dictionary = probe.load(atoms)
    return [probe.inspect(i, dictionary) for i in SOURCE]


def _reference():
    receipts = ((1, 1, 1), (1, 1, 1), (0, 1, 1), (0, 1, 1), (1, 0, 0), (0, 0, 0))
    out = []
    for (item, source), (read, gate, center) in zip(SOURCE.items(), receipts, strict=True):
        line, kind, start, end, slots, atoms = source
        out.append(dict(item=item, line=line, type=kind, canmergefrom=start, canmergeto=end,
                        source_slots=list(slots), atoms=[list(v) for v in atoms], cached=1,
                        input_read=read, output_gate=gate, count_controls=[[0, 0, 0], [0, center, 0], [0, 0, 0]]))
    return out


def _collect(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_reference()), "different candidate receipts")
    return dict(schema="stoneage.quest.request-courier-candidates.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, dictionary_rows=83, loaded_items=len(rows),
                rows=rows[:4], controls=rows[4:], cache_slots_zero_based=True,
                atom_columns=["zero_based_index", "value", "dictionary_flag"],
                count_axes=dict(supplied_hits=list(COUNTS), supplied_size=list(COUNTS)),
                material_reads=len(rows), output_gates=len(rows), count_checks=len(rows)*len(COUNTS)**2,
                limits=dict(full_item_table_loaded=False, item_callbacks_executed=False, real_hits=False,
                            value_match=False, input_exclusion_checked=False, candidate_selected=False,
                            recipe_verified=False, success_rate_verified=False, merge_action=False,
                            item_granted=False, connected=False, player_write=False))


def report(root=None):
    sources = _sources()
    require(_identity() == INPUT, "changed candidate inputs")
    rows = _reference() if root is None else _measure(Path(root).resolve(), *sources)
    return _collect(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
