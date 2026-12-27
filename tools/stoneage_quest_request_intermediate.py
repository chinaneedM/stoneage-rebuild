"""Read-only reconciliation of intermediate ACCEPT sections in the paired PC records.

An opening, an inserted slot and an uninterrupted request/return interval
are separate observations. The only inputs are verified repository receipts.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_accept_openings as openings
from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_debit_operands as debits
from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_first_followup_boundaries as followup
from tools import stoneage_quest_request_multiple_status as multi
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_request_grant_operands import check_requests
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _sections(owners):
    """Identify physical sections before counting groups or replies."""
    catalogue = {(b["script_path"], b["script_block_ordinal"]): b
                 for b in frozen_catalogue()["source_event_blocks"]}
    table = openings._targets(openings.index.collect()[1])
    terms = debits.by_section()
    scope = {}
    for owner in owners["entries"]:
        n = owner["number"]
        for accept in owner["accepts"]:
            if n in accept["flags"]:
                continue
            key = tuple(accept["key"])
            block, target, debit = catalogue[key], table[key], terms.get(key)
            require(key not in scope and n == target["number"] == block["event_number"]
                    and accept["section"] == block[multi.SECTION] == target["section"]
                    and block["raw_type"] == "ACCEPT", "ambiguous intermediate section")
            if debit:
                require(debit["section"] == target["section"] and debit["number"] == n,
                        "unrelated debit row")
            operands = debit["terms"] if debit else []
            require([item for item, _ in operands] == accept["declared_removals"],
                    "different intermediate debit")
            scope[key] = dict(number=n, key=list(key), section=target["section"],
                              declared_groups=len(target["group_sizes"]), openings=[], witnesses=[],
                              debit=operands, issued=block["item_numeric_refs"].get("GetItem", []))
    doc = openings.collect()
    vectors = openings._vectors(table, doc["inputs"])
    for index, ((path, i, j, actor), row) in enumerate(zip(vectors, doc["openings"], strict=True)):
        if (path, i) not in scope:
            continue
        require(_same(row[:2], [[i, j], [0, 12, 235]]), "different opening or condition group")
        scope[path, i]["openings"].append(dict(index=index, group=j, before=_post(actor)))
    unseen = set()
    for (path, i), entry in scope.items():
        groups = sorted({r["group"] for r in entry["openings"]})
        require(groups and 1 <= groups[0] <= groups[-1] <= entry["declared_groups"], "missing opening")
        entry["groups"] = groups
        unseen.update((path, i, j) for j in range(1, entry["declared_groups"] + 1) if j not in groups)
    require(unseen == set(map(tuple, doc["masked"])) and len(unseen) == 23, "group coverage changed")
    return scope


def _samples(data, owners):
    # Only count rows strictly inside an already verified same-number window.
    for n, blob, case, paths, rows, first, last in multi._windows(data):
        owner, = (e for e in owners["entries"] if e["number"] == n)
        matched, = (w for w in owner["windows"] if w["name"] == case)
        require(matched["blob"] == blob and matched["interval"] == [first, last],
                "different request interval")
        for pos in range(first + 1, last):
            key = [paths[pos], rows[pos]["selected"][0][0]]
            if any(a["key"] == key and n not in a["flags"] for a in owner["accepts"]):
                yield paths[pos], blob, case, pos, "interval", rows[pos-1]["post"], rows[pos]

    six = data["branches"]["6"]["route"]
    yield branch.PATHS[62], branch.BLOB, "route", 1, "prefix", six[0]["post"], six[1]
    for n, label in ((6, "one"), (17, "replace")):
        _, site, actor, *_ = next(c for c in branch.controls(n) if c[0] == label)
        r = data["branches"][str(n)]["controls"][label]
        yield branch.PATHS[site], branch.BLOB, label, 0, "independent", _post(actor), r

    # A retry after a partial grant has a different inventory from the one-item control.
    follow = followup.report()
    for tag in ("next_factory", "next_insert"):
        partial, retry = follow["failures"][tag]
        require(partial["inserted"] == [6] and partial["post"][0] == [[5, 2427], [6, 2414]],
                "missing first item before retry")
        yield branch.PATHS[62], followup.RETRY, tag, 1, "prefix", partial["post"], retry

    cases = {k: (state, order) for k, state, order, *_ in split.cases()}
    for tag, pos, origin in (
        ("initial", 5, "prefix"), ("later", 0, "independent"), ("later", 1, "independent"),
        ("exchange27", 1, "prefix"), ("exchange_both", 1, "prefix"),
        ("items1-2767", 0, "independent"), ("items1-2768", 0, "independent"),
        ("items2-2767", 0, "independent"), ("via_aux", 1, "independent"),
    ):
        actor, order = cases[tag]
        rows = data["split"][tag]
        before = rows[pos-1]["post"] if pos else _post(actor)
        yield split.PATHS[order[pos]], split.BLOB, tag, pos, origin, before, rows[pos]

    # The station matrix stores column values and a digest, not full rows.
    # Decode only those exact tuples, including the one explicit decline.
    for pos, (site, ordinal, ids, output, slot, fingerprint) in enumerate(data["stations"]["matrix"]):
        require((site, ordinal) == (pos // 3 + 1, pos % 3), "station identity changed")
        before = _post(Start(tuple(ids), (28,), level=31))
        if output is None:
            require((site, ordinal) == (21, 2) and slot is None, "unconfirmed station")
            row = stations._declined(ordinal, before)
        else:
            row = stations._accept(ordinal, tuple(ids), output)
            require(_same(row["inserted"], [slot]), "different station slot")
        require(digest(row) == fingerprint, "station digest mismatch")
        yield stations.PATHS[site], stations.BLOB, "matrix", pos, "independent", before, row


def _bag(slots):
    require(type(slots) is list and all(type(k) is int and 5 <= k <= 19
            and type(item) is int and item > 0 for k, item in slots)
            and len(dict(slots)) == len(slots), "invalid inventory positions")
    return dict(slots)


def _compare(entry, before, row):
    """Account for every physical slot, even when its number is immediately reused."""
    selected = row["selected"][0]
    i, group = selected
    require(row["stop"] == "return" and type(i) is type(group) is int
            and i == entry["key"][1] and group in entry["groups"], "not a returned intermediate")
    after = row["post"]
    n = entry["number"]
    require(len(before) == len(after) == 5 and _same(before[1:], after[1:])
            and all(type(v) is int for section in before[1:3] for v in section)
            and type(before[3]) is type(before[4]) is int
            and n in before[1] and n not in before[2], "interrupted task or different actor")
    bag = _bag(before[0])
    final = _bag(after[0])
    removed, added, requested = row["cleared"], row["inserted"], row["requested"]
    require(all(type(v) is int for v in removed + added + requested)
            and len(added) == len(requested), "unpaired slot or item")
    spent = []
    for k in removed:
        require(k in bag and bag[k] in [v for v, _ in entry["debit"]], "unaccounted debit")
        spent.append(bag.pop(k))
    for k, item in zip(added, requested, strict=True):
        require(k == next((i for i in range(5, 20) if i not in bag), None)
                and item in entry["issued"], "unaccounted insertion")
        bag[k] = item
    require(bag == final, "unexplained inventory change")
    if _same(row["replies"], [8]):
        require(_same(row["selected"], [selected, None]) and _same(row["headers"], [[12, 235]])
                and not (added or removed or row["changes"]) and _same(before, after), "changed decline")
        outcome = "declined"
    else:
        check_requests(entry["key"], entry["section"], requested)
        actions = [["remove"]] * len(spent) + [["create"], ["insert"]] * len(added)
        require(_same(row["selected"], [selected]*3) and _same(row["replies"], [4, 1])
                and _same(row["headers"], [[12, 235], [1, 430]])
                and _same(row["changes"], [[2, actions]] if actions else []),
                "response or physical actions changed")
        require(added or (not spent and _same(before, after)), "debit without observed output")
        outcome = "inserted" if added else "unchanged"
    return dict(group=group, before=before, post=after, cleared=removed, spent=spent,
                requested=requested, inserted=added, outcome=outcome, trace=digest(row))


def _boundaries(scope, owners, data):
    """Keep calls with no return and look-alike final states out of the sample pool."""
    stops = multi.decisions.report()["entries"]
    require(len(stops) == 63 and not any((r["script"], r["ordinal"]) in scope for r in stops),
            "unresolved service included as an intermediate return")
    by_number = {o["number"]: o for o in owners["entries"]}
    for n, caller, count in ((6, 6, 2), (21, 22, 1), (31, 31, 5)):
        records = by_number[n]["boundary"]["independent"]
        require(len(records) == count and all(r["caller"] == caller for r in records),
                "different independent service")
    initial = data["split"]["initial"]
    require(initial[-1]["stop"] == multi.decisions.RANDOM and "post" not in initial[-1]
            and initial[-2]["post"] == [[], [21], [20], 1, 20]
            and data["split"]["later"][0]["post"][2] == [20, 22], "unsupported continuation")

    # The complete post-image is identical even for a different kind of contact.
    seventeen = data["branches"]["17"]
    replacement, = scope[branch.PATHS[174], 0]["witnesses"]
    require(all(_same(row["post"], replacement["post"])
                for row in (seventeen["request"], seventeen["active"]))
            and seventeen["request"]["selected"][0] == [1, 1]
            and seventeen["active"]["selected"][0] == [2, 1], "different 17 control")
    held, = data["split"]["items1-2769"]
    same = [w for w in scope[split.PATHS[11], 1]["witnesses"] if _same(w["post"], held["post"])]
    require(held["selected"][0] == [2, 1] and not held["inserted"] and not held["changes"]
            and len(same) == 5 and sorted(len(w["cleared"]) for w in same) == [0, 1, 1, 1, 2],
            "different 46 control")
    return dict(service_receipts=len(stops), services_inside=0, independent_callers={"6": 6, "21": 22, "31": 31},
                held_46=dict(case="items1-2769", receipt=split.BLOB, same_post_as=[w["case"] for w in same]),
                same_post_17=["request", "active", "replace"])


def _summarize(entries):
    counts = Counter()
    for entry in entries:
        samples = entry["witnesses"]
        outcomes = {w["outcome"] for w in samples}
        require(len(outcomes) <= 1, "retain new mixed outcomes separately")
        entry["status"] = next(iter(outcomes), "opening_only")
        origins = {w["origin"] for w in samples}
        entry["extent"] = next((k for k in ("interval", "prefix", "independent") if k in origins),
                               "opening_only")
        counts.update(sections=1, declared_groups=entry["declared_groups"],
                      opened_groups=len(entry["groups"]), openings=len(entry["openings"]),
                      debit_sections=int(bool(entry["debit"])), samples=len(samples))
    require(counts == dict(sections=82, declared_groups=106, opened_groups=83, openings=129,
                           debit_sections=48, samples=94), "changed scope or repeated observation")
    outcomes = Counter(e["status"] for e in entries)
    extents = Counter(e["extent"] for e in entries)
    require(outcomes == dict(inserted=77, unchanged=2, declined=1, opening_only=2)
            and extents == dict(interval=9, prefix=4, independent=67, opening_only=2),
            "changed intermediate evidence")
    return dict(counts, outcomes=dict(outcomes), extents=dict(extents))


@cache
def _public():
    data = json.loads(multi._inputs())
    owners = multi._join(data)
    scope = _sections(owners)
    observed = set()
    for path, receipt, tag, step, origin, before, row in _samples(data, owners):
        key = path, row["selected"][0][0]
        identity = receipt, tag, step
        require(key in scope and identity not in observed, "non-intermediate or repeated observation")
        observed.add(identity)
        witness = _compare(scope[key], before, row)
        scope[key]["witnesses"].append(dict(receipt=receipt, case=tag, step=step, origin=origin, **witness))
    controls = _boundaries(scope, owners, data)
    entries = list(scope.values())
    summary = _summarize(entries)
    return serialize(dict(schema="stoneage.quest.request-intermediate.r1",
                          catalogue=owners["catalogue"], openings_blob=openings.BLOB,
                          debit_blob=debits.BLOB, service_blob=multi.decisions.BLOB,
                          summary=summary, controls=controls, entries=entries,
                          limits=dict(unobserved_returns=False, service_result=False,
                                      independent_inputs_joined=False, player_write=False,
                                      gameplay_enabled=False)))


def report():
    return json.loads(_public())


def _recorded_contacts():
    # The two orders of 10/11 contribute overlapping views of the same rows.
    # Keep the immediate successor on its own receipt, never across fixtures.
    contacts = {}
    for _, receipt, tag, paths, rows, *_ in multi._windows(json.loads(multi._inputs())):
        for i, (path, row) in enumerate(zip(paths, rows, strict=True)):
            key = receipt, tag, i
            step = dict(receipt=receipt, case=tag, step=i, key=[path, row["selected"][0][0]],
                        post=row["post"], next_key=None)
            if i+1 < len(rows):
                step["next_key"] = [paths[i+1], rows[i+1]["selected"][0][0]]
            require(_same(contacts.setdefault(key, step), step), "different views of one recorded contact")
    return list(contacts.values())


def compare():
    """Compare actor images independently of the observed history and section selection."""
    doc = report()
    contacts = _recorded_contacts()
    fields = ("slots", "active", "ended", "level", "field17")
    matched = Counter()
    differences, gaps = [], []
    for entry in doc["entries"]:
        for w in entry["witnesses"]:
            same_group = [o for o in entry["openings"] if o["group"] == w["group"]]
            if any(_same(w["before"], o["before"]) for o in same_group):
                matched[w["origin"]] += 1
            else:
                candidates = [dict(index=o["index"], differs=[
                    k for k, a, b in zip(fields, w["before"], o["before"], strict=True) if not _same(a, b)
                ]) for o in same_group]
                differences.append(dict(key=entry["key"], case=w["case"], step=w["step"],
                                        group=w["group"], receipt=w["receipt"], openings=candidates))
        if entry["status"] in ("opening_only", "declined"):
            for opening in entry["openings"]:
                prior = [r for r in contacts if _same(r["post"], opening["before"])]
                gaps.append(dict(key=entry["key"], opening=opening["index"], same_image=prior,
                                 followed_by_section=any(r["next_key"] == entry["key"] for r in prior)))
    require(sum(matched.values())+len(differences) == doc["summary"]["samples"],
            "missing intermediate comparison")
    return dict(schema="stoneage.quest.request-intermediate-comparison.r1",
                catalogue=doc["catalogue"], openings_blob=doc["openings_blob"], matched=dict(matched),
                differences=differences, recorded_contacts=len(contacts), gaps=gaps, limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--details", action="store_true")
    view.add_argument("--number", type=int, choices=multi.NUMBERS)
    view.add_argument("--gaps", action="store_true", help="sections without a confirmed response")
    view.add_argument("--compare", action="store_true", help="compare independent opening inputs and recorded successors")
    args = parser.parse_args()
    if args.compare:
        print(serialize(compare()))
        raise SystemExit
    doc = report()
    if args.number is not None:
        doc["entries"] = [r for r in doc["entries"] if r["number"] == args.number]
    elif args.gaps:
        doc["entries"] = [r for r in doc["entries"] if r["status"] in ("opening_only", "declined")]
    elif not args.details:
        del doc["entries"]
    if args.number is not None or args.gaps:
        doc["scope_summary"] = doc.pop("summary")
        doc["matched_sections"] = len(doc["entries"])
    print(serialize(doc))
