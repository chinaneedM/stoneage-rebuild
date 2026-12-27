"""Identify recorded pet-service stops by section, trial and incoming actor.

Only frozen numeric observations are compared. A matching scan or visible
inventory never supplies a missing return, transfer or continuation.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_carried_stops as carried
from tools import stoneage_quest_request_first_followup_boundaries as follow
from tools import stoneage_quest_request_message_debits as messages
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_service_scope as scope
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


FIELDS = ("slots", "active", "completed", "level", "field17")


def _diff(left, right):
    return [k for k, a, b in zip(FIELDS, left, right, strict=True) if not _same(a, b)]


def _accepts(rows, blocks):
    """Keep the position in the complete 63-trial table, including non-pet rows."""
    require(type(rows) is list and len(rows) == 63, "incomplete service receipts")
    for index, row in enumerate(rows):
        decisions.check_observation(row, position=index)
        if row["service"] != "GetPet":
            continue
        block = scope._owner(blocks, row, "ACCEPT")
        check = row["stop"] == decisions.TEAM
        require(check == bool(row["roster"]) == ("DelPet" in block["other_operations"])
                and row["stop"] in (decisions.PET, decisions.TEAM) and row["debit"] == "not_entered"
                and not any(row["scans"][-1][5:]), "unverified guard or transfer")
        yield dict(index=index, number=block["number"], script=row["script"], ordinal=row["ordinal"],
                   group=row["group"], section=row["section"], before=row["before"], stop=row["stop"],
                   roster=row["roster"], declared=block["other_operations"], scan=digest(row["scans"]),
                   reads=row["reads_sha256"], replies=[s[0] for s in row["scans"][1:] if s[0] != 8])


def _messages(blocks):
    doc = messages.load_report()
    catalogue = messages._catalogue()
    inputs = messages._cases(catalogue, doc["conditions"])
    for index, ((key, group, tag, state), row) in enumerate(zip(inputs, doc["openings"], strict=True)):
        if row["stop"] != messages.STOP:
            continue
        source = catalogue[key]
        p, i = scope._key(source)
        block = blocks[p, i]
        require(block["kind"] == "MESSAGE" and source[scope.SECTION] == block["section"]
                and messages._verify_opening(source, key, group, tag, state, row) == "service",
                "wrong initial message call")
        yield dict(index=index, script=p, ordinal=i, group=group, section=block["section"],
                   before=_post(state), scan=digest(row), stop=row["stop"])


def _collisions(records, *columns):
    grouped = defaultdict(list)
    for r in records:
        grouped[serialize([r[k] for k in columns])].append(r["index"])
    return dict(unique=len(grouped), shared=[v for v in grouped.values() if len(v) > 1])


def _owner(calls, path, selection):
    candidates = [r for r in calls if r["script"] == path and _same([r["ordinal"], r["group"]], selection)]
    require(len(candidates) == 1, "unknown or duplicate service owner")
    return candidates[0]


def _other_contacts(calls):
    doc = carried._verify(_load(carried.NAME, carried.BLOB))
    for key, number, _, _, _, script in carried._inputs():
        trial = doc["trials"][key]
        stop = trial["boundary"]
        if stop["stop"] != decisions.PET:
            continue
        ref = _owner(calls, script, stop["selected"][-1])
        require(number == ref["number"] and stop["declined"] and not stop["calls"]
                and _same(stop["before"], trial["contacts"][-1]["post"])
                and _same(ref["replies"], stop["replies"]), "mismatched carried boundary")
        yield dict(case=key, index=ref["index"], before=stop["before"],
                   different=_diff(stop["before"], ref["before"]))


def _six(calls, rows):
    early = follow.branch.load_report()["observations"]["6"]
    observations = follow.report()
    after_one = observations["observations"]
    earlier = []
    for count, offer in sorted(early["offers"].items()):
        ref = _owner(calls, follow.PATHS[61], offer["section"])
        require(ref["number"] == 6 and offer["header"] == decisions.OFFER
                and offer["declined_header"] is None, "wrong six refusal")
        earlier.append(dict(count=int(count), index=ref["index"], before=offer["post"],
                            different=_diff(offer["post"], ref["before"])))
    require(early["route"][-1]["post"] == early["held"]["post"] == earlier[1]["before"]
            and after_one["6"]["post"] == [[[5, 2427]], [6], [1], 1, 20]
            and after_one["grant"]["post"] == after_one["direct"]["post"] ==
            after_one["repeat"]["post"] == after_one["revisit"]["post"] == follow.FULL,
            "changed preceding contacts")
    # The carried scan omits the intermediate return map. Compare only shared
    # columns, never identify the caller by this projection.
    same_columns = []
    for ref in calls:
        reduced = [[s[0], s[1], *s[3:]] for s in rows[ref["index"]]["scans"]]
        if _same(reduced, observations["offer"]):
            same_columns.append(ref["index"])
    direct = _owner(calls, follow.PATHS[61], after_one["direct"]["section"])
    require(direct["index"] in same_columns, "different carried confirmation")
    retries = []
    for fault, (attempt, retry) in sorted(observations["failures"].items()):
        require(_same(retry["post"], follow.FULL)
                and _same(attempt["inserted"] + retry["inserted"], [6, 7])
                and not attempt["cleared"] and not retry["cleared"], "unverified inventory recovery")
        retries.append(dict(fault=fault, first=attempt["inserted"], retry=retry["inserted"],
                            partial=attempt["post"]))
    return dict(offers=earlier, accepted=after_one["6"]["post"], carried=after_one["direct"]["post"],
                index=direct["index"], different=_diff(follow.FULL, direct["before"]),
                matching_scan_columns=same_columns, retries=retries)


@cache
def _public():
    blocks = scope._scope(frozen_catalogue())
    _, rows = decisions.collect()
    accepts = list(_accepts(rows, blocks))
    calls = [r for r in accepts if r["stop"] == decisions.PET]
    guards = [r for r in accepts if r["stop"] == decisions.TEAM]
    notices = list(_messages(blocks))
    declared = {k for k, r in blocks.items() if "GetPet" in r["declared"]}
    covered = {(r["script"], r["ordinal"]) for r in accepts + notices}
    require(covered == declared and len(covered) == 25 and len(guards) == 5
            and len(calls) == 17 and len(notices) == 4, "missing or duplicated pet section")
    collisions = dict(scans=_collisions(calls, "scan"), raw_trials=_collisions(calls, "scan", "reads"),
                      with_input=_collisions(calls, "scan", "reads", "before"),
                      owners=_collisions(calls, "script", "ordinal", "group", "section"))
    other = list(_other_contacts(calls))
    six = _six(calls, rows)
    summary = dict(declared_sections=len(declared), accept_calls=len(calls), message_calls=len(notices),
                   guarded_sections=len({r["section"] for r in guards}), guarded_groups=len(guards),
                   **{k: v["unique"] for k, v in collisions.items()},
                   declared_operations=dict(Counter(op for r in calls for op in r["declared"])),
                   service_returns=0)
    evidence = dict(calls=calls, guards=guards, messages=notices, comparisons=other,
                    six=six, collisions=collisions)
    return serialize(dict(schema="stoneage.quest.request-pet-stops.r1", summary=summary, **evidence,
                          sources={m.NAME: m.BLOB for m in (decisions, messages, carried, follow.branch)},
                          catalogue=scope.CATALOGUE_BLOB, six_trace=follow.TRACE, retries=follow.RETRY,
                          evidence_sha256=digest(evidence),
                          limits=dict(contacts_joined=False, pet_added=False, service_return=False,
                                      native_rollback=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    doc = report()
    print(serialize(doc if parser.parse_args().details else doc["summary"]))
