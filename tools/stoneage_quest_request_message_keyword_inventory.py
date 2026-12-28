"""Compare archived inventory callbacks to both declaration addresses.

The input quantity in the PC declarations is absent. Report what happened
to the occupied slots, including full, duplicate and prior-credit controls,
without inferring a default quantity or exporting any keyword.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_debit_operands as operands
from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_message_keywords as keywords
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

TAGS = ("primary", "held", "full", "extra")
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _ref(m, position, raw):
    return dict(source=m.NAME, blob=m.BLOB, position=position, trace=digest(raw))


def _declarations(rows, catalogue, debit_doc, transfer_rows, transfer_doc):
    debits = operands._verify(debit_doc)
    places = {r[0]:i for i,r in enumerate(debit_doc["rows"])}
    blocks = {(b["script_path"],b["script_block_ordinal"]):(i,b) for i,b in enumerate(catalogue)}
    credits = {(g["script"],g["ordinal"]):g for g in transfer_rows}
    seen, result = set(), {}
    for r in rows:
        key = r["script"],r["ordinal"]
        require(key in debits and key in credits and key not in result, "different declaration owner")
        i, b = blocks[key]
        d, g = debits[key], credits[key]
        require(b["raw_type"] == d["role"] == g["role"] == "MESSAGE"
                and b[SECTION] == g["section"] == d["section"] == r["section"]
                and b["event_number"] == d["number"] == g["number"] == -1
                and _same(d["terms"], [[r["debit_id"],None]]) and _same(g["terms"], [[r["credit_id"],None]])
                and d["line"]+1 == g["line"] and d["line"] > b["source_type_line"],
                "different items, quantities or line ownership")
        n = places[i]
        debit_row = debit_doc["rows"][n]
        require(_same(debit_row,[i,d["line"],d["terms"]]), "wrong debit operand address")
        fi, oi = g["position"]
        file = transfer_doc["files"][fi]
        require(file[0] == key[0] and oi > 0, "wrong transfer file or operation")
        links = []
        for j, field, dec in [(oi-1,"DelItem",d),(oi,"GetItem",g)]:
            raw = file[6][j]
            line, name, text, sha, context, slots = raw
            terms = [[item,q] for item,q,_ in grants._components(text,slots)]
            require((fi,j) not in seen and name == field and _same(terms,dec["terms"])
                    and _same([line,context],[dec["line"],g["context"]])
                    and (field == "DelItem" or sha == g["line_sha256"]), "different transfer record")
            seen.add((fi,j))
            links.append(dict(**_ref(grants,["files",fi,6,j],raw), line=line, line_sha256=sha,
                              context=context, field=field, terms=terms))
        result[key] = dict(catalogue_index=i, debit=_ref(operands,["rows",n],debit_row),
                           transfers=links, context_differs=g["context"] != r["ordinal"])
    return result


def _effect(r, index, tag, obs, raw):
    require(_same(raw,[obs[k] for k in keywords.COLUMNS]), "different keyword archive position")
    slots = dict(obs["before"][0])
    require(len(slots) == len(obs["before"][0]) and obs["stop"] == "return", "invalid input or stop")
    hit = tag in TAGS
    require(hit == _same(obs["selected"], [r["ordinal"],1]), "wrong selected group")
    removed = []
    for n in obs["cleared"]:
        require(type(n) is int and slots.get(n) == r["debit_id"], "wrong debit slot")
        removed.append([n,slots.pop(n)])
    retained = [[n,v] for n,v in sorted(slots.items())]
    added = []
    for n, item in zip(obs["inserted"], obs["credit"], strict=True):
        require(type(n) is int and n == 5 and n not in slots and item == r["credit_id"], "wrong credit slot")
        added.append([n,item])
        slots[n] = item
    post = [[[n,v] for n,v in sorted(slots.items())], *obs["before"][1:]]
    if hit:
        require(_same(obs["cleared"], [5,6] if tag == "extra" else [5]) and _same(obs["inserted"],[5])
                and _same([obs["outer"],obs["grant"]],[1,1])
                and _same(obs["ops"],[["remove"]]*len(removed)+[["create"],["insert"]]),
                "wrong order or result")
    else:
        require(not (added or removed or obs["ops"]) and obs["grant"] is None, "effect on alternate selection")
    require(_same(post,obs["post"]), "unaccounted slot or actor change")
    return dict(**_ref(keywords,["observations",index,tag],raw), selected=obs["selected"], target=hit,
                input_trace=digest(obs["before"]), post_trace=digest(post), removed=removed, added=added,
                retained=retained, reused=sorted(set(obs["cleared"]) & set(obs["inserted"])))


def _join(doc, rows, declarations):
    require(digest(rows) == doc["entries_sha256"], "different keyword projections")
    entries, aliases = [], defaultdict(list)
    for i, (r, runs) in enumerate(zip(rows,doc["observations"],strict=True)):
        variants = dict(primary=r, **r["controls"])
        if "split_control" in r:
            variants["split_control"] = r["split_control"]
        require(runs.keys() == variants.keys(), "missing control")
        effects = {tag:_effect(r,i,tag,v,runs[tag]) for tag,v in variants.items()}
        base, held, extra, full = (effects[k] for k in ("primary","held","extra","full"))
        require(held["retained"] == [[6,r["credit_id"]]] and len(full["retained"]) == 14
                and not extra["retained"] and extra["post_trace"] == base["post_trace"]
                and extra["input_trace"] != base["input_trace"], "incorrect held, duplicate or full control")
        pair = r["debit_id"], r["credit_id"]
        aliases[pair].append(i)
        entries.append(dict(index=i, **{k:r[k] for k in ("script","ordinal","section","group","debit_id","credit_id")},
                            declaration=declarations[r["script"], r["ordinal"]], effects=effects))
    require(len(entries) == 48 and len(aliases) == 24, "wrong keyword population")
    for r in entries:
        peers = aliases[r["debit_id"],r["credit_id"]]
        require(len(peers) == 2 and len({entries[j]["script"] for j in peers}) == 2, "wrong numeric pair")
        r["other_script_index"], = [j for j in peers if j != r["index"]]
    return entries


def _summary(entries):
    trials = [w for r in entries for w in r["effects"].values()]
    return dict(groups=len(entries), positions=len(trials), targets=sum(w["target"] for w in trials),
                shifted=[r["index"] for r in entries if r["declaration"]["context_differs"]],
                removed=sum(len(w["removed"]) for w in trials), inserted=sum(len(w["added"]) for w in trials),
                reused=sum(len(w["reused"]) for w in trials), controls=dict(Counter(
                    tag for r in entries for tag in r["effects"])))


@cache
def _public():
    doc, rows = keywords.collect()
    gr = grants.report()
    by_owner = _declarations(rows, frozen_catalogue()["source_event_blocks"], _load(operands.NAME,operands.BLOB),
                             gr["grants"], _load(grants.NAME,grants.BLOB))
    entries = _join(doc,rows,by_owner)
    return serialize(dict(schema="stoneage.quest.request-message-keyword-inventory.r1", entries=entries,
                          sources=dict(keywords=keywords.BLOB,debits=operands.BLOB, transfers=grants.BLOB,
                                       grants=gr["sha256"]), sha256=digest(entries), summary=_summary(entries),
                          limits=dict(default_quantity=False, followup=False, keywords_exported=False,
                                      native_inventory=False, player_write=False, gameplay=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a keyword group index")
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
