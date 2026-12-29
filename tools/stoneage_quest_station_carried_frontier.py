"""Bounded source and original opening frontier from the measured 1/6/7/8 chain.

All 49 positive-request scripts are independent opening forks, never joined
as a speculative quest order. Observe original callback selection and any
early effects; do not reply, publish successor state or touch the real save.
"""
from collections import Counter,defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_station_seven_eight_trial as carried
from tools import stoneage_quest_request_first_followup_boundaries as prior
from tools import stoneage_quest_request_first_alternatives as alternatives
from tools import stoneage_quest_request_access as access
from tools.stoneage_quest_request_funding import _reachable
from tools.stoneage_quest_exchange_audit import require,frozen_catalogue,bindings,read,NPC
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import Start,talk,compact
from tools.stoneage_quest_exchange_probe import digest

PREFIX=(2427,2414,2414,1206)
KEY=re.compile(r"(NOWEV|ENDEV|ITEM)(!=|<=|>=|=|<|>)([0-9]+)(?:\*([0-9]+))?")
FOCUS_FLAGS={7,8}
FOCUS_ITEM=1206


def source_terms(expression):
    rows=[]
    for group,branch in enumerate(expression.split(","),1):
        for order,term in enumerate(branch.split("&"),1):
            token=term.strip()
            m=KEY.fullmatch(token)
            if m:
                rows.append([group,order,m[1],m[2],int(m[3]),int(m[4]) if m[4] else None])
            elif re.match(r"^(NOWEV|ENDEV|ITEM)\b",token):
                raise ValueError("unreviewed flag/item token")
    return rows


def _condition(raw,block):
    lines=raw.splitlines()
    anchor=block["source_type_line"]-1
    require(lines[anchor].strip()==b"TYPE:REQUEST","different original request anchor")
    section=[]
    for line in lines[anchor+1:]:
        row=line.strip()
        if row==b"EventEnd" or row.startswith(b"TYPE:"):
            break
        section.append(row)
    operands=[row.split(b":",1)[1].strip() for row in section if row.startswith(b"EVENT:")]
    require(len(operands)==1,"different original request condition")
    expr=operands[0].decode("cp950","strict")
    require(sha256(expr.encode()).hexdigest()==block["condition_expression_decoded_cp950_UTF8_sha256"],
            "request condition digest")
    terms=source_terms(expr)
    require(Counter(t[2] for t in terms)=={k:v for k,v in block["condition_keywords"].items()
                                         if k in ("NOWEV","ENDEV","ITEM")},
            "condition token count")
    return terms


def scope(root):
    cat=frozen_catalogue()
    blocks={(b["script_path"],b["script_block_ordinal"]):b for b in cat["source_event_blocks"]}
    paths=defaultdict(list)
    for (path,ordinal),b in blocks.items():
        if b["raw_type"]=="REQUEST" and b["event_number"]>0:
            paths[path].append([b["event_number"],ordinal])
    require(len(paths)==49 and sum(map(len,paths.values()))==58
            and len({n for rows in paths.values() for n,_ in rows})==52
            and digest(paths)==alternatives.SCOPE,"different positive request scope")
    pins={s["path"]:(s["original_size"],s["original_sha256"]) for s in cat["source_scripts"]}
    all_paths=set(paths)|set(carried.transfer.PATHS.values())|{prior.PATHS[61],prior.PATHS[62]}
    flags={1,6,7,8,87,105,172,173}
    for b in blocks.values():
        if type(b["event_number"]) is int and b["event_number"]>0:
            flags.add(b["event_number"])
        flags.update(n for n in b["end_set_flags"] if type(n) is int and n>0)
    rows=[]
    for path in sorted(all_paths):
        raw=checked(root,"data/npc/"+path,pins[path])
        for line in raw.splitlines():
            if line.strip().startswith(b"EVENT:"):
                flags.update(int(v) for v in re.findall(rb"(?:NOWEV|ENDEV)(?:!=|<=|>=|=|<|>)([0-9]+)",line)
                             if int(v)>0)
        for number,ordinal in paths.get(path,()):
            block=blocks[path,ordinal]
            terms=_condition(raw,block)
            focus=[t for t in terms if (t[2] in ("NOWEV","ENDEV") and t[4] in FOCUS_FLAGS)
                   or (t[2]=="ITEM" and t[4]==FOCUS_ITEM)]
            rows.append(dict(path=path,ordinal=ordinal,event=number,closed=block["source_End_found"],
                             section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                             condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                             dependencies=focus))
    require(len(rows)==58,"missing original request condition")
    return cat,blocks,dict(paths),rows,flags


def actor_state(expected):
    slots,now,end,level,field=expected
    require([k for k,_ in slots]==list(range(5,5+len(slots))),"different carried inventory layout")
    return Start(tuple(n for _,n in slots),tuple(now),tuple(end),level,field)


def classify(row,block,expected):
    if row["status"]!="return":
        return "unmeasured" if row["status"].startswith("unmeasured") else "no_selected_request"
    if row["effects"] or row["post"]!=expected or row["wallet_changed"]:
        return "effectful_opening_held"
    if block is None or block["raw_type"]!="REQUEST" or block["event_number"]<=0:
        return "other_opening"
    if not block["source_End_found"]:
        return "unclosed_source_held"
    if block["event_number"] in expected[1]+expected[2]:
        return "existing_task"
    if row["header"] in ([0,12,234],[0,32,234]):
        return "new_request_window"
    return "other_request_window"


def opening(probe,script,path,bag,work,expected,blocks):
    from unicorn import UcError
    probe.start(actor_state(expected))
    require(probe.state(bag)==expected,"independent opening origin")
    selected=header=post=None
    stop="return"
    boundary=None
    try:
        row,after,_=probe.step(script,dict(bag),deepcopy(work),None,None,None)
        selected,header,post,stop=_selected(row),row["header"],probe.state(after),row["stop"]
    except (ValueError,UcError):
        stop="unmeasured_original_boundary"
        name=probe.names.get(probe.cpu.reg_read(probe.ip))
        boundary=name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
    owner=blocks.get((path,selected[0])) if selected and selected[0]>=0 else None
    if selected and selected[0]>=0:
        require(owner is not None,"unbound selected original section")
    result=dict(path=path,selected=selected,header=header,status=stop,boundary=boundary,
                post=post,effects=list(probe.ops),
                wallet_changed=probe.gold!=probe.fixture_gold,
                requested=list(probe.requested),cleared=list(probe.removed),
                inserted=list(probe.added),flag_reads=list(probe.flag_reads),
                selected_type=owner["raw_type"] if owner else None,
                selected_event=owner["event_number"] if owner else None,
                section_sha256=owner["source_section_decoded_cp950_normalized_UTF8_sha256"] if owner else None)
    result["classification"]=classify(result,owner,expected)
    return result


def summarize(baseline,terminal,carried_work,source_rows):
    require(len(baseline)==len(terminal)==len(carried_work)==49 and
            [r["path"] for r in baseline]==[r["path"] for r in terminal]==[r["path"] for r in carried_work],
            "incomplete independent opening frontier")
    def offered(row):
        return ((row["path"],row["selected"][0],row["selected_event"])
                if row["classification"]=="new_request_window" else None)
    before={x for r in baseline if (x:=offered(r)) is not None}
    fresh={x for r in terminal if (x:=offered(r)) is not None}
    carried_set={x for r in carried_work if (x:=offered(r)) is not None}
    common=fresh&carried_set
    return dict(source_request_sections=len(source_rows),positive_scripts=len(baseline),
                baseline_classes=dict(Counter(r["classification"] for r in baseline)),
                final_fresh_classes=dict(Counter(r["classification"] for r in terminal)),
                final_carried_classes=dict(Counter(r["classification"] for r in carried_work)),
                direct_new_condition_dependencies=[r for r in source_rows if r["dependencies"]],
                final_stable_offers=[list(k) for k in sorted(common)],
                newly_stable_offers=[list(k) for k in sorted(common-before)],
                baseline_only_offers=[list(k) for k in sorted(before-common)],
                work_context_disagreements=[a["path"] for a,b in zip(terminal,carried_work,strict=True)
                    if (a["classification"],a["selected"],a["header"],a["status"])!=
                       (b["classification"],b["selected"],b["header"],b["status"])],
                actual_request_accepted=False,official_order_verified=False,
                no_material_grant=True,production_handler_enabled=False)


def private_check(root,accepted):
    root=Path(root).resolve()
    cat,blocks,paths,source_rows,flags=scope(root)
    plan=carried.routes.replay_steps("transfer")
    p,scripts,bag,work=prior.prior._finish(root,[*paths,prior.PATHS[61],prior.PATHS[62],
                    *(step["path"] for step in plan)],prior.prior.first.load_report(),
                    prior._IssueProbe,flags)
    p.roster=()
    first=prior.prior.POST
    base_bag,base_work=dict(bag),deepcopy(work)
    baseline=[opening(p,scripts[path],path,base_bag,{},first,blocks) for path in sorted(paths)]
    # Reset only synthetic actor fields to the measured event1 state. Reuse
    # the exact original handles and work from the already observed chain.
    p.start(actor_state(first))
    bag,work=base_bag,base_work
    take,bag,work=talk(p,scripts[prior.PATHS[61]],bag,work,decline=True)
    issue,bag,work=talk(p,scripts[prior.PATHS[62]],bag,work,decline=True)
    require(p.state(bag)==carried.expected(0),"different original event6 frontier origin")
    rows=[]
    for step in plan:
        trace,bag,work=talk(p,scripts[step["path"]],bag,work,decline=True)
        rows.append(compact(trace))
    require(carried.compare_original(rows,plan) and rows==accepted["rows"]
            and p.state(bag)==carried.expected(5),"unrelated accepted carried chain")
    final=carried.expected(5)
    fresh=[opening(p,scripts[path],path,bag,{},final,blocks) for path in sorted(paths)]
    inherited=[opening(p,scripts[path],path,bag,work,final,blocks) for path in sorted(paths)]
    summary=summarize(baseline,fresh,inherited,source_rows)
    locations=bindings(cat,read(NPC))[0]
    ordinary,timed=access._classic()
    ordinary+=access._extension()
    reach=_reachable(ordinary,20401)
    # Floor relation is only a coarse bound. No route or position is changed.
    summary["offer_sites"]=[dict(path=path,ordinal=i,event=n,
            sites=[dict(floor=s.floor,x=s.x,y=s.y) for s in locations[path]],
            ordinary_floor_bound=(any(s.floor in reach for s in locations[path]) if locations[path] else None))
            for path,i,n in summary["final_stable_offers"]]
    return dict(summary=summary,predecessor=final,source_conditions=source_rows,
                baseline=baseline,final_fresh=fresh,final_carried=inherited,
                source_chain_receipt=accepted["receipt_sha256"],synthetic_actor_inventory=True,
                actual_movement=False,actual_pet_created=False,user_save_modified=False)
