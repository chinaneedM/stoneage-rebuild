"""One source-keyed lifecycle frontier, without promoting archive tests to gameplay.

Scope: the pinned ExChangeMan PC carrier only. The existing WarpMan courier
contract is listed separately. References address validated report arrays;
the raw source and previous reports are not copied or modified.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json
from pathlib import Path

from tools import stoneage_quest_exchange_remaining as observed
from tools import stoneage_quest_request_accept_index as ai
from tools import stoneage_quest_request_accept_group_outcomes as accepts
from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_issue_comparisons as issues
from tools import stoneage_quest_request_unnumbered_issues as anonymous
from tools import stoneage_quest_request_joint_comparisons as joints
from tools import stoneage_quest_request_message_index as mi
from tools import stoneage_quest_request_message_openings as ordinary
from tools import stoneage_quest_request_message_alternates as alternates
from tools import stoneage_quest_request_message_ordinals as ordinals
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_message_special as special
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_debit_groups as debits
from tools import stoneage_quest_request_message_reply_links as replies
from tools import stoneage_quest_request_cleanup as clean
from tools import stoneage_quest_request_cleanup_revisit as revisit
from tools import stoneage_quest_courier_reference as courier
from tools import stoneage_quest_courier_grant as grant
from tools.stoneage_quest_exchange_audit import audit, Case, CARRIER, frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_index import CATALOGUE_BLOB
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
ROLES = {"REQUEST":81,"ACCEPT":494,"MESSAGE":769,"CLEAN":5}
GROUPS = {"REQUEST":92,"ACCEPT":654,"MESSAGE":1979,"CLEAN":7}
SERVICES = {"GetPet","DelPet","GetRandItem","NpcWarp"}
ROOT = Path(__file__).resolve().parents[1]/"research/recovered"


def _key(row):
    return row["script"], row["ordinal"]


def _catalogue(cat, req, acc, msg):
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in cat["source_event_blocks"]}
    require(len(blocks)==len(cat["source_event_blocks"])==1349
            and Counter(b["raw_type"] for b in blocks.values())==ROLES,
            "different source section population")
    owners=defaultdict(list)
    seen=set()
    for r in cat["source_creation_references"]:
        key=r["create_source_path"],r["create_brace_ordinal"]
        require(key not in seen,"duplicate original CREATE reference")
        seen.add(key)
        owners[r["original_script_path"]].append(list(key))
    require(len(seen)==315 and len(owners)==295,"different creation population")
    sections={}
    for role,rows in (("REQUEST",req),("ACCEPT",acc),("MESSAGE",msg)):
        for r in rows:
            key=_key(r)
            require(key in blocks and key not in sections and blocks[key]["raw_type"]==role
                    and r["section"]==blocks[key][SECTION]
                    and _same(r["number"],blocks[key]["event_number"]),"different section or role")
            sections[key]=(r["groups"],r["syntax"])
    for key,(n,_,fields) in clean.TARGETS.items():
        require(key not in sections and blocks[key]["raw_type"]=="CLEAN"
                and blocks[key]["event_number"]==-1 and type(n) is int,"different CLEAN declaration")
        sections[key]=(len(fields),"parsed")
    require(sections.keys()==blocks.keys(),"missing source section")
    result={}
    for key,b in sorted(blocks.items()):
        groups,syntax=sections[key]
        require(type(groups) is int and groups>=0 and (groups>0)==(syntax=="parsed"),
                "invalid parsed group population")
        result[key]=dict(script=key[0],ordinal=key[1],role=b["raw_type"],number=b["event_number"],
                         section=b[SECTION],script_sha256=b["source_file_sha"],
                         condition=b["condition_expression_decoded_cp950_UTF8_sha256"],
                         syntax=syntax,closed=b["source_End_found"],owners=sorted(owners[key[0]]),
                         operations=sorted(b["source_operations"]),
                         declared_services=sorted(SERVICES.intersection(b["source_operations"])),
                         groups=[dict(group=j,observations=[],comparisons=[]) for j in range(1,groups+1)],
                         holds=[],joint=[],runtime="not_enabled")
    require({k:sum(len(r["groups"]) for r in result.values() if r["role"]==k) for k in ROLES}==GROUPS,
            "different group denominator")
    return result


def _source_only(cat,rows):
    # The catalogue also contains an exact script reference with no TYPE,
    # EVENT, EventNo or EventEnd controls. Never invent a synthetic section.
    paths={r["script"] for r in rows}
    scripts={r["path"]:r for r in cat["source_scripts"]}
    require(len(scripts)==295 and paths<=scripts.keys() and len(paths)==294,
            "different event-bearing script population")
    key,=scripts.keys()-paths
    r=scripts[key]
    require(key=="genout/msg_1006_18_22" and r["original_size"]==34
            and r["original_sha256"]=="b9059845290da85055a0ffaf381e17e01a785550ba671c95b361458026cb2839"
            and not r["actual_block_type_counts"]
            and r["source_control_lines"]==dict(EventNo=0,TYPE=0,EVENT=0,EventEnd=0),
            "different zero-event source")
    owners=sorted([x["create_source_path"],x["create_brace_ordinal"]]
                  for x in cat["source_creation_references"] if x["original_script_path"]==key)
    require(owners==[["genout/shop_m.create",13]],"different zero-event ownership")
    return [dict(script=key,script_sha256=r["original_sha256"],original_size=r["original_size"],
                 owners=owners,reason="no_event_controls",runtime="not_enabled")]


def _section(rows, role, r):
    key=_key(r)
    require(key in rows and type(key[1]) is int and rows[key]["role"]==role
            and rows[key]["section"]==r["section"],"foreign section reference")
    return rows[key]


def _group(rows,role,r):
    owner=_section(rows,role,r)
    j=r["group"]
    require(type(j) is int and 1<=j<=len(owner["groups"]),"foreign condition group")
    return owner["groups"][j-1]


def _ref(source,offset,r,status,**extra):
    return dict(source=source,offset=offset,trace=digest(r),status=status,**extra)


def _primary(rows,role,r,source,offset,status,**extra):
    g=_group(rows,role,r)
    require(not g["observations"],"duplicate primary group")
    g["observations"].append(_ref(source,offset,r,status,**extra))
    return g


def _requests(rows, numbered, anon, joint):
    for i,r in enumerate(numbered["entries"]):
        status=r["status"]
        require(status in ("primary","independent","different_only"),"unknown request result")
        _primary(rows,"REQUEST",r,"issue_comparisons",i,
                 "same_input_take" if status!="different_only" else "different_input_only",detail=status)
    for i,r in enumerate(anon["entries"]):
        require(r["status"] in ("issued","no_issue"),"unknown negative request")
        _primary(rows,"REQUEST",r,"unnumbered_issues",i,
                 "returned_issue" if r["status"]=="issued" else "returned_no_issue")
    for i,r in enumerate(joint["entries"]):
        owner=_section(rows,"REQUEST",r)
        require(len(owner["groups"])==2 and not owner["joint"],"duplicate joint")
        owner["joint"].append(_ref("joint_comparisons",i,r,"joint_opening_only"))
    require(sum(len(r["joint"]) for r in rows.values())==11,"joint population")


def _accepts(rows,doc):
    require(digest([doc["entries"],doc["exceptions"]])==doc["sha256"],"foreign ACCEPT report")
    for i,r in enumerate(doc["entries"]):
        _primary(rows,"ACCEPT",r,"accept_group_outcomes",i,r["result"],opening=r["opening"])
    for i,r in enumerate(doc["exceptions"]):
        owner=_section(rows,"ACCEPT",r)
        require(not owner["groups"] and not owner["holds"],"wrong ACCEPT exception")
        owner["holds"].append(_ref("accept_exceptions",i,r,r["hold"]))


def _opening_status(r):
    status=r["status"]
    if status=="selected":
        return "selected_silent" if r.get("header") is None else "selected_opening"
    require(status in ("redirected","no_match","held","service_stop"),"unknown MESSAGE selection")
    return status


def _messages(rows, normal, alt, ordinal, lengthy, exceptional, flag_rows, credit_rows, debit_rows, reply_doc):
    for i,r in enumerate(normal):
        _primary(rows,"MESSAGE",r,"message_openings",i,_opening_status(r),selection=r["selected"])
    for source,records in (("message_alternates",alt),("message_ordinals",ordinal)):
        for i,r in enumerate(records):
            g=_group(rows,"MESSAGE",r)
            require(g["observations"] and g["observations"][0]["source"]=="message_openings",
                    "supplement without ordinary target")
            g["observations"].append(_ref(source,i,r,_opening_status(r),selection=r["selected"]))
    for i,r in enumerate(lengthy):
        _primary(rows,"MESSAGE",r,"message_long",i,_opening_status(r),selection=r["selected"])
    for i,r in enumerate(exceptional):
        if r["group"] is None:
            owner=_section(rows,"MESSAGE",r)
            require(not owner["groups"] and not owner["holds"],"wrong MESSAGE exception")
            owner["holds"].append(_ref("message_special",i,r,r["status"],stop=r["stop"]))
        else:
            _primary(rows,"MESSAGE",r,"message_special",i,_opening_status(r),selection=r["selected"])
    grouped=defaultdict(list)
    for i,r in enumerate(flag_rows):
        grouped[(*_key(r),r["group"])].append((i,r))
    for key,records in grouped.items():
        g=_group(rows,"MESSAGE",records[0][1])
        require(not g["observations"],"duplicate flag group")
        for i,r in records:
            require(_group(rows,"MESSAGE",r) is g,"different flag owner")
            effect=r["effect"]
            status="selected_effect" if effect in ("activated","reasserted") else (
                "no_match" if effect=="random_stop" else "redirected")
            g["observations"].append(_ref("message_flags",i,r,status,effect=effect))
    for i,r in enumerate(credit_rows):
        g=_primary(rows,"MESSAGE",r,"message_credits",i,
                   "selected_effect" if r["status"]=="selected" else "redirected",
                   selection=r["selected"])
        if r["preloaded"] is not None:
            v=r["preloaded"]
            require(v["status"]=="selected" and _same(v["selected"],[r["ordinal"],r["group"]]),
                    "wrong preloaded credit")
            g["observations"].append(_ref("message_credits",i,r,"selected_effect",control="preloaded"))
    for i,r in enumerate(debit_rows):
        _primary(rows,"MESSAGE",r,"message_debit_groups",i,
                 "service_stop" if r["result"]=="service" else "selected_effect",detail=r["result"])
    require(digest(reply_doc["entries"])==reply_doc["sha256"],"different reply report")
    for i,r in enumerate(reply_doc["entries"]):
        if r["selected_type"]!="MESSAGE":
            continue
        o,j=r["selected"]
        g=_group(rows,"MESSAGE",dict(script=r["script"],ordinal=o,group=j,section=r["section"]))
        kinds=[w["kind"] for w in r["links"]]
        require(kinds and all(k in ("reply","silent") for k in kinds),"different reply type")
        g["comparisons"].append(_ref("message_reply_links",i,r,
            "independent_reply" if "reply" in kinds else "independent_silent",witnesses=len(kinds)))


def _cleanup(rows,doc,inputs):
    require(digest(inputs)==doc["entries_sha256"],"different CLEAN receipt")
    grouped=defaultdict(list)
    for i,r in enumerate(inputs):
        group=r["branch"]
        grouped[(*_key(r),group)].append((i,dict(r,group=group)))
    for _,members in grouped.items():
        require(len(members)==2 and {r["guarded"] for _,r in members}=={True,False},"missing CLEAN input")
        g=_group(rows,"CLEAN",members[0][1])
        require(not g["observations"],"duplicate CLEAN group")
        for i,r in members:
            require(_group(rows,"CLEAN",r) is g and len(r["outcomes"])==4,"wrong CLEAN branch")
            g["observations"].append(_ref("cleanup_revisit",i,inputs[i],"controlled_return",
                                      modes=sorted(r["outcomes"]),guarded=r["guarded"]))


def _runtime(rows):
    report,candidates=audit()
    verified=observed.catalogue()
    prior={(r["path"],r["ordinal"]):r for r in verified["rows"]}
    require(prior.keys()==candidates.keys() and len(prior)==51,"different original exchange decision population")
    require(verified["counts"]==dict(observed_bag_only=14,debit_conflict=21,no_accept=1,
            ack_only=3,centre_only=3,currency=4,unresolved_dr=5),"changed observed decisions")
    fixtures,replays,decisions=[],[],[]
    for key,case in sorted(candidates.items()):
        r=rows[key]
        actual=prior[key]
        require(r["role"]=="ACCEPT" and actual["section_sha256"]==r["section"],"different exchange section")
        decision=actual["decision"]
        r["runtime_decision"]=decision
        entry=dict(script=key[0],ordinal=key[1],section=r["section"],sites=actual["sites"],
                   decision=decision,evidence=actual["evidence"],
                   archived_group_returns=sum(g["observations"][0]["status"]=="returned" for g in r["groups"]))
        decisions.append(entry)
        if isinstance(case,Case):
            require(case.section_sha==r["section"] and _same(entry["sites"],[list(s.key) for s in case.sites])
                    and decision in ("debit_conflict","ack_only","no_accept"),
                    "explicit fixture contradicts retained observed decision")
            r["runtime"]="isolated_fixture_only"
            fixtures.append(entry)
        else:
            require(type(case) is str,"unknown fixture hold")
            r["fixture_hold"]=case
            if decision==observed.REPLAY:
                r["runtime"]="observed_bag_replay_only"
                replays.append(entry)
    require(len(fixtures)==report["fixture_sections"]==22 and len(replays)==14
            and Counter(r["decision"] for r in fixtures)==dict(debit_conflict=18,ack_only=3,no_accept=1),
            "fixture/observed replay partition")
    require(not ({(r["script"],r["ordinal"]) for r in fixtures}
                 & {(r["script"],r["ordinal"]) for r in replays}),"fixture promoted")
    recipients,held=courier.contract(ROOT/courier.INDEX)
    grants,held_grants=grant.source_contract()
    require(len(recipients)==len(held)==len(grants)==len(held_grants)==4
            and all(r["role"]=="WarpMan" for r in recipients.values())
            and all(r["role"]=="WarpMan" for r in grants.values()),"different courier contract")
    return dict(exchangeman_fixtures=fixtures,fixture_scope=report["scope"],
                exchange_decisions=decisions,exchange_decision_counts=verified["counts"],
                exchange_observed_replay_sections=replays,
                exchange_replay_inputs=verified["replay_inputs"],exchange_site_replays=verified["site_replays"],
                courier=dict(scope="conditional_live_bound_modern_reference",
                    recipients=[dict(key=list(k),script=r["script"],stages=[s["talkevent"] for s in r["stages"]])
                                for k,r in sorted(recipients.items())],
                    grants=[dict(key=list(k),script=r["script"],item=r["item"]) for k,r in sorted(grants.items())],
                    held_recipient_keys=[list(k) for k in sorted(held)],held_grant_keys=[list(k) for k in sorted(held_grants)],
                    genuine_birth_to_delivery=False,source_exp_awarded=False,official_version_verified=False))


def _finish(rows):
    for r in rows.values():
        require(bool(r["groups"])!=bool(r["holds"]),"missing group or exception")
        for g in r["groups"]:
            obs=g["observations"]
            require(obs,"unaccounted group")
            if r["role"]=="MESSAGE":
                statuses={v["status"] for v in obs}
                status=next((s for s in ("selected_effect","selected_opening","selected_silent","service_stop",
                                          "redirected","held","no_match") if s in statuses),None)
                require(status is not None,"unknown MESSAGE frontier")
                g["status"]=status
            elif r["role"]=="CLEAN":
                require(all(v["status"]=="controlled_return" for v in obs),"unverified CLEAN return")
                g["status"]="controlled_return"
            else:
                require(len(obs)==1,"ambiguous primary group")
                g["status"]=obs[0]["status"]
        if r["holds"] or not r["closed"] or r["number"] is None:
            r["next"]="source_exception"
        elif r["role"]=="ACCEPT" and any(g["status"] in ("before_open","service_stop") for g in r["groups"]):
            r["next"]="service_boundary"
        elif r["runtime"]=="observed_bag_replay_only":
            r["next"]="archive_replay_to_runtime_gate"
        elif r["runtime"]=="isolated_fixture_only":
            r["next"]="fixture_contradiction_hold"
        elif r["role"]=="REQUEST" and (r["joint"] or any(g["status"]=="different_input_only" for g in r["groups"])):
            r["next"]="exact_request_reply"
        elif r["role"]=="ACCEPT" and any(g["status"]!="returned" for g in r["groups"]):
            r["next"]="exact_accept_reply_or_selection"
        elif r["role"]=="MESSAGE" and any(g["status"] in ("service_stop","held","no_match","redirected") for g in r["groups"]):
            r["next"]="message_selection_or_service"
        else:
            r["next"]="integration_review"
    return list(rows.values())


def _summary(rows,runtime,source_only):
    result={}
    for role in ROLES:
        selected=[r for r in rows if r["role"]==role]
        statuses=Counter(g["status"] for r in selected for g in r["groups"])
        result[role]=dict(sections=len(selected),groups=sum(statuses.values()),states=dict(statuses),
                          exceptions=sum(bool(r["holds"]) for r in selected),
                          next=dict(Counter(r["next"] for r in selected)),
                          independent_message_comparisons=sum(len(g["comparisons"]) for r in selected for g in r["groups"]))
    return dict(sections=len(rows),scripts=len({r["script"] for r in rows})+len(source_only),
                event_scripts=len({r["script"] for r in rows}),source_only_scripts=len(source_only),groups=sum(GROUPS.values()),
                roles=result,fixture_sections=len(runtime["exchangeman_fixtures"]),
                observed_replay_sections=len(runtime["exchange_observed_replay_sections"]),
                exchange_decisions=runtime["exchange_decision_counts"],
                exchangeman_gameplay_enabled_sections=0,
                courier_recipient_sites=len(runtime["courier"]["recipients"]),
                courier_grant_sites=len(runtime["courier"]["grants"]),
                courier_recipient_stages=sum(len(r["stages"]) for r in runtime["courier"]["recipients"]))


@cache
def _public():
    req=conditions.request_index()["requests"]
    groups=conditions._resolve(req,conditions.load_report()["supplements"])
    req_rows=[dict(script=r["path"],ordinal=r["ordinal"],number=r["event_number"],section=r["section_sha256"],
                   groups=len(groups[conditions.anon._key(r)]),syntax="parsed") for r in req]
    a_doc,at=ai.collect()
    m_doc,mt=mi.collect()
    def shape(table):
        return [dict(r,groups=len(r["group_sizes"])) for r in table]
    cat=frozen_catalogue()
    rows=_catalogue(cat,req_rows,shape(at),shape(mt))
    numbered,anon,joint=issues.report(),anonymous.report(),joints.report()
    _requests(rows,numbered,anon,joint)
    a=accepts.report()
    _accepts(rows,a)
    od=ordinary.report()["entries"]
    al=alternates.report()["entries"]
    oo=ordinals.report()["entries"]
    lo=long.report()["entries"]
    sp=special.report()["entries"]
    fl=flags.report()["entries"]
    cr=credits.load_report()["entries"]
    de=debits.report()["entries"]
    re=replies.report()
    _messages(rows,od,al,oo,lo,sp,fl,cr,de,re)
    cd,ci=revisit.collect()
    _cleanup(rows,cd,ci)
    runtime=_runtime(rows)
    result=_finish(rows)
    source_only=_source_only(cat,result)
    summary=_summary(result,runtime,source_only)
    require(summary["sections"]==1349 and summary["scripts"]==295 and
            {k:summary["roles"][k]["exceptions"] for k in ROLES}==
            {"REQUEST":0,"ACCEPT":15,"MESSAGE":5,"CLEAN":0},"changed overall scope: "+serialize(summary))
    return serialize(dict(schema="stoneage.quest.lifecycle-frontier.r1",carrier=CARRIER,
                          sources=dict(catalogue=CATALOGUE_BLOB,request_conditions=conditions.BLOB,
                            issue_comparisons=numbered["sha256"],unnumbered_issues=anon["sha256"],
                            joint_comparisons=joint["sha256"],accept_index=ai.BLOB,
                            accept_group_outcomes=a["sha256"],message_index=mi.BLOB,
                            message_openings=ordinary.BLOB,message_alternates=alternates.BLOB,
                            message_ordinals=ordinals.BLOB,message_long=long.BLOB,message_special=special.BLOB,
                            message_flags=flags.BLOB,message_credits=credits.BLOB,message_debit_groups=digest(de),
                            message_reply_links=re["sha256"],cleanup_revisit=revisit.BLOB),
                          entries=result,source_only=source_only,runtime=runtime,summary=summary,sha256=digest([result,source_only,runtime]),
                          limits=dict(official_version=False,whole_game=False,all_inputs=False,
                                      inferred_service_return=False,continuous_route=False,
                                      player_write=False,new_gameplay_activation=False)))


def report():
    return json.loads(_public())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group()
    p.add_argument("--script")
    group.add_argument("--request-replies", action="store_true", help="exact REQUEST comparisons, optionally by script")
    group.add_argument("--exceptions", action="store_true", help="explain source holds, optionally by script")
    group.add_argument("--frontier",choices=("source_exception","service_boundary","archive_replay_to_runtime_gate","fixture_contradiction_hold",
                           "exact_request_reply","exact_accept_reply_or_selection","message_selection_or_service",
                           "integration_review"))
    group.add_argument("--runtime",action="store_true")
    p.add_argument("--limit",type=int,default=20)
    args=p.parse_args()
    if args.script is not None and (args.frontier or args.runtime):
        p.error("--script may only be combined with --exceptions or --request-replies")
    d=report()
    if args.exceptions or args.request_replies:
        if args.exceptions:
            from tools import stoneage_quest_request_source_exceptions as evidence
        else:
            from tools import stoneage_quest_issue_evidence as evidence
        view=evidence.report(d)
        out={k:v for k,v in view.items() if k not in ("entries", "accept_comparisons")}
        if args.script is not None:
            rows=[r for r in view["entries"] if r["script"]==args.script]
            require(rows,"no matching observations for script")
            out=dict(entries=rows,sources=view["sources"],scope_sha256=view["sha256"],limits=view["limits"])
            if args.request_replies:
                indices = {r["index"] for r in rows}
                out["accept_comparisons"] = [p for p in view["accept_comparisons"] if p["request"] in indices]
    elif args.script:
        rows=[r for r in d["entries"] if r["script"]==args.script]
        source_only=[r for r in d["source_only"] if r["script"]==args.script]
        require(rows or source_only,"unknown script")
        out=dict(entries=rows,source_only=source_only,scope_sha256=d["sha256"])
    elif args.frontier:
        require(1<=args.limit<=100,"bounded frontier limit")
        rows=[r for r in d["entries"] if r["next"]==args.frontier]
        out=dict(total=len(rows),entries=[{k:r[k] for k in ("script","ordinal","section","role","number","next")}
                    for r in rows[:args.limit]],scope_sha256=d["sha256"])
    elif args.runtime:
        out=d["runtime"]
    else:
        out={k:d[k] for k in ("summary","sha256")}
    print(serialize(out))
