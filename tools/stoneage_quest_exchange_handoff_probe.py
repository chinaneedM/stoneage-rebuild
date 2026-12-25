"""Private offline handoff probes. Emit numeric outcomes, never window contents.

Retain the work integers across page, decision, final response and follow-up.
The inventory and event flags are explicit substitutes. Stop at a random
fallback instead of synthesizing a default message or continuing its effects.
"""
import argparse
from itertools import combinations, permutations
import json
from pathlib import Path
import struct

from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_handoff_sources import UPSTREAM, cases, source_report
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, PERSON, symbols
from tools.stoneage_quest_exchange_window import WindowProbe
from tools.stoneage_transport_usage_probe import merge_file


def sources(root, selected):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    catalogue = {r["path"]: r for r in frozen_catalogue()["source_scripts"]}
    scripts = {}
    for ref in [c.path for c in selected] + [UPSTREAM]:
        row = catalogue[ref]
        name = "data/npc/" + ref
        checked(root, name, (row["original_size"], row["original_sha256"]))
        s = merge_file(root / name)
        require(len(s) < 32768 and b"\0" not in s and b"Break" not in s, "unexpected parameter shape")
        scripts[ref] = s
    return raw, scripts


class HandoffProbe(WindowProbe):
    responses = WindowProbe.responses | {32}
    terminals = WindowProbe.terminals | {"_rand"}

    def reset(self, script, bag, failure=None):
        super().reset(script, bag, failure)
        self.work.update(self.carry)
        self.flags = set()

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name in ("_NPC_NowEventCheckFlg", "_NPC_EventCheckFlg"):
            sp = cpu.reg_read(self.sp)
            ret, actor, flag = struct.unpack("<3I", cpu.mem_read(sp, 12))
            if flag not in (0, 0xffffffff):
                require(ret in self.allowed and actor == PERSON
                        and flag in (1, 23, 24, 25, 26, 87), "unexpected event condition")
                self.flags.add((name[5:], flag))
                cpu.reg_write(self.ax, 0)
                cpu.reg_write(self.sp, sp + 4)
                cpu.reg_write(self.ip, ret)
                return
        super().visit(cpu, pc, size, user)

    def call(self, script, bag, work=None, header=None, response=None, failure=None):
        self.carry = dict(work or {})
        if header is None:
            require(response is None and failure is None, "reject unsolicited input")
            result = self.phase(script, bag)
        else:
            result = self.phase(script, bag, work=work, header=header, response=response, failure=failure)
        result.update(stop=self.boundary, flags=sorted(self.flags), response=response)
        # Map the actual simulated handles left by the callbacks back to
        # physical slots. Do not reconstruct the result from DelItem.
        post = {slot: self.items[handle] for slot, handle in sorted(self.slots.items())}
        return result, post, dict(self.work)


def inventory(ids):
    return {5 + i: (v, 1) for i, v in enumerate(ids)}


def slots(bag):
    require(all(v[1] == 1 for v in bag.values()), "non-unit item")
    return [[k, v[0]] for k, v in sorted(bag.items())]


def experiment(probe, script, bag, *, change=None, failure=None, carry=None, reopen=False):
    """Follow only offered buttons. Decline is a separate fork of the decision."""
    phases = []
    work = dict(carry or {})
    header = response = None
    declined = None
    for _ in range(4):
        if change is not None and response == change[0]:
            bag = change[1]
        before = bag
        phase, bag, work = probe.call(script, before, work, header, response,
                                      failure if response == 1 else None)
        phases.append(phase)
        header = phase["header"]
        if header is None:
            break
        require(before == bag and not any(phase[k] for k in ("requested", "retired", "cleared", "inserted")),
                "effect before reply")
        if header == [0, 32, 235]:
            response = 32
        elif header == [0, 12, 235]:
            require(declined is None, "repeated decision")
            declined, unchanged, _ = probe.call(script, bag, work, header, 8)
            require(unchanged == bag and not declined["header"] and not declined["modes"]
                    and not any(declined[k] for k in ("cleared", "retired", "requested", "inserted")),
                    "decline had effects")
            response = 4
        elif header == [0, 1, 430]:
            response = 1
        else:
            require(header == [0, 4, 231], "unknown window header")
            response = 4
    else:
        raise ValueError("unclosed conversation")
    require(change is None or any(p["response"] == change[0] for p in phases), "unused change")
    require(failure is None or (phases[-1]["requested"] and not phases[-1]["inserted"]),
            "unused failure")
    result = dict(phases=phases, decline=declined, post=slots(bag))
    if reopen:
        opening, unchanged, _ = probe.call(script, bag, work)
        require(unchanged == bag and not opening["requested"] and not opening["cleared"], "reopen effect")
        result["reopen"] = opening
    return result, bag, work


def variant(script, ordinal):
    # In-memory comparison with the earlier Break observation only.
    blocks = script.split(b"EventEnd")
    require(b"Break" not in script and blocks[ordinal].count(b"DelItem:") == 1, "invalid control")
    blocks[ordinal] = blocks[ordinal].replace(b"DelItem:", b"Break:1|DelItem:")
    return b"EventEnd".join(blocks)


def vectors(case):
    ids = tuple(i for i, n in case.required for _ in range(n))
    yield "baseline", ids, None, None
    for n, other in enumerate(permutations(ids)):
        if other != ids:
            yield f"order-{n}", other, None, None
    for n in range(len(ids)):
        for j, subset in enumerate(combinations(ids, n)):
            yield f"subset-{n}-{j}", subset, None, None
    for count in (14, 15):
        yield f"capacity-{count}", (ids*15)[:count], None, None
    for i in ids:
        yield f"duplicate-{i}", ids + (i,), None, None
        for step in ((32, 4, 1) if case.report == "11" else (4, 1)):
            changed = inventory(ids)
            del changed[5 + ids.index(i)]
            yield f"remove-{i}-at-{step}", ids, (step, changed), None
    for item in (case.credit[0],) + ((2401,) if 1982 in ids else ()):
        yield f"present-{item}", ids + (item,), None, None
        yield f"arrive-{item}", ids, (1, inventory(ids + (item,))), None
    if 1982 in ids:
        yield "both-earlier", ids + (1984, 2401), None, None
    for failure in ("factory", "insert"):
        yield failure, ids, None, failure
    yield "control", ids, None, None


def measure_case(probe, script, case):
    results = {}
    for tag, ids, change, failure in vectors(case):
        data = variant(script, case.ordinal) if tag == "control" else script
        results[tag], _, _ = experiment(probe, data, inventory(ids), change=change,
                                         failure=failure, reopen=tag == "baseline")
    return results


def measure_links(probe, scripts, downstream, counts):
    """The second opening inherits the first result, including the work fields."""
    links = {}
    for count in counts:
        first, bag, work = experiment(probe, scripts[UPSTREAM], inventory([2446] * count))
        second, _, _ = experiment(probe, scripts[downstream], bag, carry=work, reopen=True)
        links[str(count)] = [first, second]
    return links


def measure(root):
    from tools.stoneage_quest_exchange_handoff_items import run
    selected = cases()
    raw, scripts = sources(root, selected)
    probe = HandoffProbe(raw, symbols(raw))
    rows = [measure_case(probe, scripts[c.path], c) for c in selected]
    links = measure_links(probe, scripts, selected[-1].path, source_report()["upstream"]["observed_counts"])
    return run(root), rows, links


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_handoff import collect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(collect(*measure(parser.parse_args().root)), sort_keys=True, indent=1))
