"""Trace retained CLEAN flag changes to REQUEST conditions and independent windows.

A literal comparison is not a callback, an accepted request or a continuous
route. The endpoint projection removes a bit only for analysis; it never
writes an actor or claims the CLEAN confirmation actually occurred there.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_cleanup as clean
from tools import stoneage_quest_request_cleanup_delivery_links as delivery
from tools import stoneage_quest_request_cleanup_revisit as revisit
from tools import stoneage_quest_request_competing_groups as scans
from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_unnumbered_issues as anonymous
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

FLAGS = (2, 13, 18, 19)
TOUR = "jaruga/event/oev_0"
DIRECT = {2: {("sainasu/event/event02_1", 2), ("sainasu/event/event02_2", 2), (TOUR, 5)},
          13: {("sainasu/event/event13_1", 2)},
          18: {("jaruga/event/20501ev3", 5)},
          19: {("jaruga/event/20501ev1", 4)}}


def _related(refs, groups):
    require(len(refs) == 81 and len(groups) == 81 and sum(map(len, groups.values())) == 92,
            "changed REQUEST condition population")
    result = {}
    for flag in FLAGS:
        paths, direct = set(), set()
        for r in refs:
            key = (r["path"], r["ordinal"])
            terms = groups[conditions.anon._key(r)]
            if r["event_number"] == flag or any(k in ("ENDEV", "NOWEV") and n == flag
                    for g in terms for k, _, n, _, _ in g):
                direct.add(key)
                paths.add(key[0])
        require(direct == DIRECT[flag], "changed direct flag reader/number scope")
        rows = []
        for r in refs:
            key = r["path"], r["ordinal"]
            if key[0] not in paths:
                continue
            for j, terms in enumerate(groups[conditions.anon._key(r)], 1):
                rows.append(dict(script=key[0], ordinal=key[1], group=j, number=r["event_number"],
                                 section=r["section_sha256"], condition=r["condition_sha256"],
                                 direct=key in direct, terms=terms))
        result[flag] = sorted(rows, key=lambda r:(r["script"], r["ordinal"], r["group"]))
    require({f:len(rows) for f,rows in result.items()} == {2:6,13:1,18:1,19:3},
            "changed related script context")
    return result


def _actor(post):
    slots, now, end, level, field17 = post
    require(all(type(v) is int for v in [level, field17, *now, *end])
            and not set(now)&set(end) and now == sorted(set(now)) and end == sorted(set(end))
            and all(type(s) is type(v) is int and 5 <= s <= 19 and v > 0 for s,v in slots)
            and slots == [list(p) for p in sorted(dict(slots).items())], "invalid actor image")
    return Start(tuple(v for _,v in slots), tuple(now), tuple(end), level, field17)


def _evaluate(rows, post, field):
    actor = _actor(post)
    result = []
    for r in rows:
        require(field is not None or all(t[0] != "SP" for t in r["terms"]), "unknown SP input")
        literal = all(conditions._truth(r["terms"], actor, field or 0))
        number = r["number"]
        ended, active = number in actor.end, number in actor.now
        result.append(dict(script=r["script"], ordinal=r["ordinal"], group=r["group"],
                           number=number, literal=literal, ended=ended, active=active,
                           candidate=literal and not ended and not active))
    return result


def _identity(r):
    return r["script"],r["ordinal"],r["group"]


def _changes(a,b):
    require([_identity(r) for r in a] == [_identity(r) for r in b], "different projection keys")
    return [dict(script=x["script"], ordinal=x["ordinal"], group=x["group"],
                 number=x["number"], literal=[x["literal"],y["literal"]],
                 candidate=[x["candidate"],y["candidate"]])
            for x,y in zip(a,b,strict=True) if (x["literal"],x["candidate"]) != (y["literal"],y["candidate"])]


def _clearable(flag, post, field):
    """Only the declared CLEAN predicates, not the preceding section order."""
    actor = _actor(post)
    result = []
    if flag not in actor.end:
        return result
    for (path, i),(n,item,bits) in sorted(clean.TARGETS.items()):
        if n != flag:
            continue
        if n == 2:
            require(type(field) is int, "missing event-2 field")
            if item in actor.ids:
                continue
            group = next((j for j,bit in enumerate(bits,1) if field&bit), None)
            if group is None:
                continue
        else:
            # Event 19's extra item in TARGETS is a drift control, not a
            # conjunct of CLEAN. A preceding MESSAGE can still shadow CLEAN.
            require(bits == (None,), "unreviewed CLEAN predicate")
            group = 1
        result.append(dict(script=path, ordinal=i, group=group))
    return result


def _same_input_refs(rows, post, field, archive):
    paths = {r["script"] for r in rows}
    sp = {r["script"] for r in rows if any(t[0]=="SP" for t in r["terms"])}
    result = []
    for r in archive:
        path = r["script"]
        if path not in paths or not _same(post,r["before"]):
            continue
        if path in sp:
            if not _same(field,r["field30"]):
                continue
            comparison = "actor5_and_controlled_field30"
        else:
            require(r["field30_read"] is False, "unexpected field read in independent comparison")
            comparison = "actor5_field30_not_read"
        result.append(dict(**{k:r[k] for k in ("source","blob","position","trace","index","script","ordinal",
                                                "group","inverted","selected","header","stop","early_change","status")},
                           comparison=comparison, field30_read=r["field30_read"]))
    return result


def _tour_receipts(doc, groups):
    records = [r for r in doc["entries"] if r["script"] == TOUR]
    require([r["ordinal"] for r in records] == [5,6] and all(r["group"]==1 for r in records),
            "changed tour REQUEST scope")
    result = []
    for r in records:
        i = r["ordinal"]
        spec, = [x for x in groups[2] if (x["script"],x["ordinal"],x["group"]) == (TOUR,i,1)]
        before = [[],[],[2] if i==5 else [],1,20]
        require(r["section"] == spec["section"] and r["number"] == -1 and _same(r["before"],before)
                and _same(r["requested"],[2552]) and _same(r["inserted"],[5]) and not r["cleared"]
                and _same(r["post"],[[[5,2552]],*before[1:]])
                and _same(r["changes"],[[1,[["create"],["insert"],["take",-1]]]])
                and r["status"]=="issued" and r["replies"]==[4,1],
                "wrong anonymous tour reply")
        result.append({k:r[k] for k in ("script","ordinal","section","group","number","source","blob",
                                         "position","trace","before","post","requested","inserted","opening")})
    require(result[0]["section"] != result[1]["section"], "same item is not the same source section")
    return result


def _tour_links(post, refs, receipts):
    return [dict(source=r["source"],blob=r["blob"],position=r["position"],trace=r["trace"],
                 ordinal=r["ordinal"],post=r["post"])
            for r in receipts if _same(post,r["before"]) and any(
                v["script"]==TOUR and _same(v["selected"],[r["ordinal"],1])
                and _same(v["header"],r["opening"]["header"]) and v["stop"]=="return"
                and v["early_change"] is None for v in refs)]


def _retained_states(source, inputs, groups, archive, tour):
    require(digest(inputs)==source["entries_sha256"] and len(inputs)==14, "different CLEAN input receipt")
    states = []
    for i,t in enumerate(inputs):
        flag, field = t["flag"],t["field30"]
        rows = groups[flag]
        before = t["outcomes"]["accept"]["before"]
        base = _evaluate(rows,before,field)
        for stored in (False,True):
            modes = [name for name,(_,write) in revisit.MODES.items() if write is stored]
            a,b = (t["outcomes"][name] for name in modes)
            after = a["after"]
            expected = [before[0], before[1], [n for n in before[2] if n!=flag] if stored else before[2], *before[3:]]
            require(len(modes)==2 and _same(a["before"],before) and _same(b["before"],before)
                    and _same(a["after"],expected) and _same(b["after"],expected)
                    and {a["ack"],b["ack"]}=={0,1}
                    and a["notice"]==b["notice"]==clean.NOTICE
                    and a["stop"]==b["stop"]==("_rand" if stored else "return")
                    and _same(a["reopened"],b["reopened"]) and
                    _same(a["reopened"],None if stored else clean.OFFER), "changed CLEAN stored/ack relation")
            after_groups = _evaluate(rows,after,field)
            refs = _same_input_refs(rows,after,field,archive)
            states.append(dict(clean_index=i,flag=flag,script=t["script"],ordinal=t["ordinal"],
                               branch=t["branch"],guarded=t["guarded"],field30=field,stored=stored,
                               before=before,post=after,actual_reopen=a["reopened"],actual_stop=a["stop"],
                               mode_refs=[dict(mode=m,position=["trials",i,list(revisit.MODES).index(m)],
                                               trace=t["outcomes"][m]["sequence_sha256"],
                                               ack=t["outcomes"][m]["ack"]) for m in modes],
                               before_groups=base,after_groups=after_groups,changes=_changes(base,after_groups),
                               independent_windows=refs,independent_tour_replies=_tour_links(after,refs,tour)))
    return states


def _project(endpoints, groups, shadows):
    result = []
    for r in endpoints:
        if not r["finish"]:
            require(r["status"]=="no_finish", "unexpected unconfirmed endpoint")
            continue
        n,field,post = r["flag"],r["field30"],r["post"]
        require(n in post[2] and n not in post[1] and r["finish"]==[n], "missing returned finish")
        # This is an explicitly conditional projection even if CLEAN
        # literals hold: the actual earlier branches and callback are not run.
        hypothetical = [post[0],post[1],[f for f in post[2] if f!=n],*post[3:]]
        before,after = (_evaluate(groups[n],p,field) for p in (post,hypothetical))
        matching = [s["comparison_position"] for s in shadows if n==19 and _same(s["post"],post)]
        result.append(dict(**{k:r[k] for k in ("source","blob","position","trace","script","ordinal","flag",
                                               "field30","status","post")},
                           clean_literal_matches=_clearable(n,post,field),
                           same_input_as_shadow=matching,
                           independent_clean_indices=[v["clean_index"] for v in r["comparisons"] if v["same_input"]],
                           hypothetical_post=hypothetical,changes=_changes(before,after),
                           actual_clear=False,actual_reissue=False))
    return result


def _summary(groups,states,projected,tour):
    written = [r for r in states if r["stored"]]
    refs = [v for r in states for v in r["independent_windows"]]
    unique = {(v["blob"],tuple(v["position"])) for v in refs}
    return dict(request_sections=81,request_groups=92,related_sections=len({(r["script"],r["ordinal"])
                    for part in groups.values() for r in part}), related_groups=sum(map(len,groups.values())),
                direct_sections=sum(map(len,DIRECT.values())),
                cleanup_inputs=len(states)//2,stored_states=len(states),mode_refs=sum(len(r["mode_refs"]) for r in states),
                with_changes=dict(Counter(r["flag"] for r in written if r["changes"])),
                own_request_gain=sum(any(v["number"]==r["flag"] and v["candidate"]==[False,True]
                                         for v in r["changes"]) for r in written),
                independent_window_links=len(refs),independent_window_addresses=len(unique),
                tour_reply_addresses=len(tour),tour_reply_links=sum(len(r["independent_tour_replies"]) for r in states),
                conditional_delivery_projections=len(projected),
                literal_clean_candidates=sum(bool(r["clean_literal_matches"]) for r in projected),
                shadow_state_matches=sum(bool(r["same_input_as_shadow"]) for r in projected),
                observed_new_reissues=0)


@cache
def _public():
    refs=conditions.request_index()["requests"]
    doc=conditions.load_report()
    groups=_related(refs,conditions._resolve(refs,doc["supplements"]))
    source,inputs=revisit.collect()
    archive=scans.report()
    require(len(archive["entries"])==296 and digest(archive["entries"])==archive["sha256"], "wrong scan population")
    tour_doc=anonymous.report()
    tour=_tour_receipts(tour_doc,groups)
    states=_retained_states(source,inputs,groups,archive["entries"],tour)
    endpoints=delivery.report()
    projected=_project(endpoints["entries"],groups,endpoints["shadows"])
    summary=_summary(groups,states,projected,tour)
    require(summary["stored_states"]==28 and summary["mode_refs"]==56
            and summary["own_request_gain"]==8 and summary["with_changes"]=={2:8}
            and summary["conditional_delivery_projections"]==37 and summary["literal_clean_candidates"]==29,
            "changed CLEAN reissue projection")
    return serialize(dict(schema="stoneage.quest.request-cleanup-reissue.r1",
                          sources=dict(conditions=conditions.BLOB, cleanup=revisit.BLOB,
                                       openings=archive["sha256"], anonymous=tour_doc["sha256"],
                                       delivery=endpoints["sha256"]),
                          groups=groups,states=states,tour=tour,conditional_endpoints=projected,
                          summary=summary,sha256=digest([groups,states,tour,projected]),
                          limits=dict(literal_is_selection=False, same_input_is_same_trial=False,
                                      endpoint_clear_observed=False, native_actor=False,
                                      actual_reissue=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details",action="store_true")
    result=report()
    print(serialize(result if parser.parse_args().details else {k:result[k] for k in ("summary","sha256")}))
