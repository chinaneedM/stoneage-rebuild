"""Verify refusal to save event-53 outcomes in disposable local profiles.

Fork each observed cancellation from the original snapshot. The external
inventory changes in the other branch have no independent save authority.
"""
from collections import Counter
from dataclasses import asdict, replace
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_other_debits as audit
from tools import stoneage_quest_request_other_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize


@cache
def _plans():
    rows = audit.collect()["observations"]
    plans = {}
    for case in audit._cases():
        row = rows[case.tag]
        # Identical effects can result from different changes between
        # callbacks. Bind the entire input, including its phase, to the row.
        record = dict(input=asdict(case),branch="observed",row=row)
        if row["changes"]:
            goal = "missing_debit" if len(row["inserted"])==3 else "incomplete"
        else:
            goal = "lost_condition" if row["decline"] else "redirect"
        plans[case.tag] = case.initial,((serialize(record),goal),)
        if row["decline"]:
            cancel = dict(input=asdict(case),branch="cancel",row=dict(
                header=row["headers"][0],post=row["cancel_post"]))
            plans["cancel-"+case.tag] = case.initial,((serialize(cancel),"cancelled"),)
    require(len(plans)==98,"profile coverage")
    return MappingProxyType(plans)


class _Trial(lab._Trial):
    prefix = "material-53-"
    profiles = staticmethod(_plans)

    @staticmethod
    def classify(record,state):
        row = record["row"]
        require(serialize(record["input"]["initial"])==serialize(asdict(state)),"wrong initial state")
        if record["branch"]=="cancel":
            require(row["header"]==[12,235] and row["post"]==audit._post(state),"changed cancellation")
            return "cancelled"
        require(record["branch"]=="observed" and row["stop"]=="return" and not row["cleared"],
                "unreviewed completion")
        if row["selected"][0]==[7,1]:
            require(not row["changes"] and row["post"]==audit._post(state),"redirect mutation")
            return "redirect"
        drift = record["input"]["drift"]
        before = replace(state,ids=tuple(drift[1])) if drift else state
        if row["selected"][-1]==[7,1]:
            require(drift and not set(audit.REQUIRED)<=set(before.ids)
                    and not row["changes"] and row["post"]==audit._post(before),"wrong external loss")
            return "lost_condition"
        # A successful debit return alone cannot establish consumption.
        effects = row["effects"]
        require(effects["returns"]["EventDelItem"]==[1] and effects["before_add"]==0
                and row["post"][0][:len(before.ids)]==audit._post(before)[0]
                and row["post"][1:]==[[],[53],1,21] and row["reopen"]==[[7,1],[0,4,231]],
                "unreviewed material or flag change")
        if effects["returns"]["EventAddItem"]==[0]:
            require(len(row["inserted"])<len(row["requested"]),"missing interruption")
            return "incomplete"
        require(row["requested"]==list(audit.OUTPUTS) and len(row["inserted"])==3,"wrong complete grant")
        return "missing_debit"


def report():
    outcomes,grants = Counter(),Counter()
    for name in _plans():
        with _Trial(name) as trial:
            text,goal = trial.plan[0]
            record = json.loads(text)
            before = trial.store.load(lab.SLOT)
            reason = trial.apply(record)
            trial.reopen()
            require(reason==goal and trial.store.load(lab.SLOT)==before==trial.last
                    and trial.state==_plans()[name][0],"unverified state published")
            outcomes[reason] += 1
            if reason in ("incomplete","missing_debit"):
                grants[str(len(record["row"]["inserted"]))] += 1
    require(outcomes==dict(cancelled=46,redirect=6,lost_condition=8,incomplete=15,missing_debit=23)
            and grants=={"0":6,"1":5,"2":4,"3":23},"material save controls")
    return dict(schema="stoneage.quest.request-other-debits-lab.r1",source=audit.BLOB,
                profiles=len(_plans()),outcomes=dict(outcomes),retained_materials_by_grant_count=dict(grants),
                limits=dict(player_write=False,native_rollback=False,external_changes_saved=False,
                            completion_saved=False,runtime_enabled=False))


if __name__=="__main__":
    print(serialize(report()))
