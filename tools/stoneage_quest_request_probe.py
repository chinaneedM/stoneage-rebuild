"""Offline PC task-window observations on pinned user-supplied parameters.

Only the isolated callbacks execute. Actor integers, flags, inventory handles
and item creation are controlled. No process entry, player files or UI text.
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import struct

from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_handoff_probe import inventory, slots
from tools.stoneage_quest_exchange_inputs import EXPECTED, check_setup, checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, PERSON, digest, symbols
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_remaining_probe import RemainingProbe

LEFT, RIGHT = ("sainasu/event/event03_" + i for i in ("1", "2"))
ORDER = (RIGHT, LEFT, LEFT, RIGHT)
READ = {"_NPC_EventCheckFlg": "end", "_NPC_NowEventCheckFlg": "now"}
WRITE = {"_NPC_NowEventSetFlg": "take", "_NPC_NowEventSetFlgCls": "clear",
         "_NPC_EventSetFlg": "finish"}
ITEM = {"__CHAR_setItemIndex": "remove", "_ITEM_makeItemAndRegist": "create",
        "_CHAR_addItemSpecificItemIndex": "insert"}
FOCUS = frozenset((3, 5))


def sources(root, paths):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    refs = {r["path"]: r for r in frozen_catalogue()["source_scripts"]}
    scripts = {}
    for path in sorted(set(paths)):
        ref = refs[path]
        data = checked(root, "data/npc/" + path, (ref["original_size"], ref["original_sha256"]))
        merged = b""
        for line in data.splitlines():
            if merged and not merged.endswith(b"|"):
                merged += b"|"
            merged += line
        require(0 < len(merged) < 32768 and b"\0" not in merged, "parameter extent")
        scripts[path] = merged
    return raw, scripts


@dataclass(frozen=True)
class Start:
    ids: tuple = ()
    now: tuple = ()
    end: tuple = ()
    level: int = 1
    field17: int = 20


STARTS = (Start(), Start((2416,), (3,)), Start(end=(3,)), Start((2423,), (5,), (3,)))


class RequestProbe(RemainingProbe):
    native_functions = RemainingProbe.native_functions | {"_NPC_RequestMain", "_NPC_AcceptMain"}
    word = b""
    allowed_flags = FOCUS
    fixture_gold = 99

    def start(self, state):
        self.level, self.gold, self.field17 = state.level, self.fixture_gold, state.field17
        self.now, self.end = set(state.now), set(state.end)
        require(not self.now & self.end and self.now | self.end <= self.allowed_flags, "invalid flag input")
        return inventory(state.ids), {}

    def state(self, bag):
        return [slots(bag), sorted(self.now), sorted(self.end), self.level, self.field17]

    def reset(self, *args):
        super().reset(*args)
        self.ops, self.flag_reads = [], []

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name in ITEM:
            self.ops.append([ITEM[name]])
        if name not in READ and name not in WRITE and name not in ("_CHAR_getInt", "__CHAR_setInt"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unknown task callback")
        if name == "_NPC_EventCheckFlg" and b == 0 and self.empty_numbers:
            # Lost input can reach the carrier's empty fallback. Preserve the
            # previously tested empty-token boundary, not a real event zero.
            return super().visit(cpu, pc, size, user)
        if name in READ or name in WRITE:
            flag = -1 if b == 0xffffffff else b
            require(a == PERSON and (flag in self.allowed_flags or (flag == -1 and name in READ)),
                    "unreviewed task flag")
            if name in READ:
                value = int(flag in (self.now if READ[name] == "now" else self.end))
                self.flag_reads.append([READ[name], flag, value])
            else:
                self.ops.append([WRITE[name], flag])
                if WRITE[name] == "take":
                    self.now.add(flag)
                elif WRITE[name] == "clear":
                    self.now.discard(flag)
                else:
                    self.end.add(flag)
                value = 1
        elif name == "_CHAR_getInt" and b == 17:
            require(a == PERSON, "field 17 owner")
            value = self.field17
            self.fields.add(17)
        elif name == "__CHAR_setInt" and d == 17:
            require(c == PERSON and e < 100000, "field 17 write")
            self.field17, value = e, 1
            self.ops.append(["field17", e])
        else:
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        before = self.state(bag)
        row, post, work = self.step(script, bag, work, header, reply, fault)
        require(not row["writes"] and not row["prices"] and self.gold == self.fixture_gold, "wallet effect")
        if header is None or reply in (8, 32) or header[2] in (231, 238) or header[1:] == [12, 235]:
            require(not self.ops and self.state(post) == before, "unexpected early mutation")
        require(row["stop"] == "return" or (header is None and row["stop"] == "_rand"
                and _selected(row) in (None, [-1, -1])), "unreviewed boundary")
        row.update(ops=self.ops, reads=self.flag_reads, state=self.state(post))
        return row, post, work


def talk(probe, script, bag, work, *, option=4, fault=None, drift=None, decline=False):
    """Drive only offered responses. Branch off a decline without carrying it forward."""
    phases, cancelled = [], None
    header = reply = None
    for index in range(12):
        if drift is not None and drift[0] == index:
            bag = inventory(drift[1])
        apply = header in ([0, 12, 234], [0, 1, 430]) and reply in (1, 4)
        row, bag, work = probe.stage(script, bag, work, header, reply, fault if apply else None)
        phases.append(row)
        header = row["header"]
        if header is None:
            break
        require(header[0] == 0 and header[1] in (1, 4, 12, 32)
                and header[2] in (231, 232, 234, 235, 238, 430), "unknown task window")
        if header[1] == 12:
            if decline:
                require(cancelled is None and header[2] in (234, 235), "ambiguous decline")
                cancelled, post, _ = probe.stage(script, bag, work, header, 8)
                require(not cancelled["header"] and not cancelled["ops"] and post == bag, "decline result")
            reply = option
        else:
            reply = header[1]
    else:
        raise ValueError("unclosed task window")
    require(not decline or cancelled is not None, "unused decline")
    require(not fault or any(r["requested"] for r in phases), "unused fault")
    require(not drift or drift[0] < len(phases), "unused change")
    return dict(phases=phases, cancel=cancelled), bag, work


def _field_set(fields):
    require(type(fields) is list and all(type(v) is int and v >= 0 for v in fields)
            and fields == sorted(set(fields)), "invalid observed field set")
    return list(fields)


def _page_reads(phase):
    """Retain observed reads only. An omitted stream is not an empty stream."""
    fields, flags = phase.get("fields"), phase.get("reads")
    checks, groups = phase["checks"], phase["returns"].get("ExChangeManEventCheck", [])
    require(type(checks) is type(groups) is list and len(checks) == len(groups)
            and all(type(i) is int and i >= 0 for i in checks)
            and all(type(g) is int and (g == -1 or 1 <= g <= 10) for g in groups),
            "invalid page checks")
    require(phase["response"] is None or type(phase["response"]) is int, "invalid page response")
    if flags is not None:
        require(type(flags) is list and all(
            type(r) is list and len(r) == 3 and r[0] in ("now", "end")
            and type(r[1]) is int and type(r[2]) is int and r[2] in (0, 1) for r in flags),
            "invalid observed flag reads")
    # fields records a set of integers per phase. Flag reads are ordered,
    # with repeats. This trace format has no physical slot-read stream.
    return dict(response=phase["response"], checks=list(checks), groups=list(groups),
                fields=None if fields is None else _field_set(fields),
                flag_reads=None if flags is None else [list(r) for r in flags], slot_reads=None)


def compact(trace, *, reads=None):
    """Project a numeric QA trace. Default to the original receipt format."""
    require(reads in (None, "fields", "pages"), "unknown read projection")
    phases = trace["phases"]
    result = dict(selected=[_selected(p) for p in phases],
                  headers=[p["header"][1:] for p in phases[:-1]],
                  replies=[p["response"] for p in phases[1:]],
                  decline=bool(trace["cancel"]), stop=phases[-1]["stop"],
                  changes=[[i, p["ops"]] for i, p in enumerate(phases) if p["ops"]],
                  cleared=[i for p in phases for i in p["cleared"]],
                  requested=[i for p in phases for i in p["requested"]],
                  inserted=[i for p in phases for i in p["inserted"]],
                  post=phases[-1]["state"])
    if reads == "fields":
        result["fields"] = [_field_set(p.get("fields")) for p in phases]
    elif reads == "pages":
        cancel = trace["cancel"]
        require(phases[0]["response"] is None and all(type(p["response"]) is int for p in phases[1:]),
                "missing phase response")
        require(cancel is None or (cancel["response"] == 8 and cancel["stop"] == "return"
                and cancel["header"] is None and not any(cancel[k] for k in ("ops", "cleared", "requested", "inserted"))
                and any(p["header"] and p["header"][1] == 12 for p in phases)), "invalid decline branch")
        result["read_pages"] = dict(phases=[_page_reads(p) for p in phases],
                                    cancel=None if cancel is None else _page_reads(cancel))
    return result


@dataclass(frozen=True)
class Check:
    tag: str
    path: str
    start: Start
    option: int = 4
    fault: str | None = None
    drift: tuple | None = None


def checks():
    for i, (path, initial) in enumerate(zip(ORDER, STARTS, strict=True)):
        if i != 1:
            for fault in ("factory", "insert"):
                yield Check(f"{i}-{fault}", path, initial, fault=fault)
        if i in (0, 2):
            item = 2416 if not i else 2423
            yield Check(f"{i}-full", path, Start((2479,) * 15, end=initial.end))
            yield Check(f"{i}-last", path, Start((2479,) * 14, end=initial.end))
            yield Check(f"{i}-held", path, Start((item,), end=initial.end))
            yield Check(f"{i}-fills", path, initial, drift=(1, (2479,) * 15))
        else:
            for at in (1, 2):
                yield Check(f"{i}-removed-{at}", path, initial, drift=(at, ()))
                yield Check(f"{i}-double-{at}", path, initial, drift=(at, initial.ids * 2))
            for option in (4, 8):
                yield Check(f"{i}-active-{option}", ORDER[i-1], initial, option)
                missing = Start(now=initial.now, end=initial.end)
                yield Check(f"{i}-missing-{option}", ORDER[i-1], missing, option)
    yield Check("not-started", LEFT, Start())
    yield Check("zero", RIGHT, Start(level=0))
    yield Check("unflagged-3", LEFT, Start((2416,)))
    yield Check("unflagged-5", RIGHT, Start((2423,), end=(3,)))
    yield Check("no-3", LEFT, Start(now=(5,)))
    yield Check("early-5", RIGHT, Start((2423,), (5,)))
    yield Check("3-done", RIGHT, Start(end=(3,)))
    for path in (LEFT, RIGHT):
        yield Check("done-" + path[-1], path, Start((2448,), end=(3, 5)))


def measure(probe, scripts):
    traces = []
    bag, work = probe.start(STARTS[0])
    for path in ORDER:
        trace, bag, work = talk(probe, scripts[path], bag, work, decline=True)
        traces.append(trace)
    for path in (RIGHT, LEFT):
        trace, bag, work = talk(probe, scripts[path], bag, work)
        traces.append(trace)
    controls = list(checks())
    variants = []
    for c in controls:
        trace, _, _ = talk(probe, scripts[c.path], *probe.start(c.start),
                           option=c.option, fault=c.fault, drift=c.drift)
        variants.append(trace)
    return dict(main=list(map(compact, traces)), controls={c.tag: compact(row) for c, row in
                zip(controls, variants, strict=True)}, inputs_sha256=digest([asdict(c) for c in controls]),
                trace_sha256=digest([traces, variants]))


def run(root):
    from tools.stoneage_quest_request_chain import collect
    from tools.stoneage_quest_request_sites import private_check
    raw, scripts = sources(root, ORDER)
    return collect(measure(RequestProbe(raw, symbols(raw)), scripts), private_check(root))


if __name__ == "__main__":
    from tools.stoneage_quest_request_chain import serialize
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(serialize(run(parser.parse_args().root)))
