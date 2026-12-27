"""Compare the 178 pinned ACCEPT openings with selected, independently observed replies.

Index counts refer to inputs, never to quests, completed runs or all possible
outcomes. Match physical slots, flags, level and controlled fields exactly.
The three roster-only groups outside the opening array are not included.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_accept_openings as openings
from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_collections as materials
from tools import stoneage_quest_request_divergent as divergent
from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_probe as probe
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_sink as sink
from tools import stoneage_quest_request_station_outcomes as station
from tools.stoneage_quest_request_grant_operands import check_requests
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "229112b88b7e1338786449eaa8276e497888510bae8157167d8e57a59de4931f"
RETURNS = ("inserted", "missing_item", "changed", "unchanged")
FIELDS = ("slots", "now", "end", "level", "field17", "field30")


def _windows():
    table = openings._targets(openings.index.collect()[1])
    doc = openings.collect()
    vectors = openings._vectors(table, doc["inputs"])
    for index, ((path, i, j, actor), scan) in enumerate(zip(vectors, doc["openings"], strict=True)):
        target = table[path, i]
        require(_same(scan[0], [i, j]), "opening selection")
        # The controlled field used by accept_openings._measure is not in _post.
        field = 2 if target["number"] == 2 else None
        yield dict(index=index, number=target["number"], script=path, ordinal=i, group=j,
                   section=target["section"], before=_post(actor), field30=field, header=scan[1],
                   status="opening_only", witnesses=[], alternatives=[])


def _examples():
    """Source positions are paths within the named, blob-checked JSON receipt."""
    loaded = {}

    def at(source, position):
        if source not in loaded:
            loaded[source] = source.load_report()
        value = loaded[source]
        for key in position:
            value = value[key]
        return value

    def sample(src, pos, script, actor, field=None):
        return src, list(pos), script, _post(actor), field, at(src, pos)

    def after(src, pos, script, step, field=None):
        prev = at(src, (*pos, step-1))
        require(step > 0 and prev["stop"] == "return", "missing previous return")
        return src, [*pos, step], script, prev["post"], field, at(src, (*pos, step))

    def control(src, pos, cases, tag):
        case, = (c for c in cases if c.tag == tag)
        require(not case.fault and not case.drift, "different control")
        return sample(src, (*pos, "controls", tag), case.path, case.start)

    actor, = (s for tag, s, fault in materials.controls(45) if tag == "without_flag" and not fault)
    yield sample(materials, ("observations", "45", "controls", "without_flag"), materials.PATHS[45], actor)
    yield sample(sink, ("observations", "independent"), sink.PATHS[2], sink.STATES[2])
    yield after(first, ("observations", "route"), first.PATHS[first.ORDER[2]], 2)

    entry = ("observation", "entrance")
    yield control(sequence, entry, entrance.controls(), "without-flag")
    yield after(sequence, (*entry, "chains", "full_relay"), entrance.SECOND, 1)
    yield sample(sequence, (*entry, "chains", "relay_first", 0), entrance.ALTERNATE, Start(level=30))
    transfer = routes.transfer
    yield control(routes, ("observation", "transfer"), transfer.checks(), "missing-7")
    for i in (1, 2):
        yield after(routes, ("observation", "transfer", "main"), transfer.PATHS[transfer.ORDER[i]], i)
    for i in (2, 3):
        yield after(routes, ("observation", "interlock", "main"), routes.interlock.ORDER[i], i)

    yield after(branches, ("observations", "6", "route"), branches.PATHS[62], 1)
    for n, tag in ((6, "one"), (17, "replace")):
        site, start, field, opts = next((k, s, f, o) for t, k, s, f, o in branches.controls(n) if t == tag)
        require("fault" not in opts, "different branch control")
        yield sample(branches, ("observations", str(n), "controls", tag), branches.PATHS[site], start, field)
    for site in branches.REWARDS:
        yield after(branches, ("observations", "17", "routes", str(site)), branches.PATHS[site], 1)
    for field, order in branches.ORDERS.items():
        yield after(branches, ("observations", "2", "routes", str(field)), branches.PATHS[order[1]], 1, field)

    yield after(chain, ("observation", "main"), probe.ORDER[1], 1)
    yield control(chain, ("observation",), probe.checks(), "early-5")
    yield control(relay, ("observation",), relay.controls(), "1-missing-now")
    for tag, steps in (("later", (1,)), ("initial", (2, 3, 5))):
        order, = (order for name, _, order, *_ in divergent.cases() if name == tag)
        for i in steps:
            yield after(divergent, ("observations", tag), divergent.PATHS[order[i]], i)
    path, actor = next((k, s) for t, k, s, *_ in poru.controls(65) if t == "only_now65")
    yield sample(poru, ("observations", "65", "controls", "only_now65"), path, actor)
    yield sample(materials, ("observations", "13", "matrix", "14"), materials.PATHS[13], materials.subset(13, 14))


def _outcome(entry, row):
    """A stopped call cannot supply a post-state, even with successful slot calls."""
    sel = [entry["ordinal"], entry["group"]]
    if row["stop"] == materials.SERVICE:
        require(entry["number"] == 45 and "post" not in row and _same(row["selected"], [sel, sel])
                and _same(row["headers"], [service.OFFER, service.FINAL]) and _same(row["replies"], [4, 1])
                and _same(row["cleared"], [5, 6, 7, 8, 9]) and _same(row["requested"], [2765])
                and _same(row["inserted"], [5]), "invalid warp stop")
        return "service_stop"
    more = _same(entry["header"], [0, 32, 235])
    require(row["stop"] == "return" and _same(row["headers"], ([[32, 235]] if more else []) + [[12, 235], [1, 430]])
            and _same(row["selected"], [sel, None, sel, sel] if more else [sel]*3)
            and _same(row["replies"], [32, 4, 1] if more else [4, 1]), "incomplete confirmation")
    before = entry["before"]
    bag = dict(before[0])
    for slot in row["cleared"]:
        require(type(slot) is int and slot in bag, "invalid removal")
        del bag[slot]
    grants, requested = row["inserted"], row["requested"]
    require(all(type(n) is int and n > 0 for n in requested)
            and (len(grants) == len(requested) or (not grants and len(requested) == 1)), "invalid grant count")
    check_requests((entry["script"], entry["ordinal"]), entry["section"], requested)
    for index, slot in enumerate(grants):
        require(type(slot) is int and slot == next((k for k in range(5, 20) if k not in bag), None),
                "invalid grant slot")
        bag[slot] = requested[index]
    require(_same(row["post"][0], [list(pair) for pair in sorted(bag.items())]), "different inventory")
    if grants:
        return "inserted"
    if requested:
        require(entry["number"] == 4 and len(bag) == 15 and requested == [2418], "unverified shortfall")
        return "missing_item"
    return "unchanged" if _same(row["post"], before) else "changed"


def _bind(entries, source, position, path, before, field, row):
    first_header = row["headers"][0]
    header = [0, *first_header] if len(first_header) == 2 else first_header
    candidates = [e for e in entries if _same([e["script"], [e["ordinal"], e["group"]], e["header"]],
                                               [path, row["selected"][0], header])]
    require(bool(candidates), "no matching section and group")
    ref = dict(source=source.NAME, blob=source.BLOB, position=position, trace=digest(row))
    exact = []
    for entry in candidates:
        actual, expected = [*before, field], [*entry["before"], entry["field30"]]
        diff = {k: x for k, x, y in zip(FIELDS, actual, expected, strict=True) if not _same(x, y)}
        if not diff:
            exact.append(entry)
        elif len(diff) == 1:
            entry["alternatives"].append(dict(**ref, differs=diff))
    require(len(exact) <= 1, "ambiguous opening")
    if exact:
        entry, = exact
        require(not entry["witnesses"], "duplicate representative")
        entry["status"] = _outcome(entry, row)
        keys = ("selected", "replies", "stop", "requested", "cleared", "inserted", "post")
        entry["witnesses"].append(dict(**ref, status=entry["status"], **{k: row[k] for k in keys if k in row}))


def _stops(entries):
    for i, row in enumerate(service.report()["entries"]):
        if row["script"] in openings.stations.PATHS or row["roster"]:
            continue
        keys = ("script", "ordinal", "group", "section", "before", "header")
        for e in entries:
            if not all(_same(e[k], row[k]) for k in keys):
                continue
            scans = row["scans"]
            require(not e["witnesses"] and e["field30"] is None and "post" not in row
                    and row["stop"] == scans[-1][4] and row["stop"] in (service.RANDOM, service.PET)
                    and _same([s[0] for s in scans[:3]], [None, 8, 4])
                    and _same(scans[-1][0], 1) and row["debit"] == "not_entered", "invalid service stop")
            e["status"] = "service_stop"
            e["witnesses"].append(dict(source=service.NAME, blob=service.BLOB, position=["trials", i],
                                       trace=digest(row), status=e["status"], stop=row["stop"],
                                       replies=[s[0] for s in scans[2:]], side_decline=True))


def _stations(entries):
    for row in station.report()["entries"]:
        entry = entries[row["index"]]
        keys = ("script", "ordinal", "group", "section", "before", "number")
        require(all(_same(entry[k], row[k]) for k in keys) and _same(entry["header"], service.OFFER)
                and not entry["witnesses"] and not entry["alternatives"], "different station input")
        entry.update(site=row["site"], point=row["point"])
        for w in row["witnesses"]:
            src = service if w["source"] == "service" else openings.stations
            position = ["trials", w["position"]] if src is service else ["observations", w["source"], w["position"]]
            state = "inserted" if w["status"] == "returned" else w["status"]
            entry["witnesses"].append({**w, "source": src.NAME, "blob": src.BLOB, "position": position, "status": state})
        entry["status"] = "inserted" if row["status"] == "returned" else row["status"]


def _summary(entries):
    counts = Counter(e["status"] for e in entries)
    return dict(inputs=len(entries), numbers=len({e["number"] for e in entries}),
                returned=sum(counts[k] for k in RETURNS), outcomes=dict(counts),
                witnesses=sum(len(e["witnesses"]) for e in entries))


def _validate(entries):
    require(digest(entries) == ROWS_SHA256 and [e["index"] for e in entries] == list(range(178)),
            "opening input or source position changed")
    for entry in entries:
        outcomes = {w["status"] for w in entry["witnesses"]}
        primary = entry["status"]
        require(outcomes == (set() if primary == "opening_only" else {primary})
                or (primary == "inserted" and outcomes == {"inserted", "missing_item"}),
                "different input outcome")
    return _summary(entries)


@cache
def _public():
    entries = list(_windows())
    for case in _examples():
        _bind(entries, *case)
    _stops(entries)
    _stations(entries)
    summary = _validate(entries)
    return serialize(dict(schema="stoneage.quest.request-opening-outcomes.r1", summary=summary,
                          entries=entries, sha256=ROWS_SHA256, openings=openings.BLOB, index=openings.index.BLOB,
                          limits=dict(exhaustive=False, continuous_play=False, service_return=False,
                                      player_write=False, gameplay_enabled=False)))


def report(*, index=None, number=None, status=None):
    doc = json.loads(_public())
    filters = [(k, v) for k, v in (("index", index), ("number", number), ("status", status)) if v is not None]
    if not filters:
        return doc
    require(len(filters) == 1, "select one opening, number or status")
    key, value = filters[0]
    rows = [row for row in doc["entries"] if _same(row[key], value)]
    require(rows, "unknown opening, number or status")
    doc.update(scope_summary=doc["summary"], scope_sha256=doc["sha256"],
               entries=rows, summary=_summary(rows), sha256=digest(rows))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details", action="store_true")
    mode.add_argument("--index", type=int, help="zero-based ACCEPT opening index")
    mode.add_argument("--number", type=int, help="request number")
    mode.add_argument("--status", help="input outcome, e.g. opening_only")
    args = parser.parse_args()
    try:
        result = report(index=args.index, number=args.number, status=args.status)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or "scope_summary" in result else result["summary"]))
