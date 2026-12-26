"""Exact section and condition-group union of offline PC ACCEPT evidence.

The prior 51 are an overlapping consistency check, never another partition.
One physical window need not mean transfer, safe replay or natural reachability.
"""
import argparse
from collections import Counter

from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_accept_openings as paired
from tools import stoneage_quest_request_minus_exceptions as exceptions
from tools import stoneage_quest_request_minus_openings as ordinary
from tools import stoneage_quest_request_minus_roster as roster
from tools import stoneage_quest_request_other_accept as other
from tools import stoneage_quest_request_prior_exchange as prior
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTIONS_SHA256 = "549d2c17d406056d2938bfbeeb551d81a066cd5b6045db92579b462a8b684f8b"


def _key(row):
    return row["script"], row["ordinal"]


def _evidence(table):
    matched = paired.collect()
    masked = {tuple(k) for k in matched["masked"]}
    hits = set()
    for k, r in paired._targets(table).items():
        for j in range(1, len(r["group_sizes"])+1):
            if (*k, j) in masked:
                yield k, r["section"], "paired", j, "masked"
            else:
                hits.add((*k, j))
                yield k, r["section"], "paired", j, "selected"
    require(digest(sorted(hits)) == matched["groups_sha256"], "different paired observations")

    alternate = other.collect()
    columns = other._targets(table)
    for (p, i, j, tag), result in zip(alternate["cases"], alternate["observations"], strict=True):
        if tag == "full":
            require(result["declined"] and result["selected"] == [i, j], "other number not opened")
            yield (p, i), columns[p]["section"], "other_number", j, "selected"

    for r in ordinary.report()["entries"]:
        if r["case"] == "standard":
            yield _key(r), r["section"], "ordinary", r["group"], r["status"]
    for r in roster.load_report()["entries"]:
        yield _key(r), r["section"], "roster", r["group"], r["status"]
    for r in exceptions.report()["entries"]:
        yield _key(r), r["section"], "exceptions", None, r["status"]


def _union(table, evidence, previous):
    refs = {_key(r): r for r in table}
    prior_rows = {_key(r): r for r in previous}
    require(len(table) == len(refs) == 494 and len(previous) == len(prior_rows) == 51, "section duplication")
    seen = {}
    allowed = dict(paired={"selected", "masked"}, other_number={"selected"},
                   ordinary={"selected", "redirected"}, roster={"selected", "service_stop"})
    holds = dict(time="time_stop", dr="prior_dr", malformed="malformed")
    for k, section, source, j, status in evidence:
        require(k in refs and refs[k]["section"] == section and (k, j) not in seen,
                "unknown, moved or duplicated observation")
        r = refs[k]
        if r["syntax"] == "parsed":
            require(type(j) is int and 1 <= j <= len(r["group_sizes"])
                    and source in allowed and status in allowed[source]
                    and r["group"] == ("minus_one" if source in ("ordinary", "roster") else source),
                    "condition group identity")
        else:
            require(j is None and source == "exceptions" and r["group"] == "minus_one"
                    and status == holds[r["syntax"]] and not r["group_sizes"], "unresolved condition promoted")
        seen[k, j] = (source, status)
    rows = []
    for k, r in sorted(refs.items()):
        numbers = list(range(1, len(r["group_sizes"])+1))
        required = [(k, j) for j in (numbers or [None])]
        require(all(key in seen for key in required) and len({seen[key][0] for key in required}) == 1,
                "missing group or mixed evidence")
        source = seen[required[0]][0]
        groups = [seen[k, j][1] for j in numbers]
        selected = [j for j, status in enumerate(groups, 1) if status == "selected"]
        hold = seen[k, None][1] if not numbers else None
        if k in prior_rows:
            old = prior_rows[k]
            require(old["section"] == r["section"] and old["condition"] == r["condition"] and old["opened"]
                    and old["syntax"] == r["syntax"] and r["group"] == "minus_one"
                    and old["opened_groups"] == selected
                    and old["missing_groups"] == [j for j in numbers if j not in selected]
                    and (bool(selected) or hold == "prior_dr"), "prior observations differ")
        require(hold != "prior_dr" or k in prior_rows, "missing DR record")
        rows.append(dict(script=k[0], ordinal=k[1], number=r["number"], section=r["section"],
                         source=source, groups=groups, hold=hold, prior=k in prior_rows,
                         opening=bool(selected) or hold == "prior_dr"))
    require(set(prior_rows) <= set(refs), "unmatched prior section")
    return rows


def _summary(rows):
    groups = Counter(x for r in rows for x in r["groups"])
    holds = Counter(r["hold"] for r in rows if r["hold"])
    full = sum(bool(r["groups"]) and set(r["groups"]) == {"selected"} for r in rows)
    partly = sum("selected" in r["groups"] for r in rows) - full
    return dict(sections=len(rows), scripts=len({r["script"] for r in rows}),
                by_source=dict(Counter(r["source"] for r in rows)), groups=sum(groups.values()),
                outcomes=dict(groups), unresolved=dict(holds), parsed_full=full, parsed_partial=partly,
                parsed_none=sum(bool(r["groups"]) and not r["opening"] for r in rows),
                any_opening=sum(r["opening"] for r in rows), prior_overlap=sum(r["prior"] for r in rows))


def report():
    _, table = index.collect()
    rows = _union(table, _evidence(table), prior.report()["entries"])
    summary = _summary(rows)
    require(summary["groups"] == 654 and summary["any_opening"] == 481 and
            summary["outcomes"] == dict(selected=613, masked=23, redirected=16, service_stop=2)
            and digest(rows) == SECTIONS_SHA256, "changed ACCEPT coverage")
    return dict(schema="stoneage.quest.request-accept-coverage.r1", carrier=CARRIER,
                inputs=[x.BLOB for x in (index, paired, other, ordinary, roster, exceptions)],
                sections_sha256=digest(rows), summary=summary, entries=rows,
                limits=dict(all_opened=False, all_groups=False, full_route=False, confirmed_all=False,
                            complete_grants=False, player_write=False, runtime_enabled=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else result["summary"]))
