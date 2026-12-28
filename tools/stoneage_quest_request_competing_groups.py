"""Compare all REQUEST expressions in each of 296 archived first-window trials.

A true expression is a literal observation on the supplied fields. It is not
a record of a visit. Only the original selected pair identifies a selection.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_condition_inversions as controls
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _scope(refs, groups):
    by_script = defaultdict(list)
    for r in refs:
        key = controls.conditions.anon._key(r)
        for g, terms in enumerate(groups[key], 1):
            by_script[r["path"]].append((r["ordinal"], g, r["event_number"], r["section_sha256"], terms))
    for parts in by_script.values():
        parts.sort(key=lambda part: part[:2])
        require(len(parts) == len({row[:2] for row in parts}), "duplicate section and group")
    require(len(by_script) == 59 and sum(map(len, by_script.values())) == 92, "incomplete REQUEST scope")
    return by_script


def _row(i, case, raw, parts, contrast):
    key, group, inv, state, bits = case
    script, ordinal = key.rsplit("#", 1)
    ordinal = int(ordinal)
    selected, stop, header, read, early = raw
    before = controls.conditions.anon._post(state)
    if inv:
        require(contrast and _same([i, key, group, inv, before, bits, digest(raw)],
                [contrast["index"], f'{contrast["script"]}#{contrast["ordinal"]}', contrast["group"],
                 contrast["inverted"], contrast["before"], contrast["field30"], contrast["trace"]]),
                "different inversion or trace")
        outcome = contrast["status"]
    else:
        require(not contrast and _same(selected, [ordinal, group or 1]) and stop == "return" and early is None,
                "different positive control")
        outcome = "REQUEST"

    matches = []
    for o, g, n, section, terms in parts:
        if all(controls.conditions._truth(terms, state, bits)):
            matches.append(dict(ordinal=o, group=g, number=n, section=section,
                                in_end=n in state.end, in_now=n in state.now,
                                selected=_same([o, g], selected)))
    chosen = [m for m in matches if m["selected"]]
    require(len(chosen) == int(outcome == "REQUEST"), "literal comparison disagrees with recorded selection")
    # Record two discrepancies for the archived trials only. Do not ascribe
    # rejection to a particular carrier call or invent a read order.
    first = matches[0] if matches else None
    unfinished = [m for m in matches if not m["in_end"]]
    expected = chosen[0] if chosen else None
    require(not any(m["in_now"] for m in matches) and (unfinished[0] if unfinished else None) == expected,
            "archived ordering contrast changed")
    return dict(**controls._address(i, raw), index=i, script=script, ordinal=ordinal,
                group=group, inverted=inv, before=before, field30=bits, field30_read=read,
                selected=selected, stop=stop, header=header, early_change=early, status=outcome,
                groups_compared=len(parts), matches=matches, distinct_sections=len({m["ordinal"] for m in matches}),
                first_literal_differs=first != expected)


def _rows(refs, groups, doc, base):
    by_script = _scope(refs, groups)
    cases = list(controls.conditions._cases(groups))
    require(digest([[k,g,j,controls.conditions.anon._post(s),b] for k,g,j,s,b in cases]) == doc["inputs_sha256"]
            and digest(groups) == doc["groups_sha256"], "different input order or conditions")
    contrasts = {r["index"]: r for r in base}
    rows = [_row(i, case, raw, by_script[case[0].rsplit("#", 1)[0]], contrasts.pop(i, None))
            for i, (case, raw) in enumerate(zip(cases, doc["observations"], strict=True))]
    require(len(rows) == 296 and len(base) == 193 and not contrasts, "incomplete trial set")
    return rows


def _summary(rows):
    return dict(trials=len(rows), comparisons=sum(r["groups_compared"] for r in rows),
                literal_counts={str(k): v for k, v in Counter(len(r["matches"]) for r in rows).items()},
                selected=sum(r["status"] == "REQUEST" for r in rows),
                cross_section=[r["index"] for r in rows if r["distinct_sections"] > 1],
                same_section_only=[r["index"] for r in rows if r["distinct_sections"] == 1 and len(r["matches"]) > 1],
                with_ended=[r["index"] for r in rows if any(m["in_end"] for m in r["matches"])],
                ended_occurrences=sum(m["in_end"] for r in rows for m in r["matches"]),
                first_literal_differs=[r["index"] for r in rows if r["first_literal_differs"]])


@cache
def _public():
    base = controls.report()
    doc = controls.conditions.load_report()
    refs = controls.conditions.request_index()["requests"]
    groups = controls.conditions._resolve(refs, doc["supplements"])
    rows = _rows(refs, groups, doc, base["entries"])
    return serialize(dict(schema="stoneage.quest.request-competing-groups.r1",
                          sources=dict(conditions=controls.conditions.BLOB, inputs=doc["inputs_sha256"],
                                       inversions=base["sha256"]), summary=_summary(rows),
                          entries=rows, sha256=digest(rows), limits=dict(visit_order_inferred=False,
                          random_return=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is not None:
        require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a CONDITIONS index")
        return doc["entries"][index]
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k:data[k] for k in ("summary","sha256")}))
