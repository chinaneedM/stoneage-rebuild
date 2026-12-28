"""Audit numeric effects of the returned ACCEPT observations at their source addresses.

An opening may have several witnesses. Keep each receipt position, including
failure controls, separate. The five post fields do not include field 30.
"""
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_request_station_outcomes as station
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

OWNER = ("index", "number", "script", "ordinal", "group", "section", "header", "before", "field30")
TRACE = ("replies", "stop", "changes", "cleared", "requested", "inserted", "post")
FAULTS = {"finish_factory": "factory", "finish_insert": "insert"}


def _observations():
    """Resolve owner, input and trace together, including compact matrix fingerprints."""
    table = {}

    def add(source, position, script, before, field, row, site=None):
        key = source.NAME, serialize(position)
        require(key not in table, "reused receipt position")
        table[key] = source.BLOB, script, before, field, row, site

    for sample in outcomes._examples():
        add(*sample)
    stations = station.stations
    for tag, pos, site, before, row in station._station_rows(stations.load_report()):
        add(stations, ["observations", tag, pos], stations.PATHS[site], before, None, row, site)
    return table


def _inventory(before, row):
    """Clear by slot first. A replacement can reuse a removed slot, even for the same id."""
    bag = dict(before[0])
    require(_same(before[0], [list(p) for p in sorted(bag.items())])
            and all(type(s) is int and 5 <= s <= 19 and type(i) is int and i > 0
                    for s, i in bag.items()), "invalid starting slots")
    removed, added = [], []
    for slot in row["cleared"]:
        require(type(slot) is int and slot in bag, "unknown cleared slot")
        removed.append([slot, bag.pop(slot)])
    requested, inserted = row["requested"], row["inserted"]
    require(all(type(i) is int and i > 0 for i in requested)
            and (len(requested) == len(inserted) or (len(requested) == 1 and not inserted)),
            "unexplained request count")
    for i, slot in enumerate(inserted):
        require(type(slot) is int and slot == next((s for s in range(5, 20) if s not in bag), None),
                "unexpected insertion slot")
        bag[slot] = requested[i]
        added.append([slot, requested[i]])
    require(_same(row["post"][0], [list(p) for p in sorted(bag.items())]), "unexplained inventory")
    return dict(removed=removed, added=added, reused_slots=sorted(set(inserted) & set(row["cleared"])))


def _effects(entry, row, control):
    """Check calls against net changes. A clear call can target an inactive flag."""
    before, post = entry["before"], row["post"]
    require(row["stop"] == "return" and len(before) == len(post) == 5, "incomplete return")
    effects = _inventory(before, row)
    for i, name in ((1, "now"), (2, "end")):
        a, b = before[i], post[i]
        require(all(type(n) is int and n > 0 for n in a+b) and a == sorted(set(a)) and b == sorted(set(b)),
                "noncanonical flags")
        effects[name + "_added"] = sorted(set(b) - set(a))
        effects[name + "_removed"] = sorted(set(a) - set(b))
    for i, name in ((3, "level"), (4, "field17")):
        require(type(before[i]) is type(post[i]) is int, "invalid scalar field")
        effects[name + "_delta"] = post[i] - before[i]

    number = entry["number"]
    finished = bool(effects["end_added"])
    require(not effects["now_added"] and not effects["end_removed"] and not effects["level_delta"]
            and effects["end_added"] == ([number] if finished else [])
            and effects["now_removed"] == ([number] if finished and number in before[1] else [])
            and effects["field17_delta"] in (0, 1), "unexplained flag or field")
    effects["clear_inactive"] = finished and number not in before[1]

    # The source records individual calls by phase. An insert attempt is
    # absent on factory failure and can itself fail without adding a slot.
    ops = [["remove"] for _ in row["cleared"]]
    for _ in row["requested"]:
        ops.append(["create"])
        if control != "factory":
            ops.append(["insert"])
    if finished:
        ops.extend([["clear", number], ["finish", number]])
    if effects["field17_delta"]:
        ops.append(["field17", post[4]])
    require(_same(row["changes"], [[len(row["replies"]), ops]] if ops else []),
            "calls do not account for returned state")
    return effects


def _resolve(entry, witness, table):
    source, position = witness["source"], witness["position"]
    key = source, serialize(position)
    require(key in table, "unknown receipt address")
    blob, script, before, field, row, site = table[key]
    require(witness["blob"] == blob and witness["trace"] == digest(row), "receipt identity changed")
    require(_same([script, before, field, site, row["selected"][0], [0, *row["headers"][0]]],
                  [entry["script"], entry["before"], entry["field30"], entry.get("site"),
                   [entry["ordinal"], entry["group"]], entry["header"]]), "different opening input")
    require(all(_same(row[k], witness[k]) for k in ("replies", "requested", "inserted", "post")),
            "return projection changed")
    control, encoding = "normal", "direct"
    if site is None:
        require(all(_same(row[k], witness[k]) for k in ("cleared", "selected", "stop")),
                "direct trace changed")
        status = outcomes._outcome(entry, row)
    else:
        require(_same(row["decline"], witness["side_decline"]), "independent refusal changed")
        status = station._returned(site, before, row)
        if status == "returned":
            status = "inserted"
        if position[1] == "matrix":
            encoding = "matrix"
        if position[1] == "controls" and position[2] in FAULTS:
            control = FAULTS[position[2]]
            require(entry["index"] == 177 and status == "missing_item", "misplaced fault control")
        if status == "declined":
            control = "decline"
    require(status == witness["status"] and
            entry["status"] == ("inserted" if control in ("factory", "insert") else status),
            "wrong witness or opening outcome")
    effects = _effects(entry, row, control)
    return dict(**{k: entry[k] for k in OWNER}, source=source, blob=blob, position=position,
                trace=witness["trace"], encoding=encoding, primary_status=entry["status"], status=status,
                control=control, side_decline=row["decline"], **{k: row[k] for k in TRACE}, **effects)


def _summary(rows):
    indices = Counter(r["index"] for r in rows)
    require(len({(r["source"], serialize(r["position"])) for r in rows}) == len(rows),
            "duplicate witness address")
    return dict(inputs=len(indices), returned_inputs=len({r["index"] for r in rows if r["status"] in outcomes.RETURNS}),
                witnesses=len(rows), multiple=[k for k, v in indices.items() if v > 1],
                outcomes=dict(Counter(r["status"] for r in rows)),
                controls=dict(Counter(r["control"] for r in rows)),
                encodings=dict(Counter(r["encoding"] for r in rows)),
                requested=sum(len(r["requested"]) for r in rows), added=sum(len(r["added"]) for r in rows),
                removed=sum(len(r["removed"]) for r in rows), reused_slots=sum(len(r["reused_slots"]) for r in rows),
                now_removed=sum(len(r["now_removed"]) for r in rows), end_added=sum(len(r["end_added"]) for r in rows),
                clear_inactive=sum(r["clear_inactive"] for r in rows),
                field17_changes=sum(bool(r["field17_delta"]) for r in rows))


@cache
def _public():
    openings = outcomes.report()
    outcomes._validate(openings["entries"])
    observations = _observations()
    rows = [_resolve(entry, witness, observations) for entry in openings["entries"]
            if entry["status"] in (*outcomes.RETURNS, "declined") for witness in entry["witnesses"]]
    sources = dict(openings=openings["openings"], index=openings["index"], outcomes=outcomes.ROWS_SHA256,
                   receipts={r["source"]: r["blob"] for r in rows})
    return serialize(dict(schema="stoneage.quest.request-returned-effects.r1", sources=sources,
                          entries=rows, summary=_summary(rows), sha256=digest(rows),
                          limits=dict(exhaustive=False, continuous_play=False, service_return=False,
                                      post_field30=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize(dict(summary=result["summary"], sha256=result["sha256"])))
