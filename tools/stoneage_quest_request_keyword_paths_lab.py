"""Reject keyword-path writes using a disposable pre-call fixture per choice.

Load each complete input from the pinned path observations. A later input is
checked against the observed predecessor, never created by saving a callback.
No private carrier, keyword value, live save, or service result is required.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_keyword_paths as paths
from tools import stoneage_quest_request_message_keywords_lab as windows
from tools import stoneage_quest_request_other_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize

SLOT = lab.SLOT


def _name(route,step,choice):
    return f"path-{route}-{step}-{choice}"


@cache
def _items():
    rows = paths.kw.report()["entries"]
    pairs = {(r["script"],r["ordinal"],r["group"],r["section"]):(r["debit_id"],r["credit_id"])
             for r in rows}
    require(len(pairs)==len(rows)==48,"keyword identity collision")
    return MappingProxyType(pairs)


def _classify(record,state):
    row = record["opening"]
    require(serialize(record["before"])==serialize(_post(state)),"wrong five-field input")
    if record["choice"] is None:
        require(row["status"]=="service_stop" and row["stop"]==paths.kw.old.STOP and "post" not in row
                and row["debit_id"]==state.ids[0] and serialize(row["before"])==serialize(record["before"]),
                "unobserved terminal result")
        return "service_refused"
    owner = row["script"],row["ordinal"],row["group"],row["section"]
    require(owner in _items(),"foreign keyword section")
    debit,credit = _items()[owner]
    require(row.get("before",record["before"])==record["before"] and row["group"]==1
            and row["header"]==[0,4,231] and debit==state.ids[0],"wrong choice")
    # Reuse the independent physical-slot and operation-order checks from
    # the isolated keyword opening lab, including the no-change redirect.
    control = dict(row,debit_id=debit,credit_id=credit)
    control["opening"] = dict(row,before=record["before"])
    return windows._Trial.classify(control,state)


def _build(entries):
    plans,starts = {},set()
    for route,entry in enumerate(entries):
        start = tuple(entry["start"])
        require(start not in starts and len(start)==3 and start[2]==1
                and len(entry["steps"])==12,"unexpected path")
        starts.add(start)
        prior = entry["initial"]
        for step,edge in enumerate(entry["steps"]):
            before = edge["before"]
            require(serialize(prior)==serialize(before) and len(edge["choices"])==2,"broken handoff")
            state = paths.adjacent._start(before)
            owners,selected = set(),0
            for choice,row in enumerate(edge["choices"]):
                owners.add((row["script"],row["ordinal"],row["group"],row["section"]))
                record = dict(start=start,start_section=entry["start_section"],step=step,
                              choice=choice,before=before,opening=row)
                goal = _classify(record,state)
                if goal=="exchange_refused":
                    require(serialize(row["post"])==serialize(edge["post"]),"exchange output mismatch")
                    selected += 1
                plans[_name(route,step,choice)] = state,((serialize(record),goal),)
            require(len(owners)==2 and selected,"duplicate or missing exchange")
            prior = edge["post"]
        state = paths.adjacent._start(prior)
        terminal = dict(start=start,start_section=entry["start_section"],step=12,
                        choice=None,before=prior,opening=entry["terminal"])
        goal = _classify(terminal,state)
        plans[_name(route,12,None)] = state,((serialize(terminal),goal),)
    require(len(starts)==4 and len(plans)==100,"keyword path profile scope")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(paths.report()["entries"])


class _Trial(lab._Trial):
    prefix = "keyword-path-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)

    def reload(self):
        super().reload()
        session = self.snapshot.session
        player = session.player_state
        items = sorted([[slot.value+5,item.template_id.value] for slot,item in player.inventory.items()])
        require(items==_post(self.state)[0] and session.world_flags==lab.seq.KEEP|lab.seq.base._flags(self.state)
                and player.character.fields==dict(level=self.state.level,field17=self.state.field17,gold=99)
                and lab.travel.encode(self.snapshot)==self.last,"reloaded fixture differs")


def _record(name):
    return json.loads(_plans()[name][1][0][0])


def report():
    counts = Counter()
    for route in range(4):
        for step in range(13):
            for choice in ((None,) if step==12 else (0,1)):
                name = _name(route,step,choice)
                other_step = 11 if step==12 else step+1
                other_choice = None if other_step==12 else 0
                with _Trial(name) as trial:
                    before = trial.store.load(SLOT).encode("utf-8")
                    trial.reopen()
                    foreign = _record(_name(route,other_step,other_choice))
                    require(trial.apply(foreign)=="unexpected" and trial.index==0,"accepted a different step")
                    record = _record(name)
                    result = trial.apply(record)
                    trial.reopen()
                    require(trial.store.load(SLOT).encode("utf-8")==before and trial.apply(record)=="closed",
                            "opening saved or reused")
                    counts[result] += 1
    require(counts==dict(exchange_refused=71,unchanged=25,service_refused=4),"path storage coverage")
    return dict(schema="stoneage.quest.request-keyword-paths-lab.r1",source=paths.BLOB,
                starts=4,steps=48,profiles=len(_plans()),counts=dict(counts),cross_step_rejected=sum(counts.values()),
                limits=dict(player_write=False,native_rollback=False,opening_saved=False,terminal_saved=False,
                            service_result=False,continuous_native_session=False,gameplay_enabled=False))


if __name__=="__main__":
    print(serialize(report()))
