"""Reconcile declared item operands against 136 deduplicated return addresses.

Keep missing quantities, actual slot order and repeated item IDs. A declared
debit, a reported operation result and a physical removal are different fields.
Helper projections are comparisons and never supply unrecorded call parameters.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_exchange_debit as helper
from tools import stoneage_quest_request_debit_operands as debits
from tools import stoneage_quest_request_finish_calls as returns
from tools import stoneage_quest_request_grant_operands as grants
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _sources():
    report = grants.report()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    additions = {(r["script"], r["ordinal"]): r for r in report["grants"]}
    removals = debits.by_section()
    uses = {(r["script"], r["ordinal"]): r for r in report["uses"]
            if r["field"] == "DelItem" and r["ordinal"] is not None}
    require(len(additions) == len(report["grants"]) and uses.keys() == removals.keys(),
            "different transfer scope")
    return blocks, additions, removals, uses


def _operands(row, sources):
    key = row["script"], row["ordinal"]
    blocks, additions, removals, uses = sources
    block = blocks.get(key)
    require(type(row["ordinal"]) is int and block is not None
            and _same([block["event_number"], block[grants.random.SECTION], block["raw_type"]],
                      [row["number"], row["section"], "ACCEPT"]), "wrong inventory owner")
    give, take = additions.get(key), removals.get(key)
    for field, ref in (("GetItem", give), ("DelItem", take)):
        require((field in block["source_operations"]) == (ref is not None), "missing item declaration")
        if ref:
            require(all(_same(ref[k], row[k]) for k in ("script", "ordinal", "number", "section"))
                    and ref["role"] == "ACCEPT" and ref["terms"], "unverified item operands")
    if take:
        use = uses[key]
        require(_same([use["line"], use["items"]], [take["line"], [t[0] for t in take["terms"]]]),
                "different debit position")
        take = dict(terms=take["terms"], form=take["form"], line=take["line"], position=use["position"])
    if give:
        give = {k: give[k] for k in ("terms", "context", "line", "position", "line_sha256")}
    return give, take


def _debit(row, declaration):
    cleared, removed = row["cleared"], row["removed"]
    if declaration is None:
        require(_same([cleared, removed], [[], []]), "undeclared removal")
        return dict(case="not_declared")
    terms = declaration["terms"]
    bag = dict(row["before"][0])
    counts = Counter(bag.values())
    needed = Counter()
    for item, quantity in terms:
        needed[item] += 1 if quantity is None else quantity
    require(not (needed-counts), "insufficient starting units for this comparison")
    require(_same(removed, [[slot, bag.get(slot)] for slot in cleared]), "wrong cleared item or slot")
    units = {s: (v, 1) for s, v in bag.items()}
    alternatives = [helper._projection(terms, flag, units)["clear"] for flag in (0, 1)]
    matches = [flag for flag, slots in enumerate(alternatives) if _same(cleared, slots)]
    if declaration["form"] == "omitted":
        require(all(q is None for _, q in terms) and matches == [0, 1]
                and _same([v for s, v in removed], [v for v, q in terms]), "different ordered removal")
        status = "cleared"
    else:
        require(declaration["form"] == "explicit" and all(type(q) is int and q > 0 for _, q in terms)
                and not cleared and matches == [0] and len(alternatives[1]) == sum(needed.values()),
                "different explicit-quantity control")
        status = "retained"
    return dict(case=status, available=[[item, counts[item]] for item in needed],
                matching_projections=matches, projected_clears=alternatives)


def _grant(row, declaration):
    key = row["script"], row["ordinal"]
    grants.check_requests(key, row["section"], row["requested"])
    require(row["stop"] == "return" and bool(row["requested"]) == bool(declaration),
            "missing or unexpected creation request")
    items = row["requested"]
    bag = dict(row["before"][0])
    for slot in row["cleared"]:
        require(type(slot) is int and slot in bag, "invalid cleared slot")
        del bag[slot]
    remaining = dict(bag)
    held = set(remaining.values())
    for slot, item in row["added"]:
        require(type(slot) is int and slot == next((s for s in range(5, 20) if s not in bag), None),
                "different insertion or overwrite")
        bag[slot] = item
    inserted = row["inserted"]
    require(_same(row["post"][0], [list(p) for p in sorted(bag.items())])
            and _same(inserted, [s for s, v in row["added"]])
            and (not inserted or _same(items, [v for s, v in row["added"]]))
            and _same(sorted(set(inserted).intersection(row["cleared"])), row["reused_slots"]),
            "unexplained physical change")
    ops = [op[0] for _, changes in row["changes"] for op in changes if op[0] in ("remove", "create", "insert")]
    expected = ["remove"]*len(row["cleared"])
    for item in items:
        expected.extend(["create"] if row["control"] == "factory" else ["create", "insert"])
    require(ops == expected, "unexpected callback order")
    if not items:
        result = "not_declared"
    elif inserted:
        require(row["control"] == "normal", "unexpected success in fault trial")
        result = "inserted"
    elif row["control"] in ("factory", "insert"):
        require(row["index"] == 177 and _same(items, [2517]) and len(remaining) < 15, "wrong fault")
        result = row["control"] + "_fault"
    else:
        require(len(remaining) == 15 and row["index"] == 17 and _same(items, [2418]), "unexplained shortfall")
        result = "full_bag"
    return dict(case=result, calls=ops, same_id_still_held=[v for s, v in row["added"] if v in held],
                delta=len(bag)-len(row["before"][0]))


def _row(row, sources):
    give, take = _operands(row, sources)
    keys = ("source", "blob", "position", "trace", "index", "number", "script", "ordinal", "group",
            "section", "control", "requested", "cleared", "inserted", "added", "removed", "reused_slots",
            "end_added")
    return dict(**{k: row[k] for k in keys}, debit=take, grant=give, removal=_debit(row, take),
                insertion=_grant(row, give), initial=row["before"][0], final=row["post"][0])


def _summary(rows):
    require(len({(r["source"], serialize(r["position"])) for r in rows}) == len(rows), "duplicate address")
    requested = sum(len(r["requested"]) for r in rows)
    inserted = sum(len(r["added"]) for r in rows)
    cleared = sum(len(r["removed"]) for r in rows)
    delta = sum(r["insertion"]["delta"] for r in rows)
    require(inserted - cleared == delta, "unbalanced slot total")
    return dict(positions=len(rows), sections=len({(r["script"], r["ordinal"]) for r in rows}),
                debit_sections=len({(r["script"], r["ordinal"]) for r in rows if r["debit"]}),
                grant_sections=len({(r["script"], r["ordinal"]) for r in rows if r["grant"]}),
                removal=dict(Counter(r["removal"]["case"] for r in rows)),
                insertion=dict(Counter(r["insertion"]["case"] for r in rows)),
                requested=requested, insertion_calls=sum(r["insertion"]["calls"].count("insert") for r in rows),
                inserted=inserted, cleared=cleared, net_slots=delta,
                reused=sum(len(r["reused_slots"]) for r in rows),
                out_of_order=sum(r["cleared"] != sorted(r["cleared"]) for r in rows),
                grant_context_differs=sum(r["grant"]["context"] != r["ordinal"] for r in rows if r["grant"]),
                same_id_present=sum(bool(r["insertion"]["same_id_still_held"]) for r in rows),
                retained_with_grant=sum(r["removal"]["case"] == "retained" and bool(r["added"]) for r in rows),
                requests_without_insert=requested-inserted)


@cache
def _public():
    baseline = returns.report()
    sources = _sources()
    rows = [_row(r, sources) for r in baseline["entries"]]
    summary = _summary(rows)
    return serialize(dict(schema="stoneage.quest.request-item-effects.r1",
                          sources=dict(returns=baseline["sha256"], transfers=grants.BLOB,
                                       debits=debits.BLOB, catalogue=grants.CATALOGUE_BLOB),
                          summary=summary, entries=rows, sha256=digest(rows),
                          limits=dict(all_inputs=False, helper_parameter_inferred=False,
                                      omitted_quantity_is_one=False, awards_guaranteed=False,
                                      player_write=False, gameplay_enabled=False)))


def report(*, item=None):
    doc = json.loads(_public())
    if item is None:
        return doc
    require(type(item) is int and item > 0, "expected a positive item identifier")
    rows = []
    for row in doc["entries"]:
        roles = [k for k in ("debit", "grant") if row[k] and any(v == item for v, q in row[k]["terms"])]
        if roles:
            rows.append(dict(row, roles=roles))
    require(rows, "no item operand at the verified return positions")
    # Totals below refer only to the selected item, even for multi-item rows.
    return dict(item=item, positions=len(rows), requested=sum(r["requested"].count(item) for r in rows),
                inserted=sum(v == item for r in rows for s, v in r["added"]),
                removed=sum(v == item for r in rows for s, v in r["removed"]),
                entries=rows, scope_sha256=doc["sha256"], limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", type=int)
    args = parser.parse_args()
    try:
        result = report(item=args.item)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.item is not None else {k: result[k] for k in ("summary", "sha256")}))
