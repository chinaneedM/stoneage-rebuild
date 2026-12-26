"""Five CLEAN sections, with isolated reads up to a flag-clear call.

The callee never runs. Its argument is not evidence of clearing any bit or
item. Synthetic input changes between callbacks are separate test forks.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_branching as prior
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_probe import PERSON, digest, symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key, _terms
from tools.stoneage_quest_request_probe import Start, sources
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CLEANUP-20261226.json"
BLOB = "c9bc6d5c2319f23aae750312a2abf44daec1d600"
CLEAR = "_NPC_NowEndEventSetFlgCls"
OFFER = [0, 12, 237]
NOTICE = [0, 1, 231]
# Target completion bit, item added by the drift control, field 30 per branch.
TARGETS = {
    ("jaruga/event/20501ev1", 7): (19, 2465, (None,)),
    ("jaruga/event/20501ev4", 0): (18, None, (None,)),
    (prior.PATHS[21], 0): (2, 2414, (1, 8)),
    (prior.PATHS[22], 0): (2, 2415, (2, 4)),
    ("sainasu/event/event13_2", 0): (13, None, (None,)),
}
COLUMNS = ["reply", "checks", "results", "header", "stop", "clear_operand", "changes"]
LIMITS = dict(clear_return=False, flags_cleared=False, items_cleared=False, subsequent_window=False,
              field30_origin=False, native_inventory=False, player_write=False, natural_route=False,
              service_executed=False, completed=False)


def _scope():
    cat = frozen_catalogue()
    blocks = cat["source_event_blocks"]
    files = {s["path"]: s["original_sha256"] for s in cat["source_scripts"]}
    rows = {_key(b): b for b in blocks if b["raw_type"] == "CLEAN"}
    require(len(blocks) == len({_key(b) for b in blocks}) == 1349
            and rows.keys() == TARGETS.keys(), "CLEAN coverage")
    for key, b in rows.items():
        require(b["source_file_sha"] == files[key[0]] and b["source_End_found"] is True
                and b["condition_present"] is True and b["event_number_literals"] == [-1]
                and b["event_number"] == -1 and not b["end_set_flags"]
                and b["source_operations"] == {"EVENT": 1, "EventNo": 1, "TYPE": 1}, "CLEAN source")
    return rows


def _private_sources(scripts, rows):
    for key, row in rows.items():
        path, n = key
        flag, item, fields = TARGETS[key]
        lines = [s for s in scripts[path].split(b"|") if s.strip().startswith((b"TYPE:", b"EVENT:"))]
        kind, event = lines[2*n:2*n+2]
        require(kind == b"TYPE:CLEAN" and event.startswith(b"EVENT:")
                and sha256(event[6:]).hexdigest() == row["condition_expression_decoded_cp950_UTF8_sha256"],
                "private CLEAN identity")
        expected = []
        for field in fields:
            terms = [["ENDEV", "=", flag, None, None]]
            if field is not None:
                terms.extend([["ITEM", "!=", item, None, None], ["SP", "=", field.bit_length()-1, None, None]])
            expected.append(terms)
        require(_terms(event[6:].decode("ascii")) == expected, "unexpected CLEAN terms")


class _ClearCall(Exception):
    pass


class _Probe(prior.BranchProbe):
    allowed_flags = frozenset((2, 6, 13, 17, 18, 19))

    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) == CLEAR:
            cpu.emu_stop()
            caller, actor, operand = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp), 12))
            require(pc not in self.allowed and caller in self.allowed and actor == PERSON
                    and not self.pending, "unbound clear call")
            raise _ClearCall(operand)
        return super().visit(cpu, pc, size, user)


def _phase(probe, script, state, work=None, header=None, reply=None):
    bag, _ = probe.start(state)
    before = probe.state(bag)
    operand = None
    try:
        row, post, carry = probe.step(script, bag, work or {}, header, reply, None)
        result, stop = row["header"], row["stop"]
    except _ClearCall as exc:
        require(header == OFFER and reply == 4 and not probe.windows
                and probe.boundary is None, "clear without affirmative response")
        post = {slot: probe.items[handle] for slot, handle in probe.slots.items()}
        result, stop, carry, operand = None, CLEAR, None, exc.args[0]
    require(probe.state(post) == before and probe.gold == probe.fixture_gold
            and not any((probe.ops, probe.writes, probe.prices, probe.removed, probe.requested,
                         probe.added, probe.ended)), "change before cleanup boundary")
    return [reply, probe.checked, probe.results["_NPC_ExChangeManEventCheck"],
            result, stop, operand, probe.ops], carry


def _inputs(key, guarded):
    flag, item, _ = TARGETS[key]
    if not guarded:
        return Start(end=(flag,)), {}
    initial = Start((2479,), now=(6,), end=tuple(sorted((flag, 17))))
    changed = {"without_flag": replace(initial, end=(17,))}
    if item:
        changed["with_item"] = replace(initial, ids=initial.ids + (item,))
    return initial, changed


def _measure(probe, script, key, field, guarded):
    probe.field30 = field
    state, drifts = _inputs(key, guarded)
    opening, work = _phase(probe, script, state)
    require(opening[3] == OFFER, "unexpected offer")
    phases = dict(open=opening)
    phases["decline"], _ = _phase(probe, script, state, work, opening[3], 8)
    for label, changed in drifts.items():
        stale, next_work = _phase(probe, script, changed, work, opening[3], 4)
        require(stale[3] == NOTICE, "drift did not lead to notice")
        phases[label] = stale
        phases[label + "_close"], _ = _phase(probe, script, changed, next_work, stale[3], 1)
        phases[label + "_fresh"], _ = _phase(probe, script, changed)
    phases["confirm"], _ = _phase(probe, script, state, work, opening[3], 4)
    return phases


def _expected(key, branch, guarded):
    flag, item, _ = TARGETS[key]
    scan = [0, 3, 5, 6, 7] if flag == 19 else [0]
    decisions = [-1]*(len(scan)-1) + [branch]
    phases = dict(open=[None, scan*2, decisions*2, OFFER, "return", None, []],
                  decline=[8, [], [], None, "return", None, []],
                  confirm=[4, scan, decisions, None, CLEAR, flag, []])
    if guarded:
        count = {19: 10, 2: 3}.get(flag, 1)
        # The final negative scan on a stale reply is not a catalogue section.
        phases.update(without_flag=[4, list(range(count+1)), [-1]*(count+1), NOTICE, "return", None, []],
                      without_flag_close=[1, [], [], None, "return", None, []],
                      without_flag_fresh=[None, list(range(count)), [-1]*count, None, "_rand", None, []])
        if item:
            phases.update(with_item=[4, [0, 3], [-1, 1 if flag == 19 else -1], NOTICE, "return", None, []],
                          with_item_close=[1, [], [], None, "return", None, []])
            phases["with_item_fresh"] = ([None, [0, 3]*2, [-1, 1]*2, [0, 4, 231], "return", None, []]
                                         if flag == 19 else [None, [0], [-1], None, "_rand", None, []])
    return phases


def _build(root=None):
    rows = _scope()
    old = prior.load_report()["observations"]["2"]["clean"]
    if root is not None:
        raw, scripts = sources(root, [k[0] for k in rows])
        _private_sources(scripts, rows)
        probe = _Probe(raw, symbols(raw))
    entries, inputs, retained = [], [], set()
    for key, source in sorted(rows.items()):
        path, n = key
        flag, _, fields = TARGETS[key]
        cases = []
        for branch, field in enumerate(fields, 1):
            if field is not None:
                require(prior.PATHS[prior.ORDERS[field][-1]] == path and
                        old[str(field)] == [[n, branch], OFFER, "return", True], "prior CLEAN choice")
                retained.add(str(field))
            for guarded in (False, True):
                initial, drifts = _inputs(key, guarded)
                inputs.append([path, n, field, asdict(initial), {k: asdict(s) for k, s in drifts.items()}])
                phases = _expected(key, branch, guarded)
                if root is not None:
                    actual = _measure(probe, scripts[path], key, field, guarded)
                    require(digest(actual) == digest(phases), "private CLEAN projection")
                cases.append(dict(branch=branch, field30=field, guarded=guarded, phases=phases))
        entries.append(dict(script=path, ordinal=n, status="clear_call_stop", flag=flag,
                            section=source["source_section_decoded_cp950_normalized_UTF8_sha256"],
                            condition=source["condition_expression_decoded_cp950_UTF8_sha256"], cases=cases))
    require(retained == old.keys(), "prior opening coverage")
    runs = [c["phases"] for e in entries for c in e["cases"]]
    summary = dict(sections=len(entries), groups=sum(len(v[2]) for v in TARGETS.values()),
                   prior_openings=len(retained), openings=len(runs), declines=len(runs),
                   clear_stops=sum(r["confirm"][4] == CLEAR for r in runs),
                   without_flag=sum("without_flag" in r for r in runs),
                   with_item=sum("with_item" in r for r in runs),
                   callbacks=sum(map(len, runs)), early_changes=0)
    return dict(schema="stoneage.quest.request-cleanup.r1", carrier_sha256=CARRIER,
                catalogue_blob=CATALOGUE_BLOB, branching_blob=prior.BLOB, inputs_sha256=digest(inputs),
                columns=COLUMNS, summary=summary, entries=entries, entries_sha256=digest(entries),
                limits=LIMITS.copy())


def report(root=None):
    result = _build(root)
    require(serialize(result) == serialize(_load(NAME, BLOB))
            and git_blob((serialize(result) + "\n").encode()) == BLOB, "CLEAN receipt")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
