"""Compare Garuna openings, independent messages and records continuing into 7/8.

Only adjacent positions within the same verified run carry inventory. Mark the
source of each 2414 separately, including changes introduced by a test fixture.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_material_links as links
from tools import stoneage_quest_request_material_history as history
from tools import stoneage_quest_request_origin as origin
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

SOURCES = {m.NAME: m.BLOB for m in (history.garuna, sequence, history.credits,
                                     history.unnumbered, history.flags, history.windows.openings)}
ROWS_SHA256 = "5fda8a38e5877bdf941bb47e7b09b14ad56fae9ac24c0de11a31957ea22f3573"


def _row(source, path, pos, raw, *, drift=None):
    return dict(source=source.NAME, position=pos, trace=digest(raw), script=path,
                selected=raw["selected"][0], replacement=drift, **{k: raw[k] for k in
                ("stop", "post", "requested", "inserted", "cleared", "replies", "changes", "decline")})


def _garuna(materials):
    doc = history.garuna.load_report()
    for h in materials["samples"]:
        if h["source"] != history.garuna.NAME:
            continue
        rows = []
        for s in h["contacts"]:
            value = doc
            for key in s["position"]:
                value = value[key]
            require(digest(value) == s["trace"] and _same(value["post"], s["post"]),
                    "different material position")
            rows.append(_row(history.garuna, s["script"], s["position"], value))
        yield h["case"], h["contacts"][0]["before"], rows


def _sequences():
    doc = sequence.load_report()
    sequence.verify(doc)
    for n, path in origin.PATHS.items():
        base = ["observation", "origin", "results", str(n)]
        data = doc["observation"]["origin"]["results"][str(n)]
        prefix = f"origin-{n}"
        paths = [path] + [origin.transfer.PATHS[k] for k in origin.transfer.ORDER]
        route = [_row(sequence, script, [*base, "route", i], r)
                 for i, (script, r) in enumerate(zip(paths, data["route"], strict=True))]
        for i, r in enumerate(data["reopen"]):
            owner = origin.PATHS[47-n] if i == 0 else path
            route.append(_row(sequence, owner, [*base, "reopen", i], r))
        yield prefix, _post(origin.ENTRY), route
        for fault, pair in data["failures"].items():
            rows = [_row(sequence, path, [*base, "failures", fault, i], r) for i, r in enumerate(pair)]
            yield f"{prefix}.{fault}", _post(origin.ENTRY), rows
        rows = [_row(sequence, path, [*base, "message", i], r) for i, r in enumerate(data["message"])]
        yield prefix+".message", _post(Start(now=(n,), level=30)), rows
        for check in origin.checks(n):
            tag, drift = check.tag, None
            if check.drift:
                phase, ids = check.drift
                drift = dict(before_reply=phase, slots=[[i, v] for i, v in enumerate(ids, 5)])
            r = _row(sequence, path, [*base, "controls", tag], data["controls"][tag], drift=drift)
            yield f"{prefix}.{tag}", _post(check.start), [r]


def _independent():
    credits = history.credits.load_report()["entries"]
    single = history.unnumbered.load_report()
    flags = history.flags.collect()["observations"]
    scans = history.windows.openings.collect()["openings"]
    for c in history.report()["comparisons"]:
        if c["script"] not in history.garuna.PATHS.values():
            continue
        name, pos = c["id"], c["position"]
        if c["source"] == history.windows.openings.NAME:
            scan = scans[pos[-1]]
            require(_same(scan[:2], [c["selected"], c["header"]]), "different independent opening")
            yield name, c["before"], [dict(source=c["source"], position=pos, trace=digest(scan),
                  script=c["script"], selected=c["selected"], header=c["header"], stop="opening_only")]
            continue
        if c["source"] == history.unnumbered.NAME:
            raw = single["observations"][pos[-1]]
            require(digest(raw) == c["trace"], "different single contact")
            yield name, c["before"], [_row(history.unnumbered, c["script"], pos, raw)]
            continue
        credit = c["source"] == history.credits.NAME
        require(credit or c["source"] == history.flags.NAME, "unexpected opening input")
        raw = (credits if credit else flags)[pos[-1]]
        require(digest(raw) == c["trace"], "different independent source")
        # A recorded first window can include a grant at phase zero.
        # There is no acknowledgement in these two archives.
        cases = [(name, pos, c["before"], raw)]
        if credit:
            state = history.credits._state(raw["input"])
            for suffix, free in (("one_free", 1), ("full", 0)):
                before = _post(history.credits._pad(state, free))
                cases.append((name+"."+suffix, [*pos, suffix], before, raw[suffix]))
        for label, position, before, value in cases:
            info = {k: value[k] for k in ("selected", "header", "stop", "requested", "inserted", "post")}
            yield label, before, [dict(source=c["source"], position=position, script=c["script"],
                  trace=digest(value), replies=None, cleared=[], replacement=None,
                  changes=[[0, value["ops"]]] if value["ops"] else [], **info)]


def _run(name, before, rows):
    """Check physical custody, not item counts or the ordinal of a dense list."""
    history._state(before)
    require(rows, "empty trial")
    bag = {s: (v, -1) for s, v in before[0]}
    for i, row in enumerate(rows):
        require(not i or rows[i-1]["stop"] == "return", "continued after stop")
        row.update(before=before, step=i, next_step=i+1 if i+1 < len(rows) else None)
        if row["stop"] == "opening_only":
            require(len(rows) == 1 and row["source"] == history.windows.openings.NAME and
                    not any(k in row for k in ("post", "replies", "requested", "inserted", "cleared")),
                    "unobserved reply")
            continue
        change = row["replacement"]
        if change is not None:
            require(len(rows) == 1 and _same(change["before_reply"], 1) and row["replies"]
                    and name in {"origin-23.arrives", "origin-24.arrives", "origin-23.fills", "origin-24.fills"}
                    and not row["cleared"] and not bag, "unexpected inventory replacement")
            history._state([change["slots"], *before[1:]])
            bag = {s: (v, -2) for s, v in change["slots"]}
        fault = next((k for k in ("factory", "insert")
                      if i == 0 and name.endswith(("."+k, "_"+k))), None)
        require(row["stop"] == "return" or (row["stop"] == "_rand" and _same(before, row["post"])
                and not any(row[k] for k in ("changes", "cleared", "requested", "inserted", "replies"))),
                "unverified service effect")
        removed, _ = history._moves(bag, i, row, fault)
        row.update(removed_2414=[_origin(s, t) for s, v, t in removed if v == 2414],
                   held_2414=[_origin(s, t) for s, (v, t) in sorted(bag.items()) if v == 2414])
        before = row["post"]
    return dict(case=name, contacts=rows)


def _origin(slot, step):
    if step == -2:
        return [slot, "replacement", 0]
    return [slot, "input" if step == -1 else "grant", step]



def _compare(opening, runs):
    owner = "opening:" + str(opening["index"])
    candidates, same = [], []
    for run in runs:
        for s in run["contacts"]:
            if run["case"] == owner:
                require(_same([s["script"], s["selected"], s["before"], s["header"]],
                              [opening["script"], [opening["ordinal"], opening["group"]],
                               opening["before"], opening["header"]]), "wrong opening")
                continue
            position = [run["case"], s["step"]]
            if _same(s["before"], opening["before"]):
                same.append(position)
            if s["stop"] != "return" or not _same(s["post"], opening["before"]):
                continue
            match = dict(at=position, next_step=s["next_step"])
            if s["inserted"]:
                require(s["inserted"] == [5] and s["requested"] == [opening["before"][0][0][1]],
                        "different source of matched item")
                match["effect"] = "inserted"
            else:
                require(_same(s["before"], s["post"]), "unknown state change")
                match["effect"] = "unchanged"
            candidates.append(match)
    require(not opening["witnesses"] and opening["status"] == "opening_only"
            and opening["field30"] is None, "review new reply")
    return dict(index=opening["index"], number=opening["number"], before=opening["before"],
                matching_outputs=candidates, other_inputs=same)


def _exchange(cases, number, credit, single, opening, initial, result):
    """The three independently recorded positions have no shared run ID."""
    source, = cases[credit]
    swap, = cases[single]
    window, = cases[f"opening:{opening}"]
    active = [[number], [], 1, 20]
    require(all(s["next_step"] is None for s in (source, swap, window))
            and source["stop"] == swap["stop"] == "return" and window["stop"] == "opening_only"
            and source["replies"] is None and _same(source["before"], [[], *active])
            and _same(source["inserted"], [5]) and _same(source["requested"], [initial])
            and _same(source["post"], [[[5, initial]], *active]) and _same(source["post"], swap["before"])
            and _same(swap["replies"], [4, 1]) and _same(swap["cleared"], [5])
            and _same(swap["inserted"], [5]) and _same(swap["requested"], [result])
            and _same(swap["post"], [[[5, result]], *active]) and _same(swap["post"], window["before"])
            and source["script"] == window["script"] != swap["script"], "unverified independent comparison")
    return dict(number=number, credit=credit, exchange=single, opening=opening,
                slot=5, initial=initial, result=result, continuous=False)


def _branches(n, cases):
    seq = cases[f"origin-{n}"]
    peers = [cases[f"{n}-{b}"] for b in (25, 26)]
    first = seq[0]
    for group in peers:
        require(_same([group[0][k] for k in ("trace", "before", "script", "post")],
                      [first[k] for k in ("trace", "before", "script", "post")])
                and group[1]["script"] != seq[1]["script"] and group[1]["post"][2] == [n],
                "wrong shared prefix")
    require(len(seq) == 10 and _same(seq[5]["post"], [[[5, 2414], [6, 1206]], [n], [7, 8], 31, 20])
            and seq[7]["replies"] == [8, 1] and seq[8]["replies"] == [4, 1]
            and _same(seq[8]["removed_2414"], [] if n == 23 else [[5, "grant", 0]])
            and _same(seq[9]["held_2414"], [[5, "grant", 0], [7, "grant", 9]] if n == 23 else
                      [[5, "grant", 9]]) and _same(seq[9]["post"][1:], [[n], [7, 8], 31, 19]),
            "unexpected abandonment or reissue")
    for fault in ("factory", "insert"):
        fail, again = cases[f"origin-{n}.{fault}"]
        require(first["decline"] is True and again["decline"] is False and
                _same([first[k] for k in ("before", "post", "replies", "changes", "selected")],
                      [again[k] for k in ("before", "post", "replies", "changes", "selected")])
                and fail["requested"] == [2414] and not fail["inserted"]
                and _same(fail["post"], again["before"]) and _same(again["post"], first["post"])
                and _same(again["held_2414"], [[5, "grant", 1]]), "unverified retry")
    return dict(number=n, common_first=first["trace"],
                after_first=[dict(case=name, next_script=cases[name][1]["script"])
                             for name in (f"{n}-25", f"{n}-26", f"origin-{n}")])


def _summary(runs):
    rows = [s for r in runs for s in r["contacts"]]
    # An opening has an input, but no measured final bag. Partition it out
    # before balancing the physical quantities in the other samples.
    observed = [r["contacts"] for r in runs if r["contacts"][-1]["stop"] != "opening_only"]
    preset = sum(v == 2414 for seq in observed for _, v in seq[0]["before"][0])
    opening = sum(v == 2414 for s in rows if s["stop"] == "opening_only" for _, v in s["before"][0])
    last = sum(len(seq[-1]["held_2414"]) for seq in observed)
    summary = dict(samples=len(runs), positions=len(rows), adjacent=sum(s["next_step"] is not None for s in rows),
                preset_2414=preset, last_visible_2414=last, opening_only_2414=opening,
                stops=dict(Counter(s["stop"] for s in rows)),
                grants_2414=sum(len(s["inserted"]) for s in rows if s.get("requested") == [2414]),
                failed_2414=sum(s.get("requested") == [2414] and not s["inserted"] for s in rows),
                removed_2414=sum(len(s.get("removed_2414", [])) for s in rows),
                external_2414=sum(v == 2414 for s in rows if s.get("replacement")
                                  for _, v in s["replacement"]["slots"]))
    require(preset + summary["grants_2414"] + summary["external_2414"] == last + summary["removed_2414"],
            "unbalanced 2414 quantities")
    return summary


def _audit():
    runs = [_run(*trial) for source in (_garuna(links.report()), _sequences(), _independent())
            for trial in source]
    cases = {r["case"]: r["contacts"] for r in runs}
    refs = [(s["source"], tuple(s["position"])) for r in runs for s in r["contacts"]]
    require(len(cases) == len(runs) and len(set(refs)) == len(refs), "duplicate trial or address")
    targets = [r for r in history.windows.report()["entries"] if r["number"] in origin.PATHS or
               r["number"] in (25, 26)]
    for row in targets:
        require(f"opening:{row['index']}" in cases, "missing independent opening")
    return dict(samples=runs, openings=[_compare(e, runs) for e in targets],
                exchanges=[_exchange(cases, 25, "credit:2", "single:giiru/event/garunaev4#3", 7, 2499, 2502),
                           _exchange(cases, 26, "credit:4", "single:giiru/event/garunaev1#3", 9, 2500, 2501)],
                branches=[_branches(n, cases) for n in (23, 24)])


@cache
def _public():
    evidence = _audit()
    require(digest(evidence) == ROWS_SHA256, "different contact provenance")
    return serialize(dict(schema="stoneage.quest.request-material-contacts.r1", sources=SOURCES,
                          sha256=ROWS_SHA256, **evidence, summary=_summary(evidence["samples"]),
                          material_sha256=links.ROWS_SHA256, history_sha256=history.ROWS_SHA256,
                          limits=dict(merged_trials=False, new_replies=False, confirmed_travel=False,
                                      player_write=False)))


def report(*, case=None, opening=None):
    require(case is None or opening is None, "select one scope")
    doc = json.loads(_public())
    if case is None and opening is None:
        return doc
    if case is not None:
        wanted = [case]
        targets = []
    else:
        targets = [r for r in doc["openings"] if _same(opening, r["index"])]
        require(targets, "no matching opening")
        target, = targets
        wanted = [f"opening:{opening}", *(r["at"][0] for r in target["matching_outputs"]),
                  *(k for k, _ in target["other_inputs"])]
    exchanges = [r for r in doc["exchanges"] if _same(opening, r["opening"])]
    wanted.extend(r["credit"] for r in exchanges)
    rows = [r for r in doc["samples"] if r["case"] in wanted]
    require(rows, "unknown contact case")
    data = dict(samples=rows, openings=targets, branches=[], exchanges=exchanges)
    doc.update(**data, scope_sha256=doc["sha256"], sha256=digest(data), summary=_summary(rows))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--case")
    mode.add_argument("--opening", type=int)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        doc = report(case=args.case, opening=args.opening)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(doc if args.details or "scope_sha256" in doc else
                    {k: doc[k] for k in ("summary", "openings", "branches", "exchanges")}))
