"""Private offline window observations for the 24 outstanding PC sections.

Only verified original parameters are used. Keyword bytes remain in memory.
Character fields, unit inventory, creation and insertion are controlled. No
process entry, server, player saves, map, time conversion or dialog output.
"""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import struct

from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_handoff_probe import HandoffProbe, inventory, slots
from tools.stoneage_quest_exchange_inputs import EXPECTED, check_setup, checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, PERSON, RAM, digest, symbols
from tools.stoneage_quest_exchange_remaining_sources import SINK, source_report
from tools.stoneage_transport_usage_probe import merge_file

TICKETS = (2521, 2522, 2523, 2524, 2597, 2598, 2599, 2600, 2601, 2602)
SWAPS = {"jaruga/event/20700_1": (2479, 2480), "sainasu/event/10900_1": (2480, 2479)}
MULTI = "sainasu/event/nevent01_1"
BOY = "poru/boy05"
MARY = "poru/mary12"


@dataclass(frozen=True)
class Input:
    tag: str
    ids: tuple = ()
    level: int = 1
    gold: int = 99
    keyword: int = 0
    failure: str | None = None
    # Only the last reply may see an externally changed inventory.
    changed: tuple | None = None
    late_word: int = 0


def ticket(path):
    n = int(path.split("ticket")[1])
    return 2601 if n == 110 else (2520 if n % 1000 else 2596) + n // 1000


def vectors(path):
    if path.startswith("chatroom/"):
        reward = ticket(path)
        other = 2521 if reward != 2521 else 2522
        old = tuple(i for i in TICKETS if i != reward)
        yield Input("empty")
        yield Input("own", (reward,))
        yield Input("other", (other,))
        yield Input("all-other", old)
        yield Input("mixed", (other, reward, other))
        yield Input("duplicates", (other, other))
        yield Input("factory", (other,), failure="factory")
        yield Input("insert", (other,), failure="insert")
        if reward <= 2524:
            yield Input("zero", (other,), level=0)
            yield Input("other-ticket", (2597,))
            yield Input("changed", (other,), changed=(reward,))
        else:
            yield Input("ten", (other,), level=10)
            yield Input("eleven-own", (reward,), 11, 33)
            for gold in (32, 33, 34):
                yield Input(f"balance-{gold}", (other,), 11, gold)
            yield Input("twelve", (other,), 12, 36)
            yield Input("paid-empty", (), 11, 33)
            yield Input("paid-factory", (other,), 11, 33, failure="factory")
            yield Input("paid-insert", (other,), 11, 33, failure="insert")
            yield Input("arrives", (other,), 11, 33, changed=(reward,))
    elif path in SWAPS:
        old, new = SWAPS[path]
        yield Input("empty")
        yield Input("other", (old,))
        yield Input("own", (new,))
        yield Input("both", (old, new))
        yield Input("reverse", (new, old))
        yield Input("duplicates", (old, old))
        yield Input("full", (old,) * 15)
        yield Input("removed", (old,), changed=())
        yield Input("arrives", (old,), changed=(old, new))
        for failure in ("factory", "insert"):
            yield Input(failure, (old,), failure=failure)
    elif path == SINK:
        yield Input("empty")
        yield Input("silent", (2708,))
        for word in (1, 2, 3):
            for label, ids in (("single", (2708,)), ("duplicates", (2708, 2708))):
                yield Input(f"{label}-{word}", ids, keyword=word)
            yield Input(f"late-{word}", (2708,), keyword=word, late_word=word % 3 + 1)
            yield Input(f"missing-{word}", keyword=word)
            yield Input(f"removed-{word}", (2708,), keyword=word, changed=())
            for failure in ("factory", "insert"):
                yield Input(f"{failure}-{word}", (2708,), keyword=word, failure=failure)
        for item in range(2709, 2719):
            yield Input(f"excluded-{item}", (2708, item), keyword=1)
    elif path == BOY:
        yield Input("empty")
        for item in range(2248, 2254):
            yield Input(str(item), (item,))
        yield Input("all", tuple(range(2248, 2254)))
        yield Input("reverse", tuple(range(2253, 2247, -1)))
        yield Input("mixed", (2251, 2248, 2248, 2252))
        yield Input("changed", (2249,), changed=(2252,))
        yield Input("insert", (2251,), failure="insert")
    elif path == MARY:
        yield Input("empty")
        for item in (18562, 18561):
            yield Input(str(item), (item,))
            yield Input(f"double-{item}", (item, item))
            yield Input(f"insert-{item}", (item,), failure="insert")
        yield Input("both", (18562, 18561))
        yield Input("reverse", (18561, 18562))
        yield Input("changed", (18562,), changed=(18561,))
        yield Input("last-space", (18562,) + (18561,) * 14)
    else:
        require(path == MULTI, "unrecognized script")
        for item in (2434, 2433, 2432):
            yield Input(str(item), (item,))
            yield Input(f"double-{item}", (item, item))
            yield Input(f"insert-{item}", (item,), failure="insert")
            for n in range(11, 16):
                yield Input(f"size-{item}-{n}", (item,) * n)
        yield Input("all", (2434, 2433, 2432))
        yield Input("reverse", (2432, 2433, 2434))
        yield Input("changed", (2432,), changed=(2434,))


def sources(root, report):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    catalogue = {row["path"]: row for row in frozen_catalogue()["source_scripts"]}
    scripts, keywords = {}, []
    for path in sorted({s["path"] for s in report["sections"]}):
        ref = catalogue[path]
        name = "data/npc/" + path
        data = checked(root, name, (ref["original_size"], ref["original_sha256"]))
        merged = merge_file(root / name)
        require(len(merged) < 32768 and b"\0" not in merged, "unexpected script extent")
        scripts[path] = merged
        if path == SINK:
            keywords = [line.split(b":", 1)[1].strip() for line in data.splitlines()
                        if line.startswith(b"KeyWord:")]
            require(len(set(keywords)) == len(keywords) == 3 and all(
                0 < len(k) < 64 and b"\0" not in k and merged.count(b"KeyWord:" + k + b"|") == 1
                for k in keywords), "keyword binding")
        if path.startswith("chatroom/"):
            fields = re.findall(rb"^EVENT:([^\r\n]*)", data, re.M)
            charge = re.findall(rb"^DelStone:([^\r\n]*)", data, re.M)
            own = f"ITEM={ticket(path)}".encode()
            if ticket(path) > 2524:
                require(fields == [b"LV<11,DR<11,DR=77,DR=777", own, b"LV>10"]
                        and charge == [b"LV*3"], "ticket conditions")
            else:
                require(fields == [b"LV>0", own] and not charge, "return conditions")
    return raw, scripts, keywords


class RemainingProbe(HandoffProbe):
    display_numbers = (33, 36, 1149)

    def reset(self, script, bag, failure=None):
        super().reset(script, bag, failure)
        self.writes, self.prices, self.fields = [], [], set()
        if self.word:
            self.write(RAM + 128, self.word + b"\0")

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("_CHAR_getInt", "__CHAR_setInt", "_CHAR_getMaxHaveGold", "_sprintf"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected caller")
        if name == "_CHAR_getInt" and b in (8, 9):
            require(a == PERSON, "actor identity")
            self.fields.add(b)
            value = self.level if b == 8 else self.gold
        elif name == "__CHAR_setInt":
            require(c == PERSON and d == 9 and 0 <= e <= 100000, "unexpected character write")
            self.writes.append(e)
            self.gold, value = e, 1
        elif name == "_CHAR_getMaxHaveGold":
            require(a == PERSON, "actor identity")
            value = 100000
        elif name == "_sprintf" and not re.fullmatch(rb"[A-Za-z]+%d", self.string(b)) and (
                re.findall(rb"%[0-9]*[A-Za-z]", self.string(b)) in ([b"%d"], [b"%8d"])):
            require(c in self.display_numbers, "unrecognized display number")
            self.prices.append(c)
            self.write(a, b"\0")
            value = 0
        else:
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def step(self, *args):
        phase, post, work = self.call(*args)
        phase.update(prices=self.prices, writes=self.writes, fields=sorted(self.fields))
        return phase, post, work


def observe(probe, script, words, case):
    probe.level, probe.gold = case.level, case.gold
    original = inventory(case.ids)
    bag, work, header, reply = original, {}, None, None
    phases, decline = [], None
    for _ in range(5):
        idx = case.keyword if reply is None else case.late_word
        probe.word = words[idx - 1] if idx else b""
        final = header == [0, 1, 430]
        if final and case.changed is not None:
            bag = inventory(case.changed)
        before = bag
        phase, bag, work = probe.step(script, bag, work, header, reply, case.failure if final else None)
        phases.append(phase)
        header = phase["header"]
        if not header:
            break
        require(before == bag and not any(phase[k] for k in ("cleared", "requested", "inserted", "writes")),
                "effect before closure")
        if header == [0, 12, 235]:
            require(decline is None, "repeated prompt")
            probe.word = b""
            decline, unchanged, _ = probe.step(script, bag, work, header, 8)
            require(unchanged == bag and not any(decline[k] for k in
                    ("header", "cleared", "requested", "retired", "inserted", "writes")), "decline effect")
            reply = 4
        elif header in ([0, 1, 430], [0, 1, 231], [0, 4, 231]):
            reply = header[1]
        else:
            raise ValueError(f"unreviewed numeric window {header}")
    else:
        raise ValueError("conversation not closed")
    require(case.failure is None or any(p["requested"] for p in phases), "failure not reached")
    require(case.changed is None or any(p["header"] == [0, 1, 430] for p in phases), "unused change")
    return dict(phases=phases, decline=decline, post=slots(bag), gold=probe.gold)


def measure(probe, data, words, path):
    return {v.tag: observe(probe, data, words, v) for v in vectors(path)}


def run(root):
    from tools.stoneage_quest_exchange_remaining_items import run as measure_items
    from tools.stoneage_quest_exchange_remaining import collect
    report = source_report()
    raw, scripts, words = sources(root, report)
    probe = RemainingProbe(raw, symbols(raw))
    rows = {p: measure(probe, script, words, p) for p, script in scripts.items()}
    return collect(report, measure_items(root), rows)


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_remaining import serialize
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(serialize(run(parser.parse_args().root)))
