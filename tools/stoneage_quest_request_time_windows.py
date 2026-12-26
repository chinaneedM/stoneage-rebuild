"""Observe the ten fixed time predicates in a disposable PC fixture.

Run the two previously pinned clock functions, never a time or award stub.
Only numeric observations are exported. Do not advance a player or a clock.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_clock as clock
from tools import stoneage_quest_request_minus_exceptions as old
from tools import stoneage_quest_request_message_special as special
from tools import stoneage_quest_request_message_long as codec
from tools import stoneage_recovered25_clock_phase_replay as conversion
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import RequestProbe, Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-TIME-WINDOWS-20261226.json"
BLOB = "95cccda89e3af993d5c843e100b721ff3cf538cf"
EDGES = (8,9,1068,1069,1596,1597,3705,3706,4918,4919)
TIMES = EDGES + tuple(t + clock.DAY for t in EDGES)
OFFER, CONFIRM, MESSAGE = [0,12,235], [0,1,430], [0,4,231]
CHECK = "ExChangeManEventCheck"
# A new call is made only for a window actually returned by the preceding one.
PLANS = {
    "decline": ((1596,None), (1597,8)),
    "steady": ((1596,None), (1596,4), (1596,1)),
    "expires_first": ((1596,None), (1597,4), (1598,1)),
    "expires_last": ((1596,None), (1596,4), (1597,1)),
    "reopens": ((1596,None), (1597,4), (3706,1)),
    "allowed_change": ((3706,None), (4919,4), (clock.DAY+1069,1)),
}


def _inputs():
    clock.verify(clock.load_report())
    previous = [r for r in old.report()["entries"] if r["script"] == old.TIME_PATH]
    previous += [r for r in special.report()["entries"] if (r["script"],r["ordinal"]) == special.index.TIME]
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]
              if "TIME" in b["condition_keywords"]}
    require(len(blocks) == len(previous) == 10 and set(blocks) == {special.index.TIME,
            *((old.TIME_PATH,i) for i in range(9))}, "clock scope")
    cases = []
    for row in previous:
        key = row["script"], row["ordinal"]
        block = blocks[key]
        refs = block["item_numeric_refs"]
        state = Start(ids=tuple(refs["predicate_ITEM"]))
        message = key == special.index.TIME
        require(block["raw_type"] == ("MESSAGE" if message else "ACCEPT") and block["event_number"] == -1
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == row["section"]
                and row["clock"]["stop"] == old.STOP and row["clock"]["input_sha256"] == digest(asdict(state))
                and row["clock"]["checks"] == list(range(key[1]+1)), "prior clock boundary")
        require(not state.ids if message else len(state.ids)==2 and refs["DelItem"] == list(state.ids)
                and len(refs["GetItem"])==1, "material scope")
        # The catalogue has no parsed groups for these ten. Check the entire
        # conjunction, including counts, before assigning a single group.
        expr = "&".join(["LV>0", *[f"ITEM={item}*1" for item in state.ids], "TIME!=0"])
        require(sha256(expr.encode("ascii")).hexdigest() ==
                block["condition_expression_decoded_cp950_UTF8_sha256"], "unbound time predicate")
        cases.append((key, row["section"], state, None if message else refs["GetItem"][0]))
    require(len({key for key, *_ in cases}) == 10, "duplicate clock input")
    return cases


class _Timed(RequestProbe):
    native_functions = RequestProbe.native_functions | {old.STOP,"_getLSTime"}

    def visit(self, cpu, pc, size, user):
        if pc in (conversion.CONVERT, conversion.PHASE):
            ret, first, second = struct.unpack("<III",cpu.mem_read(cpu.reg_read(self.sp),12))
            require(ret in self.allowed and self.end_check is None, "unbound clock call")
            if pc == conversion.CONVERT:
                require(first == self.second and self.output is None, "changed second")
                self.output = second
            else:
                require(first == self.output and self.output is not None, "unrelated phase input")
                observed = struct.unpack("<iii",cpu.mem_read(first,12))
                require(observed == conversion.descendant_clock(self.second), "clock output mismatch")
                self.output = None
                self.end_check = ret
        elif self.end_check == pc:
            self.phases.append(cpu.reg_read(self.ax))
            self.end_check = None
        return super().visit(cpu,pc,size,user)

    def at(self, script, state, plan):
        bag, work = self.start(state)
        header = None
        result = []
        for offset, reply in plan:
            require((header,reply) in ((None,None),(OFFER,4),(OFFER,8),(CONFIRM,1)), "unoffered reply")
            self.second = clock.START+offset
            self.output = self.end_check = None
            self.phases = []
            self.cpu.mem_write(0x6bf390,struct.pack("<I", self.second))
            row, bag, work = self.stage(script,bag,work,header,reply)
            require(self.output is self.end_check is None and not row["retired"], "incomplete clock check")
            header = row["header"]
            result.append([self.phases, row["checks"], row["returns"], header, row["stop"], row["ops"],
                           row["cleared"], row["requested"], row["inserted"], row["state"]])
        return result


def _plans(credit):
    for t in TIMES:
        yield "open", ((t,None),)
    if credit is not None:
        yield from PLANS.items()


def _measure(root, cases):
    raw, scripts = sources(root, [key[0] for key,*_ in cases])
    probe = _Timed(raw,symbols(raw))
    require(probe.entry[old.STOP] == conversion.CONVERT and probe.entry["_getLSTime"] == conversion.PHASE,
            "wrong clock function")
    observations = []
    for (p,i), _, state, credit in cases:
        line, = [v[6:] for v in scripts[p].split(b"EventEnd")[i].split(b"|") if v.startswith(b"EVENT:")]
        target = next(b for b in frozen_catalogue()["source_event_blocks"]
                      if (b["script_path"],b["script_block_ordinal"]) == (p,i))
        require(sha256(line).hexdigest() == target["condition_expression_decoded_cp950_UTF8_sha256"]
                and line.endswith(b"&TIME!=0"), "time predicate identity")
        for _, plan in _plans(credit):
            observations.append(probe.at(scripts[p], state, plan))
    return observations


def _verify_phase(i, state, credit, offset, reply, row):
    # Compare fields as serialized values so a boolean cannot replace a count.
    phase = clock.phase(conversion.descendant_clock(clock.START+offset)[2])
    post = _post(state)
    header, stop, ops, requested, inserted = None, "return", [], [], []
    if reply == 8:
        checks, calls, phases = [], {}, []
    elif phase == 0:
        # The reply scan can also examine the trailing empty fragment. This
        # extra check is never credited as a catalogue section.
        checks = list(range((4 if credit is None else 9) + int(reply is not None)))
        calls, phases = {CHECK:[-1]*len(checks)}, [phase]
        if reply is None:
            stop = "_rand"
        elif reply == 4:
            header = CONFIRM
    else:
        scans = 1 if reply == 4 else 2
        checks, phases = list(range(i+1))*scans, [phase]*scans
        calls = {CHECK:([-1]*i+[1])*scans}
        if credit is None or reply == 1:
            calls.update(ItemFullCheck=[1], EventFile=[1], AcceptDel=[1])
        if reply is None:
            header = MESSAGE if credit is None else OFFER
        elif reply == 4:
            header = CONFIRM
        else:
            require(reply == 1 and credit is not None, "confirmation without offer")
            calls.update(EventDelItem=[1], EventAddItem=[1])
            ops, requested, inserted = [["create"],["insert"]], [credit], [7]
            post[0].append([7,credit])
    require(serialize(row) == serialize([phases,checks,calls,header,stop,ops,[],requested,inserted,post]),
            "changed clock, selection or inventory")


def _package(cases, observations):
    plans = [(key,section,state,credit,tag,plan) for key,section,state,credit in cases
             for tag,plan in _plans(credit)]
    entries = []
    for ((p,i),section,state,credit,tag,plan), rows in zip(plans,observations,strict=True):
        for (offset,reply), row in zip(plan,rows,strict=True):
            _verify_phase(i,state,credit,offset,reply,row)
        if tag == "open":
            outcome = "opened" if rows[0][3] else "fallback"
        elif tag == "decline":
            outcome = "cancelled"
        else:
            outcome = "credit_without_debit" if rows[-1][8] else "no_selection"
        entries.append(dict(script=p, ordinal=i, section=section, before=_post(state), credit=credit,
                            case=tag, plan=[list(step) for step in plan], phases=rows, outcome=outcome))
    counts = Counter(r["outcome"] for r in entries)
    require(counts == dict(opened=160, fallback=40, cancelled=9, credit_without_debit=27, no_selection=18),
            "time window coverage")
    positions = {(r["script"],r["ordinal"]) for r in entries if r["outcome"] == "opened"}
    require(len(positions) == 10, "missing time selection")
    summary = dict(sections=len(cases), distinct_seconds=len(TIMES), openings=200, decisions=54,
                   phases=sum(len(r) for r in observations),
                   clock_pairs=sum(len(step[0]) for r in observations for step in r),
                   outcomes=dict(counts))
    patterns, indices = codec._compress(observations)
    return dict(schema="stoneage.quest.request-time-windows.r1", carrier=CARRIER,
                sources=[clock.BLOB,old.BLOB,special.BLOB], summary=summary, offsets=list(TIMES),
                columns=["time_phases","checks","returns","header","stop","operations","cleared",
                         "requested","inserted","observed_state"],
                entries_sha256=digest(entries), patterns=patterns, indices=indices,
                limits=dict(player_time_changed=False, real_session=False, real_award=False,
                            native_inventory=False, service_result=False, player_write=False, release=False)),entries


def collect(root=None):
    doc = _load(NAME,BLOB)
    cases = _inputs()
    rows = codec._expand(doc) if root is None else _measure(root,cases)
    rebuilt, entries = _package(cases,rows)
    require(serialize(doc) == serialize(rebuilt) and git_blob((serialize(rebuilt)+"\n").encode()) == BLOB,
            "time observation identity")
    return doc, entries


def report(root=None):
    doc,entries = collect(root)
    return dict(summary=doc["summary"],entries=entries,limits=doc["limits"])


def reconcile(previous, entries):
    from tools import stoneage_quest_request_event_review as review
    require(previous["review_sha256"] == review.REVIEW_SHA256 == digest(previous["entries"]),
            "unreviewed gap list")
    held = list(review._remaining(previous["entries"]))
    clocks = {(r["script"],r["ordinal"]):r for r in held if r["unresolved"] == "time_stop"}
    hits = Counter()
    for row in entries:
        key = row["script"], row["ordinal"]
        require(key in clocks and row["section"] == clocks[key]["section"] and
                not clocks[key]["findings"], "time section mismatch")
        if row["case"] == "open" and row["outcome"] == "opened":
            trace, = row["phases"]
            require(trace[1][-1] == key[1] and trace[2][CHECK][-1] == 1, "unverified group")
            hits[key] += 1
    require(len(clocks) == 10 and hits == {key:16 for key in clocks}
            and digest(entries) == _load(NAME,BLOB)["entries_sha256"], "incomplete time witnesses")
    remaining = [r for r in held if r["unresolved"] != "time_stop"]
    parsed = 1349 - sum(bool(r["unresolved"]) for r in remaining)
    missing = sum(len(r["findings"]) for r in remaining)
    require(len(remaining) == 86 and parsed == 1339 and missing == 369, "remaining task scope")
    summary = dict(sections=1349, parsed=parsed, groups=2732+len(hits), selected_groups=2363+len(hits),
                   selected_sections=1294+len(hits), fully_selected_sections=1349-len(remaining),
                   remaining_sections=len(remaining), remaining_groups=missing,
                   unparsed=dict(Counter(r["unresolved"] for r in remaining if r["unresolved"])))
    return dict(schema="stoneage.quest.request-time-coverage.r1", previous=review.REVIEW_SHA256,
                receipt=BLOB, summary=summary, entries=remaining)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details",action="store_true")
    mode.add_argument("--gaps",action="store_true")
    args = parser.parse_args()
    receipt, entries = collect(args.root)
    if args.gaps:
        from tools import stoneage_quest_request_event_review as review
        print(serialize(reconcile(review.report(), entries)))
    else:
        print(serialize(receipt if args.root or args.details else receipt["summary"]))
