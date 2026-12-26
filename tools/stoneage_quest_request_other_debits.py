"""Check the event-53 material discrepancy on isolated synthetic inventories.

Observe the physical slots separately from the debit return code. Cancel on
a fork before the final response. Never publish or persist a character state.
"""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from tools import stoneage_quest_request_other_accept as openings
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_jaruga import JarugaProbe
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-OTHER-DEBITS-20261226.json"
BLOB = "b6b07ff306b380dce00b25c157bbd76c45cdc21f"
PATH = openings.MATERIAL
REQUIRED = (2701,2707,2735,2770)
DECLARED = (2701,2702,2703,2704)
UNION = tuple(sorted(set(REQUIRED) | set(DECLARED)))
OUTPUTS = (20570,20571,20572)


@dataclass(frozen=True)
class Case:
    tag: str
    initial: Start
    drift: tuple | None = None
    fault: str | None = None
    target: int | None = None


def _cases():
    yield Case("required",Start(REQUIRED))
    yield Case("declared",Start(DECLARED))
    yield Case("union",Start(UNION))
    yield Case("active",Start(UNION,now=(53,)))
    yield Case("ended",Start(UNION,end=(53,)))
    yield Case("reverse",Start(UNION[::-1]))
    yield Case("held",Start(UNION+OUTPUTS))
    yield Case("twice",Start(UNION*2))
    for item in UNION:
        missing = tuple(n for n in UNION if n!=item)
        yield Case(f"omit-{item}",Start(missing))
        yield Case(f"duplicate-{item}",Start((item,)+UNION))
        for phase in (1,2):
            yield Case(f"drop-{phase}-{item}",Start(UNION),drift=(phase,missing))
    for key,ids in (("required",REQUIRED),("union",UNION)):
        for free in range(4):
            yield Case(f"{key}-space-{free}",Start(ids+(2479,)*(15-free-len(ids))))
    for phase in (1,2):
        yield Case(f"fill-{phase}",Start(UNION),drift=(phase,UNION+(2479,)*8))
    for fault in ("factory","insert"):
        for target in (1,2,3):
            yield Case(f"{fault}-{target}",Start(UNION),fault=fault,target=target)


def _observe(probe,script,case):
    probe.fail_at = case.target
    eligible = set(REQUIRED)<=set(case.initial.ids) and not case.initial.end
    trace,bag,work = talk(probe,script,*probe.start(case.initial),fault=case.fault,drift=case.drift,
                          decline=eligible)
    row = compact(trace)
    phases = trace["phases"]
    require(all(p["stop"]=="return" for p in phases),"unexpected interruption")
    if eligible:
        cancel = trace["cancel"]
        require(cancel["stop"]=="return" and cancel["response"]==8
                and not cancel["ops"] and not cancel["header"],"cancellation boundary")
        row["cancel_post"] = cancel["state"]
    if row["changes"]:
        end = phases[-1]
        require(all(not p["ops"] and not p["retired"] for p in phases[:-1]),"premature write")
        row["effects"] = dict(before_add=end["before_add"], flags=end["deletion_flags"],
                              retired=len(end["retired"]), returns=end["returns"])
        probe.fail_at = None
        again,post,_ = probe.stage(script,bag,work)
        require(not again["ops"] and post==bag and again["state"]==row["post"]
                and again["stop"]=="return","reopen mutation")
        row["reopen"] = [_selected(again),again["header"]]
    return row


def _measure(root):
    raw,scripts = sources(root,[PATH])
    probe = JarugaProbe(raw,symbols(raw))
    probe.allowed_flags = frozenset(range(48,54))
    return {case.tag:_observe(probe,scripts[PATH],case) for case in _cases()}


def _expected(case):
    initial = case.initial
    row = dict(selected=[[7,1],None],headers=[[4,231]],replies=[4],decline=False,stop="return",
               changes=[],cleared=[],requested=[],inserted=[],post=_post(initial))
    if initial.end or not set(REQUIRED)<=set(initial.ids):
        return row
    before = replace(initial,ids=case.drift[1]) if case.drift else initial
    row.update(selected=[[0,1]]*3,headers=[[12,235],[1,430]],replies=[4,1],
               decline=True,cancel_post=_post(initial),post=_post(before))
    # The synthetic inventory changes between callbacks only on the
    # confirmation branch. The decline fork has the original inventory.
    if not set(REQUIRED)<=set(before.ids):
        phase = case.drift[0]
        row["selected"][phase:] = [[7,1]]*(3-phase)
        return row

    free = 15-len(before.ids)
    delivered = min(3,free) if case.target is None else case.target-1
    attempted = min(delivered+1,3)
    grant = OUTPUTS[:delivered]
    first = 5+len(before.ids)
    operations = [["create"],["insert"]]*attempted
    if case.fault=="factory":
        operations.pop()
    operations += [["clear",53],["finish",53],["field17",21]]
    returns = dict(ExChangeManEventCheck=[1,1],ItemFullCheck=[1],EventFile=[1],EventDelItem=[1],
                   EventAddItem=[int(delivered==3)],AcceptDel=[1])
    effects = dict(before_add=0,flags=[0],retired=int(delivered<3 and case.fault!="factory"),returns=returns)
    row.update(changes=[[2,operations]],requested=list(OUTPUTS[:attempted]),
               inserted=list(range(first,first+delivered)),effects=effects,reopen=[[7,1],[0,4,231]],
               post=_post(replace(before,ids=before.ids+grant,now=(),end=(53,),field17=21)))
    return row


def _source(rows):
    prior = openings.collect()
    block = openings.index._sources(frozen_catalogue())[0][PATH,0]
    require(block["event_number"]==53 and block["end_set_flags"]==[53]
            and block["item_numeric_refs"]==dict(predicate_ITEM=list(REQUIRED),DelItem=list(DECLARED),
                                                  GetItem=list(OUTPUTS)),"wrong material operands")
    labels = {"full":"required","declared":"declared","union":"union"}
    seen = set()
    for (p,i,j,tag),old in zip(prior["cases"],prior["observations"],strict=True):
        if p==PATH and tag in labels:
            row = rows[labels[tag]]
            require((i,j)==(0,1) and old["selected"]==row["selected"][0]
                    and old["headers"]==[[0,*row["headers"][0]]] and old["declined"]==row["decline"],
                    "prior opening differs")
            seen.add(tag)
    require(seen==set(labels),"missing prior opening")
    return block["source_file_sha"]


def _package(rows):
    cases = list(_cases())
    require(len(rows)==len(cases)==52 and set(rows)=={c.tag for c in cases},"material case coverage")
    counts = Counter()
    for case in cases:
        row = rows[case.tag]
        require(serialize(row)==serialize(_expected(case)),"material result changed for "+case.tag)
        if row["changes"]:
            counts[str(len(row["inserted"]))] += 1
        elif row["decline"]:
            counts["redirect_after_open"] += 1
        else:
            counts["other_opening"] += 1
    require(counts=={"0":6,"1":5,"2":4,"3":23,"redirect_after_open":8,"other_opening":6},
            "wrong material outcomes")
    return dict(schema="stoneage.quest.request-other-debits.r1",carrier_sha256=CARRIER,
                previous_blob=openings.BLOB,source_sha256=_source(rows),
                inputs_sha256=digest([asdict(c) for c in cases]),observations=rows,
                summary=dict(cases=len(cases),decline_forks=sum(r["decline"] for r in rows.values()),
                             confirmed=sum("effects" in r for r in rows.values()),
                             cleared_slots=sum(len(r["cleared"]) for r in rows.values()),outcomes=dict(counts)),
                limits=dict(native_inventory=False,native_item_factory=False,natural_inputs=False,
                            actual_reward=False,rollback=False,player_write=False,runtime_enabled=False))


def collect(root=None):
    if root is None:
        doc = _load(NAME,BLOB)
        result = _package(doc["observations"])
        require(serialize(doc)==serialize(result),"changed material receipt")
    else:
        result = _package(_measure(Path(root).resolve()))
    require(git_blob((serialize(result)+"\n").encode())==BLOB,"material receipt digest")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    print(serialize(collect(parser.parse_args().root)))
