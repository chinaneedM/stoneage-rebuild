"""Classify each occupied input slot at the 136 returned observation addresses.

A row describes one observed use of an item. A slot in two rows can refer
to the same insertion. Never infer its origin from an equal output elsewhere.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_finish_calls as finish
from tools import stoneage_quest_request_independent_finishes as independent
from tools import stoneage_quest_request_interval_issues as issues
from tools import stoneage_quest_request_item_effects as items
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


IDENTITY = (*finish.ADDRESS, "number", "script", "ordinal", "group", "section")


def _history(doc):
    # Bind the four indexed intermediate contacts as well as delivery
    # endpoints. Never count a shared prefix more than once.
    table = {}
    for r in doc["entries"]:
        slots = {s: (v, None) for s, v in r["initial"][0]}
        for step in r["steps"]:
            key = step["source"], serialize(step["position"])
            before = [[s, v, src] for s, (v, src) in sorted(slots.items())]
            require(_same(table.setdefault(key, before), before), "inconsistent prefix slots")
            for removed in step["removed"]:
                s = removed["slot"]
                require(s in slots and _same(slots.pop(s)[0], removed["item"]), "unknown historical removal")
            for s, v in step["added"]:
                require(s not in slots, "historical overwrite")
                slots[s] = v, {k: step[k] for k in IDENTITY}
    selected = {}
    for c in doc["contacts"]:
        i = c["index"]
        if i is not None:
            key = c["source"], serialize(c["position"])
            require(type(i) is int and i not in selected and key in table, "unbound shared contact")
            selected[i] = c, table[key]
    require(len(selected) == 52, "changed interval overlap")
    return selected


def _previous(ref, load, blocks):
    """The other three nonterminal array positions have their own predecessors."""
    source, pos = ref["source"], ref["position"]
    branch = finish.effects.outcomes.branches
    targets = ((branch, ["observations", "6", "route", 1], branch.PATHS[61]),
               (split, ["observations", "initial", 5], split.PATHS[6]),
               (split, ["observations", "later", 1], split.PATHS[6]))
    matches = [(m, s) for m, p, s in targets if m.NAME == source and _same(p, pos)]
    require(len(matches) == 1, "unverified input source")
    module, script = matches[0]
    prev = [*pos[:-1], pos[-1]-1]
    raw = finish.multiple._at(load(module.NAME, module.BLOB), prev)
    require(ref["blob"] == module.BLOB and raw["stop"] == "return" and _same(raw["post"], ref["before"]),
            "different predecessor")
    if pos[1] != "later":
        require(not raw["post"][0] and not raw["inserted"], "unrecorded item history")
        return []
    _, state, order, *_ = next(c for c in split.cases() if c[0] == "later")
    require(order[0] == 6 and not state.ids and _same(raw["inserted"], [5])
            and _same(raw["requested"], [2488]) and _same(raw["cleared"], []), "different later source")
    finish.effects._inventory(_post(state), raw)
    address = dict(source=source, blob=module.BLOB, position=prev, trace=digest(raw),
                   script=script, selected=raw["selected"][0])
    owner = issues._owner(blocks, address, raw)
    return [[5, 2488, {k: owner[k] for k in IDENTITY}]]


def _input(i, ref, histories, resets, load, blocks):
    if i in histories:
        contact, before = histories[i]
        require(all(_same(ref[k], contact[k]) for k in IDENTITY), "different interval owner")
        return ("endpoint" if ref["interval"] else "intermediate"), before
    require(ref["interval"] is None and ref["opening_witness"], "unmatched interval")
    before = [[s, v, None] for s, v in ref["before"][0]]
    if i in resets:
        r = resets[i]
        require(all(_same(r[k], ref[k]) for k in IDENTITY) and _same(r["initial"], ref["before"])
                and _same(r["end_added"], ref["end_added"]), "wrong independent finish")
        return "independent_finish", before
    require(not ref["end_added"], "unbound finish")
    if ref["encoding"] == "matrix":
        require(ref["source"] == finish.effects.station.stations.NAME
                and ref["position"][:2] == ["observations", "matrix"], "different station matrix")
        return "matrix", before
    if ref["position"][-2] == "controls":
        require((ref["number"], ref["position"][-1]) in ((6, "one"), (17, "replace"), (28, "both")),
                "unknown initial control")
        return "control", before
    return "following", _previous(ref, load, blocks)


def _row(i, ref, item, kind, before):
    require(all(_same(ref[k], item[k]) for k in (*IDENTITY, "removed", "added", "requested", "inserted"))
            and _same([x[:2] for x in before], item["initial"]) and _same(item["initial"], ref["before"][0])
            and _same(item["final"], ref["post"][0]), "wrong item row or slot origin")
    terms = item["debit"]["terms"] if item["debit"] else []
    operand = {v for v, _ in terms}
    held = dict(item["final"])
    slots = []
    for slot, value, source in before:
        if source is not None:
            require(source["blob"] == ref["blob"] and source["source"] == ref["source"]
                    and not _same(source["position"], ref["position"]), "independent history substitution")
        if slot in ref["cleared"]:
            require(value in operand, "unknown removed item")
            outcome = "removed"
        else:
            require(_same(held.get(slot), value), "missing retained item")
            outcome = "retained" if value in operand else "other"
        basis = "prior_insert" if source else "matrix_input" if kind == "matrix" else "initial"
        slots.append(dict(slot=slot, item=value, source=source, basis=basis, outcome=outcome))
    require(Counter((r["slot"], r["item"]) for r in slots if r["outcome"] == "removed")
            == Counter(map(tuple, ref["removed"])), "unexplained debit")
    return dict(finish_position=i, opening=ref["index"], kind=kind, slots=slots, final=item["final"],
                **{k: ref[k] for k in (*IDENTITY, "removed", "added", "requested", "inserted", "end_added")})


def _summary(rows, item=None):
    def chosen(value):
        return item is None or item == value
    slots = [s for r in rows for s in r["slots"] if chosen(s["item"])]
    inserted = sum(chosen(v) for r in rows for _, v in r["added"])
    requested = sum(chosen(v) for r in rows for v in r["requested"])
    final = sum(chosen(v) for r in rows for _, v in r["final"])
    counts = Counter(s["outcome"] for s in slots)
    require(counts["removed"] == sum(chosen(v) for r in rows for _, v in r["removed"])
            and len(slots)-counts["removed"]+inserted == final, "unbalanced observed slot totals")
    origins = {name: dict(Counter(s["basis"] for s in slots if s["outcome"] == name))
               for name in ("removed", "retained", "other")}
    sources = {(s["source"]["source"], serialize(s["source"]["position"]), s["slot"])
               for s in slots if s["source"]}
    return dict(addresses=len(rows), prior_insert_locations=len(sources), kinds=dict(Counter(r["kind"] for r in rows)),
                inputs=len(slots), outcomes=dict(counts), origins=origins,
                requested=requested, inserted=inserted, final=final)


@cache
def _public():
    end, inv = finish.report(), items.report()
    intervals, other = issues.report(), independent.report()
    histories = _history(intervals)
    reset = {r["finish_position"]: r for r in other["entries"]}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    require(len(reset) == 9 and reset.keys().isdisjoint(histories), "missing or repeated finish")
    load = cache(_load)
    rows = [_row(i, ref, item, *_input(i, ref, histories, reset, load, blocks))
            for i, (ref, item) in enumerate(zip(end["entries"], inv["entries"], strict=True))]
    return serialize(dict(schema="stoneage.quest.request-slot-sources.r1", entries=rows, sha256=digest(rows),
                          summary=_summary(rows), sources=dict(finishes=end["sha256"], items=inv["sha256"],
                               intervals=intervals["sha256"], contacts=intervals["contacts_sha256"],
                               independent=other["sha256"]),
                          limits=dict(counts_are_unique_objects=False, initial_items_earned=False,
                                      intervals_joined=False, player_write=False, gameplay_enabled=False)))


def report(*, item=None):
    doc = json.loads(_public())
    if item is None:
        return doc
    require(type(item) is int and item > 0, "expected positive integer item id")
    rows = [r for r in doc["entries"] if item in r["requested"] or any(s["item"] == item for s in r["slots"])]
    require(rows, "no observation of that item")
    return dict(item=item, entries=rows, summary=_summary(rows, item), scope_sha256=doc["sha256"],
                sha256=digest(rows), limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", type=int)
    args = parser.parse_args()
    try:
        doc = report(item=args.item)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(doc if args.item is not None else {k: doc[k] for k in ("summary", "sha256")}))
