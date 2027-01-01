"""Validate the independent REQUEST replies against their archived openings.

The source index stays immutable. An exact observation covers one controlled
input, not the route, an acquired item, or a production transaction.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

NAME = "STONEAGE-QUEST-ISSUE-REPLIES-20270101.json"
FILE_SHA = "b8a07777393836400dbd56e1ab712442a203eef74b1b5e46b5774a7f107a5a96"
ROOT = Path(__file__).resolve().parents[1] / "research/recovered"


def _require(value, message):
    if not value:
        raise ValueError(message)


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _digest(value):
    return sha256(_encode(value).encode()).hexdigest()


def _check_branch(ref, row, positive):
    selected, headers, replies, changes, cleared, requested, inserted, post, reads = row
    before = ref["before"]
    opening = ref["opening"]
    _require(re.fullmatch("[0-9a-f]{64}", reads) and len(selected) == len(replies) + 1
             and len(headers) == len(replies) and selected[0] == opening[0]
             and headers and [0, *headers[0]] == opening[2], "opening or reply scope")
    choice = headers.index([12, 234])
    _require(headers.count([12, 234]) == 1 and replies[choice] == (4 if positive else 8)
             and all(r == h[0] for i, (r, h) in enumerate(zip(replies, headers)) if i != choice),
             "choice not offered")
    expected_prefix = ([[32, 234]] if opening[2][1] == 32 else []) + [[12, 234]]
    expected_tail = ([[32, 238], [1, 238]] if len(headers) == choice+3 else [[1, 231]]) if positive else []
    _require(headers == expected_prefix + expected_tail and all(s is None for i, s in enumerate(selected)
             if i and not (positive and i == choice+1)), "unexpected page or selection")
    if not positive:
        _require(_encode(post) == _encode(before) and not any((changes, cleared, requested, inserted)),
                 "refusal changed actor")
        return "declined"
    _require(selected[choice+1] == selected[0], "changed selection on confirmation")
    slots, now, end, level, field = before
    bag = dict(slots)
    for i in cleared:
        _require(type(i) is int and i in bag, "invalid removal")
        del bag[i]
    for i, item in zip(inserted, requested, strict=True):
        _require(type(i) is type(item) is int and i == next((s for s in range(5, 20) if s not in bag), None),
                 "invalid insertion")
        bag[i] = item
    number = ref["number"]
    taken = number > 0 or bool(inserted)
    calls = [["remove"] for _ in cleared]
    for _ in inserted:
        calls.extend([["create"], ["insert"]])
    if taken:
        calls.append(["take", number])
    expected = [sorted(bag.items()), sorted(now + ([number] if number > 0 else [])), end, level, field]
    _require(_encode(changes) == _encode([[choice+1, calls]] if calls else [])
             and _encode(post) == _encode(expected), "unverified effect or actor")
    return "positive_take" if number > 0 else "anonymous_grant" if inserted else "no_grant"


def _check_rows(records, targets):
    rows = []
    _require([r[0] for r in records] == sorted(targets), "missing, repeated or reordered input")
    for pos, identity, yes, no in records:
        ref = targets[pos]
        _require(type(pos) is int and identity == _digest(ref), "changed input or section")
        status = _check_branch(ref, yes, True)
        _check_branch(ref, no, False)
        rows.append(dict(index=pos, **ref, status=status, confirm=yes, decline=no))
    return rows


def _link(rows, entries):
    pending = {(r["script"], r["ordinal"], r["group"]): r for r in rows}
    _require(len(pending) == len(rows) == 21, "duplicate observed group")
    states = Counter()
    bound = []
    sections = Counter()
    for i, owner in enumerate(entries):
        if owner["role"] != "REQUEST":
            continue
        key = owner["script"], owner["ordinal"]
        needed = []
        for group in owner["groups"]:
            states[group["status"]] += 1
            if group["status"] == "different_input_only":
                needed.append(group["group"])
        if owner["joint"]:
            _require(len(owner["joint"]) == 1 and len(owner["groups"]) == 2
                     and owner["joint"][0]["status"] == "joint_opening_only", "changed joint")
            needed.append(0)
        if needed:
            sections[owner["next"]] += 1
        for group in needed:
            _require((*key, group) in pending, "source group absent")
            row = pending.pop((*key, group))
            _require(row["section"] == owner["section"] and row["closed"] is owner["closed"]
                     and row["number"] == owner["number"], "foreign REQUEST section")
            bound.append(dict(**row, lifecycle_index=i, earlier_frontier=owner["next"]))
    _require(not pending and states == dict(same_input_take=52, different_input_only=10,
             returned_issue=21, returned_no_issue=9)
             and sections == dict(exact_request_reply=16, source_exception=1), "changed REQUEST scope")
    return sorted(bound, key=lambda r: r["index"])


def _summary(rows):
    single = Counter(r["status"] for r in rows if r["group"])
    joint = Counter(r["status"] for r in rows if not r["group"])
    return dict(new_inputs=len(rows), sections=len({(r["script"], r["ordinal"]) for r in rows}),
                new_single=dict(single), new_joint=dict(joint),
                single_positive_same_input=52+single["positive_take"], single_positive_total=62,
                single_anonymous_reply=30, joint_reply=sum(joint.values()),
                refusals=len(rows), unclosed=[r["index"] for r in rows if not r["closed"]],
                cleared_slots=sum(len(r["confirm"][4]) for r in rows),
                inserted_slots=sum(len(r["confirm"][6]) for r in rows))


def _revisit(record, source, original):
    _require(record["schema"] == "stoneage.quest.poru-revisit.r1" and record["source"] == source
             and record["repeat"] == 2 and record["sha256"] == _digest(record["entries"])
             and all(v is False for v in record["limits"].values()), "revisit receipt")
    results = []
    for observed, mode in zip(record["entries"], ("normal", "factory", "insert"), strict=True):
        target = original["independent"]
        delivery = target if mode == "normal" else original["controls"][mode]
        first = original["repeat"] if mode == "normal" else original["controls"]["refill"]
        contacts = [original["preloaded"], delivery, first, original["repeat"]]
        expected = dict(mode=mode, contacts=[_digest(c) for c in contacts],
                        selections=[c["selected"][0] for c in contacts],
                        grants=[c["inserted"] for c in contacts], cleared=[c["cleared"] for c in contacts],
                        states=[_digest(c["post"]) for c in contacts])
        _require(_encode(observed) == _encode(expected), "different contact sequence")
        _require(first["post"] == original["repeat"]["post"] == target["post"]
                 and not original["repeat"]["changes"] and delivery["cleared"] == [5, 6]
                 and sum((c["inserted"] for c in contacts), []) == [5], "different final inventory")
        results.append(dict(mode=mode, delivery_slots=delivery["inserted"],
                            first_visit_slots=first["inserted"], second_visit_slots=original["repeat"]["inserted"],
                            final_state=original["repeat"]["post"]))
    return results


def _handoffs(rows, windows):
    """A matching actor alone does not prove travel or a service return."""
    fields = ("slots", "now", "end", "level", "field17", "field30")
    pairs = []
    for r in rows:
        if r["number"] <= 0:
            continue
        after = [*r["confirm"][7], r["field30"]]
        for w in windows:
            if w["number"] != r["number"]:
                continue
            before = [*w["before"], w["field30"]]
            differs = [name for name, a, b in zip(fields, after, before, strict=True) if _encode(a) != _encode(b)]
            pairs.append(dict(request=r["index"], accept=w["index"], number=w["number"],
                              section=w["section"], group=w["group"], differs=differs))
    return pairs


def report(frontier):
    from tools import stoneage_quest_station_issue_replies as observed
    from tools import stoneage_quest_request_poru as poru
    from tools import stoneage_quest_request_opening_outcomes as outcomes

    _require(_digest([frontier[k] for k in ("entries", "source_only", "runtime")]) == frontier["sha256"],
             "changed lifecycle index")
    raw = (ROOT / NAME).read_bytes()
    _require(sha256(raw).hexdigest() == FILE_SHA, "foreign reply archive")
    doc = json.loads(raw)
    _require(doc["schema"] == "stoneage.quest.issue-replies.r1" and doc["rows"] == len(doc["records"]) == 21
             and all(doc[k] is False for k in ("native_services", "gameplay", "player_write")), "invalid scope")
    _require(doc["conditions"] == frontier["sources"]["request_conditions"] == observed.coverage.BLOB
             and _digest(doc["records"]) == doc["sha256"] and doc["repeat"] == 2, "reply provenance")
    refs = {pos: {k: v for k, v in ref.items() if k != "state"}
            for pos, ref in observed.targets().items()}
    rows = _link(_check_rows(doc["records"], refs), frontier["entries"])
    revisit = _revisit(doc["poru"], poru.BLOB, poru.load_report()["observations"]["65"])
    openings = outcomes.report()
    pairs = _handoffs(rows, openings["entries"])
    summary = _summary(rows)
    summary.update(same_number_pairs=len(pairs), identical_inputs=sum(not p["differs"] for p in pairs),
                   identical_bags=sum("slots" not in p["differs"] for p in pairs))
    return dict(schema="stoneage.quest.issue-evidence.r1", entries=rows, summary=summary,
                accept_comparisons=pairs,
                supplied_revisit=revisit,
                sha256=_digest([rows, revisit, pairs]), sources=dict(frontier=frontier["sha256"], archive=FILE_SHA,
                    accept_openings=openings["openings"], outcomes=openings["sha256"],
                    conditions=doc["conditions"], job=doc["job"]),
                limits=dict(natural_delivery=False, paid_success=False, live_inventory=False,
                            native_semantics=False, player_write=False, gameplay_enabled=False))
