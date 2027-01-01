"""Account for all 193 single-condition changes without treating a redirect as the intended selection."""
import argparse
from collections import Counter

from tools import stoneage_quest_redirect_evidence as receipts
from tools import stoneage_quest_request_condition_inversions as conditions
from tools import stoneage_quest_request_unselected_inputs as misses
from tools import stoneage_quest_station_message_inputs as messages
from tools import stoneage_quest_switched_evidence as switched
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-CHANGED-MESSAGES-20270101.json"
PIN = "88636a4e5f009aa5f3a22b699880df3c3e64c8be"


def _message(i, ref, outcome):
    before = ref["before"]
    effect = ref["early_change"]
    if i in (39,70):
        n = 26 if i == 39 else 25
        require(n in before[1] and effect == [[["take",n]],[],[],[],before], "not an existing flag")
    elif i == 138:
        require(before[0] == [[5,2593]] and effect == [[["remove"]],[5],[],[],[[],*before[1:]]],
                "different early removal")
    else:
        require(effect is None, "unverified first-window effect")
    silent = ref["header"] is None
    post = effect[-1] if effect else before
    require((silent or ref["header"] == [0,4,231])
            and serialize(outcome) == serialize(dict(reply=None if silent else 4,post=post)),
            "reply without a window or wrong post")
    return dict(status="silent" if silent else "acknowledged", reply=outcome["reply"],
                early=effect, post=post, changed=post!=before, trace=digest(outcome))


def _messages(receipt):
    cases = messages.targets()
    rows = receipts._check(receipt,"changed-messages",list(cases))
    require(receipt["inputs"] == messages.PIN and receipt["service_return"] is False,
            "unverified message population")
    observed = {}
    for i,identity,result in rows:
        r, _, opening = cases[i]
        require(identity == digest([r["section"],r["before"],opening]), "different message address")
        observed[i] = dict(script=r["script"],selected=r["selected"],selected_section=r["section"],
                           before=r["before"],opening=r["trace"],selection_type="MESSAGE",
                           evidence=_message(i,r,result))
    return observed


def _bind(r, hit):
    require(hit["script"] == r["script"] and hit["before"] == r["before"]
            and hit["selection_type"] == r["status"] and hit["selected"] == r["selected"]
            and hit["selected_section"] == r["target"]["section"] and hit["opening"] == r["trace"]
            and r["selected"][0] != r["ordinal"] and r["field30"] == 0 and r["field30_read"] is False,
            "different response owner")
    return hit["evidence"]


def _join(rows, responses, unselected):
    entries, signatures = [], {}
    for r in rows:
        i = r["index"]
        if r["target"] is not None:
            result = _bind(r,responses.pop(i))
        else:
            old = unselected.pop(i)
            require(all(r[k] == old[k] for k in ("trace","status","script","before","field30","stop"))
                    and r["header"] is None and r["selected"] == [-1,-1], "unexpected no-selection result")
            result = dict(status=r["status"],stop=r["stop"],independent=bool(old["matches"]))
        signature = digest([r["script"],r["before"],r["field30"]])
        selected = [r["status"],r["selected"],r["trace"],result["status"]]
        require(signatures.setdefault(signature,selected) == selected,"different result for same input")
        entries.append(dict(**r,input_id=signature,result=result))
    require(not responses and not unselected and len(entries)==len({r["index"] for r in entries})==193
            and len(signatures)==178, "unbound condition change")
    return entries


def report():
    base = conditions.report()
    other = switched.report()
    record = _load(NAME,PIN)
    related = _load(switched.NAME,switched.PIN)
    require(all(record[k] == related[k] for k in ("commit","run","job")), "unrelated observations")
    hits = _messages(record)
    for r in other["entries"]:
        require(r["index"] not in hits, "repeated address")
        hits[r["index"]] = r
    unselected = misses.report()
    absent = {i:r for r in unselected["entries"] for i in r["indices"]}
    entries = _join(base["entries"],hits,absent)
    summary = dict(trials=len(entries),inputs=len({r["input_id"] for r in entries}),
                   outcomes=dict(Counter(r["status"] for r in entries)),
                   messages=dict(Counter(r["result"]["status"] for r in entries if r["status"]=="MESSAGE")),
                   early=[r["index"] for r in entries if r["early_change"] is not None],
                   without_independent_control=sum(r["result"].get("independent") is False for r in entries))
    return dict(schema="stoneage.quest.condition-responses.r1",summary=summary,entries=entries,
                sources=dict(controls=base["sha256"],absent=unselected["sha256"],switched=other["sha256"],messages=PIN),
                sha256=digest(entries),limits=dict(random_result=False,player_write=False,natural_route=False,
                                                  same_trial=False,service_return=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index",type=int)
    args = parser.parse_args()
    doc = report()
    rows = doc.pop("entries")
    if args.index is not None:
        doc["entry"] = next((r for r in rows if r["index"] == args.index),None)
        if doc["entry"] is None:
            parser.error("not a single-condition change")
    print(serialize(doc))
