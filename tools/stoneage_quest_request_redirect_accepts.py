"""Compare single-term REQUEST inversions selecting an unnumbered ACCEPT.

Retain the original conditions index and separate input/scan offsets. Only
the independent mail controls include replies and a returned inventory.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_minus_openings as offers
from tools import stoneage_quest_request_minus_roster as roster
from tools import stoneage_quest_request_uncertain as mail
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _redirects(refs, groups, doc, blocks):
    requests = {conditions.anon._key(r): r for r in refs}
    cases = list(conditions._cases(groups))
    inputs = [[key, g, inv, _post(s), bits] for key, g, inv, s, bits in cases]
    require(digest(inputs) == doc["inputs_sha256"] and digest(groups) == doc["groups_sha256"]
            and sum(bool(v[2]) for v in inputs) == 193, "changed inversion inputs")
    for index, (case, raw) in enumerate(zip(inputs, doc["observations"], strict=True)):
        key, group, inv, before, bits = case
        selected, stop, header, read, early = raw
        if not inv or selected == [-1, -1]:
            continue
        ref = requests[key]
        script, ordinal = ref["path"], ref["ordinal"]
        require(all(type(v) is int for v in selected) and len(selected) == 2, "invalid selection")
        logical = roster._logical(script, selected)
        dest = blocks[script, logical[0]]
        if dest["raw_type"] != "ACCEPT":
            continue
        require(ref["type"] == "REQUEST" and blocks[script, ordinal][SECTION] == ref["section_sha256"]
                and ordinal != logical[0] and logical == selected and dest["event_number"] == -1
                and dest["source_End_found"] is True and stop == "return" and early is None
                and read is False and _same(bits, 0)
                and (_same(header, [0, 12, 235]) or _same(header, [0, 32, 235])),
                "unexpected ACCEPT redirect or opening change")
        yield dict(index=index, script=script, ordinal=ordinal, number=ref["event_number"],
                   section=ref["section_sha256"], group=group, inverted=inv,
                   term=groups[key][group-1][inv-1], before=before, field30_read=read,
                   selected=selected, selected_section=dest[SECTION], selected_number=dest["event_number"],
                   header=header, early_change=early, stop=stop, position=["observations", index],
                   trace=digest(raw), source=conditions.NAME, blob=conditions.BLOB)


def _standards(targets, doc):
    keys = offers._keys(targets)
    indices = {key: i for i, key in enumerate(keys)}
    cases = offers._cases(keys, doc["inputs"])
    entries = list(offers._entries(targets, doc["inputs"], doc["scans"]))
    require(digest(keys) == doc["keys_sha256"] and digest(entries) == doc["entries_sha256"],
            "different independent scan order")
    result = {}
    for pos, (case, entry) in enumerate(zip(cases, entries, strict=True)):
        key, tag, state, keyword = case
        if tag != "standard":
            continue
        require(key not in result and key == (entry["script"], entry["ordinal"], entry["group"])
                and keyword is entry["keyword"], "duplicate or changed target")
        result[key] = dict(**entry, source=offers.NAME, blob=offers.BLOB, before=_post(state),
                           input_position=["inputs", indices[key]], position=["scans", pos],
                           trace=digest(doc["scans"][pos]))
    return result


def _compare(row, standard):
    require(standard["script"] == row["script"] and standard["section"] == row["selected_section"]
            and standard["status"] == "selected" and standard["keyword"] is False
            and _same([standard["ordinal"], standard["group"]], row["selected"])
            and _same(standard["physical_selected"], row["selected"])
            and _same(standard["selected"], row["selected"]) and _same(standard["header"], row["header"]),
            "different ACCEPT owner, group or window")
    fields = ("slots", "now", "end", "level", "field17")
    differences = [k for k, a, b in zip(fields, row["before"], standard["before"], strict=True)
                   if not _same(a, b)]
    return dict(standard, differences=differences, same_input=not differences)


def _controls(doc):
    """Bind the input fixture before considering a reply or returned item."""
    controls = {}
    for key, path, state, fault in mail.controls():
        if key not in ("other_issue", "low_38", "no_letter"):
            continue
        raw = doc["observations"]["controls"][key]
        before = _post(state)
        slot = 5 + len(before[0])
        post = [[*before[0], [slot, 2697]], *before[1:]]
        require(path == mail.HAND and fault is None and raw["stop"] == "return"
                and raw["decline"] is False and _same(raw["selected"], [[2, 1]]*3)
                and _same(raw["headers"], [[12, 235], [1, 430]]) and _same(raw["replies"], [4, 1])
                and _same(raw["changes"], [[2, [["create"], ["insert"]]]])
                and _same(raw["requested"], [2697]) and _same(raw["inserted"], [slot])
                and _same(raw["cleared"], []) and _same(raw["post"], post), "different mail control")
        controls[key] = dict(source=mail.NAME, blob=mail.BLOB, position=["observations", "controls", key],
                             trace=digest(raw), script=path, before=before, **raw)
    return controls


def _roster_control(row, doc):
    # The short trial retains the first member. Only its five actor fields coincide.
    candidates = [(i, r) for i, r in enumerate(doc["entries"]) if r["script"] == row["script"]
                  and _same(r["short"]["selected"], row["selected"])]
    require(len(candidates) == 1, "missing or ambiguous roster control")
    pos, sample = candidates[0]
    short = sample["short"]
    require(_same([sample["ordinal"], sample["group"]], [6, 1]) and _same(sample["selected"], [6, 1])
            and _same(sample["input"], row["before"]) and _same(sample["roster"], [[291, 0, 25], [294, 0, 25]])
            and short["status"] == "redirected" and _same(short["physical_selected"], row["selected"])
            and short["stop"] == "return" and _same(short["header"], row["header"]), "different roster contrast")
    return dict(source=roster.NAME, blob=roster.BLOB, position=["entries", pos, "short"],
                trace=digest(short), before=sample["input"], roster=sample["roster"][:-1],
                same_input=False, **short)


def _join(row, standards, controls, teams):
    key = row["script"], *row["selected"]
    require(key in standards, "missing selected ACCEPT group")
    standard = _compare(row, standards[key])
    siblings = [r for k, r in standards.items() if k[:2] == key[:2] and k != key]
    control = None
    if row["script"] == mail.HAND:
        require(_same(controls["other_issue"]["before"], standard["before"]), "wrong baseline control")
        for candidate in controls.values():
            require(candidate["script"] == row["script"] and _same(candidate["selected"][0], row["selected"])
                    and _same([0, *candidate["headers"][0]], row["header"]), "foreign control")
            if _same(row["before"], candidate["before"]):
                require(control is None, "duplicate control input")
                control = candidate
    team = _roster_control(row, teams) if row["script"] == mail.PET else None
    status = "opening" if standard["same_input"] else "control" if control else "different_input"
    return dict(**row, standard=standard, siblings=siblings, control=control, roster_control=team, status=status)


@cache
def _public():
    first = conditions.load_report()
    refs = conditions.request_index()["requests"]
    groups = conditions._resolve(refs, first["supplements"])
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    standards = _standards(offers._targets(), offers.collect())
    controls, teams = _controls(mail.load_report()), roster.load_report()
    rows = [_join(r, standards, controls, teams) for r in _redirects(refs, groups, first, blocks)]
    require(len(rows) == 7, "different ACCEPT redirect scope")
    gaps = [r["index"] for r in rows if r["status"] == "different_input"]
    summary = dict(redirects=len(rows), sections=len({(r["script"], r["ordinal"]) for r in rows}),
                   targets=len({(r["script"], *r["selected"]) for r in rows}),
                   opening_traces=len({r["trace"] for r in rows}), status=dict(Counter(r["status"] for r in rows)),
                   same_input=len(rows)-len(gaps), missing_indices=gaps,
                   early_changes=sum(r["early_change"] is not None for r in rows))
    return serialize(dict(schema="stoneage.quest.request-redirect-accepts.r1", entries=rows,
                          summary=summary, sha256=digest(rows), baseline_control=controls["other_issue"],
                          sources=dict(conditions=conditions.BLOB, inputs=first["inputs_sha256"],
                                       openings=offers.BLOB, controls=mail.BLOB, roster=roster.BLOB),
                          limits=dict(replies_in_inversions=False, controls_joined=False, inferred_rewards=False,
                                      all_archives=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
