"""Compare four numbered REQUEST openings with level and inventory controls.

Keep redirects, direct replies and compact second-contact states separate.
An observed refusal of an active request has a different first header.
"""
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_delivery_revisits as revisits
from tools import stoneage_quest_request_issue_openings as openings
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

TARGETS = {20: (stations.PATHS[24], 1, 31), 23: (stations.PATHS[24], 2, 31),
           268: (relay.FROM, 0, 34), 272: (relay.FROM, 1, 33)}


def _difference(op, before):
    changed = [name for name, a, b in zip(openings.FIELDS, [*op["before"], op["field30"]],
                                         [*before, None], strict=True) if not _same(a, b)]
    return dict(before=before, field30=None, differences=changed, same_input=not changed)


def _windows(parent, first, groups):
    selected = {}
    for op in parent["entries"]:
        i = op["position"][1]
        if i not in TARGETS:
            continue
        path, ordinal, number = TARGETS[i]
        require(_same([op["script"], op["ordinal"], op["number"], op["selected"], op["group"]],
                      [path, ordinal, number, [ordinal, 1], 1]) and op["field30"] is None
                and not op["has_same_input"] and len(op["issues"]) == 1, "different opening scope")
        selected[path, ordinal] = dict(op, redirects=[], replies=[], compact_controls=[])
    require(len(selected) == 4, "missing opening")
    cases = openings.conditions._cases(groups)
    for i, ((key, group, inverse, actor, bits), raw) in enumerate(zip(cases, first["observations"], strict=True)):
        path = key.rsplit("#", 1)[0]
        op = selected.get((path, raw[0][0]))
        if op is None:
            continue
        require(_same(raw, [op["selected"], "return", op["header"], False, None])
                and digest(raw) == op["trace"] and bits == 0, "different first window")
        delta = _difference(op, _post(actor))
        if inverse:
            op["redirects"].append(dict(source=op["source"], blob=op["blob"], position=["observations", i],
                                        trace=digest(raw), from_key=key, group=group, inverted=inverse, **delta))
        else:
            require(op["key"] == key and delta["same_input"] and _same(op["position"], ["observations", i]),
                    "different individual opening")
    return selected


def _cases(load):
    """Independent controls use their declared start. A chain uses its own previous return."""
    for tag, site, actor, options in stations.controls():
        if tag in ("replace", "replace_factory", "replace_insert", "full_replace", "keep31"):
            require(site == 24, "wrong station")
            ordinal = 2 if tag == "keep31" else 1
            yield stations, ["observations", "controls", tag], ordinal, _post(actor), options
    data = load(relay.NAME, relay.BLOB)["observation"]
    controls = list(relay.controls())
    require(digest([asdict(c) for c in controls]) == data["inputs_sha256"], "different relay controls")
    for c in controls:
        if c.tag in ("2-factory", "2-insert", "3-refuse-stop", "4-factory", "4-insert", "5-refuse-stop"):
            require(c.path == relay.FROM and c.drift is None, "wrong relay control")
            ordinal = 1 if c.tag[0] in "23" else 0
            yield relay, ["observation", "controls", c.tag], ordinal, _post(c.start), dict(option=c.option, fault=c.fault)
    chains = [(stations, ["observations", "chain"], stations.ORDER, 24, (7,)),
              (relay, ["observation", "main"], (relay.FROM, relay.TO)*3, relay.FROM, (2, 4))]
    for key, indices in (("relay_first", (3, 5)), ("interlock_first", (7, 9))):
        chains.append((sequence, ["observation", "entrance", "chains", key],
                       sequence.entrance.ORDERS[key], relay.FROM, indices))
    for src, prefix, order, site, indices in chains:
        chain = openings._at(load(src.NAME, src.BLOB), prefix)
        for j, i in enumerate(indices):
            prior = chain[i-1]
            require(order[i] == site and prior["stop"] == "return", "wrong preceding return")
            yield src, [*prefix, i], 2 if src is stations else 1-j, prior["post"], dict(decline=True)


def _reply(op, before, raw, options):
    n, select = op["number"], op["selected"]
    station = n == 31
    active = n in before[1]
    fault = options.get("fault")
    full = len(before[0]) == 15
    require(active == (options.get("option") == 8) and fault in (None, "factory", "insert")
            and raw["decline"] is options.get("decline", False) and raw["stop"] == "return",
            "wrong active request or side control")
    outcome = "refusal" if active else "full" if full else fault or "taken"
    phase = 1 if active or (station and op["ordinal"] == 2) else 2
    headers = [[12, 232]] if active else [[32, 234]]*(phase-1) + [[12, 234]]
    if not fault:
        headers += [[1, 231]] if station or active else [[32, 238], [1, 238]]
    replies = [32]*(phase-1) + [8 if active else 4] + [h[0] for h in headers[phase:]]
    selectors = [select] + [None]*(phase-1) + [select] + [None]*(len(headers)-phase)
    require(_same([raw["headers"], raw["replies"], raw["selected"]], [headers, replies, selectors]),
            "different selection, page or reply")
    requested = [] if phase == 1 or full else [2517 if station else 2603]
    inserted = [5+len(before[0])] if requested and not fault else []
    ops = [] if not requested else [["create"]] + ([] if fault == "factory" else [["insert"]])
    if outcome == "taken":
        ops.append(["take", n])
    slots, now, *tail = before
    after = [slots + [[s, requested[0]] for s in inserted], [n] if outcome == "taken" else now, *tail]
    require(_same([raw[k] for k in ("requested", "inserted", "cleared", "changes", "post")],
                  [requested, inserted, [], [[phase, ops]] if ops else [], after]), "different issue effects")
    return dict(**_difference(op, before), control=fault or "normal", outcome=outcome,
                take_call=[phase, len(ops)-1, n] if outcome == "taken" else None,
                same_header=_same(op["header"], [0, *headers[0]]), side_decline=raw["decline"],
                **{k: raw[k] for k in ("selected", "headers", "replies", "changes", "stop", "cleared",
                                       "requested", "inserted", "post")})


def _direct(rows, load):
    for src, pos, ordinal, before, options in _cases(load):
        raw = openings._at(load(src.NAME, src.BLOB), pos)
        op = rows[stations.PATHS[24] if src is stations else relay.FROM, ordinal]
        ref = dict(source=src.NAME, blob=src.BLOB, position=pos, trace=digest(raw))
        previous = [*pos[:-1], pos[-1]-1] if type(pos[-1]) is int else None
        reply = _reply(op, before, raw, options)
        issue, = op["issues"]
        old = ref["source"] == issue["source"] and _same(pos, issue["position"])
        if old:
            require(all(_same(issue[k], v) for k, v in ref.items()) and reply["outcome"] == "taken"
                    and all(_same(issue[k], reply[k]) for k in ("take_call", "before", "differences")),
                    "changed indexed issue")
        op["replies"].append(dict(**ref, indexed=old, previous=previous, **reply))
    for op in rows.values():
        require(sum(x["indexed"] for x in op["replies"]) == 1, "missing or repeated indexed issue")


def _compact(rows, doc):
    """The public checks retain physical states and a pair digest, without reply pages."""
    require(doc["sources"][1] == stations.BLOB, "different station receipt")
    for i, name in enumerate(("28-normal", "28-factory", "28-insert", "28-full"), 3):
        tag, pair, prior, raw = doc["checks"][i]
        op = rows[stations.PATHS[24], 2 if name == "28-normal" else 1]
        before = prior[2]
        ids = stations.REQUIRED + ((2517,) if i == 3 else (2479,)*10 if i == 6 else ())
        slots = [list(p) for p in enumerate(ids, 5)]
        replacement = i in (4, 5)
        post = [slots + ([[10, 2517]] if replacement else []), [] if i == 6 else [31], [28], 31, 20]
        require(tag == name and _same(before, [slots, [], [28], 31, 20])
                and _same(raw, [[2517] if replacement else [], [10] if replacement else [], post]),
                "different second-contact input or outcome")
        op["compact_controls"].append(dict(source=revisits.NAME, blob=revisits.BLOB, position=["checks", i, 3],
                                            trace=digest(raw), pair_sha256=pair, case=tag, **_difference(op, before),
                                            requested=raw[0], inserted=raw[1], post=raw[2]))


def _summary(entries):
    replies = [v for row in entries for v in row["replies"]]
    redirects = [v for row in entries for v in row["redirects"]]
    compact = [v for row in entries for v in row["compact_controls"]]
    all_rows = [*entries, *replies, *redirects, *compact]
    require(len({(r["source"], serialize(r["position"])) for r in all_rows}) == len(all_rows),
            "duplicate receipt address")
    return dict(groups=len(entries), opening_traces=len({r["trace"] for r in entries}),
                redirects=len(redirects), same_input_redirects=sum(r["same_input"] for r in redirects),
                replies=len(replies), indexed=sum(r["indexed"] for r in replies),
                same_input_replies=sum(r["same_input"] for r in replies),
                same_header_replies=sum(r["same_header"] for r in replies),
                outcomes=dict(Counter(r["outcome"] for r in replies)),
                compact_controls=len(compact), same_input_compact=sum(r["same_input"] for r in compact))


@cache
def _public():
    parent, conditions = openings.report(), openings.conditions
    first = conditions.load_report()
    groups = conditions._resolve(conditions.request_index()["requests"], first["supplements"])
    rows = _windows(parent, first, groups)
    _direct(rows, cache(_load))
    _compact(rows, _load(revisits.NAME, revisits.BLOB))
    entries = list(rows.values())
    return serialize(dict(schema="stoneage.quest.request-level-slot-issues.r1", entries=entries,
                          sources=dict(openings=parent["sha256"]), summary=_summary(entries), sha256=digest(entries),
                          limits=dict(all_possible_replies=False, redirect_reply=False, compact_pages=False,
                                      natural_inputs=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
