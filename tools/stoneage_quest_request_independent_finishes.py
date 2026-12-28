"""Trace successful flag writes outside the indexed request-to-delivery intervals.

Compare an interval only at the same opening. Identical actors or returned
receipts do not transfer a slot's history between independent trials.
"""
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_finish_calls as finish
from tools import stoneage_quest_request_interval_issues as issues
from tools import stoneage_quest_request_item_effects as items
from tools import stoneage_quest_request_opening_outcomes as openings
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _inputs(load):
    """Bind reset actors to the original control lists, including their order."""
    transfer = openings.routes.transfer
    for source, path, cases, tag in (
        (openings.chain, ["observation"], openings.probe.checks(), "early-5"),
        (openings.relay, ["observation"], openings.relay.controls(), "1-missing-now"),
        (openings.routes, ["observation", "transfer"], transfer.checks(), "missing-7"),
        (openings.sequence, ["observation", "entrance"], openings.entrance.controls(), "without-flag"),
    ):
        data = finish.multiple._at(load(source.NAME, source.BLOB), path)
        controls = list(cases)
        spec = [asdict(c) for c in controls]
        if source is openings.routes:
            spec = [transfer.ORDER, [asdict(s) for s in transfer.SIDE], spec]
        case, = (c for c in controls if c.tag == tag)
        require(digest(spec) == data["inputs_sha256"] and case.option == 4
                and case.drift is case.fault is None, "different control input")
        yield source, path + ["controls", tag], case.path, case.start, "control", "normal"

    poru = openings.poru
    controls = [(n, *c) for n in poru.ASK for c in poru.controls(n)]
    spec = [[n, k, p, asdict(s), i, mode] for n, k, p, s, i, mode in controls]
    require(digest(spec) == load(poru.NAME, poru.BLOB)["controls_sha256"], "different Poru reset")
    path, state = next((p, s) for n, k, p, s, i, mode in controls
                       if n == 65 and k == "only_now65" and i == 3 and not mode)
    yield poru, ["observations", "65", "controls", "only_now65"], path, state, "control", "normal"

    sink = openings.sink
    state = Start(**load(sink.NAME, sink.BLOB)["independent_input"])
    require(_same(_post(state), _post(sink.STATES[2])), "different independent input")
    yield sink, ["observations", "independent"], sink.PATHS[2], state, "independent_input", "normal"
    first = openings.entrance.ORDERS["relay_first"][0]
    yield (openings.sequence, ["observation", "entrance", "chains", "relay_first", 0],
           first, Start(level=30), "chain_start", "normal")
    stations = openings.station.stations
    for tag, site, state, options in stations.controls():
        if tag in finish.effects.FAULTS:
            require(site == 24 and options == dict(fault=finish.effects.FAULTS[tag]), "wrong station fault")
            yield stations, ["observations", "controls", tag], stations.PATHS[site], state, "control", options["fault"]


def _initial(ref, case, load):
    source, pos, script, state, basis, control = case
    before = _post(state)
    raw = finish.multiple._at(load(source.NAME, source.BLOB), pos)
    require(ref["interval"] is None and ref["opening_witness"] is True and ref["encoding"] == "direct"
            and ref["field30"] is None and _same(ref["end_added"], [ref["number"]])
            and _same([ref[k] for k in (*finish.ADDRESS, "script", "before", "control")],
                      [source.NAME, source.BLOB, pos, digest(raw), script, before, control])
            and all(_same(ref[k], raw[k]) for k in finish.effects.TRACE), "wrong independent return")
    finish._pages([ref["ordinal"], ref["group"]], raw)
    changes = finish._calls(ref["number"], before, raw, control)
    require(all(_same(ref[k], v) for k, v in changes.items()), "changed completion or item effect")
    return before, dict(basis=basis, control=control, side_decline=raw["decline"])


def _slots(ref, inventory):
    """Keep materials retained by an explicit debit separate from unrelated slots."""
    require(all(_same(inventory[k], ref[k]) for k in (*finish.ADDRESS, *finish.OWNER,
                "removed", "added", "cleared", "end_added")) and _same(inventory["initial"], ref["before"][0])
            and _same(inventory["final"], ref["post"][0]), "different inventory address or slots")
    terms = inventory["debit"]["terms"] if inventory["debit"] else []
    declared = {item for item, _ in terms}
    cleared = ref["cleared"]
    removed, retained, other = [], [], []
    for slot, item in ref["before"][0]:
        value = dict(slot=slot, item=item, step=None, origin="initial")
        if slot in cleared:
            require(item in declared, "undeclared removal")
            removed.append(value)
        elif item in declared:
            retained.append(value)
        else:
            other.append(value)
    require(all(q is None or (type(q) is int and 1 <= q <= 15) for _, q in terms)
            and _same([[v["slot"], v["item"]] for v in removed], ref["removed"])
            and _same([v["item"] for v in removed], [item for item, q in terms if q is None])
            and _same([v["item"] for v in retained], [item for item, q in terms if q is not None for _ in range(q)]),
            "changed material order or retained quantity")
    return dict(delivery_removed=removed, delivery_retained=retained, delivery_other=other)


def _origin(interval, value):
    """Check the last insertion at this slot on the comparison side only."""
    slot, item = value["slot"], value["item"]
    prior, start = interval["steps"][:-1], interval["start"]
    source = next((j for j in reversed(range(len(prior))) if slot in dict(prior[j]["added"])), None)
    if source is None:
        origin, slots = "initial", interval["initial"][0]
    else:
        slots = prior[source]["added"]
        origin = "issue" if source == start else "intermediate" if source > start else "earlier"
    require(_same(value["step"], source) and value["origin"] == origin
            and _same(dict(slots).get(slot), item), "different comparison history")
    return origin


def _compare(ref, slots, target, interval):
    last = interval["steps"][-1]
    same_address = all(_same(ref[k], target[k]) for k in ("source", "position"))
    require(not same_address and target["interval"] is not None
            and _same(interval["profile"], target["interval"]) and _same(interval["opening"], ref["index"])
            and all(_same(ref[k], target[k]) for k in (*finish.OWNER, "requested", "end_added"))
            and all(_same(last[k], target[k]) for k in (*finish.ADDRESS, "number", "script", "ordinal",
                                                        "section", "group")), "unrelated interval endpoint")
    differences = [k for k, a, b in zip(openings.FIELDS, [*ref["before"], ref["field30"]],
                                        [*target["before"], target["field30"]], strict=True) if not _same(a, b)]
    require(set(differences) <= {"now", "end"}, "different physical input")
    origins = {}
    for key, values in slots.items():
        peer = interval[key]
        require(_same([[s["slot"], s["item"]] for s in peer], [[s["slot"], s["item"]] for s in values]),
                "different slot or item")
        origins[key] = [_origin(interval, s) for s in peer]
    return dict(**{k: target[k] for k in finish.ADDRESS}, finish_position=interval["finish_position"],
                profile=interval["profile"], differences=differences, same_input=not differences,
                same_address=same_address, same_trace=ref["trace"] == target["trace"],
                same_post=_same(ref["post"], target["post"]), same_changes=_same(ref["changes"], target["changes"]),
                origins=origins)


def _rows(ends, inventory, intervals, load):
    cases = {(src.NAME, serialize(pos)): (src, pos, *rest) for src, pos, *rest in _inputs(load)}
    require(len(cases) == 9 and len(ends) == 136 and len(intervals) == 48, "wrong independent scope")
    for i, (ref, item) in enumerate(zip(ends, inventory, strict=True)):
        if ref["interval"] is not None or not ref["end_added"]:
            continue
        key = ref["source"], serialize(ref["position"])
        require(key in cases, "unverified or repeated independent return")
        initial, evidence = _initial(ref, cases.pop(key), load)
        slots = _slots(ref, item)
        peers = [r for r in intervals if _same(r["opening"], ref["index"])]
        comparison = None
        if peers:
            require(len(peers) == 1, "ambiguous comparison")
            pos = peers[0]["finish_position"]
            require(type(pos) is int and 0 <= pos < len(ends), "invalid endpoint address")
            comparison = _compare(ref, slots, ends[pos], peers[0])
        else:
            require(evidence["basis"] == "chain_start", "missing comparison")
        fields = {k: ref[k] for k in (*finish.ADDRESS, "number", "script", "ordinal", "group", "section",
                                     "post", "requested", "added", "end_added", "now_removed", "clear_inactive")}
        yield dict(**fields, finish_position=i, opening=ref["index"], initial=initial, **slots,
                   evidence=evidence, comparison=comparison)
    require(not cases, "missing independent evidence")


def _summary(rows):
    peers = [r["comparison"] for r in rows if r["comparison"]]
    return dict(positions=len(rows), openings=len({r["opening"] for r in rows}), comparisons=len(peers),
                unpaired=len(rows)-len(peers), same_input=sum(r["same_input"] for r in peers),
                same_address=sum(r["same_address"] for r in peers), same_trace=sum(r["same_trace"] for r in peers),
                same_post=sum(r["same_post"] for r in peers), clear_inactive=sum(r["clear_inactive"] for r in rows),
                initial=sum(len(r["initial"][0]) for r in rows), removed=sum(len(r["delivery_removed"]) for r in rows),
                retained=sum(len(r["delivery_retained"]) for r in rows), other=sum(len(r["delivery_other"]) for r in rows),
                requested=sum(len(r["requested"]) for r in rows), inserted=sum(len(r["added"]) for r in rows))


@cache
def _public():
    parent, inventory, intervals = finish.report(), items.report(), issues.report()
    rows = list(_rows(parent["entries"], inventory["entries"], intervals["entries"], cache(_load)))
    return serialize(dict(schema="stoneage.quest.request-independent-finishes.r1", entries=rows,
                          sources=dict(finishes=parent["sha256"], items=inventory["sha256"],
                                       intervals=intervals["sha256"]), summary=_summary(rows), sha256=digest(rows),
                          limits=dict(initial_items_earned=False, intervals_joined=False, service_return=False,
                                      player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
