"""Isolated CLEAN helper checks with controlled, non-persistent actor fields.

The earlier caller trace stops at the operand. Here a fresh fixture invokes
only the helper and the two corresponding readers. An accepted test write
changes a dictionary. No service result is returned to the caller.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_cleanup as prior
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_probe import PERSON, Probe, digest, symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import READ, sources
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CLEANUP-FLAGS-20261226.json"
BLOB = "e51d81cae8dbb04124595a3433431cccebf8039d"
READERS = {kind: symbol for symbol,kind in READ.items()}
FIELDS = {73: "now", 67: "end"}
FLAGS = (2, 13, 18, 19)
# Mode, initially set target kinds, kinds whose test setter refuses the write.
MODES = {
    "empty": ((), ()),
    "accept_now": (("now",), ()),
    "refuse_only_now": (("now",), ("now",)),
    "accept_end": (("end",), ()),
    "refuse_end": (("end",), ("end",)),
    "accept_both": (("now","end"), ()),
    "refuse_now": (("now","end"), ("now",)),
    "refuse_second": (("now","end"), ("end",)),
    "refuse_both": (("now","end"), ("now","end")),
}
LIMITS = dict(native_actor=False, native_setter=False, caller_resumed=False,
              return_semantics=False, natural_overlap=False, items_cleared=False,
              service_completed=False, player_write=False, rollback=False, gameplay_enabled=False)


def _words(state):
    return {k: sum(1 << flag for flag in flags) for k,flags in zip(("now","end"),state,strict=True)}


class _Actor:
    """Temporary integer responses shared by direct and caller-bound tests."""

    def __init__(self, before, refused):
        self.fields = _words(before)
        self.refused = refused
        self.events = []

    def access(self, probe, name, allowed, *, retained=None):
        cpu = probe.cpu
        require(name in ("_CHAR_getInt", "__CHAR_setInt"), "unexpected actor operation")
        sp = cpu.reg_read(probe.sp)
        caller, a, b, actor, field, value = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(caller in allowed, "unexpected actor caller")
        if name == "_CHAR_getInt":
            require(a == PERSON and b in FIELDS, "unexpected flag read")
            kind = FIELDS[b]
            result = self.fields[kind]
            self.events.append(["read",kind,result])
        else:
            require(actor == PERSON and field in FIELDS, "unexpected flag write")
            kind = FIELDS[field]
            result = int(kind not in self.refused)
            self.events.append(["write",kind,value,result])
            # Direct tests honor the acknowledgment. Caller tests may vary
            # the dictionary write independently of the reported result.
            apply = bool(result) if retained is None else retained
            if apply:
                self.fields[kind] = value
        cpu.reg_write(probe.ax, result)
        cpu.reg_write(probe.sp, sp + 4)
        cpu.reg_write(probe.ip, caller)


class _Flags(Probe):
    native_functions = frozenset((*READ, prior.CLEAR))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("_CHAR_getInt", "__CHAR_setInt"):
            require(pc in self.allowed, "unexpected flag dependency")
            return super().visit(cpu, pc, size, user)
        self.actor.access(self,name,self.allowed)

    def _call(self, name, flag):
        self.reset(b"", {})
        self.actor.events = []
        self.invoke(name, PERSON, flag)
        require(self.boundary == "return" and self.calls == {name:1}, "unexpected flag call")
        return self.actor.events

    def _readback(self, flag):
        # Check the target and both sentinels with the pinned readers,
        # independently of the integers accepted by the temporary setter.
        snapshot = []
        for kind in ("now","end"):
            present = []
            for n in sorted((6, 17, flag)):
                raw = self.actor.fields[kind]
                events = self._call(READERS[kind], n)
                bit = self.cpu.reg_read(self.ax)
                require(events == [["read",kind,raw]] and bit in (0,1), "invalid flag reader")
                if bit:
                    present.append(n)
            snapshot.append(present)
        require(_words(snapshot) == self.actor.fields, "flag readback mismatch")
        return snapshot

    def measure(self, flag, before, refused):
        self.actor = _Actor(before,refused)
        start = self._readback(flag)
        events = self._call(prior.CLEAR, flag)
        # Do not interpret a leftover register as success or failure.
        return dict(before=start, events=events, after=self._readback(flag))


def _input(flag, guarded, mode):
    kinds, refused = MODES[mode]
    before = [[6],[17]] if guarded else [[],[]]
    for kind, values in zip(("now","end"), before, strict=True):
        if kind in kinds:
            values.append(flag)
            values.sort()
    return before, refused


def _verified(flag, guarded, mode, observation):
    before, refused = _input(flag, guarded, mode)
    after = [row.copy() for row in before]
    words = _words(before)
    expected, writes = [], []
    for kind, values in zip(("now","end"), after, strict=True):
        read = ["read",kind,words[kind]]
        expected.append(read)
        if flag in values:
            accepted = int(kind not in refused)
            expected.extend([read, ["write",kind,words[kind] & ~(1 << flag),accepted]])
            writes.append([kind,accepted])
            if accepted:
                values.remove(flag)
    require(serialize(observation) == serialize(dict(before=before,events=expected,after=after)),
            "changed flag target, order, acknowledgment or readback")
    return dict(before=before, after=after, writes=writes)


def _keys():
    return [(flag,guarded,mode) for flag in FLAGS for guarded in (False,True) for mode in MODES]


def _measure(root):
    raw, _ = sources(root, [k[0] for k in prior.TARGETS])
    probe = _Flags(raw,symbols(raw))
    return [probe.measure(flag,*_input(flag,guarded,mode)) for flag,guarded,mode in _keys()]


def _join(baseline, observations):
    require(git_blob((serialize(baseline)+"\n").encode()) == prior.BLOB, "unverified CLEAN inputs")
    matrix = {key: _verified(*key,obs) for key,obs in zip(_keys(),observations,strict=True)}
    entries, linked = [], Counter()
    for row in baseline["entries"]:
        flag = row["flag"]
        for case in row["cases"]:
            guard = case["guarded"]
            state, _ = prior._inputs((row["script"],row["ordinal"]), guard)
            require(case["phases"]["confirm"][4:] == [prior.CLEAR,flag,[]]
                    and matrix[flag,guard,"accept_end"]["before"] == [list(state.now),list(state.end)],
                    "unbound clear operand or input")
            linked[flag,guard] += 1
            # Only the end-only pair matches the recorded target state.
            trials = {m:matrix[flag,guard,m] for m,(kinds,_) in MODES.items() if "end" in kinds}
            origin = {k:row[k] for k in ("script","ordinal","section","flag")}
            entries.append(dict(origin, branch=case["branch"], field30=case["field30"],
                                guarded=guard, trials=trials))
    require(linked == {(f,g):4 if f == 2 else 1 for f in FLAGS for g in (False,True)},
            "CLEAN operand coverage")
    writes = [ack for record in matrix.values() for _,ack in record["writes"]]
    partial = sum(len(t["writes"]) == 2 and sum(a for _,a in t["writes"]) == 1 for t in matrix.values())
    summary = dict(sections=5, groups=7, confirmed_inputs=len(entries), unique_actor_inputs=len(linked),
                   helpers=len(matrix), reader_checks=12*len(matrix), attempts=len(writes),
                   refused=writes.count(0), accepted=writes.count(1), partial_controls=partial,
                   confirmed_caller_returns=0, writable_sections=0)
    receipt = dict(schema="stoneage.quest.request-cleanup-flags.r1", carrier=CARRIER, prior=prior.BLOB,
                   keys=_keys(), observations=observations, entries_sha256=digest(entries),
                   summary=summary, limits=LIMITS.copy())
    return receipt, entries


def collect(root=None):
    pinned = _load(NAME,BLOB)
    baseline = prior.report(root)
    obs = pinned["observations"] if root is None else _measure(root)
    doc, entries = _join(baseline,obs)
    require(serialize(doc) == serialize(pinned) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "changed CLEAN helper evidence")
    return doc, entries


def report(root=None):
    doc, entries = collect(root)
    return dict(summary=doc["summary"], entries=entries, limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result, rows = collect(args.root)
    print(serialize(result if args.root else rows if args.details else result["summary"]))
