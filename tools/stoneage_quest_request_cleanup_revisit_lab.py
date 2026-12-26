"""Replay each controlled CLEAN observation against an immutable input.

Even a simulated successful readback cannot authorize a player save.
The later contact was measured in the observer, not loaded from disk.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_cleanup_flags_lab as guard
from tools import stoneage_quest_request_cleanup_revisit as audit
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_relay import serialize

SLOT = guard.SLOT


def _classify(record, state):
    origin, result, scan = record["origin"], record["result"], record["scan"]
    require(guard._originals().get(guard._key(origin), ())[:2] == (state,serialize(origin))
            and guard.prior._classify(origin,state) == "clear_refused", "unbound original callback")
    ack, stored = audit.MODES[record["mode"]]
    before = origin["before"]
    after = [before[0],before[1],[n for n in state.end if not stored or n != origin["flag"]],*before[3:]]
    require(serialize([result["ack"],result["stored"],result["before"],result["after"]]) ==
            serialize([ack,stored,before,after]), "wrong setter result or unrelated change")
    step = record["step"]
    require(type(step) is int and 0 <= step < 4 and scan[6] == (before if step == 0 else after),
            "wrong observed actor")
    if step == 0:
        require(scan[:5] == origin["opening"][:5], "wrong offer")
        return "offer"
    if step == 1:
        require(scan[:3] == origin["callback"][:3] and scan[3] == result["notice"] == audit.prior.NOTICE
                and scan[5][-1][:2] == ["write","end"] and scan[5][-1][-1] == ack, "wrong notice")
        return "conflict_refused" if ack != int(stored) else "consistent_refused"
    if step == 2:
        require(scan[:6] == [1,[],[],None,"return",[]], "notice remained open")
        return "notice_closed"
    fresh = (None,"_rand") if stored else (audit.prior.OFFER,"return")
    require(scan[0] is None and (scan[3],scan[4]) == (result["reopened"],result["stop"]) == fresh,
            "contact inconsistent with readback")
    return "fallback_refused" if stored else "offer_repeated"


def _build(doc, entries):
    require(git_blob((serialize(doc)+"\n").encode()) == audit.BLOB
            and audit.digest(entries) == doc["entries_sha256"], "changed CLEAN receipt")
    plans = {}
    for row, sequences in zip(entries,doc["trials"],strict=True):
        state, text, base = guard._originals()[guard._key(row)]
        for mode, seq in zip(doc["modes"],sequences,strict=True):
            result = row["outcomes"][mode]
            require(result["sequence_sha256"] == audit.digest(seq) and len(seq) == 4, "wrong sequence")
            records = [dict(origin=json.loads(text),mode=mode,result=result,step=i,scan=s)
                       for i,s in enumerate(seq)]
            plans[base+"-"+mode] = state, tuple((serialize(r),_classify(r,state)) for r in records)
    require(len(plans) == 56, "incomplete CLEAN profile set")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(*audit.collect())


class _Trial(guard._Trial):
    prefix = "cleanup-revisit-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def report():
    counts, rejected = Counter(), 0
    for name, (_,plan) in _plans().items():
        with _Trial(name) as trial:
            initial = trial.last
            for step,(text,goal) in enumerate(plan):
                row = json.loads(text)
                if step == 1:
                    base = guard._originals()[guard._key(row["origin"])][2]
                    for mode in audit.MODES:
                        if mode != row["mode"]:
                            other = json.loads(_plans()[base+"-"+mode][1][step][0])
                            require(other["scan"][3] == row["scan"][3] and trial.apply(other) == "unexpected"
                                    and trial.index == step, "accepted equivalent header")
                            rejected += 1
                require(trial.apply(row) == goal, "unreviewed response")
                counts[goal] += 1
                trial.reopen()
                require(trial.last == trial.store.load(SLOT) == initial
                        and trial.apply(row) == ("closed" if step == 3 else "unexpected"), "saved or reused")
    require(counts == dict(offer=56, conflict_refused=28, consistent_refused=28, notice_closed=56,
                           fallback_refused=28, offer_repeated=28) and rejected == 168, "save coverage")
    return dict(schema="stoneage.quest.request-cleanup-revisit-lab.r1", source=audit.BLOB,
                profiles=len(_plans()), callbacks=sum(counts.values()), counts=dict(counts),
                same_notice_rejected=rejected, limits=dict(native_completion=False, player_write=False,
                native_rollback=False, flags_persisted=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
