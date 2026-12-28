"""Compare five independent MESSAGE debit windows with five station controls.

The two fixtures select the same group with different bags. A compact
station observation retains no separate slot callbacks or stop field.
Matrix item IDs and equal chain images never establish a carried input.
"""
import argparse
from functools import cache
import json

from tools import stoneage_quest_request_debit_operands as operands
from tools import stoneage_quest_request_message_debits as messages
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


SCRIPT = stations.PATHS[24]
KEY = SCRIPT + "#3"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _ref(module, position, raw):
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw))


def _declaration(block, doc, station, debit):
    source = operands._verify(debit)[SCRIPT,3]
    catalog = frozen_catalogue()["source_event_blocks"]
    index, = [i for i,b in enumerate(catalog) if b == block]
    pos, = [i for i,r in enumerate(debit["rows"]) if r[0] == index]
    ref = debit["rows"][pos]
    ids = list(stations.REQUIRED)
    terms = [[v,1] for n in ids for v in (n,n+1)]
    section = block[SECTION]
    require(KEY == messages.MISSING and _same(ref,[index,source["line"],terms])
            and _same([source["role"],source["number"],source["section"]],["MESSAGE",28,section])
            and _same(block["item_numeric_refs"]["predicate_ITEM"],ids)
            and _same(doc["conditions"][KEY],[[["NOWEV","=",28,None,None],["ITEM","!=",v,None,None]] for v in ids]),
            "different station declaration or missing-item groups")
    j, = [j for j,r in enumerate(station["sections"]) if r[:2] == [24,3]]
    require(_same(station["sections"][j],[24,3,28,"MESSAGE",[v for v,q in terms],None,None,[],section]),
            "different station section")
    return dict(_ref(operands,["rows",pos],ref), catalogue_index=index, terms=terms, line=source["line"],
                section=section, station_position=["sections",j])


def _inputs(doc, blocks):
    cases = list(messages._cases(blocks,doc["conditions"]))
    require(digest([[k,g,tag,_post(s)] for k,g,tag,s in cases]) == doc["inputs_sha256"],
            "wrong MESSAGE input order")
    for index, ((key,group,tag,state),row) in enumerate(zip(cases,doc["openings"],strict=True)):
        if key != KEY:
            continue
        require(tag == "primary" and messages._verify_opening(blocks[key],key,group,tag,state,row) == "reasserted",
                "unrelated message control")
        yield index,group,_post(state),row


def _observe(index, group, before, raw, source, extra=False):
    expected = [3,group]
    ids = stations.REQUIRED
    missing = ids[group-1]
    present = ids[:group-1]+ids[group:]+((missing+1,) if extra else ())
    section = source["section"]
    require(_same(before,_post(Start(present,(28,),level=31))) and _same(raw["post"],before)
            and _same(raw["ops"],[["take",28]]), "changed station input, flag or post")
    if extra:
        require(_same(raw,dict(selected=expected,missing=missing,header=[4,231],ops=[["take",28]],post=before)),
                "different station comparison or added callback")
        ref = _ref(stations,["observations","missing",index],raw)
    else:
        require(_same(raw,dict(checks=[0,1,2,3]*2,groups=[-1,-1,-1,group]*2,header=[0,4,231],
                               stop="return",ops=[["take",28]],cleared=[],credit=[],inserted=[],post=before)),
                "different MESSAGE selection, removal or request")
        ref = _ref(messages,["openings",index],raw)
    return dict(ref,index=index,script=SCRIPT,ordinal=3,group=group,section=section,number=28,
                before=before,roster=[],selected=expected,selected_section=section,selected_number=28,
                header=raw["header"],stop=raw.get("stop"),ops=raw["ops"],post=raw["post"],
                missing=missing,retained=before[0],cleared=raw.get("cleared"),requested=raw.get("credit"),
                inserted=raw.get("inserted"),reasserted=[28],activated=[],
                absent_declarations=[v for v,q in source["terms"] if v not in present])


def _compare(case, station_index, raw, declaration, obs):
    index, group, before, primary = case
    require(_same(group,station_index+1), "different physical group")
    base = _observe(index,group,before,primary,declaration)
    extra = [9,base["missing"]+1]
    alternate = [[*before[0],extra],*before[1:]]
    control = _observe(station_index,group,alternate,raw,declaration,extra=True)
    require(_same(base["header"][1:],control["header"]) and _same(base["selected"],control["selected"])
            and not _same(base["before"],control["before"]), "different opening or merged bags")
    # These independent empty-bag controls have a distinct insertion slot.
    matches = []
    for i, record in enumerate(obs["matrix"]):
        site, ordinal, items, item, slot, _ = record
        if ordinal == 2 and item == extra[1]:
            require(_same([items,slot],[[],5]), "different matrix starting slots")
            matches.append(dict(_ref(stations,["observations","matrix",i],record),site=site,item=item,slot=slot))
    equals = []
    for i,r in enumerate(obs["chain"]):
        require(not _same(r["post"],alternate), "new station alternate image")
        if _same(r["post"],before):
            require((group,i) == (5,4) and stations.ORDER[i+1] == 19, "new station chain comparison")
            equals.append(dict(_ref(stations,["observations","chain",i],r),
                               site=stations.ORDER[i],next_site=stations.ORDER[i+1]))
    return dict(base,station_control=control,extra_slot=extra,matrix_comparisons=matches,chain_comparisons=equals)


def _join(cases, station, declaration):
    obs = station["observations"]
    require(_same(station["order"],list(stations.ORDER)) and _same(obs["chain"],stations._expected_chain())
            and _same(obs["matrix"],list(stations._expected_matrix())), "changed chain or compact controls")
    rows = [_compare(case,i,raw,declaration,obs)
            for i,(case,raw) in enumerate(zip(cases,obs["missing"],strict=True))]
    require(_same([r["index"] for r in rows],list(range(5)))
            and [len(r["matrix_comparisons"]) for r in rows] == [4,2,4,4,3], "different comparison scope")
    return rows


@cache
def _public():
    doc, blocks = messages.load_report(),messages._catalogue()
    station = stations.load_report()
    declaration = _declaration(blocks[KEY],doc,station,_load(operands.NAME,operands.BLOB))
    rows = _join(_inputs(doc,blocks),station,declaration)
    other = [r["station_control"] for r in rows]
    summary = dict(groups=len(rows),sections=1,station_controls=len(other),terms=len(declaration["terms"]),
                   retained=sum(len(r["retained"]) for r in rows),station_retained=sum(len(r["retained"]) for r in other),
                   reasserted=sum(len(r["reasserted"]) for r in rows),
                   station_reasserted=sum(len(r["reasserted"]) for r in other),
                   matrix_comparisons=sum(len(r["matrix_comparisons"]) for r in rows),
                   chain_comparisons=sum(len(r["chain_comparisons"]) for r in rows))
    return serialize(dict(schema="stoneage.quest.request-message-station-debits.r1",entries=rows,
                          declaration=declaration,summary=summary,sha256=digest(rows),
                          sources=dict(messages=messages.BLOB,stations=stations.BLOB,operands=operands.BLOB,
                                       catalogue=doc["catalogue_blob"]),
                          limits=dict(reply=False, matrix_origin=False, continuous_visit=False,
                                      player_write=False,gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a station MESSAGE opening index")
    return doc["entries"][index]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k:data[k] for k in ("summary","sha256")}))
