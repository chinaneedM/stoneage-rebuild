"""Inventory and flag controls on the measured random-service inputs.

Keep one sample per ordered input, even where the interrupted scans are
identical. The absence of a return is not a successful award or rollback.
"""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import permutations
from pathlib import Path

from tools import stoneage_quest_request_message_long as codec
from tools import stoneage_quest_request_service_decisions as base
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-SERVICE-VARIANTS-20261226.json"
BLOB = "dd481eda6c1f2e6e6e869379361c1c2b21420b0d"
CONTROL_ITEM = 2416


def _variants(inputs, entries):
    old = base.regional.load_report()["observations"]["independent"]["supplied_38"]
    mail = None
    for case, row in zip(inputs,entries,strict=True):
        require(all(case[k]==row[k] for k in ("script","ordinal","group","section"))
                and _post(case["state"])==row["before"], "base input identity")
        if case["script"] == base.regional.MAIL:
            require(mail is None and case["state"] == base.regional.BOUNDARIES["completed_37"]
                    and row["debit"] == "not_entered", "prior mail controls")
            state = base.regional.BOUNDARIES["supplied_38"]
            require(_post(state)==old["start"] and old["stop"]==base.RANDOM and
                    old["selected"]==[[case["ordinal"],case["group"]]]*2, "alternate mail input")
            mail = dict(case,state=state), row, "supplied_38", []
        if row["debit"] == "not_entered":
            continue
        state = case["state"]
        require(row["stop"]==base.RANDOM and not case["roster"] and
                row["scans"][-1][2]["EventDelItem"]==[1], "not a debit control")
        if row["debit"] == "slot_cleared":
            item, = state.ids
            require(item != CONTROL_ITEM and row["scans"][-1][6]==[5], "control identity")
            for tag, ids, slots in (("later",(CONTROL_ITEM,item),[6]),
                                    ("earlier",(item,CONTROL_ITEM),[5]),("two",(item,item),[5,6])):
                yield dict(case,state=replace(state,ids=ids)), row, tag, slots
        else:
            require(len(state.ids) in (2,4) and len(set(state.ids))==len(state.ids)
                    and row["debit"]=="returned_without_clear", "permutation scope")
            for ids in permutations(state.ids):
                yield dict(case,state=replace(state,ids=ids)), row, "permutation", []
    require(mail is not None, "missing alternate mail")
    yield mail


def _verify(case, prior, tag, slots, trial):
    scans, reads = trial
    checks = prior["scans"]
    require(serialize(scans[:-1]) == serialize(checks[:-1]) and
            serialize(scans[-1][:5]) == serialize(checks[-1][:5]) and
            scans[-1][4] == base.RANDOM, "changed selection or service")
    expected = [[["remove"] for _ in slots], slots, [1000+s for s in slots]]
    require(serialize(scans[-1][5:]) == serialize(expected) and reads == prior["reads_sha256"],
            "unexpected slot, handle or flag reads")
    before = _post(case["state"])
    return dict(script=case["script"], ordinal=case["ordinal"], group=case["group"],
                section=case["section"], control=tag, before=before, cleared=slots,
                observed_remaining=[pair for pair in before[0] if pair[0] not in slots],
                selection=[scans[-1][1][-1],scans[-1][2]["ExChangeManEventCheck"][-1]],
                scan_sha256=digest(trial))


def _package(variants, observations):
    records = [_verify(*v,t) for v,t in zip(variants, observations, strict=True)]
    counts = Counter(x["control"] for x in records)
    identity = {(x["script"],x["ordinal"],x["group"],digest(x["before"])) for x in records}
    require(len(identity)==len(records)==111 and counts==dict(later=26,earlier=26,two=26,
            permutation=32,supplied_38=1),"control count")
    patterns, indices = codec._compress(observations)
    summary = dict(inputs=len(records), controls=dict(counts), unchanged_selection=len(records),
                   slots_cleared=sum(len(x["cleared"]) for x in records), verified_service_returns=0)
    return dict(schema="stoneage.quest.request-service-variants.r1",carrier=CARRIER,
                prior=[base.BLOB,base.regional.BLOB], summary=summary, patterns=patterns,indices=indices,
                entries_sha256=digest(records),limits=dict(service_return=False,reward=False,
                general_count_rule=False,player_write=False,native_rollback=False)),records


def collect(root=None):
    doc = _load(NAME,BLOB)
    variants = list(_variants(base.cases(),base.report()["entries"]))
    obs = codec._expand(doc) if root is None else base._measure(root,[x[0] for x in variants])
    rebuilt, records = _package(variants,obs)
    require(serialize(doc)==serialize(rebuilt) and git_blob((serialize(doc)+"\n").encode())==BLOB,
            "control identity")
    return doc,records


def report(root=None):
    doc,records = collect(root)
    return dict(summary=doc["summary"],entries=records,limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc,_ = collect(args.root)
    print(serialize(doc if args.root or args.details else doc["summary"]))
