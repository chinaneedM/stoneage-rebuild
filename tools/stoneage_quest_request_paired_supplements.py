"""Locate the paired ACCEPT groups outside the 178 opening rows.

For a masked group the replies below belong to other selections. The
condition comparison covers only the recorded inputs. For the three team
groups a final-page control contributes no additional opening or post.
"""
import argparse
from collections import Counter
from functools import cache
from hashlib import sha256
import json

from tools import stoneage_quest_request_accept_openings as paired
from tools import stoneage_quest_request_roster_inputs as rosters
from tools import stoneage_quest_request_station_outcomes as outcomes
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _ref(module, position, raw):
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw))


def _owner(targets, path, i, j):
    target = targets[path, i]
    return dict(script=path, ordinal=i, group=j, section=target["section"], number=target["number"])


def _partition(targets, doc, vectors, teams):
    array = {(p, i, j) for p, i, j, _ in vectors}
    universe = {(p, i, j) for (p, i), r in targets.items() for j in range(1, len(r["group_sizes"])+1)}
    # collect() rebuilds sorted tuple keys. The pinned JSON uses arrays.
    # Only normalize the key container. Retain strict scalar types and order.
    masked = doc["masked"]
    require(type(masked) is list and all(type(k) in (tuple, list) for k in masked),
            "invalid masked keys")
    require(len(vectors) == len(doc["openings"]) == 178 and len(array) == 132 and len(teams) == 3
            and array.isdisjoint(teams) and digest(sorted(array | teams)) == doc["groups_sha256"]
            and digest([[p, i, j, _post(s)] for p, i, j, s in vectors]) == doc["vector_sha256"]
            and len(universe) == 158 and (array | teams) <= universe
            and _same([list(k) for k in masked], [list(k) for k in sorted(universe - array - teams)])
            and universe - array - teams == {(p, 2, 2) for p in stations.PATHS[1:24]},
            "changed opening partition or input")


def _matches(site, targets, before, selected):
    """Compare the three original conditions in order, including the reversed pair at site 5."""
    actor = Start(tuple(n for _, n in before[0]), tuple(before[1]), tuple(before[2]), *before[3:])
    require(_same(_post(actor), before), "changed station slots")
    hits = []
    for i, (_, _, expression, *_) in enumerate(stations._rules(site)):
        target = targets[stations.PATHS[site], i]
        require(target["number"] == 28 and sha256(expression.encode("ascii")).hexdigest() == target["condition"],
                "wrong condition owner")
        hits.extend([i, j] for j, terms in enumerate(_terms(expression), 1)
                    if all(paired.qa._truth(terms, actor, 0)))
    require(hits and _same(selected, hits[0]) and selected != [2, 2], "wrong recorded selection")
    return [j for i, j in hits if i == 2]


def _reply(witness, site, before, selected, original, records, opening):
    tag, pos = witness["source"], witness["position"]
    owner, actor, row = records[tag, pos]
    raw = original["observations"][tag][pos]
    status = outcomes._returned(site, before, row)
    require(owner == site and _same(actor, before) and _same(row["selected"][0], selected)
            and witness["trace"] == digest(row) and witness["status"] == status
            and all(_same(row[k], witness[k]) for k in ("post", "replies", "requested", "inserted"))
            and (raw[-1] == digest(row) if tag == "matrix" else _same(raw, row)),
            "different station reply or source address")
    return dict(**_ref(stations, ["observations", tag, pos], raw), trial_trace=digest(row),
                opening_index=opening, before=before, selected=selected, status=status,
                replies=row["replies"], requested=row["requested"], inserted=row["inserted"], post=row["post"])


def _masked(targets, doc, vectors, station, original):
    records = {(tag, pos): (site, actor, raw) for tag, pos, site, actor, raw in outcomes._station_rows(original)}
    by_site = {}
    for k, (path, i, j) in enumerate(doc["masked"]):
        site = stations.PATHS.index(path)
        by_site[site] = dict(**_owner(targets, path, i, j), **_ref(paired, ["masked", k], doc["masked"][k]),
                             site=site, result="masked", openings=[], comparisons=[])
    seen = set()
    for row in station["entries"] + station["different_inputs"]:
        site = row["site"]
        if site not in by_site:
            continue
        entry = by_site[site]
        before, index = row["before"], row.get("index")
        require(row["script"] == entry["script"], "wrong station site")
        if index is not None:
            path, i, j, actor = vectors[index]
            raw = doc["openings"][index]
            require(path == row["script"] and _same(_post(actor), before)
                    and _same(row["section"], targets[path, i]["section"])
                    and _same([row["ordinal"], row["group"]], [i, j])
                    and _same(raw, [[i, 1], [0, 12, 235], list(range(i+1))*2, ([-1]*i+[1])*2]),
                    "changed station opening or input")
            selected, witnesses = raw[0], row["witnesses"]
        else:
            selected, witnesses = row["selected"], [row]
        matched = _matches(site, targets, before, selected)
        if 2 not in matched:
            continue
        details = dict(matched=matched, selected_section=targets[entry["script"], selected[0]]["section"])
        if index is not None:
            entry["openings"].append(dict(**_ref(paired, ["openings", index], raw), **details,
                                          index=index, before=before, selected=selected))
        for witness in witnesses:
            reply = _reply(witness, site, before, selected, original, records, index)
            key = tuple(reply["position"])
            require(key not in seen, "duplicate station address")
            seen.add(key)
            entry["comparisons"].append(dict(**reply, **details))
    for entry in by_site.values():
        require([r["matched"] for r in entry["openings"]] == [[1, 2], [2]]
                and [r["opening_index"] for r in entry["comparisons"] if r["position"][1] == "matrix"]
                == [r["index"] for r in entry["openings"]], "missing masked comparison")
    return list(by_site.values())


def _bind(module, archive, witness):
    raw = archive[module.NAME]
    for key in witness["position"]:
        raw = raw[key]
    require(digest(raw) == witness["trace"], "changed team address or trace")
    return _ref(module, witness["position"], raw), raw


def _team(targets, key, rows, archive):
    owner = _owner(targets, *key)
    n = owner["number"]
    base, = [r for r in rows if "decision" in r]
    decision, trial = _bind(rosters.decisions, archive, base["decision"])
    scans = trial[0]
    selected = list(key[1:])
    require(_same([scan[0] for scan in scans], [None, 8, 4, 1])
            and _same(scans[0][3], base["header"]) and scans[-1][4] == base["decision"]["stop"]
            == rosters.decisions.TEAM, "different team decision")
    declines = {tuple(address): list(map(list, units)) for number, chosen, units, _, address in rosters._declines()
                if number == n and _same(selected, chosen)}
    orders = []
    for row in rows:
        require(all(_same(row[k], v) for k, v in owner.items()) and _same(row["before"], base["before"])
                and _same(row["header"], base["header"]), "wrong team input or section")
        units = row["roster"]
        current = dict(roster=units, result="service_stop" if "carried" in row else "declined",
                       coverage=row["coverage"])
        if "decline" in row:
            module = paired.region if n == 35 else paired.roster
            ref, raw = _bind(module, archive, row["decline"])
            require(_same(declines.pop(tuple(ref["position"]), None), units)
                    and _same(raw["selected" if n == 35 else "section"], selected)
                    and _same(raw["post"], row["before"]) and _same(raw["header"], row["header"])
                    and (raw["declined"] is True if n == 35 else raw["declined_header"] is None),
                    "different team refusal")
            current["decline"] = dict(**ref, result="declined", post=raw["post"])
        if "carried" in row:
            witness = row["carried"]
            ref, raw = _bind(rosters.carried, archive, witness)
            control = witness["final_control"]
            compare, final = _bind(rosters.checks, archive, control)
            same = _same(units, base["roster"])
            require(_same(raw["scans"], scans[:-1]) and _same(raw["units"], units)
                    and _same(raw["request"]["post"], row["before"]) and _same(raw["final"], final)
                    and _same([final[0][-1], final[1]["ExChangeManEventCheck"][-1]], selected)
                    and final[2] == witness["stop"] == rosters.checks.TRANSFER
                    and _same(control["initial_roster"], base["roster"])
                    and _same(control["decision_position"], decision["position"])
                    and control["same_initial_roster"] is same, "wrong team, final scan or baseline")
            current["carried"] = dict(**ref, stop=final[2], result="service_stop")
            current["final_control"] = dict(**compare, same_initial_roster=same)
        orders.append(current)
    require(not declines and len(orders) == len({serialize(r["roster"]) for r in orders}) == 7,
            "missing refusal or duplicate team input")
    return dict(**owner, **decision, before=base["before"], roster=base["roster"], header=base["header"],
                result="service_stop", stop=scans[-1][4], inputs=orders)


def _summary(entries):
    masked = [r for r in entries if r["result"] == "masked"]
    comparisons = [w for r in masked for w in r["comparisons"]]
    orders = [o for r in entries for o in r.get("inputs", [])]
    controls = [o["final_control"] for o in orders if "carried" in o]
    return dict(groups=len(entries), results=dict(Counter(r["result"] for r in entries)),
                masking_openings=sum(len(r["openings"]) for r in masked), station_addresses=len(comparisons),
                station_inputs=len({(r["site"], serialize(w["before"])) for r in masked for w in r["comparisons"]}),
                extra_inputs=sum(w["opening_index"] is None for w in comparisons),
                other_selection_outcomes=dict(Counter(w["status"] for w in comparisons)),
                ordered_inputs=len(orders), independent_declines=sum("decline" in o for o in orders),
                carried_stops=len(controls), different_initial_rosters=sum(not c["same_initial_roster"] for c in controls))


@cache
def _public():
    doc = paired.collect()
    targets = paired._targets(paired.index.collect()[1])
    vectors = list(paired._vectors(targets, doc["inputs"]))
    teams = set(paired._roster_cases(targets))
    _partition(targets, doc, vectors, teams)
    station, roster = outcomes.report(), rosters.report()
    entries = _masked(targets, doc, vectors, station, stations.load_report())
    modules = (paired.roster, paired.region, rosters.decisions, rosters.carried, rosters.checks)
    archive = {m.NAME: _load(m.NAME, m.BLOB) for m in modules}
    for key in sorted(teams):
        rows = [r for r in roster["entries"] if (r["script"], r["ordinal"], r["group"]) == key]
        entries.append(_team(targets, key, rows, archive))
    require(digest([station["entries"], station["different_inputs"]]) == outcomes.ROWS_SHA256
            and len(roster["entries"]) == 21, "different comparison scope")
    return serialize(dict(schema="stoneage.quest.request-paired-supplements.r1", entries=entries,
                          summary=_summary(entries), sha256=digest(entries),
                          sources={m.NAME: m.BLOB for m in (paired, paired.index, stations, *modules)},
                          limits=dict(impossible_for_all_inputs=False, replies_transferred=False,
                                      added_opening_array_rows=False, final_controls_counted_as_offers=False,
                                      service_return=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else
                    {k: data[k] for k in ("schema", "summary", "sha256")}))
