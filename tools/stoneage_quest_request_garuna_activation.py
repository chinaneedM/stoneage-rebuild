"""Where did the active 25/26 bit come from in the pinned numeric receipts?

Only recorded pre/post pairs from the same address can witness activation.
An equal post elsewhere never supplies a missing reply. The CLI emits counts
and fingerprints only. No saves, private files, clock or execution probes.
"""
from collections import Counter
import json

from tools import stoneage_quest_request_joint_openings as joint
from tools import stoneage_quest_request_material_history as history
from tools import stoneage_quest_request_post_matches as posts
from tools.stoneage_quest_exchange_audit import REC, ROOT, frozen_catalogue, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


MANIFEST = "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
NUMBERS = (25, 26)
FIELDS = ("slots", "now", "end", "level", "field17", "field30")
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _targets():
    c = joint.conditions
    doc, refs = c.load_report(), c.request_index()["requests"]
    groups = c._resolve(refs, doc["supplements"])
    first = joint._inputs(refs, groups, doc).values()
    targets = [r for r in first if r["number"] in NUMBERS]
    for row in history.windows._windows():
        if row["number"] in NUMBERS:
            targets.append(dict(**row, source=history.windows.openings.NAME,
                                blob=history.windows.openings.BLOB, selected=[row["ordinal"], row["group"]]))
    require(_same([r["index"] for r in targets], [40, 43, 46, 71, 74, 77, 7, 9]), "changed opening scope")
    return targets


def _origins():
    """Independently recover inputs from their own trial, including capacity controls."""
    for trial in history._histories():
        if trial["source"] == history.garuna.NAME:
            for step in trial["steps"]:
                yield trial["source"], step, trial["fault"]
    for row in history._comparisons():
        name = row["source"]
        if name not in (history.flags.NAME, history.credits.NAME, history.unnumbered.NAME):
            continue
        yield name, row, None
        if name == history.credits.NAME:
            c = history.credits
            state = c._state(row["before"])
            for tag, free in (("one_free", 1), ("full", 0)):
                yield name, dict(position=[*row["position"], tag], script=row["script"],
                                 before=history._post(c._pad(state, free))), None


def _read():
    """Enumerate each explicit post once. A per-file offset names its parent object."""
    pins, records = {}, {}
    for path in sorted((ROOT / REC).glob("STONEAGE-QUEST-REQUEST-*.json")):
        raw = path.read_bytes()
        pins[path.name] = git_blob(raw)
        doc = json.loads(raw, object_pairs_hook=posts._unique)
        for offset, (address, row) in enumerate(posts._parents(doc)):
            history._state(row["post"])
            records[path.name, address] = ([pins[path.name], offset], row)
    require(digest(pins) == MANIFEST and len(records) == 2032, "changed numeric corpus")
    return records


def _bind(records, origins, blocks):
    bound = {}
    for name, origin, fault in origins:
        key = name, tuple(origin["position"])
        require(key in records and key not in bound, "missing or duplicate input address")
        address, raw = records[key]
        if "trace" in origin:
            require(origin["trace"] == digest(raw), "changed input trace")
        history._state(origin["before"])
        # First-window messages use a flat selection and can already have effects.
        if "replies" in raw:
            selected = raw["selected"][0]
            header = [0, *raw["headers"][0]] if raw["headers"] else None
            ops = [op for _, phase in raw["changes"] for op in phase]
        else:
            selected, header, ops = raw["selected"], raw["header"], raw["ops"]
        block = blocks.get((origin["script"], selected[0])) if selected else None
        bound[key] = dict(address=address, before=origin["before"], script=origin["script"],
                          section=block[SECTION] if block else None, selected=selected, header=header,
                          field30=None, fault=fault, ops=ops, raw=raw)
    return bound


def _change(number, before, after, ops):
    """Do not count repeated setters, or a preloaded flag with no setter, as an issue."""
    history._state(before)
    history._state(after)
    require(number in after[1], "not an active post")
    calls = sum(_same(op, ["take", number]) for op in ops)
    require(calls <= 1, "repeated setter requires separate review")
    if number in before[1]:
        return "reasserted" if calls else "retained"
    require(calls == 1, "unexplained activation")
    return "activated"


def _difference(target, event):
    """Compare observed selection, not group zero (the both-true input label)."""
    if not all(_same(target[k], event[k]) for k in ("script", "section", "selected", "header")):
        return None
    history._state(target["before"])
    history._state(event["before"])
    left = [*target["before"], target["field30"]]
    right = [*event["before"], event["field30"]]
    return [k for k, a, b in zip(FIELDS, left, right, strict=True) if not _same(a, b)]


def _inspect(records, bound, targets, numbers):
    active, matches = [], []
    for key, (address, raw) in records.items():
        after = raw["post"]
        flags = sorted(set(numbers).intersection(after[1]))
        hits = [target for target in targets if _same(target["before"], after)]
        if not flags and not hits:
            continue
        require(key in bound and raw["stop"] == "return", "unreviewed state or stop")
        event = bound[key]
        for number in flags:
            effect = _change(number, event["before"], after, event["ops"])
            active.append(dict(address=address, number=number, effect=effect, level=after[3],
                               previous_end=event["before"][2], end=after[2],
                               call=any(_same(op, ["take", number]) for op in event["ops"]),
                               before=digest(event["before"]), after=digest(after), trace=digest(raw)))
        for target in hits:
            # Neither a different actor leading to this state nor a reassertion
            # in another script is a response to the target opening.
            matches.append(dict(address=address, index=target["index"], source=target["blob"],
                                same_input_window=_difference(target, event) == [],
                                has_reply=bool(raw.get("replies")), trace=digest(raw)))
    return active, matches


def _reply_rows(bound, targets):
    """Keep full, faulted and ordinary responses at distinct pinned addresses."""
    for (name, _), event in bound.items():
        raw = event["raw"]
        if name != history.garuna.NAME or not raw.get("replies") or raw["stop"] != "return":
            continue
        for target in targets:
            delta = _difference(target, event)
            if delta is None:
                continue
            outcome = event["fault"] or ("inserted" if raw["inserted"] else "no_insertion")
            yield dict(address=event["address"], index=target["index"], source=target["blob"],
                       differences=delta, outcome=outcome, trace=digest(raw))


def report():
    targets, records = _targets(), _read()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in frozen_catalogue()["source_event_blocks"]}
    for target in targets:
        block = blocks[target["script"], target["ordinal"]]
        require(target["section"] == block[SECTION] and _same(target["number"], block["event_number"])
                and block["raw_type"] == ("REQUEST" if target["source"] == joint.conditions.NAME else "ACCEPT")
                and target["field30"] is None, "unbound opening")
    bound = _bind(records, _origins(), blocks)
    active, links = _inspect(records, bound, targets, NUMBERS)
    replies = list(_reply_rows(bound, targets))
    summary = dict(explicit_posts=len(records), targets=len(targets), active_posts=len(active),
                   active_setters=sum(r["call"] for r in active),
                   effects_by_level={str(level): dict(Counter(r["effect"] for r in active if r["level"] == level))
                                     for level in sorted({r["level"] for r in active})},
                   active_with_both=sum({23, 24} <= set(r["end"]) for r in active),
                   active_at_one_with_either=sum(r["level"] == 1 and bool({23, 24}.intersection(r["end"]))
                                                for r in active),
                   changed_end=sum(not _same(r["previous_end"], r["end"]) for r in active),
                   matched_post_pairs=len(links), matched_posts=len({tuple(r["address"]) for r in links}),
                   matching_windows=sum(r["same_input_window"] for r in links),
                   transaction_scope=sum(name == history.garuna.NAME for name, _ in bound),
                   reply_pairs=len(replies), reply_positions=len({tuple(r["address"]) for r in replies}),
                   exact_reply_inputs=sum(not r["differences"] for r in replies),
                   level_only=[r["index"] for r in replies if r["differences"] == ["level"]])
    require(not summary["exact_reply_inputs"] and not any(x["same_input_window"] and x["has_reply"] for x in links),
            "new candidate requires direct review")
    return dict(schema="stoneage.quest.request-garuna-activation.r1", manifest_sha256=MANIFEST,
                targets_sha256=digest(targets),
                summary=summary, active=active, post_links=links, reply_pairs=replies,
                sha256=digest([active, links, replies]),
                limits=dict(all_formats=False, continuous_play=False, new_reply=False, player_write=False))


if __name__ == "__main__":
    doc = report()
    print(serialize({k: doc[k] for k in ("schema", "manifest_sha256", "targets_sha256", "summary", "sha256", "limits")}))
