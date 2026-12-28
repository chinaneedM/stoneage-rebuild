"""Reconcile ordered finish calls with newly set flags on returned ACCEPT contacts.

An opening witness and an interval endpoint can share one receipt address.
The index is the comparison opening. Only opening_witness confirms that the
address was actually used by that opening. No save replay or service calls.
"""
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_multiple_inputs as multiple
from tools import stoneage_quest_request_pair_inputs as pairs
from tools import stoneage_quest_request_returned_effects as effects
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ADDRESS = ("source", "blob", "position", "trace")
OWNER = ("index", "number", "script", "ordinal", "group", "section")
PAGES = {
    (8,): [[12, 235]],
    (4, 1): [[12, 235], [1, 430]],
    (32, 4, 1): [[32, 235], [12, 235], [1, 430]],
    (4, 32, 32, 1): [[12, 235], [32, 430], [32, 430], [1, 430]],
}


def _pages(selected, raw):
    require(raw["stop"] == "return" and "post" in raw, "a stop has no returned state")
    replies = raw["replies"]
    require(type(replies) is list and all(type(i) is int for i in replies)
            and tuple(replies) in PAGES and _same(raw["headers"], PAGES[tuple(replies)]),
            "unrecognized confirmation pages")
    selections = [selected] * (len(replies)+1)
    if replies[0] in (8, 32):
        selections[1] = None
    require(_same(raw["selected"], selections), "different selection across pages")


def _calls(number, before, raw, control):
    """Keep physical insertion, clear calls, net activity and completion separate."""
    post = raw["post"]
    require(len(before) == len(post) == 5 and type(number) is int and number > 0, "invalid state")
    for state in (before, post):
        for flags in state[1:3]:
            require(all(type(n) is int and n > 0 for n in flags) and flags == sorted(set(flags)),
                    "invalid flag list")
        require(set(state[1]).isdisjoint(state[2]) and type(state[3]) is type(state[4]) is int,
                "overlapping flags or invalid actor fields")

    # Compare the ordered callback stream with the independent net change.
    # The only two-flag returns here clear 10 once, then finish 10 and 12.
    phase = len(raw["replies"])
    finished = sorted(set(post[2]) - set(before[2]))
    removed = sorted(set(before[1]) - set(post[1]))
    require(set(before[2]) <= set(post[2]) and set(post[1]) <= set(before[1])
            and (not finished or finished == ([10, 12] if number == 10 else [number]))
            and removed == ([number] if finished and number in before[1] else [])
            and post[3] == before[3] and post[4]-before[4] in (0, 1), "unexplained flag or field delta")

    inventory = effects._inventory(before, raw)
    short = bool(raw["requested"] and not raw["inserted"])
    require(control in ("normal", "factory", "insert", "decline")
            and (control == "decline") == (raw["replies"] == [8])
            and (control != "decline" or (_same(before, post) and not raw["requested"]))
            and (control not in ("factory", "insert") or (number == 28 and short))
            and (not short or control in ("factory", "insert") or
                 (number == 4 and len(before[0]) == 15 and _same(raw["requested"], [2418]))),
            "wrong control or unverified missing insertion")

    ops = [["remove"] for _ in raw["cleared"]]
    for _ in raw["requested"]:
        ops.append(["create"])
        if control != "factory":
            ops.append(["insert"])
    if finished:
        ops.append(["clear", number])
        ops.extend(["finish", n] for n in finished)
    if post[4] != before[4]:
        ops.append(["field17", post[4]])
    require(_same(raw["changes"], [[phase, ops]] if ops else []),
            "changed callback order, phase or returned flag")
    calls = [[page, i, op[1]] for page, actions in raw["changes"]
             for i, op in enumerate(actions) if op[0] == "finish"]
    return dict(**inventory, finish_calls=calls, finish_phase=phase if calls else None,
                end_added=[c[2] for c in calls], now_removed=removed,
                clear_inactive=bool(calls and not removed), field17_delta=post[4]-before[4])


def _intervals(pair_rows, multiple_rows):
    for owner in pair_rows:
        for ep in owner.get("endpoints", []):
            delivery = ep["delivery"]
            ref = {k: delivery[k] for k in ADDRESS}
            require(owner["accept"]["script"] == delivery["script"]
                    and _same(owner["accept"]["ordinal"], delivery["selected"][0]), "wrong pair owner")
            ref.update(**owner["accept"], number=owner["number"], index=owner["opening_index"],
                       group=delivery["selected"][1], before=ep["before"], field30=None)
            same = ep["witness"]["same_address"] if ep["witness"] else False
            yield ref, ep["preceding"], dict(kind="pair", name=ep["profile"]), same
    for r in multiple_rows:
        previous = dict(source=r["source"], blob=r["blob"],
                        position=r["previous_position"], trace=r["previous_trace"])
        same = any(w["same_address"] for w in r["comparisons"])
        yield r, previous, dict(kind="multiple", name=r["name"]), same


def _preceding(ref, previous, load):
    require(all(_same(ref[k], previous[k]) for k in ("source", "blob")), "foreign predecessor")
    current, prior = ref["position"], previous["position"]
    if current[-1] == "result":
        expected = [*current[:-2], 0, "result"]
        require(_same(current[-3:], ["complete", 1, "result"]), "invalid supplied handoff")
    elif current[-1] == "independent":
        require(_same(current, ["observations", "65", "independent"]), "unknown independent trial")
        expected = ["observations", "65", "preloaded"]
    else:
        require(type(current[-1]) is int and current[-1] > 0, "invalid delivery address")
        expected = [*current[:-1], current[-1]-1]
    require(_same(prior, expected), "nonconsecutive trial positions")
    raw = multiple._at(load(ref["source"], ref["blob"]), prior)
    require(digest(raw) == previous["trace"] and raw["stop"] == "return"
            and _same(raw["post"], ref["before"]), "different input at delivery")


def _row(ref, windows, load, matrix):
    index = ref["index"]
    require(type(index) is int and 0 <= index < len(windows), "unknown comparison opening")
    opening = windows[index]
    require(all(_same(opening[k], ref[k]) for k in OWNER), "different contact owner")
    source, blob, position = ref["source"], ref["blob"], ref["position"]
    require(type(position) is list and bool(position), "missing receipt position")
    if ref["number"] == 2:
        branch = effects.outcomes.branches
        field = ref["field30"]
        require(type(field) is int and field in branch.ORDERS and source == branch.NAME
                and _same(position, ["observations", "2", "routes", str(field), 1])
                and ref["script"] == branch.PATHS[branch.ORDERS[field][1]], "wrong field 30 trial")
    else:
        require(ref["field30"] is None, "foreign field 30 input")
    raw = multiple._at(load(source, blob), position)
    encoding, control = "direct", "normal"
    station = effects.station.stations
    if source == station.NAME and position[:2] == ["observations", "matrix"]:
        require(len(position) == 3 and position[-1] in matrix and raw[-1] == ref["trace"],
                "different station matrix address")
        site, before, raw = matrix[position[-1]]
        require(_same(before, ref["before"]) and station.PATHS[site] == ref["script"],
                "different matrix actor or station")
        encoding = "matrix"
    if source == station.NAME and position[:2] == ["observations", "controls"]:
        control = effects.FAULTS.get(position[-1], "normal")
    require(digest(raw) == ref["trace"], "different raw receipt")
    _pages([ref["ordinal"], ref["group"]], raw)
    require(_same(opening["header"], [0, *raw["headers"][0]]), "wrong first header")
    if raw["replies"] == [8]:
        control = "decline"
    fields = {k: ref[k] for k in (*ADDRESS, *OWNER, "before", "field30")}
    row = dict(**fields, encoding=encoding, control=control, header=opening["header"],
               **{k: raw[k] for k in effects.TRACE}, **_calls(ref["number"], ref["before"], raw, control))
    require(all(_same(row[k], ref[k]) for k in row.keys() & ref.keys()), "different projected effect")
    return row


def _merge(table, row, interval=None, same_address=False):
    # A changed blob at the same filename and position is a conflict.
    key = row["source"], serialize(row["position"])
    prior = table.get(key)
    require(_same(prior is not None, same_address), "wrong or duplicated source position")
    if prior is None:
        table[key] = dict(row, opening_witness=interval is None, interval=interval)
        return
    require(interval is not None and prior["opening_witness"] and prior["interval"] is None
            and row.keys() == prior.keys() - {"opening_witness", "interval"}
            and all(_same(prior[k], v) for k, v in row.items()), "conflicting evidence at the same position")
    prior["interval"] = interval


def _summary(rows):
    ends = [r for r in rows if r["end_added"]]
    calls = [call for r in ends for call in r["finish_calls"]]
    keys = ("script", "ordinal", "group", "section", "before", "field30")
    return dict(positions=len(rows), files=len({r["source"] for r in rows}),
                encodings=dict(Counter(r["encoding"] for r in rows)),
                inputs=len({serialize([r[k] for k in keys]) for r in rows}),
                traces=len({r["trace"] for r in rows}),
                opening_witnesses=sum(r["opening_witness"] for r in rows),
                intervals=dict(Counter(r["interval"]["kind"] for r in rows if r["interval"])),
                shared_positions=sum(r["opening_witness"] and r["interval"] is not None for r in rows),
                finish_positions=len(ends), finish_calls=len(calls), flags=len({c[2] for c in calls}),
                finish_numbers=len({r["number"] for r in ends}),
                phases=dict(Counter(str(c[0]) for c in calls)),
                active_removed=sum(bool(r["now_removed"]) for r in ends),
                clear_inactive=sum(r["clear_inactive"] for r in ends),
                finish_with_insert=sum(bool(r["added"]) for r in ends),
                finish_without_request=sum(not r["requested"] for r in ends),
                finish_missing_item=sum(bool(r["requested"]) and not r["added"] for r in ends),
                insert_without_finish=sum(bool(r["added"]) and not r["end_added"] for r in rows))


@cache
def _public():
    returned, pair, multi = effects.report(), pairs.report(), multiple.report()
    windows = effects.outcomes.report()["entries"]
    effects.outcomes._validate(windows)
    load = cache(_load)
    stations = effects.station.stations
    matrix = {pos: (site, before, row) for tag, pos, site, before, row in
              effects.station._station_rows(load(stations.NAME, stations.BLOB)) if tag == "matrix"}
    table = {}
    for ref in returned["entries"]:
        row = _row(ref, windows, load, matrix)
        opening = windows[row["index"]]
        require(all(_same(opening[k], row[k]) for k in ("before", "field30"))
                and any(all(_same(w[k], row[k]) for k in ADDRESS) for w in opening["witnesses"]),
                "unverified opening witness")
        _merge(table, row)
    for ref, previous, interval, same in _intervals(pair["entries"], multi["entries"]):
        _preceding(ref, previous, load)
        row = _row(ref, windows, load, matrix)
        require(row["end_added"] and row["now_removed"], "interval without active completion")
        _merge(table, row, interval, same)
    rows = [table[key] for key in sorted(table)]
    summary = _summary(rows)
    require(summary["positions"] == 136 and summary["opening_witnesses"] == 97
            and summary["intervals"] == dict(pair=30, multiple=18) and summary["shared_positions"] == 9,
            "different source position scope")
    sources = dict(returned=returned["sha256"], pairs=pair["sha256"], multiple=multi["sha256"],
                   receipts={r["source"]: r["blob"] for r in rows})
    return serialize(dict(schema="stoneage.quest.request-finish-calls.r1", sources=sources, summary=summary,
                          entries=rows, sha256=digest(rows),
                          limits=dict(service_returns=False, intervals_joined=False, rewards_inferred=False,
                                      post_field30=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
