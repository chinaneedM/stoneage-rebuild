"""Verify ordered, read-only roster checks at the last confirmation.

All controls stop before a transfer. The first positive roster check
does not identify what a separate transfer routine would actually do.
"""
import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path
import struct

from tools import stoneage_quest_request_service_decisions as base
from tools import stoneage_quest_request_roster_switch as switches
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-TEAM-CHECKS-20261226.json"
BLOB = "52bdeff2aed379b88023d6e0c083b592070a6a3d"
TRANSFER = "_NPC_EventDelPet"
ORIGIN = ("script","ordinal","group","section")
FILLER = [525,0,15]


class _StopTransfer(Exception):
    pass


class _Check(base.pets._ReadOnlyProbe):
    native_functions = base.pets._ReadOnlyProbe.native_functions | {base.TEAM}

    def __init__(self,raw,functions):
        super().__init__(raw,functions)
        self.accept = {p for f in functions if f["symbol"] == "_NPC_AcceptDel" for p,_ in f["instructions"]}
        require(self.accept and TRANSFER not in self.native_functions, "invalid handoff boundary")

    def reset(self,*args):
        super().reset(*args)
        self.results[base.TEAM] = []
        self.offsets = []

    def visit(self,cpu,pc,size,user):
        name = self.names.get(pc)
        if name in (base.TEAM,TRANSFER):
            caller, = struct.unpack("<I",cpu.mem_read(cpu.reg_read(self.sp),4))
            require(caller in self.accept and not self.windows and self.boundary is None
                    and list(self.pending.values()) == ["_NPC_AcceptDel"], "unbound team operation")
            if name == TRANSFER:
                cpu.emu_stop()
                require(pc not in self.allowed and self.offsets, "unreviewed transfer")
                raise _StopTransfer
            self.offsets.append(len(self.reads_pet))
        return super().visit(cpu,pc,size,user)


def _orders(full):
    require(1 <= len(full) <= 4 and FILLER not in full and len(set(map(tuple,full))) == len(full),
            "original team controls")
    for n, members in enumerate(permutations(full)):
        yield f"order_{n}", list(members)
    yield "fifth", [FILLER]*(5-len(full)) + full[1:] + full[:1]
    yield "duplicate", full + full[:1]
    code, field, level = full[0]
    require(field == 0 and level >= 1, "unverified baseline member")
    opaque = [code,1,level]
    yield "field67", [opaque]+full
    if level > 1:
        lower = [code,field,level-1]
        yield "lower", [lower]+full
        yield "both", [opaque,lower]+full


def _origin(row):
    return {k:row[k] for k in ORIGIN}


def _source():
    decisions = [r for r in base.report()["entries"] if r["stop"] == base.TEAM]
    previous = switches.collect()["entries"]
    cases = switches._source()
    require(len(decisions) == 12 and len({(r["script"],r["ordinal"]) for r in decisions}) == 9
            and len(cases) == len(previous) == 30, "roster denominator")
    require(all(_origin(c) == _origin(p) for c,p in zip(cases,previous,strict=True)), "different groups")
    return decisions, list(zip(cases,previous,strict=True))


def _confirm(probe,script,state,units,work):
    bag, _ = probe.start(state)
    probe.roster = switches._members(units)
    try:
        row, post, _ = probe.step(script,bag,work,base.FINAL,1,None)
        require(row["stop"] == "return" and row["header"] is None and not probe.pending
                and not units and post == bag and not probe.offsets, "unexpected completed confirmation")
        stop = "return"
    except _StopTransfer:
        require(probe.names[probe.cpu.reg_read(probe.ip)] == TRANSFER
                and probe.calls[base.TEAM] == len(probe.offsets), "not a measured transfer entry")
        stop = TRANSFER
    finally:
        probe.roster = ()
    physical = {slot:probe.items[v] for slot,v in probe.slots.items()}
    require(probe.state(physical) == _post(state) and probe.gold == probe.fixture_gold
            and not any((probe.ops, probe.added, probe.removed, probe.ended, probe.requested,
                         probe.breaks, probe.writes, probe.prices, probe.windows))
            and not probe.calls["_NPC_EventDelItem"] and not probe.calls["_NPC_EventAddItem"],
            "unreviewed pre-transfer change")
    values = {k[5:]:v for k,v in probe.results.items() if v and k != base.TEAM}
    mark = probe.offsets[0] if probe.offsets else len(probe.reads_pet)
    reads = probe.reads_pet[mark:]
    return [probe.checked,values,stop,list(probe.pending.values()),probe.results[base.TEAM],
            [i-mark for i in probe.offsets],reads]


def _fixed(probe,script,row):
    state = base._start(row["before"])
    bag, work = probe.start(state)
    probe.roster = switches._members(row["roster"])
    header = None
    for expected in row["scans"][:-1]:
        reply = expected[0]
        actual, post, carry, _ = base._stage(probe,script,bag,work,header,reply)
        require(serialize(actual) == serialize(expected) and probe.state(post) == row["before"]
                and not probe.offsets, "changed team opening or decision")
        if reply != 8:
            header, bag, work = actual[3], post, carry
    require(header == base.FINAL, "no actual final page")
    return [_confirm(probe,script,state,units,work) for _,units in _orders(row["roster"])]


def _switch(probe,script,case,prior):
    state = switches.decisions._state(case)
    full, short = case["roster"], case["roster"][:-1]
    bag, work = probe.start(state)

    def check(label,units,carry,header=None,reply=None):
        actual, new, _ = switches._scan(probe,script,state,units,bag,carry,header,reply)
        require(serialize(actual) == serialize(prior["scans"][label]) and not probe.offsets,
                "changed switch prefix")
        return new

    first = check("opening",full,work)
    check("cancel_short",short,first,base.OFFER,8)
    left = check("decision_short",short,first,base.OFFER,4)
    right = check("decision_full",full,first,base.OFFER,4)
    return [_confirm(probe,script,state,units,carry) for units,carry in
            ((short,left),(short,right),(full,left))]


def _measure(root, fixed, changes):
    raw, scripts = sources(Path(root),[r["script"] for r in fixed]+[r["script"] for r,_ in changes])
    probe = _Check(raw,symbols(raw))
    probe.allowed_flags = (base.ordinary.FLAGS | {9,12,18,37,38,105,123,160,173,177,180} |
                           {n for row in fixed for part in row["before"][1:3] for n in part})
    decisions = [_fixed(probe,scripts[r["script"]],r) for r in fixed]
    probe.allowed_flags = frozenset()
    return decisions + [_switch(probe,scripts[c["script"]],c,p) for c,p in changes]


def _verify(row, tag, before, decision, decision_scan, final, expected_prefix, selected, trial,
            *, matching_member=None):
    initial = row["roster"]
    # In the original switch controls the first member of the initial team
    # defines the match. A carried team can already have a different order.
    if final:
        target = initial[0] if matching_member is None else matching_member
        matched = final.index(target)
        inspected = list(range(matched+1))
        results = [0]*matched + [1]
        stop = TRANSFER
    else:
        inspected, results, stop = [], [], "return"
    # Compare each observed field read and each helper result independently.
    # All controls include the original matching member if the team is nonempty.
    offsets, reads = [], []
    for i in inspected:
        offsets.append(len(reads))
        reads.append([i,53])
        if final[i][0] == target[0]:
            reads.append([i,67])
            if final[i][1] == target[1]:
                reads.append([i,8])
    checks, values = expected_prefix
    require(selected == [checks[-1],values["ExChangeManEventCheck"][-1]], "mismatched final group")
    expected = [checks,values,stop,["_NPC_AcceptDel"] if final else [],results,
                offsets,reads]
    require(serialize(trial) == serialize(expected), "changed final check, order or handoff")
    middle = [decision_scan[0][-1],decision_scan[1]["ExChangeManEventCheck"][-1]]
    return dict(_origin(row), case=tag, before=before, initial=initial,
                decision=decision, decision_selected=middle, final=final, selected=selected,
                inspected=inspected, results=results, stop=stop, trace_sha256=digest(trial))


def _join(fixed,changes,observations):
    records = []
    for row,trials in zip(fixed,observations[:len(fixed)],strict=True):
        last = row["scans"][-1]
        require(last[0] == 1 and last[3:] == [None,base.TEAM,[],[],[]], "unverified decision")
        decision = row["scans"][-2]
        require(decision[0] == 4 and decision[3] == base.FINAL, "missing decision")
        for (tag,units),trial in zip(_orders(row["roster"]),trials,strict=True):
            records.append(_verify(row,tag,row["before"],row["roster"],decision[1:3],units,last[1:3],
                                   [row["ordinal"],row["group"]],trial))
    orders = len(records)
    for (case,prior),trials in zip(changes,observations[len(fixed):],strict=True):
        for label,trial in zip(switches.PHASES[-3:],trials,strict=True):
            restored = label == "confirm_restored"
            members = case["roster"] if restored else case["roster"][:-1]
            selected = prior["selected" if restored else "short_selected"]
            last = prior["scans"][label]
            require(last[0:2] == [1,None] and last[4] == (base.TEAM if members else "return"),
                    "unverified roster decision")
            early = label != "confirm_late"
            decision = prior["scans"]["decision_short" if early else "decision_full"]
            roster = case["roster"][:-1] if early else case["roster"]
            require(decision[:2] == [4,base.FINAL], "missing switched decision")
            records.append(_verify(case,label,case["input"],roster,decision[2:4],members,last[2:4],
                                   selected,trial))
    unique = {serialize([r[k] for k in (*ORIGIN,"case")]) for r in records}
    def identities(*phases):
        return len({serialize([r[k] for k in (*ORIGIN,"before",*phases)]) for r in records})
    endpoints = identities("initial","final")
    require(endpoints == 173 and identities("initial","decision","final") == 203,
            "collapsed intermediate roster")
    stops = Counter(r["stop"] for r in records)
    checks = Counter(len(r["inspected"]) for r in records)
    require(len(unique) == len(records) == 203 and orders == 113 and stops == {TRANSFER:191,"return":12},
            "handoff scope")
    summary = dict(decision_groups=len(fixed), switch_groups=len(changes), ordered_confirmations=orders,
                   switch_confirmations=len(records)-orders, transfer_stops=stops[TRANSFER],
                   empty_returns=stops["return"], inspected_counts={str(k):v for k,v in checks.items()},
                   positive_checks=stops[TRANSFER], negative_checks=sum((n-1)*v for n,v in checks.items() if n),
                   changed_selection=sum(r["selected"] != [r["ordinal"],r["group"]] for r in records),
                   changed_since_decision=sum(r["selected"] != r["decision_selected"] for r in records),
                   endpoint_combinations=endpoints, observed_transfers=0, writable=0)
    doc = dict(schema="stoneage.quest.request-team-checks.r1",carrier=CARRIER,
               previous=[base.BLOB,switches.BLOB], columns=["checks","values","stop","pending",
               "team_results","read_offsets","team_reads"], observations=observations,
               summary=summary, entries_sha256=digest(records),
               limits=dict(roster_write=False, native_roster=False, identity=False, actual_transfer=False,
                           target_slot=False, reward=False, rollback=False, player_write=False,
                           gameplay_enabled=False))
    return doc,records


def collect(root=None):
    prior = _load(NAME,BLOB)
    fixed,changes = _source()
    observations = prior["observations"] if root is None else _measure(root,fixed,changes)
    doc,rows = _join(fixed,changes,observations)
    require(serialize(prior) == serialize(doc) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "changed team check receipt")
    return doc,rows


def report(root=None):
    doc,rows = collect(root)
    return dict(summary=doc["summary"],entries=rows,limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc,rows = collect(args.root)
    print(serialize(doc if args.root else rows if args.details else doc["summary"]))
