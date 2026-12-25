"""Offline dialogue observations for the seven pinned exchange parameter files.

Only the numeric window header is retained. No window payloads, live players,
network transport or persistent character state. All responses are synthetic.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct

from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_comparison import ORDINALS, PATHS, _base
from tools.stoneage_quest_exchange_probe import (
    EXE_EXPECTED_SHA, NPC, PERSON, RAM, Probe, digest, sources, symbols,
)


class WindowProbe(Probe):
    responses = frozenset((1, 4, 8))
    terminals = frozenset(("return",))
    native_functions = Probe.native_functions | {
        "_NPC_ExChangeManTalked", "_NPC_ExChangeManWindowTalked", "_NPC_MsgDisp", "_NPC_EventAdd",
    }

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name is None:
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        if name in self.native_functions:
            if name in ("_NPC_MsgDisp", "_NPC_AcceptDel", "_NPC_EventAdd"):
                self.modes.append([name[5:], c])
            return super().visit(cpu, pc, size, user)
        require(ret in self.allowed, "unexpected callback site")
        if name == "_getfdFromCharaIndex":
            require(a == PERSON, "display actor")
            result = 3
        elif name == "_CHAR_getInt" and b == 54:
            require(a == PERSON, "actor field")
            result = 1
        elif name in ("_NPC_Util_isFaceToFace", "_NPC_Util_isFaceToChara", "_NPC_Util_CharDistance"):
            require({a, b} == {NPC, PERSON}, "interaction identities")
            result = 1
        elif name == "_lssproto_WN_send":
            require(a == 3, "window target")
            self.windows.append([b, c, d])
            result = 0
        elif name == "_sprintf" and re.fullmatch(rb"[A-Za-z]+%d", self.string(b)):
            # Indexed message lookup depends on the formatted key, not on
            # display contents. Never substitute an empty key here.
            require(c < 1000, "unexpected key index")
            key = self.string(b) % c
            self.write(a, key + b"\0")
            result = len(key)
            self.key_count += 1
        elif name == "_sprintf":
            require(re.findall(rb"%[A-Za-z]", self.string(b)) == [b"%s"], "unknown display format")
            return super().visit(cpu, pc, size, user)
        elif name == "_atoi" and not self.string(a):
            self.empty_numbers += 1
            result = 0
        elif name == "_NPC_EventCheckFlg" and b == 0:
            require(a == PERSON and self.empty_numbers, "non-default flag without empty input")
            self.zero_flags += 1
            result = 0
        else:
            super().visit(cpu, pc, size, user)
            if name == "_ITEM_makeItemAndRegist" and self.failure != "factory":
                # The carrier's pre-registration sample has integer field 8 = 1.
                handle = cpu.reg_read(self.ax)
                require(self.items[handle] == (a, 0), "unexpected item stub")
                self.items[handle] = (a, 1)
            return
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def phase(self, script, bag, *, work=None, header=None, response=None, failure=None):
        # Only work integers and the supplied inventory cross a callback.
        # No previous stack bytes, pending calls or CPU registers are carried.
        self.reset(script, bag, failure)
        self.results.update({"_NPC_AcceptDel": [], "_NPC_EventAdd": []})
        self.modes, self.windows = [], []
        self.key_count = self.empty_numbers = self.zero_flags = 0
        if response is None:
            require(work is None and header is None, "unexpected state at talk")
            self.invoke("_NPC_ExChangeManTalked", NPC, PERSON, RAM + 128, 0)
        else:
            require(work and header and type(response) is int and response in self.responses and response & header[1],
                    "response outside the observed window")
            self.work = dict(work)
            self.invoke("_NPC_ExChangeManWindowTalked", NPC, PERSON, header[2], response, RAM + 128)
        require(self.boundary in self.terminals, "callback did not return")
        require(len(self.windows) <= 1, "multiple sends in one callback")
        require(all(who == PERSON and field in (87, 88, 89) for who, field in self.work),
                "unexpected work field")
        return dict(header=self.windows[0] if self.windows else None, modes=self.modes,
                    work=[self.work.get((PERSON, i), 0) for i in (87, 88, 89)],
                    checks=self.checked, returns={k[5:]: v for k, v in self.results.items() if v},
                    formatted_keys=self.key_count, empty_numbers=self.empty_numbers,
                    zero_flags=self.zero_flags, cleared=self.removed, retired=self.ended,
                    requested=self.requested, inserted=self.added, before_add=self.before_add,
                    deletion_flags=self.breaks)

    def reply(self, script, bag, phase, value, failure=None):
        work = {(PERSON, i): v for i, v in enumerate(phase["work"], 87)}
        return self.phase(script, bag, work=work, header=phase["header"], response=value, failure=failure)


def bag_for(state):
    return {5 + i: (v.item_id, 1) for i, v in enumerate(state.items)}


def paths(probe, script, initial, at_first=None, at_last=None, failure=None):
    start = probe.phase(script, initial)
    first = initial if at_first is None else at_first
    if start["header"] == [0, 1, 231]:
        require(at_last is None and failure is None, "no second window for this sample")
        return [start, None, probe.reply(script, first, start, 1), None]
    cancel = probe.reply(script, initial, start, 8)
    middle = probe.reply(script, first, start, 4)
    last = first if at_last is None else at_last
    end = probe.reply(script, last, middle, 1, failure) if middle["header"] else None
    return [start, cancel, middle, end]


def changes():
    """Vary only offered items, once before each possible confirmation."""
    for q, group in PATHS.items():
        for i, path in enumerate(group):
            mining = 2469 + i
            if q == "08":
                cases = [
                    ("lower", [mining]*14, [mining]*8),
                    ("higher", [mining]*8, [mining]*14),
                    ("same_section", [mining]*8, [mining]*10),
                    ("message", [mining]*14, [mining]*3),
                    ("none", [mining]*14, []),
                ]
            elif q == "17":
                combo = [2591, 2591, 2590, 2590]
                cases = [("pair", combo, combo[1:]), ("single_kind", combo, [2590]*4),
                         ("none", combo, [])]
            else:
                cases = [("extra", [2446]*10, [2446]*11), ("short", [2446]*10, [2446]*9),
                         ("empty", [2446]*10, [])]
            for scenario, old, new in cases:
                for stage in ("first", "last"):
                    if q == "17" and i == 2 and stage == "last":
                        continue
                    yield f"{q}-{i}-{scenario}-{stage}", path, old, new, stage, None
    for failure in ("factory", "insert"):
        yield f"28-0-{failure}", PATHS["28"][0], [2446]*11, [2446]*11, "last", failure


def control_rows(probe, scripts):
    def bag(ids):
        return {5 + i: (v, 1) for i, v in enumerate(ids)}

    for tag, path, old, new, stage, failure in changes():
        yield tag, paths(probe, scripts[path], bag(old), failure=failure, **{"at_" + stage: bag(new)})


def delimiter_copy(script, ordinal, key, insert):
    """Change exactly one delimiter in memory. Do not rewrite a source file."""
    require(ordinal in (6, 7, 8) and key in (b"AcceptMsg", b"ThanksMsg"), "control scope")
    blocks = script.split(b"EventEnd")
    parts = blocks[ordinal].split(b"|")
    matches = [j for j, v in enumerate(parts) if v.startswith(key)]
    require(len(matches) == 1, "ambiguous key")
    j = matches[0]
    tail = parts[j][len(key):]
    require(tail and tail.startswith(b":") != insert, "unexpected field delimiter")
    parts[j] = key + (b":" + tail if insert else tail[1:])
    blocks[ordinal] = b"|".join(parts)
    return b"EventEnd".join(blocks)


def missing_key(q, i, k):
    if q == "17" and i == 2 and k in (6, 7, 8):
        return b"AcceptMsg"
    if (q, i, k) == ("17", 1, 7):
        return b"ThanksMsg"
    return None


def check_scans(phase, repeats):
    """Collapse identical scans of the same phase, keeping no-hit distinct."""
    seq = phase["checks"]
    values = phase["returns"]["ExChangeManEventCheck"]
    n = len(seq) // repeats
    require(n and seq == list(range(n)) * repeats and len(values) == len(seq)
            and values == values[:n] * repeats and all(k == -1 for k in values[:n-1])
            and (values[n-1] == -1 or values[n-1] > 0), "inconsistent prefix")
    return [n - 1 if values[n-1] > 0 else -1, values[n-1]]


def passive(phase):
    return (not any(phase[k] for k in ("cleared", "retired", "requested", "inserted", "deletion_flags"))
            and phase["before_add"] is None
            and set(phase["returns"]) <= {"ExChangeManEventCheck"})


def check_dialogue(phases):
    start, cancel, middle, end = phases
    if start["header"] == [0, 1, 231]:
        require(start["modes"] == [["MsgDisp", 6]] and passive(start) and cancel is end is None
                and middle["header"] is None and not middle["modes"] and passive(middle)
                and not middle["checks"] and not middle["returns"] and middle["work"] == start["work"],
                "unexpected acknowledgement")
        return [check_scans(start, 2), None, None]
    require(start["header"] == [0, 12, 235] and start["modes"] == [["MsgDisp", 6]]
            and cancel["header"] is None and not cancel["modes"] and not cancel["checks"]
            and cancel["work"] == start["work"] and not cancel["returns"]
            and middle["header"] == [0, 1, 430] and middle["modes"] == [["MsgDisp", 81]]
            and middle["formatted_keys"] and all(passive(p) for p in phases[:3])
            and end and end["header"] is None, "dialogue boundary")
    called = "AcceptDel" in end["returns"]
    require(end["modes"] == [["MsgDisp", 8]] + ([["AcceptDel", 0]] if called else []),
            "unexpected final dispatcher")
    choices = [check_scans(start, 2), check_scans(middle, 1), check_scans(end, 2 if called else 1)]
    if called:
        r = end["returns"]
        require(r["EventFile"] == [choices[-1][1]] and end["deletion_flags"] == [0]
                and r["ItemFullCheck"] == r["EventDelItem"] == r["AcceptDel"] == [1]
                and r["EventAddItem"] in ([0], [1]) and end["before_add"] == len(end["cleared"]),
                "unresolved acceptance")
    else:
        require(passive(end), "effect without acceptance")
    return choices


def effects(end):
    return [end["cleared"], end["requested"], end["inserted"], end["retired"],
            end["returns"]["EventAddItem"][0], end["returns"]["AcceptDel"][0]]


def measured_cases(q, i, sections):
    for j, (state, expected) in enumerate(_base(q, i)):
        selected = next((n for n, b in enumerate(expected) if b > 0), -1)
        prefix = expected if selected < 0 else expected[:selected+1]
        yield j, bag_for(state), selected, prefix, selected in sections


def outcome(row):
    if row[3] is None:
        return "ack_only"
    return "accepted" if "AcceptDel" in row[3]["returns"] else "no_accept"


def stable(row, k, branch):
    choices = check_dialogue(row)
    require(all(c is None or c == [k, branch] for c in choices)
            and not any(v and (v["empty_numbers"] or v["zero_flags"]) for v in row),
            "unstable choice")
    return outcome(row)


def summarize(q, i, sections, prior, read_case):
    path = PATHS[q][i]
    counts, selected = Counter(), Counter()
    actual, projected, traces, inserts, removals = [], [], [], [], []
    for j, bag, k, prefix, accepted in measured_cases(q, i, sections):
        if not accepted:
            # Rejoin the previous selector digest. No response is supplied.
            row = read_case(path, j, bag, "selector")
            require(row["checked"] == list(range(len(prefix)))
                    and row["returns"] == {"ExChangeManEventCheck": prefix}
                    and not any(row[key] for key in ("removed", "added", "requested", "retired")),
                    "non-accept selector")
            projected.append([k, prefix, row["boundary"], row["message"], None])
            counts["selector_only"] += 1
            continue
        row = read_case(path, j, bag, "original")
        kind = stable(row, k, prefix[-1])
        traces.append([j, row])
        counts.update(dialogues=1, declines=int(row[1] is not None), checks=sum(
            len(p["checks"]) for p in row if p))
        counts[kind] += 1
        selected[k, kind] += 1
        final = effects(row[3]) if kind == "accepted" else None
        actual.append([j, k, prefix[-1], kind, final])
        if final is not None:
            cleared, requested, added, _, granted, _ = final
            counts.update(cleared=len(cleared), requested=len(requested), inserted=len(added),
                          partial=int(not granted and bool(added)), grant_zero=int(not granted),
                          with_clear=int(bool(cleared)))
        key = missing_key(q, i, k)
        expected_kind = {None: "accepted", b"AcceptMsg": "ack_only", b"ThanksMsg": "no_accept"}
        require(kind == expected_kind[key], "unexpected difference from independent probe")
        # Keep measured outcomes separate. Only the counterfactual projection
        # below may substitute a one-byte delimiter variant for a blocked row.
        if key:
            variant = read_case(path, j, bag, "insert", k, key)
            require(stable(variant, k, prefix[-1]) == "accepted", "insertion did not isolate difference")
            inserts.append([j, key.decode(), variant])
            final = effects(variant[3])
        elif q == "17" and i == 0 and selected[k, kind] == 1:
            for reverse_key, target in ((b"AcceptMsg", "ack_only"), (b"ThanksMsg", "no_accept")):
                variant = read_case(path, j, bag, "remove", k, reverse_key)
                require(stable(variant, k, prefix[-1]) == target, "reverse control")
                removals.append([j, reverse_key.decode(), variant])
        projected.append([k, prefix, "_NPC_MsgDisp", row[0]["modes"][0][1], final])
    require(digest(projected) == prior["effects_sha256"], "different prior projection")
    counts.update(insert_controls=len(inserts), reverse_controls=len(removals))
    return dict(group=q, script_index=i, counts=dict(counts),
                section_counts=[[*key, value] for key, value in sorted(selected.items())],
                trace_sha256=digest(traces), original_effects_sha256=digest(actual),
                counterfactual_trace_sha256=digest([inserts, removals]),
                prior_projection_sha256=digest(projected))


def compact_controls(rows):
    result = {}
    for tag, phases in rows:
        choices = check_dialogue(phases)
        require(tag not in result, "duplicate change")
        kind = outcome(phases)
        # No-hit callbacks checked every catalogued block and the trailing
        # fragment following the final EventEnd. It is not a new section.
        for phase, choice in zip((phases[0], phases[2], phases[3]), choices, strict=True):
            if choice == [-1, -1]:
                require(len(phase["checks"]) == ORDINALS[tag[:2]] + 1
                        and phase["empty_numbers"] == 2 and phase["zero_flags"] == 1,
                        "truncated no-hit callback")
        result[tag] = dict(choices=choices, outcome=kind,
                           empty_flag_checks=sum(p["zero_flags"] for p in phases if p),
                           effects=effects(phases[-1]) if kind == "accepted" else None)
    require(set(result) == {tag for tag, *_ in changes()}, "change coverage")
    return result


def collect(factory, read_case, transitions):
    from tools.stoneage_quest_exchange_initialization import BOUNDARIES, PINS, audit, read
    from tools.stoneage_quest_exchange_factory_probe import verify

    verify(factory)
    previous = json.loads(read(BOUNDARIES))
    require(EXE_EXPECTED_SHA == previous["exe_sha256"], "different executable")
    sections = {s["sha256"]: {b["ordinal"] for b in s["sections"]}
                for s in previous["inputs"]["files"] if s["focus"]}
    observations = []
    total = Counter()
    for prior in previous["observations"]:
        summary = summarize(prior["group"], prior["script_index"],
                            sections[prior["script_sha256"]], prior, read_case)
        observations.append(summary)
        total.update(summary["counts"])
    return dict(schema="stoneage.quest.exchange.windows.r1", exe_sha256=EXE_EXPECTED_SHA,
                previous_blob=PINS[BOUNDARIES], template_audit=audit(), factory=factory,
                phases=["talk", "independent_decline_if_offered", "first_response", "second_if_offered"],
                window_columns=["type", "buttons", "sequence"],
                windows=dict(confirm=[[0, 12, 235], [0, 1, 430]], acknowledge=[[0, 1, 231]]),
                responses=dict(decline=[8], confirm=[4, 1], acknowledge=[1]),
                base_counts=dict(total), observations=observations,
                choices=["initial", "first_response", "last_response"],
                choice_pair=["zero_based_ordinal_or_minus_one", "one_based_branch_or_minus_one"],
                effects=["cleared", "requested", "inserted", "retired", "add_return", "accept_return"],
                controls=compact_controls(transitions),
                limits=dict(real_client=False, network=False, player_state=False, official_deployment=False,
                            original_inventory=False, full_table=False, real_delivery=False,
                            distance_and_facing_stubbed=True, isolated_factory_experiment=True))


def run(root):
    from tools.stoneage_quest_exchange_factory_probe import run as factory_run

    raw, scripts = sources(root)
    fs = symbols(raw)
    probe, selector = WindowProbe(raw, fs), Probe(raw, fs)

    def replay(path, j, bag, mode, ordinal=None, key=None):
        script = scripts[path]
        if mode == "selector":
            return selector.run(script, bag)
        if mode != "original":
            require(mode in ("insert", "remove"), "unknown control")
            script = delimiter_copy(script, ordinal, key, mode == "insert")
        return paths(probe, script, bag)

    return collect(factory_run(root), replay, control_rows(probe, scripts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().root), sort_keys=True, indent=1))
