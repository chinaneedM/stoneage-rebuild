"""Private PC callback observations for seven held sections. No game entry point.

Verified parameters are read locally. Only numeric projections leave this
diagnostic. All inventories, roster handles and item services are substitutes.
Roster controls stop at the opening and never accept an exchange.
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
from tools.stoneage_quest_exchange_remaining_probe import BOY, MARY, RemainingProbe
from tools.stoneage_quest_exchange_window import delimiter_copy, missing_key

B, C = "jaruga/event/bait_03b2", "jaruga/event/bait_03c2"
RANCH = (B, C)
TARGETS = {B: (7,), C: (6, 7, 8), BOY: (0,), MARY: (0, 1)}
BASE = {6: (2591, 2591), 7: (2591, 2590, 2590), 8: (2590,) * 4}
OFFER, ACK, FINAL = [0, 12, 235], [0, 1, 231], [0, 1, 430]


@dataclass(frozen=True)
class Case:
    ordinal: int
    tag: str
    ids: tuple
    when: int = 0
    changed: tuple | None = None
    failure: str | None = None
    delimiter: bool = False


def cases(path):
    for n in TARGETS[path]:
        ids = BASE[n] if path in RANCH else ((2248,) if path == BOY else (18562 - n,))
        yield Case(n, "same", ids)
        if path in RANCH:
            overlap = {6: (2590,) * 4 + BASE[6], 7: (2590,) * 4 + (2591,), 8: BASE[8] + (2594,)}
            yield Case(n, "overlap", overlap[n])
            yield Case(n, "full", ids + (2479,) * (15 - len(ids)))
            for failure in (None, "factory", "insert"):
                yield Case(n, "separator-" + (failure or "ok"), ids, failure=failure, delimiter=True)
            for when in ((1, 2) if path == B else (1,)):
                for k, other in BASE.items():
                    if k != n:
                        yield Case(n, f"shift-{when}-{k}", ids, when, other)
                yield Case(n, f"lost-{when}", ids, when, ())
                yield Case(n, f"message-{when}", ids, when, (2595,))
            if path == B:
                for k in (6, 8):
                    yield Case(k, "into-seven", BASE[k], 2, ids)
                    for failure in ("factory", "insert"):
                        yield Case(n, f"shift-{k}-{failure}", ids, 2, BASE[k], failure)
        else:
            target = (2253,) if path == BOY else (18561 + n,)
            yield Case(n, "duplicate", ids * 2)
            yield Case(n, "full-many", ids * 15)
            yield Case(n, "one-free-after-clear", (2479,) * 14 + ids)
            yield Case(n, "two-free-after-clear", (2479,) * 13 + ids)
            for failure in ("factory", "insert"):
                yield Case(n, failure, ids, failure=failure)
            for when in (1, 2):
                yield Case(n, f"lost-{when}", ids, when, ())
                yield Case(n, f"switch-{when}", ids, when, target)
        if path == BOY:
            yield Case(n, "reverse-all", tuple(range(2253, 2247, -1)))
        if path == MARY and n == 0:
            yield Case(n, "both-reversed", (18561, 18562))
            yield Case(n, "other-remains", (18562,) + (18561,) * 14)


def guards(path):
    """Vary the earlier predicates separately from the original item windows."""
    ref, code = (2595, 559) if path == B else (2596, 558)
    wrong = 558 if path == B else 559
    for tag, extra, count, number, attr, level in (
            ("certificate", (ref,), 0, code, 0, 1),
            ("no-certificate", (), 1, code, 0, 1),
            ("different-certificate", (2594,), 1, code, 0, 1),
            ("other-number", (ref,), 1, wrong, 0, 1),
            ("level-zero", (ref,), 1, code, 0, 0),
            ("field-67", (ref,), 1, code, 1, 1),
            ("one", (ref,), 1, code, 0, 1),
            ("two", (ref,), 2, code, 0, 1),
            ("three", (ref,), 3, code, 0, 1),
            ("four", (ref,), 4, code, 0, 1),
            ("five", (ref,), 5, code, 0, 1),
            ("one-plus-four", (ref,) + (2589,) * 4, 1, code, 0, 1)):
        yield tag, BASE[7] + extra, count, number, attr, level
    yield "five-without-2590", BASE[6] + (ref,), 5, code, 0, 1


class PendingProbe(RemainingProbe):
    word, level, gold = b"", 1, 99
    roster = ()

    def reset(self, *args):
        super().reset(*args)
        self.reads_pet = []

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if self.roster and name in ("_CHAR_getCharPet", "_CHAR_getInt"):
            sp = cpu.reg_read(self.sp)
            ret, a, b = struct.unpack("<3I", cpu.mem_read(sp, 12))
            require(ret in self.allowed, "unknown pet caller")
            if name == "_CHAR_getCharPet":
                require(a == PERSON and b < 5, "roster lookup")
                value = 501 + b if b < len(self.roster) else 0xffffffff
            elif 501 <= a < 501 + len(self.roster):
                require(b in (8, 53, 67), "unreviewed roster field")
                self.reads_pet.append([a - 501, b])
                value = self.roster[a - 501][b]
            else:
                return super().visit(cpu, pc, size, user)
            cpu.reg_write(self.ax, value)
            cpu.reg_write(self.sp, sp + 4)
            cpu.reg_write(self.ip, ret)
            return
        super().visit(cpu, pc, size, user)

    def stage(self, script, bag, work, header=None, reply=None, failure=None):
        phase, post, work = self.step(script, bag, work, header, reply, failure)
        phase["pet_reads"] = self.reads_pet
        require(not phase["writes"] and not phase["prices"] and self.gold == 99,
                "unexpected wallet effect")
        if header != FINAL:
            require(post == bag and not any(phase[k] for k in ("cleared", "retired", "requested", "inserted")),
                    "action outside final response")
        if phase["stop"] != "return":
            require(header is None and _selected(phase) == [-1, -1] and phase["stop"] == "_rand",
                    "unreviewed boundary")
        return phase, post, work


def guard_rows(probe, path, script):
    for tag, ids, count, code, attr, level in guards(path):
        probe.roster = ({53: code, 67: attr, 8: level},) * count
        try:
            row, _, _ = probe.stage(script, inventory(ids), {})
            yield [tag, _selected(row), row["header"], sorted({f for _, f in row["pet_reads"]}), digest(row)]
        finally:
            probe.roster = ()


def session(probe, path, script, case):
    if case.delimiter:
        idx = 1 if path == B else 2
        key = missing_key("17", idx, case.ordinal)
        script = delimiter_copy(script, case.ordinal, key, True)
    bag, work = inventory(case.ids), {}
    header = reply = cancel = None
    phases = []
    for i in range(4):
        if case.when and i == case.when:
            bag = inventory(case.changed)
        failure = case.failure if header == FINAL else None
        row, bag, work = probe.stage(script, bag, work, header, reply, failure)
        phases.append(row)
        header = row["header"]
        if not header:
            break
        if header == OFFER:
            require(i == 0, "repeated offer")
            cancel, _, _ = probe.stage(script, bag, work, header, 8)
            require(cancel["header"] is None and not cancel["checks"] and not cancel["modes"],
                    "decline did not close")
            reply = 4
        else:
            require(header in (ACK, FINAL), "unexpected reply mask")
            reply = 1
    else:
        raise ValueError("unclosed exchange")
    require(case.when < len(phases) and (not case.failure or any(p["requested"] for p in phases)),
            "unused input or fault")
    reopen, _, _ = probe.stage(script, bag, work)
    return dict(phases=phases, cancel=cancel, post=slots(bag), reopen=reopen)


def project(case, result):
    phases, reopen = result["phases"], result["reopen"]
    headers = [p["header"] for p in phases[:-1]]
    require(headers in ([ACK], [OFFER, FINAL], [OFFER, FINAL, ACK])
            and not phases[-1]["header"] and all(p["stop"] == "return" for p in phases)
            and [p["response"] for p in phases] == [None] + [4 if h == OFFER else 1 for h in headers],
            "invalid response sequence")
    if headers[-1] == ACK:
        require(not phases[-1]["checks"] and not phases[-1]["modes"]
                and not phases[-1]["returns"], "acknowledgement re-entered exchange")
    for i, phase in enumerate(phases):
        if phase["requested"]:
            require(i == 2 and phase["before_add"] == len(phase["cleared"])
                    and phase["deletion_flags"] == [0], "assignment before final check")
    def events(key):
        return [v for p in phases for v in p[key]]
    def status(name):
        values = [v for p in phases for v in p["returns"].get(name, [])]
        require(len(values) <= 1, "duplicate effect")
        return values[0] if values else None
    return [case.ordinal, case.tag, [_selected(p) for p in phases],
            [p["header"][2] for p in phases if p["header"]], result["cancel"] is not None,
            status("ItemFullCheck"), status("AcceptDel"), status("EventAddItem"),
            events("cleared"), events("requested"), events("inserted"), result["post"],
            [_selected(reopen), reopen["header"], reopen["stop"]]]


def verified_inputs(root):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    refs = frozen_catalogue()
    index = {r["path"]: r for r in refs["source_scripts"]}
    sites = {r["create_source_path"]: r["create_source_sha"] for r in refs["source_creation_references"]
             if r["original_script_path"] in TARGETS}
    require(sites.keys() == {"jaruga/event/bait01.create", "poru/poru01.create", "poru/poru02.create"},
            "create coverage")
    for k, length in zip(("jaruga/event/bait01.create", "poru/poru01.create", "poru/poru02.create"),
                         (1214, 5146, 3204), strict=True):
        checked(root, "data/npc/" + k, (length, sites[k]))
    scripts = {}
    for path in TARGETS:
        info = index[path]
        data = checked(root, "data/npc/" + path, (info["original_size"], info["original_sha256"]))
        stream = b""
        for line in data.splitlines():
            if stream and not stream.endswith(b"|"):
                stream += b"|"
            stream += line
        require(len(stream) < 32768 and b"\0" not in stream, "script extent")
        scripts[path] = stream
    return raw, scripts


def measure(probe, path, script):
    batch = list(cases(path))
    checks = list(guard_rows(probe, path, script)) if path in RANCH else []
    sessions = [session(probe, path, script, case) for case in batch]
    profile = [[asdict(c) for c in batch], list(guards(path)) if path in RANCH else []]
    return dict(path=path, inputs_sha256=digest(profile), trace_sha256=digest(sessions), guards=checks,
                rows=[project(c, s) for c, s in zip(batch, sessions, strict=True)])


def run(root):
    from tools.stoneage_quest_exchange_pending import collect
    from tools.stoneage_quest_exchange_pending_birth import private_check
    raw, scripts = verified_inputs(root)
    private_check(root)
    probe = PendingProbe(raw, symbols(raw))
    return collect([measure(probe, p, scripts[p]) for p in TARGETS])


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_pending import serialize
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(serialize(run(parser.parse_args().root)))
