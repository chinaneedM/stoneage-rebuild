"""CLEAN confirmation, notice closure and fresh contact on controlled actor words.

Use the recorded caller and helper together without substituting a return.
Vary the temporary integer setter result and the dictionary write separately.
No text, caller work buffers, actor files or live services are exported.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_cleanup as prior
from tools import stoneage_quest_request_cleanup_flags as flags
from tools.stoneage_quest_exchange_probe import PERSON, digest, symbols
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_branching import BranchProbe
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import sources
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CLEANUP-REVISIT-20261226.json"
BLOB = "5f820c9d23e39c4002b9da2179ddb23bc3a4b748"
MODES = {"accept": (1,True), "refuse": (0,False),
         "ack_without_write": (1,False), "write_without_ack": (0,True)}
COLUMNS = ["reply", "sections", "groups", "window", "stop", "helper_events", "state"]


class _Caller(BranchProbe):
    allowed_flags = prior._Probe.allowed_flags
    native_functions = BranchProbe.native_functions | {prior.CLEAR}

    def __init__(self, raw, functions):
        super().__init__(raw, functions)
        self.caller = {pc for f in functions if f["symbol"] == "_NPC_MsgDisp" for pc,_ in f["instructions"]}
        self.helper = {pc for f in functions if f["symbol"] == prior.CLEAR for pc,_ in f["instructions"]}

    def reset(self, *args):
        super().reset(*args)
        self.return_pc = None
        self.actor = None
        self.resumed = False

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name == prior.CLEAR:
            sp = cpu.reg_read(self.sp)
            caller, actor, flag = struct.unpack("<3I",cpu.mem_read(sp,12))
            require(caller in self.caller and actor == PERSON and self.actor is None
                    and self.calls["_NPC_ExChangeManWindowTalked"] == 1 and not self.windows
                    and self.boundary is None and not self.ops
                    and self.target == flag and not self.pending, "unexpected clear caller")
            self.return_pc, self.return_sp = caller, sp+4
            self.actor = flags._Actor([sorted(self.now),sorted(self.end)],self.refused)
        elif pc == self.return_pc:
            require(cpu.reg_read(self.sp) == self.return_sp and not self.resumed, "wrong flag return")
            self.resumed = True
            self.return_pc = None
            self.now, self.end = ({f for f in self.allowed_flags if self.actor.fields[k] & (1 << f)}
                                  for k in ("now","end"))
            require(self.actor.fields == flags._words([self.now,self.end]),"unrelated bits changed")
        elif self.return_pc is not None:
            if name in ("_CHAR_getInt","__CHAR_setInt"):
                return self.actor.access(self,name,self.helper,retained=self.stored)
            require(pc in self.helper, "unexpected CLEAN dependency")
        else:
            require(pc not in self.helper, "unbound helper")
        return super().visit(cpu,pc,size,user)


def _sequence(probe, script, row, mode):
    probe.field30, probe.target = row["field30"], row["flag"]
    ack, probe.stored = MODES[mode]
    probe.refused = () if ack else ("end",)
    state, _ = prior._inputs((row["script"],row["ordinal"]), row["guarded"])
    bag, work = probe.start(state)
    sequence = []
    header = None
    for step, reply in enumerate((None,4,1,None)):
        if step == 3:
            work = {}
        require(header == (None,prior.OFFER,prior.NOTICE,None)[step], "unoffered CLEAN input")
        result, post, work = probe.step(script,bag,work,header,reply,None)
        header = result["header"]
        expected = step == 1
        require(not probe.pending and probe.return_pc is None and probe.resumed == expected and
                (not expected or (probe.boundary == result["stop"] == "return" and
                                  probe.windows == [prior.NOTICE])) and
                (probe.actor is not None) == expected and probe.calls[prior.CLEAR] == int(expected),
                "CLEAN helper did not return to its caller")
        require(post == bag and not any((probe.ops,probe.writes,probe.prices,probe.removed,
                probe.requested,probe.added,probe.ended)) and probe.gold == probe.fixture_gold,
                "unexpected item or wallet mutation")
        bag = post
        sequence.append([reply,probe.checked,probe.results["_NPC_ExChangeManEventCheck"],header,
                         result["stop"],probe.actor.events if expected else [],probe.state(post)])
    return sequence


def _measure(root, entries):
    raw, scripts = sources(root,[row["script"] for row in entries])
    prior._private_sources(scripts,prior._scope())
    probe = _Caller(raw,symbols(raw))
    return [[_sequence(probe,scripts[row["script"]],row,m) for m in MODES] for row in entries]


def _verify(row, mode, seq, evidence):
    key = row["script"], row["ordinal"]
    ack, stored = MODES[mode]
    state, _ = prior._inputs(key,row["guarded"])
    before = _post(state)
    kind = "accept_end" if stored else "refuse_end"
    trial = row["trials"][kind]
    require(before[1:3] == trial["before"], "wrong CLEAN input")
    after = [before[0],*trial["after"],*before[3:]]
    # Compare the sequence of getter and setter calls with the separate
    # helper experiment at the same acknowledgment, not the same stored bit.
    events = evidence[row["flag"],row["guarded"],"accept_end" if ack else "refuse_end"]["events"]
    phases = prior._expected(key,row["branch"],True)
    open_scan = phases["open"][1:3]
    confirm_scan = phases["confirm"][1:3]
    fresh = phases["without_flag_fresh"] if stored else phases["open"]
    expected = [[None,*open_scan,prior.OFFER,"return",[],before],
                [4,*confirm_scan,prior.NOTICE,"return",events,after],
                [1,[],[],None,"return",[],after],
                [None,*fresh[1:5],[],after]]
    require(serialize(seq) == serialize(expected), "changed CLEAN sequence or fresh selection")
    return dict(ack=ack, stored=stored, before=before, after=after, notice=seq[1][3],
                reopened=seq[3][3], stop=seq[3][4], sequence_sha256=digest(seq))


def _join(source, entries, trials):
    require(git_blob((serialize(source)+"\n").encode()) == flags.BLOB
            and digest(entries) == source["entries_sha256"], "unverified CLEAN helper inputs")
    evidence = dict(zip(flags._keys(),source["observations"],strict=True))
    rows = []
    for row, group in zip(entries,trials,strict=True):
        outcomes = {name:_verify(row,name,seq,evidence) for name,seq in zip(MODES,group,strict=True)}
        rows.append(dict({k:v for k,v in row.items() if k != "trials"}, outcomes=outcomes))
    flat = [v for row in rows for v in row["outcomes"].values()]
    summary = dict(sections=source["summary"]["sections"],groups=source["summary"]["groups"],
                   inputs=len(rows), sequences=len(flat), callbacks=sum(len(s) for g in trials for s in g),
                   helper_resumptions=len(flat), notices=sum(r["notice"] == prior.NOTICE for r in flat),
                   repeated_offers=sum(r["reopened"] == prior.OFFER for r in flat),
                   random_fallback_stops=sum(r["stop"] == "_rand" for r in flat),
                   conflicting_controls=sum(r["ack"] != int(r["stored"]) for r in flat),
                   physical_item_changes=0, native_actor_returns=0, writable_sections=0)
    doc = dict(schema="stoneage.quest.request-cleanup-revisit.r1",carrier=CARRIER,
               prior=[prior.BLOB, flags.BLOB], modes=list(MODES), columns=COLUMNS, trials=trials,
               entries_sha256=digest(rows), summary=summary, limits=dict(native_actor=False,
               native_setter=False, text_identity=False, native_rollback=False,
               player_write=False, gameplay_enabled=False, random_return=False))
    return doc,rows


def collect(root=None):
    pinned = _load(NAME,BLOB)
    source, entries = flags.collect(root)
    seq = pinned["trials"] if root is None else _measure(root,entries)
    doc, rows = _join(source,entries,seq)
    require(serialize(doc) == serialize(pinned) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "unverified CLEAN caller receipt")
    return doc,rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    result, details = collect(args.root)
    print(serialize(result if args.root else details if args.details else result["summary"]))
