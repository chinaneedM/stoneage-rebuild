"""Index declared EndSetFlg operands and the observations attached to their exact owners.

A write attempted before an interrupted service is a prefix. A returned
image with the same bit active and ended is a conflict. Neither is counted
as a clean returned delta. This audit never applies changes to an actor.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_auxiliary_writers as auxiliary
from tools import stoneage_quest_request_finish_calls as calls
from tools import stoneage_quest_request_foreign_writers as foreign
from tools import stoneage_quest_request_opening_outcomes as openings
from tools import stoneage_quest_request_other_inputs as other
from tools import stoneage_quest_request_roster_inputs as roster
from tools import stoneage_quest_request_service_openings as services
from tools import stoneage_quest_request_unpaired as lone
from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _declarations(blocks, multi):
    numbers = {b["event_number"] for b in blocks if b["raw_type"] == "REQUEST" and b["event_number"] > 0}
    extra = {(p, i): flags for p, i, flags in multi}
    require(len(numbers) == 52 and len(extra) == len(multi) == 3 and _same(extra_values(extra),
            extra_values(lone.MULTI)), "different multi-flag sources")
    entries = {}
    for i, b in enumerate(blocks):
        key = b["script_path"], b["script_block_ordinal"]
        composite = "EndSetFlg" in b["has_noninteger_operation_arguments"]
        literal = b["end_set_flags"]
        require(composite == (key in extra) and not (composite and literal)
                and _same(b["source_operations"].get("EndSetFlg", 0), int(bool(literal or composite))),
                "missing or ambiguous flag operands")
        if not (literal or composite):
            continue
        flags = extra.pop(key) if composite else literal
        require(key not in entries and all(type(f) is int and f > 0 for f in flags)
                and len(flags) == (2 if composite else 1), "invalid flag list")
        n = b["event_number"]
        targets = [f for f in flags if f in numbers]
        require(len(targets) <= 1, "review multiple numbered targets")
        scope = "same_number" if n in targets else "foreign" if targets else "auxiliary"
        entries[key] = dict(position=i, script=key[0], ordinal=key[1], section=b[SECTION],
                            role=b["raw_type"], number=n, flags=flags, scope=scope,
                            operand_source="multi_setters" if composite else "end_set_flags")
    require(not extra and Counter(e["scope"] for e in entries.values()) ==
            dict(same_number=52, foreign=16, auxiliary=8), "changed writer denominator")
    return entries, numbers


def extra_values(rows):
    return [[p, i, values] for (p, i), values in sorted(rows.items())]


def _owner(entries, r, scope):
    e = entries.get((r["script"], r["ordinal"]))
    require(e is not None and type(r["ordinal"]) is int and r["section"] == e["section"]
            and e["scope"] == scope, "foreign writer or section")
    return e


def _same_number(entries, returned, stopped, teams, windows):
    by_position = defaultdict(list)
    for r in returned:
        if not r["end_added"]:
            continue
        e = _owner(entries, r, "same_number")
        require(_same(e["flags"], r["end_added"]) and _same(e["number"], r["number"])
                and set(e["flags"]).isdisjoint(r["post"][1]), "undeclared or conflicting returned flag")
        by_position[e["position"]].append({k: r[k] for k in ("source", "blob", "position", "trace")})
    indexed = defaultdict(list)
    for row in windows:
        indexed[row["script"], row["ordinal"]].append(row)
    service_positions = {}
    for r in stopped:
        e = _owner(entries, r, "same_number")
        prefix = [x[1] for x in r["prefix"]["calls"] if x[0] == "finish"]
        require(not r["post_observed"] and not r["service_return_observed"]
                and _same(prefix, [45] if r["index"] == 0 else [])
                and (not prefix or _same(prefix, e["flags"])) and e["position"] not in service_positions,
                "unverified prefix")
        service_positions[e["position"]] = dict(index=r["index"], prefix_flags=prefix, stop=r["stop"],
                                               source=r["source"], position=r["position"])
    rosters = defaultdict(list)
    for i, r in enumerate(teams):
        e = _owner(entries, r, "same_number")
        require(_same(r["number"], e["number"]), "wrong team number")
        rosters[e["position"]].append(i)
    for key, e in entries.items():
        if e["scope"] != "same_number":
            continue
        i = e["position"]
        require(sum(i in s for s in (by_position, service_positions, rosters)) <= 1, "mixed boundary")
        if i in rosters:
            require(not indexed[key] and len(rosters[i]) == 7, "team evidence in ordinary array")
            e.update(boundary="roster_controls", team_indices=rosters[i])
            continue
        w, = indexed[key]
        require(_same(w["number"], e["number"]) and w["section"] == e["section"], "wrong opening")
        e.update(opening_index=w["index"], opening_status=w["status"])
        if i in by_position:
            e.update(boundary="returned_delta", returned=by_position[i])
        elif i in service_positions:
            require(_same(service_positions[i]["index"], w["index"]) and w["status"] == "service_stop",
                    "wrong interrupted input")
            e.update(boundary="service_stop", interrupted=service_positions[i])
        else:
            require(w["status"] == "opening_only", "unreviewed writer")
            e.update(boundary="opening_only")


def _external(entries, outside, raw, more, aux):
    for r in outside:
        if r["kind"] != "writer":
            continue
        e = _owner(entries, r, "foreign")
        require("boundary" not in e and _same(e["flags"], [r["flag"]]), "different foreign target")
        at = r["position"]
        obs = raw["observations"]["writers"][at[-1]]
        require(_same(at[:2], ["observations", "writers"]) and digest(obs) == r["trace"]
                and _same(obs["post"], r["post"]), "wrong writer receipt")
        if r["refusal"]:
            require(not r["overlap"] and _same(r["before"], r["post"]) and obs["decline"] is True,
                    "refusal changed state")
            e["boundary"] = "declined"
        else:
            writes = [op[1] for _, actions in obs["changes"] for op in actions if op[0] == "finish"]
            require(obs["stop"] == "return" and _same(writes, e["flags"]) and _same(writes, r["overlap"])
                    and _same(sorted(set(r["post"][2]) - set(r["before"][2])), writes)
                    and r["flag"] in r["post"][1], "wrong conflicting return")
            e["boundary"] = "conflicting_return"
        e.update(evidence=dict(source=r["source"], position=at, trace=r["trace"]))
    for i, r in enumerate(more):
        e = _owner(entries, r, "foreign")
        require("boundary" not in e and _same([r["flag"]], e["flags"]), "duplicate external writer")
        e.update(boundary="foreign_opening", foreign_index=i)
    for i, r in enumerate(aux):
        e = _owner(entries, r, "auxiliary")
        require("boundary" not in e and _same(r["flags"], e["flags"]), "different auxiliary operands")
        e.update(boundary="auxiliary_return" if r["observed_returns"] else "auxiliary_unverified",
                 auxiliary_index=i, observed_returns=r["observed_returns"])
    require(all("boundary" in e for e in entries.values()), "missing writer owner")


def _index(entries, numbers):
    by_flag = defaultdict(list)
    for e in entries:
        for f in e["flags"]:
            by_flag[f].append(e["position"])
    flags = [dict(flag=f, numbered=f in numbers, positions=by_flag.get(f, []))
             for f in sorted(set(by_flag) | numbers)]
    absent = sorted(numbers - set(by_flag))
    require(absent == [173] and len(by_flag) == 61 and sum(map(len, by_flag.values())) == 79,
            "changed operand census")
    return flags, dict(writers=len(entries), operands=79, distinct_flags=len(by_flag),
                       numbered=len(numbers), without_declaration=absent,
                       numbered_operands=sum(len(v) for f, v in by_flag.items() if f in numbers),
                       multi_writer_flags=sum(len(v) > 1 for v in by_flag.values()),
                       boundaries=dict(Counter(e["boundary"] for e in entries)),
                       paired_return_positions=sum(len(e.get("returned", [])) for e in entries),
                       paired_flags=sorted({e["number"] for e in entries if e["boundary"] == "returned_delta"}))


@cache
def _public():
    raw = lone.load_report()
    entries, numbers = _declarations(frozen_catalogue()["source_event_blocks"], raw["sources"]["multi_setters"])
    docs = {tag: module.report() for tag, module in (
        ("calls", calls), ("stops", services), ("teams", roster), ("windows", openings),
        ("other", other), ("foreign", foreign), ("auxiliary", auxiliary))}
    _same_number(entries, *(docs[k]["entries"] for k in ("calls", "stops", "teams", "windows")))
    _external(entries, docs["other"]["entries"], raw, docs["foreign"]["entries"], docs["auxiliary"]["entries"])
    rows = list(entries.values())
    flags, summary = _index(rows, numbers)
    sources = dict(catalogue=CATALOGUE_BLOB, unpaired=lone.BLOB, **{k: d["sha256"] for k, d in docs.items()})
    return serialize(dict(schema="stoneage.quest.request-flag-writers.r1", sources=sources, flags=flags,
                          entries=rows, summary=summary, sha256=digest([flags, rows]),
                          limits=dict(all_callbacks=False, unobserved_return=False, complete_quests=False,
                                      same_flag_connects_histories=False, player_write=False)))


def report(*, flag=None):
    doc = json.loads(_public())
    if flag is None:
        return doc
    match = [r for r in doc["flags"] if _same(flag, r["flag"])]
    require(len(match) == 1, "not a declared flag or indexed request")
    owners = [e for e in doc["entries"] if e["position"] in match[0]["positions"]]
    return dict(**match[0], entries=owners, scope_sha256=doc["sha256"], limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flag", type=int)
    args = parser.parse_args()
    try:
        result = report(flag=args.flag)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.flag is not None else {k: result[k] for k in ("summary", "sha256")}))
