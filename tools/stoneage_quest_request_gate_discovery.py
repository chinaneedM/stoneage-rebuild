"""Track two CREATE sources from recursive discovery to room record indices.

All directory entries, metadata and streams seen by the reader are in memory.
The only change between orders is which root child the fixture lists first.
No host enumeration, game process, generation loop or interaction is used.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_overlap as overlap
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize

FIND, WALK, HEADER = "_rgetFileName", "_rrd", "_NPC_IsNPCCreateFile"
ROOT, LIST = b"local", RAM+1024
FIRST, SECOND = (ROOT+b"/"+s.encode("ascii") for s in overlap.FILES_IN)
A, CHILD = (f.rpartition(b"/")[0] for f in (FIRST, SECOND))
B = CHILD.rpartition(b"/")[0]
DIRECTORIES = (ROOT, A, B, CHILD)
# Synthetic non-source entries occupy labels 3 to 8.
LEAVES = (FIRST, SECOND, A+b"/temp.bak", A+b"/cache~", B+b"/temp.bak",
          B+b"/cache~", ROOT+b"/noise~", ROOT+b"/end.bak")
LIMITS = (9, 8)
CONTROLS = (("sample.create", True), ("sample.create", False), ("sample.bin", True),
            ("sample.bak", True), ("sample.BAK", True), ("sample.create~", True))
INPUTS = "942b6590ef3f02fb81ef6bcf2aae60113a5bfe4ad923058e385070b9db155186"
OBS = "bae02aad14c799d6f63cc05d676704956ebfb6d85474ddba71da27d0f71e4a85"


def _tree(reverse):
    left, right = (B, A) if reverse else (A, B)
    return {ROOT: (b".", b"..", b".skip", left.split(b"/")[-1], b"noise~", b"missing",
                   right.split(b"/")[-1], b"end.bak"),
            A: (b"temp.bak", FIRST.split(b"/")[-1], b"cache~"),
            B: (b"temp.bak", CHILD.split(b"/")[-1], b"cache~"),
            CHILD: (SECOND.split(b"/")[-1],)}


def _inputs():
    sources = overlap._sources()
    trees = [[[k.hex(), [n.hex() for n in names]] for k, names in _tree(r).items()] for r in (False, True)]
    require(digest([overlap.INPUT_HASH, overlap.OBS, EXE_EXPECTED_SHA, trees,
                    [v.hex() for v in LEAVES], LIMITS, CONTROLS]) == INPUTS, "different reader inputs")
    return sources


class _Discovery(overlap._Create):
    # Keep the earlier file and row readers. Replace their synthetic list
    # supplier with the two original discovery functions.
    native_functions = (overlap._Create.native_functions - {
        overlap.APPEND, overlap.HEAD, overlap.GATE, overlap.INC, overlap.LOOP, overlap.WALK
    }) | {FIND, WALK}

    def __init__(self, raw, funcs, reverse, capacity):
        super().__init__(raw, funcs)
        self.dirs, self.capacity = _tree(reverse), capacity
        code = {r["symbol"]: r["instructions"] for r in funcs if r["symbol"] in self.native_functions}
        reader = code[overlap.READ]
        require(reader[20][1].endswith("<"+FIND+">") and code[FIND][12][1].endswith("<"+WALK+">")
                and code[WALK][106][1].endswith("<"+WALK+">") and reader[108][1].endswith("<"+HEADER+">")
                and reader[26][1].split()[:2] == ["jb", format(reader[39][0], "x")], "different discovery chain")
        self.after_walk, self.at_limit = reader[21][0], reader[27][0]
        self.open_sites = {code[HEADER][35][0]: "header", reader[203][0]: "body"}

    def reset(self, *args):
        super().reset(*args)
        self.results = {FIND: [], HEADER: []}
        self.write(RAM+512, ROOT+b"\0")
        self.stack, self.visits, self.filtered, self.opened = [], [], [], []
        self.stats, self.enumerated, self.candidates = [], [], []
        self.stream = None

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc == self.after_walk:
            count = cpu.reg_read(self.ax)
            require(count == len(LEAVES) and not self.candidates, "different traversal size")
            self.candidates = [self.string(LIST+64*i) for i in range(count)]
        if pc == self.at_limit:
            require(self.results[FIND] == [self.capacity] and not self.filtered, "unexpected capacity stop")
            self.boundary = "before_capacity_notice"
            cpu.emu_stop()
            return
        if name in (WALK, FIND):
            require(pc in self.allowed, "missing native discovery")
        if name == HEADER and self.calls[overlap.READ]:
            self.filtered.append(self.string(self.get(cpu.reg_read(self.sp)+4)))
        if name == "_fopen" and self.calls[overlap.READ]:
            ret, ptr = struct.unpack("<2I", cpu.mem_read(cpu.reg_read(self.sp), 8))
            require(ret in self.open_sites, "unexpected reader stream")
            self.opened.append([self.open_sites[ret], LEAVES.index(self.string(ptr))+1])
        if pc in self.allowed or name not in ("_opendir", "_readdir", "_closedir", "_stat", "___errno",
                                               "_snprintf", "_getFilesearchnum", "_allocateMemory"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected directory caller")
        value = 0
        if name == "_getFilesearchnum":
            value = self.capacity
        elif name == "_allocateMemory":
            if a != 64*self.capacity:
                require(a == 16*overlap.STRIDE, "unexpected record allocation")
                return super().visit(cpu, pc, size, user)
            value = LIST
        elif name == "_opendir":
            key = self.string(a)
            require(key in self.dirs and key not in self.visits, "unexpected directory")
            self.visits.append(key)
            self.stack.append((key, iter(self.dirs[key])))
            value = len(self.stack)
        elif name == "_readdir":
            require(a == len(self.stack) and a > 0, "inactive directory")
            key, contents = self.stack[-1]
            leaf = next(contents, None)
            if leaf is not None:
                self.enumerated.append((key, leaf))
                value = RAM+4096+64*a
                self.write(value+20, leaf+b"\0")
        elif name == "_closedir":
            require(a == len(self.stack) and a > 0, "unexpected directory close")
            self.stack.pop()
        elif name == "_snprintf":
            require(b == 1024 and self.string(c) == b"%s/%s" and sp < a < STACK
                    and self.enumerated[-1] == (self.string(d), self.string(e)), "path construction")
            path = self.string(d)+b"/"+self.string(e)
            require(len(path) < 64, "fixture path size")
            self.write(a, path+b"\0")
            value = len(path)
        elif name == "_stat":
            path = self.string(a)
            self.stats.append(path)
            require(sp < b < STACK-20, "metadata buffer")
            if path == ROOT+b"/missing":
                value = -1
            else:
                require(path in self.dirs or path in LEAVES, "unexpected metadata path")
                self.put(b+16, 0x4000 if path in self.dirs else 0x8000)
        else:
            require(name == "___errno" and self.get(RAM+928) == 0, "directory completion")
            value = RAM+928
        self.hooks[name] += 1
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def discovery(self):
        require(self.results[FIND] == [8] and self.calls[FIND] == 1 and not self.hooks[FIND]
                and not self.stack and self.calls[WALK] == self.hooks["_closedir"] == len(self.visits) == 4,
                "incomplete traversal")
        require(len(self.enumerated) == 15 and self.stats ==
                [p+b"/"+s for p, s in self.enumerated if not s.startswith(b".")]
                and len(self.stats) == 12 and self.stats.count(ROOT+b"/missing") == 1, "metadata filtering")
        files = self.candidates
        require(set(files) == set(LEAVES) and files == [p for p in self.stats if p in LEAVES],
                "candidate sorting or omissions")
        return [[DIRECTORIES.index(p) for p in self.visits], [LEAVES.index(p)+1 for p in files]]

    def trial(self, files, rows, pairs, expected):
        # The order argument to the inherited loader checks the resulting
        # records only. The reader constructs its own list in zeroed memory.
        records = self.load(files, expected, rows)
        dirs, candidates = self.discovery()
        results = self.results[HEADER]
        require(self.boundary == "return" and len(results) == 8 and self.stream is None
                and [LEAVES.index(p)+1 for p in self.filtered] == candidates, "candidate order")
        labels = [i for i, ok in zip(candidates, results, strict=True) if ok]
        room_rows = []
        for f, pair in pairs.items():
            seq = sorted(pair, key=lambda k: records[k][0])
            require([pair.index(k)+1 for k in seq] == labels, "room order")
            room_rows.append([f, *[records[k][0] for k in seq]])
        return dict(directories=dirs, candidates=candidates, filter_results=results, accepted_sources=labels,
                    opens=self.opened, row_count=self.get(overlap.COUNT), room_indices=room_rows)

    def at_capacity(self):
        self.reset(b"", {})
        self.call(overlap.READ, RAM+512, 16)
        require(self.boundary == "before_capacity_notice" and not self.hooks["_fopen"]
                and not self.results[HEADER] and not self.get(overlap.COUNT), "unexpected record read")
        return self.discovery()

    def header_controls(self, line):
        result = []
        for name, matching in CONTROLS:
            self.reset(b"", {})
            self.files = {name: line if matching else b"synthetic\n"}
            self.write(RAM+768, name.encode("ascii")+b"\0")
            # Direct top-level calls have no enclosing reader to trace.
            self.results = {}
            accepted = self.call(HEADER, RAM+768)
            require(self.hooks["_fopen"] == self.hooks["_fclose"] and self.stream is None, "header stream")
            result.append([self.hooks["_fopen"], accepted])
        return result


def _measure(root, sources):
    rows, _, pairs, pins, pin = sources
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    funcs = symbols(raw)
    template = checked(root, "data/npc/"+overlap.TEMPLATE, pins[overlap.TEMPLATE]).splitlines(True)
    block = b"".join(template[110:118])
    require(sha256(block).hexdigest() == pin, "template scope")
    files = {overlap.TEMPLATE: template[0]+block}
    for name, key in zip(overlap.FILES_IN, (FIRST, SECOND), strict=True):
        files[key.decode("ascii")] = checked(root, "data/npc/"+name, pins[name])
    orders = []
    for reverse in (False, True):
        full = _Discovery(raw, funcs, reverse, LIMITS[0])
        expected = overlap.FILES_IN[::-1] if reverse else overlap.FILES_IN
        sample = full.trial(files, rows, pairs, expected)
        control = _Discovery(raw, funcs, reverse, LIMITS[1])
        require(control.at_capacity() == [sample["directories"], sample["candidates"]], "different candidate list")
        orders.append(sample)
    controls = full.header_controls(files[FIRST.decode("ascii")].splitlines(True)[0])
    return dict(orders=orders, controls=controls)


def _expected():
    orders = []
    for reverse in (False, True):
        labels = [2, 1] if reverse else [1, 2]
        indices = [[3014, 4, 10], [4014, 6, 11]] if reverse else [[3014, 2, 8], [4014, 3, 10]]
        orders.append(dict(directories=[0, 2, 3, 1] if reverse else [0, 1, 2, 3],
                           candidates=[5, 2, 6, 7, 3, 1, 4, 8] if reverse else [3, 1, 4, 7, 5, 2, 6, 8],
                           filter_results=[0, 1, 0, 0, 0, 1, 0, 0], accepted_sources=labels,
                           opens=[[kind, n] for n in labels for kind in ("header", "body")],
                           row_count=12, room_indices=indices))
    return dict(orders=orders, controls=[[1, 1], [1, 0], [1, 1], [0, 0], [1, 1], [0, 0]])


def _check(data):
    require(digest(data) == OBS and serialize(data) == serialize(_expected()), "different directory results")
    return data


def report(root=None):
    sources = _inputs()
    data = _check(_expected() if root is None else _measure(Path(root).resolve(), sources))
    return dict(schema="stoneage.quest.request-gate-discovery.r1", carrier_sha256=EXE_EXPECTED_SHA,
                inputs_sha256=INPUTS, observations_sha256=OBS, overlap_sha256=overlap.OBS,
                source_labels=["target_argument", "alternate_argument"], source_label_base=1, row_index_base=0,
                entries=15, dotted_skipped=3, stat_skipped=1, candidates=8, load_capacity=LIMITS[0],
                capacity_control=dict(limit=LIMITS[1], stops_before_filter=2, opened=0),
                control_rows=["match", "wrong_header", "other_extension", "backup", "uppercase_backup", "tilde"],
                control_columns=["opened", "accepted"], **data, selected=None,
                limits=dict(host_enumerated=False, real_order=False, npc_generated=False,
                            callback_run=False, service=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
