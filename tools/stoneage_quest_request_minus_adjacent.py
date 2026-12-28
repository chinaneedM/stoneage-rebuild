"""Compare additional MINUS groups to three different numeric archives.

REMAINING omits both flag sets and field 17. SINK records calls before a
stop or the next notice, without a final state. JARUGA-MATERIAL preloads
every bag independently, including its four carried-item controls.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_request_jaruga_material as material
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_remaining as legacy
from tools import stoneage_quest_request_sink as sink
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_returned_effects import _inventory

FIELDS = ("slots", "now", "end", "level", "field17", "gold", "keyword")


def _reference(op, source, position, raw, before, balance, keyword=0):
    require(_same(op["header"], [0, 12, 235]) and not op["keyword"], "wrong opening type")
    target = [*op["before"], op["fixture_gold"], 0]
    values = [*before, balance, keyword]
    unknown = [k for k, v in zip(FIELDS, values, strict=True) if v is None]
    differences = [k for k, v, ref in zip(FIELDS, values, target, strict=True)
                   if v is not None and not _same(v, ref)]
    return dict(source=source.NAME, blob=source.BLOB, position=position, trace=digest(raw),
                before=before, initial_gold=balance, keyword=keyword, unknown=unknown,
                differences=differences, same_input=not (unknown or differences))


def _remaining(targets, data):
    """Only first selections outside the earlier 24-section set are eligible."""
    remaining.verify(data)
    previous = {(s["path"], s["ordinal"]) for s in data["sections"]}
    for i, window in enumerate(data["windows"]):
        path = window["path"]
        vectors = list(remaining.vectors(path))
        require(digest([asdict(v) for v in vectors]) == window["inputs_sha256"], "changed input order")
        for j, (v, raw) in enumerate(zip(vectors, window["rows"], strict=True)):
            row = remaining._fields(raw)
            key = path, *row["selection"][0]
            if key[:2] in previous or key not in targets:
                continue
            op = targets[key]
            selection = row["selection"]
            require(row["tag"] == v.tag and _same(selection[:2], [op["selected"]]*2)
                    and _same(row["masks"][:2], [12, 1]) and row["declined"] is True
                    and row["stop"] == "return", "different compact offer")
            before = [legacy._slots(v.ids), None, None, v.level, None]
            ref = _reference(op, remaining, ["windows", i, "rows", j], raw, before, v.gold, v.keyword)
            stable = _same(selection[2], op["selected"])
            slots = before[0] if v.changed is None else legacy._slots(v.changed)
            if path == remaining.SINK:
                # These rows use a keyword even though MINUS selected the
                # same group without one. No EventAddItem return is recorded.
                require(_same(slots, op["before"][0]) and ref["differences"] == ["keyword"]
                        and v.keyword == 1 and stable and row["outer"] == row["check"] == 1
                        and row["grant"] is None and _same(row["cleared"], [5])
                        and _same(row["post"], slots[1:]) and not row["inserted"] and not row["requested"]
                        and _same(row["writes"], [row["gold"]]) and row["gold"]-v.gold == 1149,
                        "different keyword contrast or debit")
                effects = dict(removed=slots[:1], added=[], result="debit_only")
            else:
                effects = legacy._effects(slots, row)
            require(stable or (v.changed is not None and effects["result"] == "no_call"),
                    "foreign confirmation")
            post_slots = row.pop("post")
            yield op, dict(**ref, **row, **effects, post_slots=post_slots, confirmation_slots=slots,
                           same_selection=stable, input_trace=digest(asdict(v)), fault=v.failure,
                           closed=True, status=effects["result"] if stable else "reselected")


def _sink(targets, data):
    section = sink.SECTIONS[1]
    op = targets[sink.PATHS[1], section, 1]
    obs = data["observations"]
    carried = obs["route"][0]
    require(_same(carried["post"], _post(sink.STATES[1])), "different SINK predecessor")
    controls = [("boundary", sink.STATES[1], None), *sink.service_controls()]
    for tag, state, fault in controls:
        primary = tag == "boundary"
        loc = ["boundary"] if primary else ["service_controls", tag]
        row = obs["boundary"] if primary else obs["service_controls"][tag]
        before = carried["post"] if primary else _post(state)
        ref = _reference(op, sink, ["observations", *loc], row, before, data["balance"])
        require(_same(row, sink._service("normal" if primary else tag))
                and _same(row["selected"], [op["selected"]]*2) and _same(row["headers"][0], op["header"])
                and "post" not in row and (row["stop"] == "return") == (row["next_header"] is not None),
                "wrong SINK stop or unsupported post")
        previous = dict(position=["observations", "route", 0], trace=digest(carried)) if primary else None
        # The compact boundary has two selections, not a third confirmed one.
        yield op, dict(**ref, **row, tag=tag, fault=fault, predecessor=previous, closed=False,
                       status="open_notice" if row["next_header"] else "service_stop")


def _materials(targets, data):
    material.verify(data)
    for tag, ids in material.cases():
        raw = data["observations"][tag]
        require(_same(data["inputs"][tag], list(ids)), "different material input")
        if 2478 not in ids:
            continue
        quantity = ids.count(2468)
        op = targets[material.PATH, 15-quantity, 1]
        state = Start(ids, (), tuple(data["end"]), data["level"])
        before = _post(state)
        ref = _reference(op, material, ["observations", tag], raw, before, data["initial_balance"])
        require(_same(raw["selected"], [op["selected"]]*3) and raw["stop"] == "return"
                and _same(raw["replies"], [4, 1]) and _same([0, *raw["headers"][0]], op["header"])
                and _same(before[1:], raw["post"][1:]) and _same(raw["deletion_flags"], [0])
                and ref["differences"] in (["end", "level"], ["slots", "end", "level"]),
                "different material branch or actor")
        effects = _inventory(before, raw)
        if quantity:
            ordinal, count, value, _, section = data["sources"]["tiers"][quantity-1]
            require(_same([ordinal, count, section], [op["ordinal"], quantity, op["section"]])
                    and _same(raw["prices"], [value]) and _same(raw["writes"], [raw["gold"]])
                    and raw["gold"]-data["initial_balance"] == value, "different material tier or write")
        else:
            require(not raw["writes"] and raw["gold"] == data["initial_balance"], "unrecorded balance change")
        yield op, dict(**ref, **raw, **effects, tag=tag, quantity=quantity,
                       input_position=["inputs", tag], input_trace=digest(data["inputs"][tag]),
                       status="complete", closed=True)


def _join(parent, catalogue, reports):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "wrong MINUS addresses")
    targets = {(r["script"], r["ordinal"], r["group"]):
               dict(**r, fixture_gold=positions.openings.OpeningProbe.fixture_gold, witnesses=[])
               for r in parent["entries"] if r["category"] == "other"}
    seen = set()
    for source, observations in ((remaining, _remaining), (sink, _sink), (material, _materials)):
        for op, row in observations(targets, reports[source.NAME]):
            block = catalogue[op["catalogue_index"]]
            address = row["source"], tuple(row["position"])
            require(address not in seen and block["raw_type"] == "ACCEPT" and block["event_number"] == -1
                    and _same([block["script_path"], block["script_block_ordinal"], block[positions.SECTION]],
                              [op["script"], op["ordinal"], op["section"]])
                    and _same(op["selected"], [op["ordinal"], op["group"]]), "foreign or repeated address")
            seen.add(address)
            op["witnesses"].append(row)
    rows = [op for op in targets.values() if op["witnesses"]]
    require(_same([r["index"] for r in rows], [2, 73, *range(75, 85), *range(163, 179), 337])
            and len(seen) == 49, "incomplete adjacent comparisons")
    return rows


def _summary(entries):
    rows = [w for op in entries for w in op["witnesses"]]
    return dict(groups=len(entries), observations=len(rows), by_source=dict(Counter(r["source"] for r in rows)),
                statuses=dict(Counter(r["status"] for r in rows)), closed=sum(r["closed"] for r in rows),
                same_input=sum(r["same_input"] for r in rows),
                same_input_closed=sum(r["same_input"] and r["closed"] for r in rows),
                incomplete_inputs=sum(bool(r["unknown"]) for r in rows),
                unknown_only=sum(bool(r["unknown"]) and not r["differences"] for r in rows),
                differences=dict(Counter(k for r in rows for k in r["differences"])),
                material_same_slots=sum(r["source"] == material.NAME and "slots" not in r["differences"]
                                        for r in rows))


@cache
def _public():
    parent = positions.report()
    sources = (remaining, sink, material)
    reports = {s.NAME: s.load_report() for s in sources}
    entries = _join(parent, frozen_catalogue()["source_event_blocks"], reports)
    return serialize(dict(schema="stoneage.quest.request-minus-adjacent.r1", entries=entries,
                          sources=dict(positions=parent["sha256"], archives={s.NAME: s.BLOB for s in sources}),
                          summary=_summary(entries), sha256=digest(entries),
                          limits=dict(shared_trial=False, service_return=False, material_continuity=False,
                                      second_confirmation=False, native_inventory=False, native_balance=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
