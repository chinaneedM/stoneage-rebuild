"""Offline numeric diagnosis for one pinned PC exchange carrier.

Trace inside the deletion call, separate from eligibility and capacity reads.
An original window, a parameter variant and a direct call are different evidence.
No server, game process, application entry point or user save is involved.
"""
import argparse
import json
from pathlib import Path
import re
import struct

from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_debit_sources import source_report
from tools.stoneage_quest_exchange_handoff_probe import HandoffProbe, experiment, inventory
from tools.stoneage_quest_exchange_handoff_sources import UPSTREAM
from tools.stoneage_quest_exchange_inputs import EXPECTED, check_setup, checked, operands
from tools.stoneage_quest_exchange_probe import END, EXE_EXPECTED_SHA, NPC, PERSON, RAM, symbols
from tools.stoneage_transport_usage_probe import merge_file

DELETE = "_NPC_EventDelItem"
MODES = ("original", "neutral", "break_zero", "break_one", "omitted")
FIELDS = {"neutral": b"Spare:1|", "break_zero": b"Break:0|", "break_one": b"Break:1|"}


def encode_terms(pairs):
    return ",".join(str(i) if n is None else f"{i}*{n}" for i, n in pairs).encode("ascii")


def parameters(script, section, mode):
    require(mode in MODES and b"Spare" not in script and b"Break" not in script, "unexpected key")
    blocks = script.split(b"EventEnd")
    ordinal = section["ordinal"]
    block = blocks[ordinal]
    target = b"DelItem:" + encode_terms(section["DelItem"])
    require(block.count(b"DelItem:") == 1 and target in block.split(b"|"), "target operand changed")
    if mode == "omitted":
        replacement = b"DelItem:" + encode_terms([(i, None) for i, _ in section["DelItem"]])
    else:
        replacement = FIELDS.get(mode, b"") + target
    blocks[ordinal] = block.replace(target, replacement)
    return b"EventEnd".join(blocks)


def load(root, report):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    index = {r["path"]: r for r in frozen_catalogue()["source_scripts"]}
    scripts = {}
    for path in sorted({r["path"] for r in report["sections"]} | {UPSTREAM}):
        r = index[path]
        name = "data/npc/" + path
        checked(root, name, (r["original_size"], r["original_sha256"]))
        scripts[path] = merge_file(root / name)
        require(len(scripts[path]) < 32768 and b"\0" not in scripts[path], "script extent")
    return raw, scripts


class DebitProbe(HandoffProbe):
    def reset(self, script, bag, failure=None):
        super().reset(script, bag, failure)
        self.until = None
        self.trace = None

    def visit(self, cpu, pc, size, user):
        if pc == self.until:
            self.until = None
        name = self.names.get(pc)
        expected = None
        if name == DELETE or (self.until is not None and name is not None):
            sp = cpu.reg_read(self.sp)
            ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
            if name == DELETE:
                require(self.trace is None and a == NPC and b == PERSON and d in (0, 1), "deletion frame")
                raw = self.string(c)
                require(re.fullmatch(rb"[0-9*,]+", raw), "non-numeric operand")
                self.until = ret
                self.trace = dict(terms=operands(raw.decode("ascii")), flag=d, numbers=[], stars=[],
                                  scan=[], reads=[], clear=[], retire=[])
            elif name == "_strchr":
                require(b == 42, "unexpected separator")
                prefix, star, _ = self.string(a).partition(b"*")
                expected = a + len(prefix) if star else 0
                self.trace["stars"].append(bool(star))
            elif name == "_atoi":
                value = self.string(a)
                require(value.isdigit(), "nondecimal deletion input")
                expected = int(value)
                self.trace["numbers"].append(expected)
            elif name == "__CHAR_getItemIndex":
                self.trace["scan"].append(d)
            elif name == "__ITEM_CHECKINDEX":
                require(c not in self.ended, "retired handle checked")
            elif name == "__ITEM_getInt":
                require(c not in self.ended and 1000 <= c < 1020, "retired or foreign item read")
                self.trace["reads"].append([c - 1000, d])
            elif name == "__CHAR_setItemIndex":
                self.trace["clear"].append(d)
            elif name == "__ITEM_endExistItemsOne":
                require(1000 <= a < 1020 and a not in self.ended, "unexpected retirement")
                self.trace["retire"].append(a - 1000)
        super().visit(cpu, pc, size, user)
        if expected is not None:
            require(cpu.reg_read(self.ax) == expected, "numeric helper disagreement")

    def direct(self, script, terms, flag, bag):
        """An independent helper call, with no claim that a window selected it."""
        self.carry = {}
        self.reset(script, bag)
        payload = encode_terms(terms)
        require(len(payload) < 128 and flag in (0, 1), "helper bounds")
        self.write(RAM + 128, payload + b"\0")
        # A top-level return goes to the emulator stop sentinel, not a caller
        # block. Read the return register there instead of using the hook.
        del self.results[DELETE]
        self.invoke(DELETE, NPC, PERSON, RAM + 128, flag)
        require(self.until == END and self.boundary == "return" and not self.requested, "helper boundary")
        return dict(self.trace, result=self.cpu.reg_read(self.ax), remaining=sorted(self.slots))


def window(probe, script, ids, *, reopen):
    trace, bag, work = experiment(probe, script, inventory(ids))
    debit = probe.trace
    require(debit and probe.until is None, "missing deletion")
    last = trace["phases"][-1]
    require(last["returns"]["EventDelItem"] == [1] and last["cleared"] == debit["clear"]
            and last["before_add"] == len(debit["clear"]), "unobserved deletion effect")
    # Open once on the actual simulated output. Do not send another confirmation.
    # Only original scenarios are reopened. The edited multi-award scenario
    # can lead to an unrelated time-based MESSAGE after removing the input.
    again = None
    if reopen:
        again, after, _ = probe.call(script, bag, work)
        require(after == bag and not any(again[k] for k in ("requested", "inserted", "cleared", "retired")),
                "opening effect")
    return dict(window=trace, debit=debit, reopen=again)


def measure_section(probe, scripts, row):
    script = scripts[row["path"]]
    return {mode: window(probe, parameters(script, row, mode), row["ids"],
                         reopen=mode == "original") for mode in MODES}


def helper_cases(row):
    """A small factorial check for each source. No assertion of legal stacking."""
    base = inventory(row["ids"])
    terms = row["DelItem"]
    omitted = [[item, None] for item, _ in terms]
    extra = inventory(row["ids"] + [terms[0][0]])
    packed = {19 - n: (item, amount) for n, (item, amount) in enumerate(terms)}
    # The first item also occupies slot 0 in this layout only. It is never
    # offered as an equipable item or as a legal inventory to a player.
    mixed = {0: (terms[0][0], 1), **base}
    for flag in (0, 1):
        yield f"source-{flag}", terms, flag, base
        yield f"extra-{flag}", terms, flag, extra
        yield f"packed-{flag}", terms, flag, packed
        yield f"mixed-{flag}", terms, flag, mixed
        yield f"omitted-{flag}", omitted, flag, extra
    if len(terms) == 2:
        for i in range(2):
            changed = list(terms)
            changed[i] = omitted[i]
            yield f"omit-only-{i}", changed, 0, extra


def measure_helpers(probe, scripts, sections):
    return [{name: probe.direct(scripts[row["path"]], terms, flag, bag)
             for name, terms, flag, bag in helper_cases(row)} for row in sections]


def run(root):
    from tools.stoneage_quest_exchange_debit import collect
    report = source_report()
    raw, scripts = load(root, report)
    probe = DebitProbe(raw, symbols(raw))
    windows = [measure_section(probe, scripts, row) for row in report["sections"]]
    helpers = measure_helpers(probe, scripts, report["sections"])
    reference = window(probe, scripts[UPSTREAM], [2446] * 11, reopen=False)
    return collect(report, windows, helpers, reference)


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_debit import serialize
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(serialize(run(parser.parse_args().root)))
