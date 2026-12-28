"""Compare independently recorded special MESSAGE openings.

Keep the ten non-station roster inputs and their empty controls separate.
Only compact route trials carry reply arrays. A shared selection at a
different level or with an extra flag cannot supply a missing outcome.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_carried_teams as carried
from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_message_special as special
from tools import stoneage_quest_request_redirect_messages as messages
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_service_decisions as decisions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


INDICES = [*range(12,18),19,20,21,22]
FIELDS = ("slots","now","end","level","field17")
SECTION = messages.SECTION
# Each tuple lists independent no-item controls, then exact one-item controls.
PORU = {
    12: (("flag",66),), 13: (("flag",69),), 14: (("ordinary",648),),
    15: (("ordinary",663),("flag",72),("flag",75)),
    16: (("ordinary",667),("flag",76),("flag",79)),
    17: (("ordinary",671),("ordinary",672),("alternate",44)),
}


def _ref(m, position, raw):
    return dict(source=m.NAME,blob=m.BLOB,position=position,trace=digest(raw))


def _owner(blocks, script, selected):
    if _same(selected,[-1,-1]):
        return dict(selected_section=None,selected_type=None,selected_number=None)
    require(type(selected) is list and len(selected)==2 and all(type(v) is int for v in selected)
            and selected[1]>0 and (script,selected[0]) in blocks, "invalid selected section")
    b = blocks[script,selected[0]]
    return dict(selected_section=b[SECTION],selected_type=b["raw_type"],selected_number=b["event_number"])


def _special(i, raw, blocks):
    p,n,j = raw["script"],raw["ordinal"],raw["group"]
    special._check_pet(p,n,j,raw)
    b = blocks[p,n]
    require(b[SECTION]==raw["section"] and b["raw_type"]=="MESSAGE" and b["event_number"]==-1,
            "different special target")
    def record(r,pos,units):
        require("post" not in r and "replies" not in r, "unrecorded post or reply")
        return dict(_ref(special,pos,r),script=p,before=raw["input"],roster=units,
                    **{k:r[k] for k in ("selected","header","stop","status","reason","ops",
                                        "trace_sha256","pet_reads","accept_del")},
                    **_owner(blocks,p,r["selected"]),post=None)
    main = record(raw,["entries",i],raw["roster"])
    empty = record(raw["empty"],["entries",i,"empty"],[])
    return dict(main,index=i,ordinal=n,group=j,section=raw["section"],number=-1,empty=empty)


def _windows():
    wanted = {k for group in PORU.values() for k in group} | {("ordinary",731),("ordinary",732)}
    windows = {}
    flags = messages.flags.collect()["observations"]
    for name,w in (*messages._ordinary(),*messages._operations()):
        key = name,w["position"][1]
        if key not in wanted:
            continue
        post = None
        if name=="flag":
            raw = flags[key[1]]
            post = raw["post"]
            require(w["trace"]==digest(raw) and _same(post,w["before"]), "different flag post")
        require(key not in windows and _same(w["roster"],[]) and _same(w["header"],[0,4,231])
                and w["stop"]=="return" and _same(w["physical_selected"],w["selected"]),
                "different independent MESSAGE input")
        windows[key] = dict(w,post=post)
    require(windows.keys()==wanted, "missing MESSAGE control")
    return windows


def _requests():
    doc = conditions.load_report()
    groups = conditions._resolve(conditions.request_index()["requests"],doc["supplements"])
    cases = list(conditions._cases(groups))
    require(digest([[k,j,c,_post(s),f] for k,j,c,s,f in cases])==doc["inputs_sha256"],
            "different condition order")
    for i in (254,256,258):
        k,j,c,s,bits = cases[i]
        p,n = k.rsplit("#",1)
        raw = doc["observations"][i]
        require(bits==0 and raw[3] is False and raw[4] is None, "different condition observation")
        yield i,dict(_ref(conditions,["observations",i],raw),script=p,before=_post(s),roster=[],
                     target=[int(n),j],inverted=c,selected=raw[0],header=raw[2],stop=raw[1],post=None)


def _compare(anchor, w, blocks, differences, selected=None):
    actual = [k for k,a,b in zip(FIELDS,anchor["before"],w["before"],strict=True) if not _same(a,b)]
    require(anchor["script"]==w["script"] and _same(anchor["roster"],w["roster"])
            and actual==differences and _same(w["selected"],selected or anchor["selected"]),
            "different actor, ordered roster or selected group")
    owner = _owner(blocks,w["script"],w["selected"])
    if selected is None:
        require(owner["selected_section"]==anchor["selected_section"] and _same(w["header"],anchor["header"])
                and (w["stop"]==anchor["stop"] or (w["stop"] is None and w["source"]==roster.NAME
                     and w["position"]==["observations","16","offers","above"])), "different comparison window")
    return dict(w,**owner,differences=actual,same_input=not actual,
                compared_to={k:anchor[k] for k in ("source","position")})


def _item(row, windows, blocks):
    i,empty = row["index"],row["empty"]
    require(_same(row["before"][0],[[5,[2474,2432,2478,2477,2432,2478][i-12]]])
            and _same(row["selected"],[row["ordinal"],1]) and empty["status"]=="redirected",
            "different one-slot control")
    result = []
    for j,key in enumerate(PORU[i]):
        w = windows[key]
        with_item = j==2
        earlier = i>=15 and not with_item
        selected = [empty["selected"][0]-1,1] if earlier else empty["selected"]
        num = None if earlier else {12:55,13:57,15:55,16:57}.get(i)
        change = [[["take",num]],[],[],[],w["before"]] if num else None
        target = selected if j==0 else empty["selected"]
        require(_same(w["target"],target) and _same(w["early_change"],change)
                and _same(w["before"][0],row["before"][0] if with_item else [])
                and _same(empty["ops"],[] if i in (14,17) else [["take",55 if i in (12,15) else 57]])
                and (not num or num in w["before"][1]), "wrong target, bag or flag reassertion")
        match = _compare(empty,w,blocks,[] if with_item else ["slots"],selected)
        require(match["selected_number"]==(num or -1) and match["selected_type"]=="MESSAGE",
                "different selected number")
        result.append(match)
    return result


def _levels(low, offer, condition, blocks):
    n,level,end,code,bound = roster.CASES[1]
    require((n,level,end)==(16,16,(15,)) and low["script"]==offer["script"]==roster.MAIN
            and _same(low["before"],_post(Start(end=end))) and low["header"] is None
            and low["status"]=="selected" and low["selected_type"]=="MESSAGE"
            and _same(offer["before"],_post(Start(now=(16,),end=end))) and offer["selected_number"]==16
            and offer["selected_type"]=="ACCEPT", "different silent selection or earlier offer")
    old = roster.load_report()["observations"]["16"]
    raw = old["low"]
    before = _post(Start(end=end,level=level-1))
    require(_same(raw["post"],before) and not raw["replies"] and not raw["headers"]
            and _same(condition["before"],before), "different low-level observation")
    other = dict(_ref(roster,["observations","16","low"],raw),script=roster.MAIN,before=before,roster=[],
                 selected=raw["selected"][0],header=None,stop=raw["stop"],post=raw["post"])
    low["comparisons"] = [_compare(low["empty"],w,blocks,["level"]) for w in (condition,other)]

    doc,trials = decisions.collect()
    trial = trials[53]
    decisions.check_observation(trial,position=53)
    decline = old["offers"]["above"]
    units = [list(t) for t in roster._rosters(code,bound)["above"]]
    carried_row = _load(carried.NAME,carried.BLOB)["records"]["16"]["order_0"]
    before = _post(Start(now=(n,),end=end,level=level))
    require(_same(before,decline["post"]) and _same(before,trial["before"])
            and _same(before,carried_row["request"]["post"]) and _same(units,trial["roster"])
            and _same(units,carried_row["units"]) and _same(trial["scans"][:-1],carried_row["scans"])
            and trial["script"]==roster.MAIN and trial["section"]==offer["selected_section"]
            and _same(decline["section"],[trial["ordinal"],trial["group"]]) and decline["declined_header"] is None
            and _same(trial["header"],decline["header"]) and trial["stop"]==decisions.TEAM,
            "unrelated roster evidence")
    require(trial["scans"][0][4]==carried_row["scans"][0][4]=="return", "different first scan stop")
    base = dict(script=roster.MAIN,before=before,roster=units,selected=decline["section"],header=decline["header"])
    refs = [dict(_ref(roster,["observations","16","offers","above"],decline),**base,
                 stop=None,outcome="declined",post=decline["post"]),
            dict(_ref(decisions,["trials",53],doc["trials"][53]),**base,stop=trial["scans"][0][4],
                 outcome=trial["stop"],post=None),
            dict(_ref(carried,["records","16","order_0"],carried_row),**base,
                 stop=carried_row["scans"][0][4],outcome=carried_row["final"][2],post=None)]
    offer["comparisons"] = [_compare(offer,w,blocks,["level"]) for w in refs]


def _routes(data):
    inter = routes.interlock
    require(inter._inputs()==data["inputs_sha256"], "different route inputs")
    cases = {c.tag:c for group in inter.checks() for c in group}
    for name in ("no-4-0","missing-2735","main"):
        main = name=="main"
        if main:
            field,index,path,state = "main",0,inter.ORDER[0],inter.STARTS[0]
        else:
            c = cases[name]
            field,index,path,state = "controls",name,c.path,c.start
        raw = data[field][index]
        before = _post(state)
        selected = [3 if main else 4 if name=="no-4-0" else 2,1]
        expected = dict(selected=[selected,None],decline=False,headers=[[4,231]],changes=[],post=before,
                        replies=[4],stop="return",cleared=[],requested=[],inserted=[])
        if main:
            expected.update(selected=[selected,selected,None],decline=True,headers=[[12,234],[1,231]],
                            replies=[4,1],changes=[[1,[["take",41]]]],post=_post(inter.STARTS[1]))
        require(_same(raw,expected), "different independent reply sequence")
        yield name,dict(_ref(routes,["observation","interlock",field,index],raw),script=path,before=before,
                        roster=[],selected=selected,header=[0,*raw["headers"][0]],stop=raw["stop"],
                        selections=raw["selected"],headers=raw["headers"],replies=raw["replies"],
                        changes=raw["changes"],post=raw["post"])


def _matrix(rows, windows, requests, replies, blocks):
    both,neither = rows[21]["empty"],rows[22]["empty"]
    single = windows["ordinary",731]
    rows[21]["comparisons"] = [_compare(both,single,blocks,["end"]),
                               _compare(both,replies["missing-2735"],blocks,["end","field17"])]
    rows[22]["comparisons"] = [_compare(neither,w,blocks,[]) for w in (windows["ordinary",732],requests[258])]
    result = []
    for end,selected,opening,others,reply in (
        ((),[4,1],neither,rows[22]["comparisons"],replies["no-4-0"]),
        ((4,),[3,1],requests[256],[],replies["main"]),
        ((42,),[2,1],single,[],None),
        ((4,42),[2,1],both,[],None)):
        script = neither["script"]
        require(script==opening["script"] and not opening["roster"] and opening["stop"]=="return"
                and _same(opening["before"],_post(Start(end=end))) and _same(opening["selected"],selected)
                and _same(opening["header"],[0,12,234] if end==(4,) else [0,4,231]),
                "different end flags, opening or target")
        owner = _owner(blocks,script,selected)
        compared = _compare(dict(opening,selected_section=owner["selected_section"]),reply,blocks,[]) if reply else None
        refs = [{k:w[k] for k in ("source","blob","position","trace")} for w in [opening,*others]]
        result.append(dict(script=script,before=opening["before"],roster=[],end=list(end),selected=selected,
                           **owner,header=opening["header"],openings=refs,reply=compared))
    return result


def _join(entries, windows, requests, replies, blocks):
    sources = {"ordinary":messages.ordinary,"alternate":messages.alternates,"flag":messages.flags}
    for (kind,i),w in windows.items():
        src = sources[kind]
        require(_same([w["position"],w["source"],w["blob"]],
                      [["observations" if kind=="flag" else "indices",i],src.NAME,src.BLOB]),
                "different comparison address")
    for i,w in requests.items():
        require(_same(w["position"],["observations",i]) and w["source"]==conditions.NAME,
                "different REQUEST comparison address")
    for name,w in replies.items():
        field = ["main",0] if name=="main" else ["controls",name]
        require(_same(w["position"],["observation","interlock",*field]) and w["source"]==routes.NAME,
                "different route comparison address")
    rows = {i:_special(i,entries[i],blocks) for i in INDICES}
    for i in PORU:
        rows[i]["comparisons"] = _item(rows[i],windows,blocks)
    _levels(rows[19],rows[20],requests[254],blocks)
    matrix = _matrix(rows,windows,requests,replies,blocks)
    comparisons = [w for r in rows.values() for w in r["comparisons"]]
    require(len({(w["source"],tuple(w["position"])) for w in comparisons})==len(comparisons),
            "duplicated independent comparison")
    summary = dict(groups=len(rows),sections=len({r["section"] for r in rows.values()}),
                   empty=dict(Counter(r["empty"]["status"] for r in rows.values())),
                   item_sets=len(PORU),item_selection_changed=sum(
                       rows[i]["comparisons"][0]["selected"]!=rows[i]["empty"]["selected"] for i in PORU),
                   empty_reasserted=sum(bool(r["empty"]["ops"]) for r in rows.values()),
                   comparisons=len(comparisons),same_input=sum(w["same_input"] for w in comparisons),
                   level_differences=sum(w["differences"]==["level"] for w in comparisons),
                   end_combinations=len(matrix),independent_replies=sum(bool(r["reply"]) for r in matrix))
    return list(rows.values()),matrix,summary


@cache
def _public():
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    route_data = routes.load_report()["observation"]["interlock"]
    rows,matrix,summary = _join(special.report()["entries"],_windows(),dict(_requests()),dict(_routes(route_data)),blocks)
    sources = {m.NAME:m.BLOB for m in (special,messages.ordinary,messages.alternates,messages.flags,conditions,
                                        routes,decisions,roster,carried)}
    return serialize(dict(schema="stoneage.quest.request-message-special-links.r1",entries=rows,end_matrix=matrix,
                          summary=summary,sha256=digest([rows,matrix]),sources=sources,
                          limits=dict(continuous_visit=False,borrowed_reply=False,special_post_recorded=False,
                                      service_result=False,gameplay_enabled=False,player_write=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and index in INDICES, "expected a comparable MESSAGE-SPECIAL index")
    return next(r for r in doc["entries"] if r["index"]==index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index",type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k:data[k] for k in ("summary","sha256")}))
