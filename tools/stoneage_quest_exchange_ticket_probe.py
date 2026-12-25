"""Private numeric ticket diagnostics. Only pinned scripts and fixed test vectors.

Reuses the isolated exchange callbacks. No executable entry point, live purse,
player file, registration or UI output. Changed parameters and repeated replies
are separate controls, never source evidence for an ordinary conversation.
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import struct

from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_handoff_probe import inventory, slots
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked
from tools.stoneage_quest_exchange_probe import PERSON, digest, symbols
from tools.stoneage_quest_exchange_remaining import _compact, _selected
from tools.stoneage_quest_exchange_remaining_probe import (
    Input, RemainingProbe, TICKETS, sources, ticket, vectors,
)
from tools.stoneage_quest_exchange_ticket_sources import source_report

ORIGINAL = b"LV<11,DR<11,DR=77,DR=777"
OFFER, CONFIRM, NOTICE = [0, 12, 235], [0, 1, 430], [0, 1, 231]
EFFECT = {"__CHAR_setInt": "balance", "__CHAR_setItemIndex": "clear",
          "_ITEM_makeItemAndRegist": "make", "_CHAR_addItemSpecificItemIndex": "put"}


def controls():
    for level in (10, 11, 12):
        yield f"original-{level}", level, ORIGINAL
    yield "level-only", 11, b"LV<11"
    for term in ORIGINAL.split(b",")[1:] + [b"DR=0", b"ZZ<11"]:
        yield term.decode("ascii"), 11, term
    for index in (1, 2, 3):
        parts = ORIGINAL.split(b",")
        parts[index] = b"LV=11"
        yield f"match-{index+1}", 11, b",".join(parts)


@dataclass(frozen=True)
class Plan:
    case: Input
    # State change before reply 4 or before the final reply 1.
    when: int = 0
    level: int | None = None
    gold: int | None = None
    ids: tuple | None = None
    repeat: bool = False


def plans(path):
    reward = ticket(path)
    paid = reward > 2524
    for v in vectors(path):
        yield Plan(v, repeat=v.tag in ("ten", "balance-33") or (not paid and v.tag == "other"))
    if not paid:
        return
    old = (2521,)
    for tag, ids in (("pair", old * 2), ("all-paid", tuple(i for i in TICKETS if i != reward)),
                     ("full-old", old * 15), ("full-other", (2479,) * 15),
                     ("last-slot", (2479,) * 14 + old)):
        yield Plan(Input(tag, ids, 11, 33))
    yield Plan(Input("twice", old, 11, 66), repeat=True)
    for gold in (35, 37):
        yield Plan(Input(f"twelve-{gold}", old, 12, gold))
    for when in (1, 2):
        for tag, lv, cost, change in (
                ("rise", 11, 36, dict(level=12)), ("rise-short", 11, 33, dict(level=12)),
                ("fall", 12, 36, dict(level=11)), ("free", 11, 33, dict(level=10)),
                ("charge", 10, 33, dict(level=11)), ("loss", 11, 33, dict(gold=32)),
                ("gain", 11, 32, dict(gold=33)), ("removed", 11, 33, dict(ids=())),
                ("swapped", 11, 33, dict(ids=(2522, 2522)))):
            yield Plan(Input(f"{tag}-{when}", old, lv, cost), when, **change)
    yield Plan(Input("early-own", old, 11, 33), 1, ids=(reward,))


class TicketProbe(RemainingProbe):
    word = b""

    def reset(self, *args):
        super().reset(*args)
        self.frame = self.term = None
        self.tests, self.effects = [], []

    def visit(self, cpu, pc, size, user):
        if pc == self.term:
            self.tests[-1][1][-1].append(cpu.reg_read(self.ax))
            self.term = None
        if pc == self.frame:
            require(self.term is None, "unfinished comparison")
            self.tests[-1].append(cpu.reg_read(self.ax))
            self.frame = None
        name = self.names.get(pc)
        if name in EFFECT:
            self.effects.append(EFFECT[name])
        if name and (name == "_NPC_ExChangeManEventCheck" or self.frame is not None):
            ret, a, b, c, d = struct.unpack("<5I", cpu.mem_read(cpu.reg_read(self.sp), 20))
            if name == "_NPC_ExChangeManEventCheck":
                require(self.frame is None, "nested section")
                self.frame = ret
                section = self.string(c)
                require(self.blocks.count(section) == 1, "unbound ticket section")
                self.tests.append([self.blocks.index(section), []])
            elif name == "_NPC_EventBigSmallCheck":
                require(self.term is None, "nested comparison")
                self.term = ret
                self.tests[-1][1].append([[], [], 0])
            elif self.term is not None:
                term = self.tests[-1][1][-1]
                if name == "_atoi":
                    raw = self.string(a)
                    require(raw.isdigit(), "ticket operand")
                    term[0].append(int(raw))
                elif name == "_CHAR_getInt":
                    require(a == PERSON, "other actor")
                    term[1].append(b)
                elif name == "_NPC_EventFreeIfCheck":
                    term[2] += 1
                elif name.startswith(("__CHAR_", "_CHAR_", "_ITEM_", "__ITEM_")):
                    # ITEM in section 1 is a separate guard, not a DR read.
                    require(self.tests[-1][0] == 1, "unexpected ticket predicate access")
        super().visit(cpu, pc, size, user)

    def stage(self, *args):
        row, post, work = self.step(*args)
        require(self.term is self.frame is None and (row["stop"] == "return" or (
            row["stop"] == "_rand" and self.level == 0 and _selected(row) == [-1, -1])), "partial observation")
        require([t[0] for t in self.tests] == row["checks"] and
                [(-1 if t[2] == 0xffffffff else t[2]) for t in self.tests]
                == row["returns"].get("ExChangeManEventCheck", []), "section trace mismatch")
        row.update(terms=self.tests, effects=self.effects)
        return row, post, work


def opening(probe, script, bag, work):
    row, after, _ = probe.stage(script, bag, work, None, None, None)
    require(after == bag and not row["effects"] and not row["writes"], "opening changed state")
    return row


def condition(probe, script, level, expression):
    probe.level, probe.gold = level, 36
    key = b"EVENT:" + ORIGINAL + b"|"
    require(script.count(key) == 1, "ambiguous original predicate")
    variant = script.replace(key, b"EVENT:" + expression + b"|")
    row = opening(probe, variant, inventory((2521,)), {})
    first = [entry for entry in row["terms"] if entry[0] == 0]
    require(len(first) == 2 and first[0] == first[1] and row["header"] == OFFER, "condition passes")
    return [first[0][1], row["returns"]["ExChangeManEventCheck"][0], _selected(row), row["prices"]]


def session(probe, script, plan):
    v = plan.case
    probe.level, probe.gold = v.level, v.gold
    bag, work, header, reply = inventory(v.ids), {}, None, None
    rows, decline, saved = [], None, None
    for index in range(4):
        if plan.when and plan.when == index:
            if plan.level is not None:
                probe.level = plan.level
            if plan.gold is not None:
                probe.gold = plan.gold
            if plan.ids is not None:
                bag = inventory(plan.ids)
        final = header == CONFIRM
        if final:
            if v.changed is not None:
                bag = inventory(v.changed)
            saved = dict(work)
        before = dict(bag)
        row, bag, work = probe.stage(script, bag, work, header, reply, v.failure if final else None)
        rows.append(row)
        header = row["header"]
        initial_price = [probe.level * 3] if index == 0 and _selected(row) == [2, 1] else []
        final_price = [probe.level * 3] if final and row["writes"] else []
        require(row["prices"] == initial_price + final_price, "unbound price stage")
        if not final:
            require(not row["effects"] and before == bag and not row["writes"], "mutation outside confirmation")
        if header is None:
            break
        if header == OFFER:
            require(index == 0, "nested offer")
            decline, post, _ = probe.stage(script, bag, work, header, 8, None)
            require(not decline["effects"] and post == bag and not decline["header"]
                    and not decline["prices"], "decline mutation")
            reply = 4
        else:
            require(header in (CONFIRM, NOTICE), "unexpected ticket window")
            reply = 1
    else:
        raise ValueError("unclosed ticket window")
    require(not plan.when or saved is not None, "unused transition")
    trace = dict(phases=rows, decline=decline, post=slots(bag), gold=probe.gold)
    reopened = opening(probe, script, bag, work)
    retry = None
    if plan.repeat:
        require(saved is not None, "absent confirmation")
        row, again, _ = probe.stage(script, bag, saved, CONFIRM, 1, None)
        retry = dict(row=row, post=slots(again), gold=probe.gold)
    return trace, reopened, retry


def project(plan, result):
    trace, reopened, retry = result
    effects = [e for row in trace["phases"] for e in row["effects"]]
    return [_compact(plan.case.tag, trace), effects,
            [_selected(reopened), reopened["header"], reopened["prices"]],
            None if retry is None else [_selected(retry["row"]), retry["row"]["header"],
                                         retry["row"]["effects"], retry["post"], retry["gold"]]]


def measure(probe, path, script):
    cases = list(plans(path))
    checks = {}
    if ticket(path) > 2524:
        checks = {tag: condition(probe, script, level, expr) for tag, level, expr in controls()}
    rows = [session(probe, script, plan) for plan in cases]
    return dict(path=path, conditions=checks, inputs_sha256=digest([asdict(p) for p in cases]),
                trace_sha256=digest(rows), rows=[project(p, row) for p, row in zip(cases, rows, strict=True)])


def verify_terms(report, path, script):
    """Bind the unquantified item operands, including the adjacent paid branch."""
    sections = {s["ordinal"]: s for s in report["sections"] + [report["neighbor"]] if s["path"] == path}
    blocks = script.split(b"EventEnd")
    require(len(blocks) == len(sections) + 2 and 0 in sections, "ticket section boundaries")
    for index, block in enumerate(blocks):
        keys = (b"DelStone:", b"GetItem:", b"DelItem:")
        terms = [t for t in block.split(b"|") if t.startswith(keys)]
        expected = []
        if index in sections:
            if index == 2:
                expected.append(b"DelStone:LV*3")
            expected.append(f"GetItem:{ticket(path)}".encode("ascii"))
            items = sections[index]["DelItem"]
            if items:
                expected.append(b"DelItem:" + b",".join(str(i).encode("ascii") for i, _ in items))
        require(sorted(terms) == sorted(expected), "ticket amount or debit mismatch")


def verified_inputs(root):
    root = Path(root).resolve()
    checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    report = source_report()
    raw, scripts, words = sources(root, report)
    require(not words and len(scripts) == 9, "wrong source group")
    # The previous helper reopens each file for joining. Bind the resulting
    # stream to an independent join of hash-checked bytes before any replay.
    catalog = {s["path"]: s for s in frozen_catalogue()["source_scripts"]}
    for path, script in scripts.items():
        ref = catalog[path]
        data = checked(root, "data/npc/" + path, (ref["original_size"], ref["original_sha256"]))
        joined = b""
        for line in data.splitlines():
            if joined and not joined.endswith(b"|"):
                joined += b"|"
            joined += line
        require(joined == script, "ticket parameter stream")
        verify_terms(report, path, script)
    return report, raw, scripts


def measure_all(root):
    report, raw, scripts = verified_inputs(root)
    probe = TicketProbe(raw, symbols(raw))
    return report, [measure(probe, p, s) for p, s in scripts.items()]


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_ticket import collect, serialize
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(serialize(collect(*measure_all(parser.parse_args().root))))
