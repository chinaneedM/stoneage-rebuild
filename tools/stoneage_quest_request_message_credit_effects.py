"""Trace the 100 archived MESSAGE credit openings to the selected declarations.

A position identifies one independent observation. Each input includes
the script, five ordered actor fields and the supplied roster. The stored
read trace alone cannot identify an input or an insertion slot.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_message_credits as credits
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
OBSERVED = ("selected","header","stop","ops","requested","inserted","post","trace_sha256")


def _declarations(blocks, rows):
    result = {}
    for row in rows:
        key = row["script"], row["ordinal"]
        if key not in blocks:
            continue
        b = blocks[key]
        require(key not in result and _same([row["section"],row["number"],row["role"],row["type_line"]],
                [b[SECTION],b["event_number"],"MESSAGE",b["source_type_line"]])
                and _same([v for v,n in row["terms"]],b["item_numeric_refs"]["GetItem"]),
                "different grant owner or operand")
        result[key] = row
    require(result.keys() == blocks.keys(), "missing credit declaration")
    return result


def _cases(entries, blocks):
    for i,(r,key) in enumerate(zip(entries,credits._keys(blocks),strict=True)):
        script, ordinal, group = key
        b = blocks[key[:2]]
        require(_same([r["script"],r["ordinal"],r["group"],r["section"],r["declared"]],
                      [script,ordinal,group,b[SECTION],b["item_numeric_refs"]["GetItem"]]), "wrong target group")
        extra = credits._earlier(script,ordinal)
        require(bool(extra) == (r["preloaded"] is not None)
                and (script == credits.PAIR) == (r["two_free"] is not None), "missing priority or pair control")
        for preloaded in (False,True):
            if preloaded and not extra:
                continue
            base = r["preloaded"] if preloaded else r
            state = credits._state(base["input"])
            if preloaded:
                before = r["input"]
                added = [[5+len(before[0])+j,v] for j,v in enumerate(extra)]
                require(_same(base["input"],[[*before[0],*added],*before[1:]]), "wrong preloaded input")
            prefix = ["entries",i] + (["preloaded"] if preloaded else [])
            for case,free in (("primary",None),("one_free",1),("full",0),("two_free",2)):
                if free == 2 and script != credits.PAIR:
                    continue
                raw = base if free is None else base[case]
                position = prefix if free is None else [*prefix,case]
                before = _post(state if free is None else credits._pad(state,free))
                yield r, raw, position, case, preloaded, before


def _effects(before, raw, owner):
    slots, now, end, level, field = before
    free = 15-len(slots)
    requested, inserted = raw["requested"], raw["inserted"]
    require(raw["stop"] == "return" and len(requested) == len(inserted) <= free,
            "different stop, requests or available slots")
    if requested:
        grants.check_requests((owner["script"],owner["ordinal"]),owner["section"],requested)
        require(_same(raw["header"],[0,4,231]), "unexpected grant window")
        outcome = "inserted"
    elif _same(raw["header"],[0,32,231]):
        require(owner["script"] == credits.WAIT, "different paged opening")
        outcome = "paged_no_request"
    else:
        require(_same(raw["header"],[0,1,231]) and (free == 0 or (free == 1 and owner["script"] == credits.PAIR)),
                "different capacity control")
        outcome = "full_no_request" if free == 0 else "one_free_no_request"
    added = [[slot,item] for slot,item in zip(inserted,requested,strict=True)]
    require(_same(inserted,list(range(5+len(slots),5+len(slots)+len(added)))), "wrong slot order")
    takes = [op[1] for op in raw["ops"] if op[0] == "take"]
    number = owner["number"]
    require(_same(takes,[number] if requested and number > 0 else [])
            and _same(raw["ops"],[["create"],["insert"]]*len(added)+[["take",n] for n in takes]),
            "different operation order or flag call")
    after = sorted(set(now).union(takes))
    require(_same(raw["post"],[[*slots,*added],after,end,level,field]), "unexplained return image")
    return dict(added=added, free=free, outcome=outcome, takes=takes,
                activated=sorted(set(after)-set(now)), reasserted=[n for n in takes if n in now])


def _row(index, declarations, r, raw, position, case, preloaded, before):
    p, i, j = r["script"],r["ordinal"],r["group"]
    target = declarations[p,i]
    redirected = raw["status"] == "redirected"
    require(redirected == (bool(credits._earlier(p,i)) and not preloaded)
            and raw["status"] in ("selected","redirected")
            and _same(raw["selected"], [1,1] if redirected else [i,j]), "different actual selector")
    owner = declarations[p,raw["selected"][0]]
    return dict(index=index, entry_index=position[1], source=credits.NAME, blob=credits.BLOB,
                position=position, trace=digest(raw), case=case, preloaded=preloaded,
                script=p, ordinal=i, group=j, section=r["section"], declared=r["declared"],
                target_terms=target["terms"], target_position=target["position"], target_context=target["context"],
                before=before, roster=r["roster"], input_trace=digest([p,before,r["roster"]]),
                status=raw["status"], selected_section=owner["section"], selected_number=owner["number"],
                selected_terms=owner["terms"], selected_declared=[v for v,n in owner["terms"]],
                transfer_position=owner["position"], transfer_context=owner["context"],
                transfer_line=owner["line"], transfer_line_sha256=owner["line_sha256"],
                **{k:raw[k] for k in OBSERVED}, **_effects(before,raw,owner))


def _join(entries, blocks, declarations):
    refs = _declarations(blocks,declarations)
    rows = [_row(i,refs,*case) for i,case in enumerate(_cases(entries,blocks))]
    require(len(rows) == len({tuple(r["position"]) for r in rows}) == 100, "different credit trial count")
    groups = defaultdict(list)
    for r in rows:
        groups[r["input_trace"]].append(r["index"])
    for r in rows:
        indices = groups[r["input_trace"]]
        require(all(_same(rows[indices[0]][k],r[k]) for k in (*OBSERVED,"script","before","roster",
                    "selected_section","transfer_position")), "different observations at equal inputs")
        r["input_indices"] = indices
    return rows


def _summary(rows):
    sources = {(r["script"],r["ordinal"]):r for r in rows}
    return dict(positions=len(rows), sections=len(sources), groups=len({r["entry_index"] for r in rows}),
                inputs=len({r["input_trace"] for r in rows}),
                duplicate_inputs=[r["input_indices"] for r in rows if len(r["input_indices"]) > 1
                                  and r["input_indices"][0] == r["index"]],
                shifted_contexts=sum(r["target_context"] != r["ordinal"] for r in sources.values()),
                quantities=dict(Counter("omitted" if q is None else str(q)
                                        for r in sources.values() for _,q in r["target_terms"])),
                redirected=[r["index"] for r in rows if r["status"] == "redirected"],
                outcomes=dict(Counter(r["outcome"] for r in rows)),
                requested=sum(len(r["requested"]) for r in rows), inserted=sum(len(r["added"]) for r in rows),
                takes=sum(len(r["takes"]) for r in rows), reasserted=sum(len(r["reasserted"]) for r in rows),
                activated=[r["index"] for r in rows if r["activated"]])


@cache
def _public():
    doc = credits.load_report()
    declarations = grants.report()
    rows = _join(doc["entries"],credits._blocks(),declarations["grants"])
    return serialize(dict(schema="stoneage.quest.request-message-credit-effects.r1", entries=rows,
                          sources=dict(credits=credits.BLOB,transfers=grants.BLOB,grants=declarations["sha256"],
                                       catalogue=doc["catalogue_blob"]), summary=_summary(rows), sha256=digest(rows),
                          limits=dict(reply=False, continuous_visit=False, implicit_quantity_inferred=False,
                                      native_inventory=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a MESSAGE credit observation index")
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
