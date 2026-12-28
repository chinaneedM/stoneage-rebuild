"""Compare unnumbered GetStone declarations with archived balance controls.

Keep the 23 separate CREDIT observations apart from the earlier adjacent
comparisons. A selected opening and an amount establish no balance write.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_credit as credit
from tools import stoneage_quest_request_debit_operands as debit
from tools import stoneage_quest_request_minus_adjacent as adjacent
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _targets(parent, data):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "different MINUS positions")
    catalogue = frozen_catalogue()["source_event_blocks"]
    ordered = debit._verify(data)
    addresses = {row[0]:i for i,row in enumerate(data["rows"])}
    targets = {}
    for op in parent["entries"]:
        index = op["catalogue_index"]
        block = catalogue[index]
        if op["category"] != "other" or "GetStone" not in block["source_operations"]:
            continue
        key = op["script"], op["ordinal"], op["group"]
        refs = block["item_numeric_refs"]
        value, = refs["GetStone"]
        spec = ordered[key[:2]]
        require(key not in targets and op["status"] == "selected" and op["case"] == "standard"
                and _same(list(key[:2]), [block["script_path"], block["script_block_ordinal"]])
                and op["section"] == spec["section"] == block[positions.SECTION]
                and spec["role"] == "ACCEPT" and spec["number"] == -1 and type(value) is int and value > 0
                and _same(op["selected"], list(key[1:])) and _same(op["header"], [0,12,235])
                and not op["display"] and op["keyword"] is False, "unbound GetStone opening")
        j = addresses[index]
        raw = data["rows"][j]
        terms = spec["terms"]
        require(spec["form"] in ("explicit","omitted") and len({item for item,_ in terms}) == len(terms)
                and _same(raw, [index, spec["line"], terms]), "different debit declaration")
        counts = Counter(item for slot,item in op["before"][0])
        # An omitted quantity is never converted to one.
        diff = [[item, n, counts[item]] for item,n in terms if n is not None and counts[item] != n]
        source = dict(source=debit.NAME, blob=debit.BLOB, position=["rows",j], trace=digest(raw),
                      line=spec["line"], form=spec["form"], terms=terms, quantity_differences=diff,
                      absent_ids=[item for item,_ in terms if item not in counts])
        targets[key] = dict(**op, fixture_gold=positions.openings.OpeningProbe.fixture_gold,
                            getstone=value, declared_items=refs.get("GetItem", []), debit=source,
                            witnesses=[], adjacent=[])
    require(len(targets) == 87 and len({k[:2] for k in targets}) == 78, "different GetStone scope")
    return targets


def _credit(op, i, case, raw):
    row = credit.remaining._fields(raw)
    slots = credit._slots(case.ids)
    ref = adjacent._reference(op, credit, ["rows",i], raw, [slots,None,None,case.level,None],
                              case.gold, case.keyword)
    require(op["script"] == credit.probe.SINK and row["tag"] == case.tag
            and _same(row["selection"], [op["selected"]]*3) and _same(row["masks"], [12,1])
            and row["declined"] is True and row["stop"] == "return"
            and _same([row["check"],row["outer"],row["grant"]], [1,1,None]), "different credit selection")
    # The carried 2414 precedes both material slots. Compare both orders
    # with the exact MINUS pair. Do not shift either slot into the gap.
    ids = [item for _,item in op["before"][0]]
    require(slots[0] == [5,2414] and len(ids) == 2 and _same(sorted(case.ids[1:]), sorted(ids))
            and op["debit"]["terms"] == [[2708,None]] and not op["declared_items"]
            and _same(op["getstone"], 1149) and _same(row["prices"], [op["getstone"]])
            and _same(row["writes"], [row["gold"]]) and row["gold"]-case.gold == op["getstone"]
            and not row["requested"] and not row["inserted"], "different materials or credit")
    removed = [pair for pair in slots if pair[1] == 2708]
    post = row.pop("post")
    require(len(removed) == 1 and _same(row["cleared"], [removed[0][0]])
            and _same(post, [pair for pair in slots if pair not in removed]), "different cleared slot or remaining bag")
    return dict(**ref, **row, input_trace=digest(vars(case)), removed=removed, added=[],
                post_slots=post, same_selection=True, closed=True, status="debit_only")


def _link(targets, earlier):
    require(earlier["sha256"] == digest(earlier["entries"]) == adjacent.report()["sha256"],
            "different adjacent archive")
    for entry in earlier["entries"]:
        key = entry["script"], entry["ordinal"], entry["group"]
        if key not in targets:
            continue
        op = targets[key]
        require(all(_same(op[k], v) for k,v in entry.items() if k != "witnesses"),
                "different adjacent opening")
        for w in entry["witnesses"]:
            require(not w["same_input"] and w["differences"] and w["closed"]
                    and _same(w["prices"], [op["getstone"]]) and _same(w["writes"], [w["gold"]])
                    and w["gold"]-w["initial_gold"] == op["getstone"]
                    and _same(w["requested"], op["declared_items"]), "different adjacent effect")
            op["adjacent"].append(dict(**{k:w[k] for k in ("source","blob","position","trace","before",
                "initial_gold","keyword","unknown","differences","same_input","prices","writes","gold",
                "cleared","requested","inserted","removed","added","stop")},
                post_slots=w["post_slots"] if "post_slots" in w else w["post"][0]))


def _join(parent, operands, earlier, receipt):
    targets = _targets(parent, operands)
    _link(targets, earlier)
    credit.verify(receipt)
    excluded = Counter()
    for i, (case, raw) in enumerate(zip(credit._cases(), receipt["rows"], strict=True)):
        row = credit.remaining._fields(raw)
        key = credit.probe.SINK, *row["selection"][0]
        if key not in targets:
            require(not row["writes"] and row["gold"] == case.gold, "unattributed balance write")
            excluded["item_exchange" if row["inserted"] else "notice"] += 1
            continue
        op = targets[key]
        op["witnesses"].append(_credit(op, i, case, raw))
    entries = list(targets.values())
    prior = [w for op in entries for w in op["adjacent"]]
    extra = [w for op in entries for w in op["witnesses"]]
    require(len(prior) == 30 and len(extra) == receipt["summary"]["preloaded_credit"] == 23
            and excluded == {"item_exchange":3, "notice":19}
            and len({(w["source"], tuple(w["position"])) for w in prior+extra}) == len(prior)+len(extra),
            "missing or repeated credit evidence")
    return entries, dict(excluded)


def _summary(entries, excluded):
    extra = [w for op in entries for w in op["witnesses"]]
    prior = [w for op in entries for w in op["adjacent"]]
    return dict(groups=len(entries), scripts=len({op["script"] for op in entries}),
                sections=len({op["catalogue_index"] for op in entries}),
                with_item=[op["index"] for op in entries if op["declared_items"]],
                debit_forms=dict(Counter(op["debit"]["form"] for op in entries)),
                quantity_differences=[op["index"] for op in entries if op["debit"]["quantity_differences"]],
                absent_ids=sum(bool(op["debit"]["absent_ids"]) for op in entries),
                credit_rows=len(extra), excluded=excluded, prior_links=len(prior),
                distinct_addresses=len(prior)+len(extra), compared_groups=sum(bool(op["witnesses"] or op["adjacent"])
                    for op in entries), additional_groups=sum(bool(op["witnesses"]) and not op["adjacent"] for op in entries),
                same_input=sum(w["same_input"] for w in prior+extra),
                credit_clears=dict(Counter(str(w["cleared"][0]) for w in extra)),
                credit_differences=dict(Counter(k for w in extra for k in w["differences"])))


@cache
def _public():
    parent, earlier = positions.report(), adjacent.report()
    entries, excluded = _join(parent, _load(debit.NAME, debit.BLOB), earlier, credit.load_report())
    return serialize(dict(schema="stoneage.quest.request-minus-credits.r1", entries=entries,
                          sources=dict(positions=parent["sha256"], adjacent=earlier["sha256"],
                                       debit=debit.BLOB, credit=credit.BLOB),
                          summary=_summary(entries, excluded), sha256=digest(entries),
                          limits=dict(inferred_debit=False, inferred_balance=False, native_wallet=False,
                                      natural_funding=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    doc = report()
    print(serialize(doc if parser.parse_args().details else {k:doc[k] for k in ("summary","sha256")}))
