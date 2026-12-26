"""Read-only diagnostic for seven pinned PC parameter files and their carrier.

Only named exchange routines run in an isolated CPU. No process entry, files,
network, user state or item factory in the emulated address space. Synthetic
slot and factory responses are explicit. Return only derived observations.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import struct
import subprocess

from tools.stoneage_character_npc_world_census import require
from tools.stoneage_quest_exchange_audit import frozen_catalogue
from tools.stoneage_quest_exchange_comparison import PATHS, _base, compare
from tools.stoneage_quest_exchange_inputs import run as inspect_inputs
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import EXE_EXPECTED_SHA, parse_disassembly
from tools.stoneage_transport_usage_probe import merge_file

SCRIPTS = tuple(path for paths in PATHS.values() for path in paths)
NPC, PERSON = 17, 29
RAM, SIZE = 0x20000000, 0x40000
STACK, END = RAM + SIZE - 512, RAM + SIZE - 64
FUNCTIONS = {
    "_NPC_" + n for n in (
        "TypeCheck", "ExChangeManEventCheck", "EventBigSmallCheck", "EventReduce",
        "EventFreeIfCheck", "Util_GetStrFromStrWithDelim", "EventFile", "PetLvCheck",
        "ItemFullCheck", "AcceptDel", "EventDelItem", "EventAddItem",
    )
} | {"_getStringFromIndexWithDelim_body", "_strcpysafe"}


def sources(root):
    root = root.resolve()
    exe = (root / "gmsv.exe").resolve()
    require(exe.is_relative_to(root), "external executable")
    raw = exe.read_bytes()
    require(len(raw) == 1897867 and sha256(raw).hexdigest() == EXE_EXPECTED_SHA,
            "wrong PC executable")
    cat = frozen_catalogue()
    hashes = {v["path"]: v["original_sha256"] for v in cat["source_scripts"]}
    scripts = {}
    for ref in SCRIPTS:
        p = (root / "data/npc" / ref).resolve()
        require(p.is_relative_to(root), "external script")
        require(sha256(p.read_bytes()).hexdigest() == hashes[ref], "wrong parameter file")
        merged = merge_file(p)
        require(len(merged) < 32768 and b"\0" not in merged, "parameter extent")
        scripts[ref] = merged
    return raw, scripts


def symbols(raw):
    # Disassemble the exact verified bytes, not an independently resolved path.
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "carrier"
        p.write_bytes(raw)
        return parse_disassembly(subprocess.check_output(
            ["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(p)],
            text=True, errors="replace", timeout=60))


class Probe:
    native_functions = frozenset(FUNCTIONS)

    def __init__(self, raw, functions):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_BLOCK, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
        require(sha256(raw).hexdigest() == EXE_EXPECTED_SHA, "unexpected executable")
        self.ax, self.sp, self.ip = UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
        base, parts = sections(raw)
        self.base, self.size = base, max(rva + n for _, rva, n, _, _ in parts)
        cpu = self.cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        cpu.mem_map(base, (self.size + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
        for _, rva, n, offset, _ in parts:
            if n:
                cpu.mem_write(base + rva, raw[offset:offset+n])
        cpu.mem_map(RAM, SIZE, UC_PROT_READ | UC_PROT_WRITE)
        self.names = {f["va"]: f["symbol"] for f in functions}
        self.entry = {f["symbol"]: f["va"] for f in functions if f["symbol"] in self.native_functions}
        require(set(self.entry) == self.native_functions
                and sum(f["symbol"] in self.native_functions for f in functions) == len(self.native_functions),
                "function inventory")
        self.allowed = {pc for f in functions if f["symbol"] in self.native_functions for pc, _ in f["instructions"]}
        self.saved = cpu.context_save()
        cpu.hook_add(UC_HOOK_BLOCK, self.visit)

    def string(self, p):
        end = self.base + self.size if self.base <= p < self.base + self.size else RAM + SIZE
        require(self.base <= p < self.base + self.size or RAM <= p < RAM + SIZE, "unknown string")
        v = bytes(self.cpu.mem_read(p, min(128, end - p)))
        if b"\0" not in v:
            v = bytes(self.cpu.mem_read(p, min(32768, end - p)))
        require(b"\0" in v, "unterminated parameter")
        return v.split(b"\0", 1)[0]

    def _section_index(self, address):
        section = self.string(address)
        require(self.blocks.count(section) == 1, "unknown or ambiguous section")
        return self.blocks.index(section)

    def write(self, p, data):
        require(RAM <= p and p + len(data) <= STACK, "write outside scratch")
        self.cpu.mem_write(p, data)

    def visit(self, cpu, pc, size, _):
        name = self.names.get(pc)
        if pc in self.pending:
            label = self.pending.pop(pc)
            value = cpu.reg_read(self.ax)
            self.results[label].append(value if value < 0x80000000 else value - 0x100000000)
        if pc in self.allowed and name is None:
            return
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        if pc in self.allowed:
            self.calls[name] += 1
            if name in self.results:
                require(ret not in self.pending, "unbalanced return")
                self.pending[ret] = name
            if name == "_NPC_EventDelItem":
                self.breaks.append(d)
            if name == "_NPC_EventAddItem":
                self.before_add = len(self.removed)
            if name == "_NPC_ExChangeManEventCheck":
                self.checked.append(self._section_index(c))
            return
        require(ret in self.allowed, "unexpected call site")
        self.hooks[name] += 1
        result = 0
        if name == "___chkstk":
            length = cpu.reg_read(self.ax)
            require(0 < length < 65536 and sp - length > RAM + 1024, "frame bound")
            sp -= length
        elif name == "_NPC_Util_GetArgStr":
            require(a == NPC and len(self.script) < c, "argument extent")
            self.write(b, self.script + b"\0")
            result = b
        elif name == "_memset":
            require(c <= 32768, "memset extent")
            self.write(a, bytes([b & 255]) * c)
            result = a
        elif name == "_strlen":
            result = len(self.string(a))
        elif name == "_strcpy":
            self.write(a, self.string(b) + b"\0")
            result = a
        elif name in ("_strstr", "_strchr"):
            needle = self.string(b) if name == "_strstr" else bytes([b & 255])
            pos = self.string(a).find(needle)
            result = 0 if pos < 0 else a + pos
        elif name == "_strcmp":
            x, y = self.string(a), self.string(b)
            result = (x > y) - (x < y)
        elif name == "_atoi":
            m = re.match(rb"\s*([+-]?[0-9]+)", self.string(a))
            require(m is not None, "unexpected nonnumeric operand")
            result = int(m[1])
        elif name in ("__CHAR_setWorkInt", "__CHAR_getWorkInt"):
            require(c in (NPC, PERSON), "work identity")
            if name == "__CHAR_setWorkInt":
                self.work[c, d] = e
                result = 1
            else:
                result = self.work.get((c, d), 0)
        elif name == "_NPC_EventCheckFlg":
            require((a, b) == (PERSON, 0xffffffff), "non-default flag")
        elif name == "_CHAR_getCharPet":
            require(a == PERSON and 0 <= b < 5, "unexpected roster")
            result = -1
        elif name == "__CHAR_getItemIndex":
            require(c == PERSON and d < 20, "inventory domain")
            result = self.slots.get(d, -1)
        elif name == "__ITEM_CHECKINDEX":
            require(c == 0xffffffff or c in self.items, "unknown item handle")
            result = int(c in self.items)
        elif name == "__ITEM_getInt":
            require(c in self.items and d in (0, 8), f"unsupported item field {d}")
            result = self.items[c][int(d == 8)]
            self.reads[d].add(c)
        elif name == "_CHAR_getInt":
            require(a == PERSON and b in (4, 5, 6, 8), f"unsupported actor field {b}")
            result = 1
        elif name == "__CHAR_setItemIndex":
            require(c == PERSON and d in self.slots and e == 0xffffffff, "unexpected slot change")
            self.removed.append(d)
            del self.slots[d]
            result = 1
        elif name == "__ITEM_endExistItemsOne":
            require(a in self.items and a not in self.slots.values(), "unexpected retirement")
            self.ended.append(a)
            result = 1
        elif name == "_ITEM_makeItemAndRegist":
            self.requested.append(a)
            if self.failure == "factory":
                result = -1
            else:
                result = 2000 + len(self.requested)
                self.items[result] = (a, 0)
        elif name == "_CHAR_addItemSpecificItemIndex":
            require(a == PERSON and b in self.items and b >= 2000, "unexpected insertion")
            result = next((i for i in range(5, 20) if i not in self.slots), 20)
            if self.failure == "insert":
                result = 20
            if result < 20:
                self.slots[result] = b
                self.added.append(result)
        elif name in ("_ITEM_getChar", "__CHAR_getChar", "___getreent"):
            result = RAM + 64
        elif name == "_sprintf":
            self.write(a, b"\0")
        elif name in ("_LogItem", "_CHAR_talkToCli", "_CHAR_sendItemDataOne",
                      "__CHAR_complianceParameter", "_CHAR_send_P_StatusString", "_fprintf", "_fwrite"):
            pass
        elif name in ("_NPC_MsgDisp", "_getfdFromCharaIndex", "_rand"):
            self.message = c if name == "_NPC_MsgDisp" else None
            self.boundary = name
            cpu.emu_stop()
            return
        else:
            raise ValueError(f"unsupported call {name} at {pc:x}, caller {ret:x}")
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def reset(self, script, bag, failure=None):
        cpu = self.cpu
        require(failure in (None, "factory", "insert"),
                "invalid injection")
        require(all(0 <= slot < 20 and item > 0 and 0 <= field <= 15
                    for slot, (item, field) in bag.items()), "synthetic inventory domain")
        cpu.mem_write(RAM, bytes(SIZE))
        self.items = {1000 + i: v for i, v in bag.items()}
        self.slots = {i: 1000 + i for i in bag}
        self.script, self.blocks = script, script.split(b"EventEnd")
        self.calls, self.hooks, self.work = Counter(), Counter(), {}
        self.removed, self.added, self.requested, self.ended = [], [], [], []
        self.checked, self.reads = [], {0: set(), 8: set()}
        self.boundary, self.failure = None, failure
        self.message, self.before_add = None, None
        self.pending, self.breaks = {}, []
        self.results = {"_NPC_" + name: [] for name in
                        ("ExChangeManEventCheck", "ItemFullCheck", "EventFile", "EventDelItem", "EventAddItem")}

    def invoke(self, entry, *args):
        cpu = self.cpu
        cpu.context_restore(self.saved)
        cpu.mem_write(STACK, struct.pack("<" + "I" * (len(args) + 1), END, *args))
        cpu.reg_write(self.sp, STACK)
        cpu.emu_start(self.entry[entry], END, count=3000000)
        if self.boundary is None:
            require(cpu.reg_read(self.ip) == END, "incomplete CPU replay")
            self.boundary = "return"
        require(not self.pending, "unobserved helper return")

    def run(self, script, bag, *, failure=None, accept=False):
        require(accept or failure is None, "invalid injection")
        self.reset(script, bag, failure)
        entry = "_NPC_AcceptDel" if accept else "_NPC_TypeCheck"
        self.invoke(entry, NPC, PERSON, 0 if accept else RAM + 128)
        return dict(read_counts=[len(self.reads[k]) for k in (0, 8)],
                    checked=self.checked, boundary=self.boundary, message=self.message,
                    returns={k[5:]: v for k, v in self.results.items() if v},
                    breaks=self.breaks, retired=self.ended, removed_before_grant=self.before_add,
                    removed=self.removed, requested=self.requested, added=self.added,
                    result=cpu.reg_read(self.ax) if self.boundary == "return" else None)


def observe(probe, script, bag, failure=None):
    """TypeCheck is stopped at a boundary. AcceptDel starts from fresh state."""
    t = probe.run(script, bag)
    prefix = t["returns"]["ExChangeManEventCheck"]
    require(t["checked"] == list(range(len(prefix))) and prefix and all(b == -1 for b in prefix[:-1])
            and (prefix[-1] == -1 or prefix[-1] > 0), "non-prefix selection")
    require(not any(t[k] for k in ("requested", "retired", "removed", "added")), "selection effect")
    selected = t["checked"][-1] if prefix[-1] > 0 else -1
    if selected == -1:
        require(t["boundary"] == "_rand", "unexpected fallback")
    elif t["message"] != 6:
        require(t["boundary"] == "_getfdFromCharaIndex", "unexpected display boundary")
    else:
        require(t["boundary"] == "_NPC_MsgDisp", "unexpected accept boundary")
        a = probe.run(script, bag, failure=failure, accept=True)
        require(a["checked"] == t["checked"] and a["returns"]["ExChangeManEventCheck"] == prefix
                and a["returns"]["EventFile"] == [prefix[-1]], "independent recheck disagrees")
        return selected, t, a
    require(failure is None, "unused injection")
    return selected, t, None


def grid(probe, script, q, i, field=0):
    for state, expected in _base(q, i):
        bag = {5 + n: (v.item_id, field) for n, v in enumerate(state.items)}
        selected, t, a = observe(probe, script, bag)
        want = next((n for n, b in enumerate(expected) if b > 0), -1)
        require(selected == want and t["returns"]["ExChangeManEventCheck"]
                == (expected if want < 0 else expected[:want + 1]), "branch mismatch")
        yield selected, t, a


def control_cases():
    # Only in-memory copies for counterfactual parameters. A slot in 0..4
    # tests the selector's domain, not whether an item can be equipped.
    herb = {k: (2446, 0) for k in range(5, 16)}
    mixed = {k: (2446, 0) for k in range(11)}
    for label, bag in (
        ("spread", herb), ("mixed", mixed), ("field9", {5: (2446, 9)}),
        ("field10", {5: (2446, 10)}), ("field11", {5: (2446, 11)}),
        ("slot0", {0: (2446, 11)}), ("full_mixed", {**mixed, **{k: (2592, 0) for k in range(11, 20)}}),
        ("full_carried", {**herb, **{k: (2592, 0) for k in range(16, 20)}}),
        ("full_slot0", {0: (2446, 11), **{k: (2592, 0) for k in range(5, 20)}}),
    ):
        yield "Q28_" + label, PATHS["28"][0], bag, None, None
    for failure in ("factory", "insert"):
        yield "Q28_" + failure, PATHS["28"][0], herb, None, failure
    # Matched pairs hold ID, slots, field 8 and procedure entry fixed.
    for name, path, bag in (
        ("Q08_14", PATHS["08"][0], {k: (2469, 0) for k in range(5, 19)}),
        ("Q08_10", PATHS["08"][2], {k: (2471, 0) for k in range(5, 15)}),
        ("Q17_overlap", PATHS["17"][0], {5: (2591, 0), 6: (2591, 0), 7: (2590, 0), 8: (2590, 0)}),
        ("Q28_11", PATHS["28"][0], herb),
    ):
        for value in (None, 0, 1):
            suffix = "_original" if value is None else "_synthetic_" + str(value)
            yield name + suffix, path, bag, value, None
    yield "Q08_field14", PATHS["08"][0], {5: (2469, 14)}, None, None


def controls(probe, scripts):
    results = {}
    for label, path, bag, value, failure in control_cases():
        script = scripts[path]
        if value is not None:
            require(b"Break" not in script and b"DelItem:" in script, "counterfactual source")
            script = script.replace(b"DelItem:", b"Break:%d|DelItem:" % value)
        selected, t, a = observe(probe, script, bag, failure)
        results[label] = dict(section=selected, selector=t, direct=a)
    return results


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def summarize(rows, sections):
    """Keep the trace digest and observable counts. Never count an unvisited condition."""
    counters, choices = Counter(), Counter()
    for selected, t, a in rows:
        counters["states"] += 1
        counters["selector_checks"] += len(t["checked"])
        choices[selected, t["returns"]["ExChangeManEventCheck"][-1]] += 1
        if a is None:
            require(selected not in sections, "candidate reached unexpected boundary")
            counters["fallback" if selected == -1 else "display"] += 1
            continue
        counters["direct"] += 1
        counters["direct_checks"] += len(a["checked"])
        require(selected in sections, "unknown item-only section")
        section = sections[selected]
        unnumbered = {n is None for _, n in section["DelItem"]}
        require(len(unnumbered) == 1 and len(section["GetItem"]) == 1, "mixed debit or reward")
        key = "implicit" if unnumbered.pop() else "explicit"
        item, quantity = section["GetItem"][0]
        require(a["boundary"] == "return" and a["breaks"] == [0]
                and a["returns"]["ItemFullCheck"] == a["returns"]["EventDelItem"] == [1]
                and a["removed_before_grant"] == len(a["removed"]), "unexpected direct path")
        require(a["requested"] and set(a["requested"]) == {item}
                and len(a["requested"]) <= (quantity or 1), "unexpected grant requests")
        counters[key] += 1
        counters[key + "_with_clear"] += int(bool(a["removed"]))
        counters["cleared_slots"] += len(a["removed"])
        counters["factory_requests"] += len(a["requested"])
        counters["inserted_by_stub"] += len(a["added"])
        counters["outer_one"] += int(a["result"] == 1)
        require(a["returns"]["EventAddItem"] in ([0], [1]), "unexpected grant return")
        if a["returns"]["EventAddItem"] == [0]:
            counters["grant_zero"] += 1
            counters["partial"] += int(bool(a["added"]))
    # Compact projection permits checking every selected branch and observed
    # effect against public numeric metadata, without the private program.
    effects = [[n, t["returns"]["ExChangeManEventCheck"], t["boundary"], t["message"],
                [a["removed"], a["requested"], a["added"], a["retired"],
                 a["returns"]["EventAddItem"][0], a["result"]] if a else None]
               for n, t, a in rows]
    return dict(counts=dict(counters), effects_sha256=digest(effects),
                selected_branch_states=[[*k, v] for k, v in sorted(choices.items())],
                trace_sha256=digest(rows))


def build_report(inputs, scripts, replay, examples):
    by_digest = {s["sha256"]: {v["ordinal"]: v for v in s["sections"]} for s in inputs["files"]}
    hashes = {s["path"]: s["original_sha256"] for s in frozen_catalogue()["source_scripts"]}
    observations = []
    total = Counter()
    for q, paths in PATHS.items():
        for i, path in enumerate(paths):
            first = list(replay(q, i, path, 0))
            second = list(replay(q, i, path, 1))
            require(len(first) == (136 if q == "17" else 16) and first == second,
                    "incomplete replay or different field 8 outcomes")
            report = summarize(first, by_digest[hashes[path]])
            total.update(report["counts"])
            observations.append(dict(group=q, script_index=i, script_sha256=hashes[path],
                                     parameter_sha256=sha256(scripts[path]).hexdigest(), **report))
    model = compare()
    require(total["states"] == model["base"]["states"] and
            total["direct"] == model["base"]["groups"]["accept"]["any_states"], "coverage")
    return dict(schema="stoneage.quest.exchange.boundaries.r1", exe_sha256=EXE_EXPECTED_SHA,
                inputs=inputs, model=model, observations=observations,
                base_counts=dict(total), controls=examples,
                protocol=dict(field8_values_with_identical_traces=[0, 1], per_field_counts=True,
                              slot_range=[5, 19], level=1, pets=0, accept_mode=0,
                              read_counts_fields=[0, 8], script_and_section_indices="zero_based",
                              matched_branches="one_based", no_match=-1,
                              parameter_assembly="merge_file", slot_insertion="first_free_or_20",
                              original_parameter_control_suffix="_original",
                              injected_Break_suffixes=["_synthetic_0", "_synthetic_1"]),
                limits=dict(actual_callback=False, item_factory=False, server_started=False,
                            user_data=False, persistent_effects=False, official_deployment=False,
                            legal_equipment_or_stacks=False, authentic_rollback_verified=False))


def run(root):
    inputs = inspect_inputs(root)
    raw, scripts = sources(root)
    probe = Probe(raw, symbols(raw))

    def replay(q, i, path, field):
        return grid(probe, scripts[path], q, i, field)

    return build_report(inputs, scripts, replay, controls(probe, scripts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().root), sort_keys=True, indent=1))
