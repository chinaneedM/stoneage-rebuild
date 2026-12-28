"""Audit independent non-keyword MESSAGE debit openings outside the station.

A checked group, the truth of its terms, and the group ultimately selected
are separate observations. A matching post and input do not establish a
second visit. A service stop has no recorded inventory outcome here.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_debit_operands as operands
from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_message_debits as messages
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_redirect_messages as redirects
from tools import stoneage_quest_request_relay as relay
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
INDICES = [5,6,7,8,33,34,*range(71,95)]
FIELDS = ("slots","now","end","level","field17")


def _ref(module, position, raw):
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw))


def _declarations(doc, table, transfers):
    verified = operands._verify(doc)
    credits = {(r["script"],r["ordinal"]):r for r in table["grants"]}
    result = {}
    for i,((key,d),raw) in enumerate(zip(verified.items(),doc["rows"],strict=True)):
        if d["role"] != "MESSAGE" or d["number"] != -1:
            continue
        credit = credits.get(key)
        if credit:
            require(credit["section"] == d["section"] and credit["role"] == "MESSAGE"
                    and credit["number"] == -1, "grant from a different section")
        result[key] = dict(_ref(operands,["rows",i],raw), catalogue_index=raw[0], section=d["section"],
                           line=d["line"], terms=d["terms"], form=d["form"], grant=credit,transfers=[])
    for u in table["uses"]:
        key = u["script"],u["ordinal"]
        if key not in result or u["field"] not in ("DelItem","GetItem"):
            continue
        d = result[key]
        i,j = u["position"]
        file = transfers["files"][i]
        raw = file[6][j]
        line,field,text,sha,context,slots = raw
        declaration = d if field=="DelItem" else d["grant"]
        terms = [[v,q] for v,q,_ in grants._components(text,slots)]
        require(file[0]==key[0] and field==u["field"] and declaration is not None
                and _same([line,terms],[declaration["line"],declaration["terms"]])
                and (field=="DelItem" or _same([sha,context,[i,j]],[declaration["line_sha256"],
                     declaration["context"],declaration["position"]])), "different transfer provenance")
        d["transfers"].append(dict(_ref(grants,["files",i,6,j],raw),line=line,field=field,context=context))
    return result


def _observe(i, case, raw, groups, block, catalogue, declaration):
    key,j,tag,state = case
    script,ordinal = block["script_path"],block["script_block_ordinal"]
    before = _post(state)
    status = messages._verify_opening(block,key,j,tag,state,raw)
    checks,results = raw["checks"],raw["groups"]
    selected = [checks[-1],results[-1]]
    owner = catalogue[script,selected[0]]
    truth = [list(conditions._truth(g,state,0)) for g in groups]
    true = [n for n,t in enumerate(truth,1) if all(t)]
    checked = ordinal in checks
    expected = [3] if i in (93,94) else list(range(selected[0]+1))
    fields = ["DelItem"]
    if key in (messages.SINK,messages.TIGER):
        fields.insert(0 if key==messages.SINK else 1,"GetItem")
    require([t["field"] for t in declaration["transfers"]]==fields, "different transfer line order")
    redirects_to = {6:[7,13],73:[0,1],75:[0,1]}
    require(_same(checks,expected*2) and _same(true,[] if i==6 else [1,2] if i==93 else [j])
            and checked == (i not in (73,75)) and _same(selected,redirects_to.get(i,[ordinal,j]))
            and (not checked or results[checks.index(ordinal)] == (true[0] if true else -1)),
            "different target truth, check path or selection")
    require(key == script+"#"+str(ordinal) and block[SECTION] == declaration["section"]
            and block["event_number"] == owner["event_number"] == -1 and owner["raw_type"] == "MESSAGE"
            and _same(sorted(v for v,q in declaration["terms"]),block["item_numeric_refs"]["DelItem"]),
            "incorrect debit origin or selected section")
    row = dict(_ref(messages,["openings",i],raw),index=i,script=script,ordinal=ordinal,group=j,
               section=block[SECTION],number=-1,case=tag,status=status,conditions=groups,truth=truth,
               true_groups=true,target_checked=checked,checks=checks,groups=results,before=before,roster=[],
               selected=selected,selected_section=owner[SECTION],selected_number=-1,declaration=declaration,
               header=raw.get("header"),stop=raw["stop"],ops=raw.get("ops"),requested=raw.get("credit"),
               cleared=raw.get("cleared"),inserted=raw.get("inserted"),post=raw.get("post"))
    if status == "service":
        return dict(row,removed=None,retained=None,added=None)
    require(set(raw) == {"checks","groups","header","stop","ops","cleared","credit","inserted","post"},
            "unexpected callback fields")
    grant = declaration["grant"] if selected == [ordinal,j] else None
    require(_same(grant["terms"] if grant else [],[[v,1] for v in row["requested"]]),
            "unexpected credit request for selection")
    removed = [p for p in before[0] if p[0] in row["cleared"]]
    kept = [p for p in before[0] if p[0] not in row["cleared"]]
    added = [p for p in row["post"][0] if p[0] in row["inserted"]]
    require(_same([s for s,v in removed],row["cleared"]) and _same([s for s,v in added],row["inserted"])
            and _same(row["post"],[[*kept,*added],*before[1:]]), "slot or actor drift")
    return dict(row,removed=removed,retained=kept,added=added)


def _entries(doc, declarations, catalogue):
    blocks = messages._catalogue()
    cases = list(messages._cases(blocks,doc["conditions"]))
    require(digest([[k,j,t,_post(s)] for k,j,t,s in cases]) == doc["inputs_sha256"], "different trial order")
    # Exclude the entire keyword family, including with17 variants of skipped primaries.
    skip = {k for (k,j,t,s),r in zip(cases,doc["openings"],strict=True) if t=="primary"
            and messages._verify_opening(blocks[k],k,j,t,s,r) == "skipped"}
    rows = {}
    for i,(case,raw) in enumerate(zip(cases,doc["openings"],strict=True)):
        key = case[0]
        if key in skip or key == messages.MISSING:
            continue
        b = blocks[key]
        d = declarations[b["script_path"],b["script_block_ordinal"]]
        rows[i] = _observe(i,case,raw,doc["conditions"][key],b,catalogue,d)
    require(len(skip)==48 and list(rows)==INDICES, "changed non-keyword scope")
    return rows


def _long_control():
    doc = _load(long.NAME,long.BLOB)
    _,table = long.index.collect()
    vectors = list(long._vectors(long._targets(table),doc["supplement"]))
    require(digest([[p,i,j,_post(s),m] for p,i,j,s,m in vectors]) == doc["vectors_sha256"],
            "different long opening inputs")
    addresses = list(zip(long._unique(vectors),long._expand(doc),strict=True))
    p,o = long.SINK
    (script,state),raw = addresses[12]
    selected,status,_ = long._classify(raw,o,13)
    require(script==p and (p,o,13,state,[13]) in vectors and status=="selected" and raw[4] is None,
            "different long group control")
    return dict(_ref(long,["indices",12],raw),pattern_position=["patterns",doc["indices"][12]],
                script=p,target=[o,13],before=_post(state),selected=selected,header=raw[2],stop=raw[3],
                early_change=None)


def _controls():
    # Keep locations distinct even when two patterns or observations are byte-identical.
    ordinary = {w["position"][1]:w for kind,w in redirects._ordinary() if kind=="ordinary"}
    result = {i:ordinary[i] for i in (489,1037,1039,1041)}
    result["long"] = _long_control()
    doc = conditions.load_report()
    groups = conditions._resolve(conditions.request_index()["requests"],doc["supplements"])
    cases = list(conditions._cases(groups))
    visits = list(conditions.visits())
    require(digest([[k,j,i,_post(s),f] for k,j,i,s,f in cases]) == doc["inputs_sha256"]
            and digest([_post(s) for s in visits]) == doc["repeat_inputs"], "condition inputs changed")
    for i in (136,138,276,279,2,3):
        if i < 4:
            field,key,j,s = "repeat_openings",conditions.BAIT,1,visits[i]
        else:
            field = "observations"
            key,j,_,s,bits = cases[i]
            require(bits == 0, "different field30 input")
        p,o = key.rsplit("#",1)
        raw = doc[field][i]
        require(raw[3] is False, "different field30 read")
        result[i] = dict(_ref(conditions,[field,i],raw),script=p,target=[int(o),j],before=_post(s),
                         selected=raw[0],header=raw[2],stop=raw[1],early_change=raw[4])
    c, = [c for c in relay.controls() if c.tag=="no-prerequisite"]
    raw = relay.load_report()["observation"]["controls"][c.tag]
    require(_same(raw,dict(selected=[[5,1],None],headers=[[4,231]],replies=[4],decline=False,
                          stop="return",changes=[],cleared=[],requested=[],inserted=[],post=_post(c.start))),
            "unrelated relay outcome")
    result["relay"] = dict(_ref(relay,["observation","controls",c.tag],raw),script=c.path,
                           before=_post(c.start),selected=raw["selected"][0],headers=raw["headers"],
                           replies=raw["replies"],stop=raw["stop"],post=raw["post"])
    return result


def _compare(row, other, relation, changed, catalogue):
    fields = row["post"] if relation=="same_post_input" else row["before"]
    differences = [k for k,a,b in zip(FIELDS,fields,other["before"],strict=True) if not _same(a,b)]
    require(row["script"] == other["script"] and _same(differences,changed)
            and not other.get("roster"), "different script, actor or comparison")
    owner = catalogue[other["script"],other["selected"][0]]
    if relation=="same_post_input":
        target = [21,1] if row["index"]==8 else [4,2] if row["index"]==93 else [5,1]
        require(_same(other["selected"],target) and other["stop"]=="return"
                and other.get("early_change") is None, "different independent post control")
    else:
        effect = [row[k] for k in ("ops","cleared","requested","inserted","post")] if row["ops"] else None
        require(_same(other["selected"],row["selected"]) and owner[SECTION]==row["selected_section"]
                and _same([other[k] for k in ("header","stop","early_change")],
                          [row["header"],row["stop"],effect]), "different selected opening")
    return dict(other,relation=relation,differences=differences,selected_section=owner[SECTION])


def _join(rows, controls, catalogue):
    for key,w in controls.items():
        if type(key) is int:
            field = "indices" if key>=489 else "repeat_openings" if key<4 else "observations"
            source = redirects.ordinary if field=="indices" else conditions
            require(_same([w["source"],w["blob"],w["position"]],[source.NAME,source.BLOB,[field,key]]),
                    "mixed comparison addresses")
    for i,r in rows.items():
        r["comparisons"] = []
        r["matches_prior_post"] = None
        r["same_actor_other_script"] = None
        if i in (6,75):
            primary = rows[i-1]
            require(primary["section"]==r["section"] and _same(primary["post"],r["before"])
                    and primary["selected"]!=r["selected"], "held input or source changed")
            r["matches_prior_post"] = primary["position"]
    for i,key,deltas in ((6,"long",["slots","end","level"]),(33,489,["end"]),(73,1037,[]),
                         (75,1039,["slots"]),(8,138,[]),(8,3,[])):
        relation = "different_input" if deltas else "same_input"
        rows[i]["comparisons"].append(_compare(rows[i],controls[key],relation,deltas,catalogue))
    for i in (8,*range(77,92),93):
        keys = (136,2) if i==8 else (279,) if i==93 else (276,1041,"relay")
        rows[i]["comparisons"].extend(_compare(rows[i],controls[k],"same_post_input",[],catalogue) for k in keys)
    for i,w in ((71,rows[73]),(73,rows[71]),(34,controls[489])):
        require(_same(rows[i]["before"],w["before"]) and rows[i]["script"]!=w["script"],
                "unrelated actor or merged scripts")
        rows[i]["same_actor_other_script"] = {k:w[k] for k in ("source","blob","position","trace","script")}
    require(_same(rows[93]["before"][:3],rows[94]["before"][:3]) and rows[94]["before"][3:]==[0,20]
            and rows[93]["before"][3:]==[1,20], "different actor comparison")
    return list(rows.values())


@cache
def _public():
    doc = messages.load_report()
    catalogue = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    decl = _declarations(_load(operands.NAME,operands.BLOB),grants.report(),_load(grants.NAME,grants.BLOB))
    rows = _join(_entries(doc,decl,catalogue),_controls(),catalogue)
    links = [w for r in rows for w in r["comparisons"]]
    summary = dict(openings=len(rows),sections=len({(r["script"],r["ordinal"]) for r in rows}),
                   primary=sum(r["case"]=="primary" for r in rows),controls=sum(r["case"]!="primary" for r in rows),
                   statuses=dict(Counter(r["status"] for r in rows)),
                   redirected=sum(r["selected"]!=[r["ordinal"],r["group"]] for r in rows),
                   removed=sum(len(r["removed"] or []) for r in rows),added=sum(len(r["added"] or []) for r in rows),
                   requested=sum(len(r["requested"] or []) for r in rows),
                   same_prior_post=sum(bool(r["matches_prior_post"]) for r in rows),
                   comparisons=dict(Counter(w["relation"] for w in links)),
                   distinct_addresses=len({(w["source"],tuple(w["position"])) for w in links}))
    return serialize(dict(schema="stoneage.quest.request-message-debit-details.r1",entries=rows,
                          summary=summary,sha256=digest(rows),sources=dict(messages=messages.BLOB,
                          catalogue=doc["catalogue_blob"],operands=operands.BLOB,grants=grants.BLOB,
                          ordinary=redirects.ordinary.BLOB,conditions=conditions.BLOB,long=long.BLOB,relay=relay.BLOB),
                          limits=dict(continuous_visits=False,reply_inferred=False,service_result=False,
                                      natural_level_zero=False,player_write=False,gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and index in INDICES, "expected an audited MESSAGE-DEBITS opening index")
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
