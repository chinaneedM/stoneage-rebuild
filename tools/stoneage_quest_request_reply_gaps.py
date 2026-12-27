"""Compare reply inputs with unresolved ACCEPT openings without changing outcomes.

Counts of receipt positions, input comparisons and expected examples are
separate. A comparison never supplies a witness to the opening table.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
from itertools import chain
import json

from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_request_reply_sources as sources
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "f84d3f216d8fd75185df0eb1801ada6abba46192fdd66b56a10f4d96f46f8a8f"


def _locate(loaded, module, position, row):
    expected = module in sources.EXPECTED
    if module not in loaded:
        if expected:
            key, pin = sources.EXPECTED[module]
            doc = module.report()
            require(digest(doc[key]) == pin, "different expected cases")
        else:
            doc = _load(module.NAME, module.BLOB)
        loaded[module] = doc
    value = loaded[module]
    for key in position:
        valid = ((type(value) is list and type(key) is int and 0 <= key < len(value))
                 or (type(value) is dict and type(key) is str and key in value))
        require(valid, "unknown reply position")
        value = value[key]

    compact = module is sources.station.stations and position[:2] == ["observations", "matrix"]
    trace = digest(row)
    require(value[-1] == trace if compact else _same(value, row), "reply trace differs from source")
    if expected:
        return dict(kind="expectation", source=module.__name__, cases_sha256=sources.EXPECTED[module][1],
                    position=position, trace=trace)
    return dict(kind="matrix" if compact else "record", source=module.NAME,
                blob=module.BLOB, position=position, trace=trace)


def _check_station(doc, position, path, before, field, row, label):
    # Several sites have byte-identical responses. The row digest alone
    # does not identify the owner or the input of a station matrix cell.
    kind, key = position[1:]
    if kind == "matrix":
        site, ordinal, ids, _, _, _ = doc["observations"]["matrix"][key]
        actor = sources.station.Start(tuple(ids), (28,), level=31)
        require(_same(row["selected"][0], [ordinal, 1]), "wrong station selection")
    else:
        require(kind == "controls" and key == "both", "unexpected station control")
        _, site, actor, _ = next(c for c in sources.station.stations.controls() if c[0] == key)
    require(_same([path, before, field, label],
                  [sources.station.stations.PATHS[site], sources._post(actor), None, ""]),
            "station owner or input changed")


def _difference(entry, before, field):
    target = [*entry["before"], entry["field30"]]
    observed = [*before, field]
    changes = {key: actual for key, original, actual in zip(outcomes.FIELDS, target, observed, strict=True)
               if not _same(original, actual)}
    left, right = map(dict, (target[0], observed[0]))
    require(len(left) == len(target[0]) and len(right) == len(observed[0]), "duplicate physical slot")
    slots = [[s, left.get(s), right.get(s)] for s in sorted(left.keys() | right.keys())
             if not _same(left.get(s), right.get(s))]
    moved = bool(slots) and _same(sorted(left.values()), sorted(right.values()))
    return dict(differences=changes, slot_changes=slots, same_items_moved=moved)


def _category(label):
    if label in ("", "retry", "drift"):
        return label or "ordinary"
    require(label.split("_")[0] in ("factory", "insert"), "unclassified reply control")
    return "fault"


def _header(row):
    if not row["headers"]:
        return None
    first = row["headers"][0]
    return [0, *first] if len(first) == 2 else first


def _join(entries, samples):
    # One station reply can be relevant to two openings with distinct inputs.
    lookup = defaultdict(list)
    for e in entries:
        require(e["status"] == "opening_only" and not e["witnesses"], "already resolved input")
        lookup[e["script"]].append(e)
        e.update(comparisons=[], expectations=[], other_selections=[])

    loaded, seen = {}, set()
    for path, module, position, before, field, row, label in samples:
        if path not in lookup:
            continue
        selected = row["selected"]
        header = _header(row)
        matches = [e for e in lookup[path] if row["replies"] and selected
                   and _same(selected[0], [e["ordinal"], e["group"]]) and _same(header, e["header"])]
        # For the four openings with no matching reply, explain every
        # position on that script, including silent and interrupted cases.
        others = [e for e in lookup[path] if e["index"] in (31, 37, 53, 54)]
        if not (matches or others):
            continue
        ref = _locate(loaded, module, position, row)
        if module is sources.station.stations:
            _check_station(loaded[module], position, path, before, field, row, label)
        source_key = serialize([ref["source"], position])
        require(source_key not in seen, "duplicate reply position")
        seen.add(source_key)
        ref.update(category=_category(label), control=label, replies=row["replies"],
                   selections=selected, headers=row["headers"], stop=row["stop"],
                   selection_changed=any(s is not None and not _same(s, selected[0]) for s in selected[1:]))
        for entry in others:
            require(not any(_same(s, [entry["ordinal"], entry["group"]]) for s in selected),
                    "review new target selection")
            entry["other_selections"].append(dict(**ref, same_header=_same(header, entry["header"]),
                                                   **_difference(entry, before, field)))
        if not matches:
            continue
        require(row["stop"] == "return" and "post" in row and
                len(selected)-1 == len(row["replies"]) == len(row["headers"]), "incomplete reply")
        group = "expectations" if ref["kind"] == "expectation" else "comparisons"
        for entry in matches:
            diff = _difference(entry, before, field)
            require(diff["differences"], "equal input found, review the opening outcome separately")
            entry[group].append({**ref, **diff})

    for e in entries:
        ordinary = [len(c["differences"]) for c in e["comparisons"] if c["category"] == "ordinary"]
        e["min_ordinary_fields"] = min(ordinary, default=None)
    return entries


def _summary(entries):
    comparisons = [c for e in entries for c in e["comparisons"]]
    expected = [c for e in entries for c in e["expectations"]]
    others = [c for e in entries for c in e["other_selections"]]
    unique = {(c["source"], tuple(c["position"])): c for c in comparisons}
    one_field = Counter()
    for e in entries:
        if e["min_ordinary_fields"] == 1:
            names = {next(iter(c["differences"])) for c in e["comparisons"]
                     if c["category"] == "ordinary" and len(c["differences"]) == 1}
            require(len(names) == 1, "multiple different single-field explanations")
            one_field.update(names)
    return dict(inputs=len(entries), station_inputs=sum("site" in e for e in entries),
                without_reply=[e["index"] for e in entries if not e["comparisons"]],
                one_field=sum(one_field.values()), by_field=dict(one_field),
                multiple_fields=[e["index"] for e in entries if (e["min_ordinary_fields"] or 0) > 1],
                positions=len(unique), by_kind=dict(Counter(c["kind"] for c in unique.values())),
                by_category=dict(Counter(c["category"] for c in unique.values())),
                comparisons=len(comparisons), moved_items=sum(c["same_items_moved"] for c in comparisons),
                selection_changed=sum(c["selection_changed"] for c in comparisons),
                other_selections=len(others), other_replies=sum(bool(c["replies"]) for c in others),
                other_same_header=sum(c["same_header"] for c in others),
                expected_comparisons=len(expected),
                exact_inputs=sum(not c["differences"] for c in chain(comparisons, expected)))


@cache
def _public():
    table = outcomes.report(status="opening_only")
    entries = _join(table["entries"], chain(sources.observations(), sources.expectations()))
    require(digest(entries) == ROWS_SHA256, "opening, input difference or position changed")
    return serialize(dict(schema="stoneage.quest.request-reply-gaps.r1", entries=entries,
                          summary=_summary(entries), sha256=ROWS_SHA256, openings=table["openings"],
                          opening_table_sha256=table["scope_sha256"], unresolved_sha256=table["sha256"],
                          slot_columns=["slot", "opening_item", "comparison_item"],
                          limits=dict(selected_sources_only=True, expected_is_observation=False,
                                      establishes_return=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None, number=None):
    doc = json.loads(_public())
    if index is None and number is None:
        return doc
    require(index is None or number is None, "select an opening or a request number")
    key, value = ("index", index) if index is not None else ("number", number)
    entries = [e for e in doc["entries"] if _same(e[key], value)]
    require(entries, "no unresolved opening for this selection")
    doc.update(scope_summary=doc["summary"], scope_sha256=doc["sha256"],
               summary=_summary(entries), entries=entries, sha256=digest(entries))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details", action="store_true")
    mode.add_argument("--index", type=int, help="zero-based ACCEPT opening index")
    mode.add_argument("--number", type=int, help="request number")
    args = parser.parse_args()
    try:
        result = report(index=args.index, number=args.number)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or "scope_summary" in result else result["summary"]))
