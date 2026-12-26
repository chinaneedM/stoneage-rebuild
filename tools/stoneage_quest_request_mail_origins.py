"""Public receipt comparison for the 37/38 letter and the 2697 item.

Only the two recorded request contacts share callback state. A matching bag,
an independent MESSAGE opening or a stopped debit is not a continuation.
"""
import argparse
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_service_variants as variants
from tools import stoneage_quest_request_uncertain as prior
from tools import stoneage_quest_request_unpaired as writers
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

MAIL, HAND = prior.MAIL, prior.HAND
BAGS = tuple(f"{MAIL}{n:02d}{suffix}" for n in range(2, 7) for suffix in ("", "a"))
FIELDS = ("slots", "now", "end", "level", "field17")


def _same(actual, expected, reason):
    require(serialize(actual) == serialize(expected), reason)


def _differences(left, right):
    return [name for name, a, b in zip(FIELDS, left, right, strict=True) if serialize(a) != serialize(b)]


def _scope(blocks, multi):
    index = {_key(b): b for b in blocks}
    require(len(index) == len(blocks) == 1349, "catalogue denominator")
    # Three comma-separated assignments are expanded in the unpaired receipt.
    expanded = {(p, i): ids for p, i, ids in multi}
    require(len(expanded) == len(multi) == 3 and expanded.keys() == {
        k for k, b in index.items() if "EndSetFlg" in b["has_noninteger_operation_arguments"]},
        "unresolved flag assignments")
    setters, numbered, refs, unknown = [], [], [], []
    for (p, i), b in sorted(index.items()):
        if b["event_number"] in (37, 38):
            numbered.append([p, i, b["raw_type"], b["event_number"]])
        for n in expanded.get((p, i), b["end_set_flags"]):
            if n in (37, 38):
                setters.append([p, i, n])
        for op in ("GetItem", "GetRandItem", "DelItem"):
            if op != "DelItem" and op in b["has_noninteger_operation_arguments"]:
                unknown.append([p, i, op])
            for n in b["item_numeric_refs"].get(op, []):
                if n in (2687, 2697):
                    refs.append([p, i, op, n])
    _same(numbered, [[MAIL, 0, "REQUEST", 37], [MAIL, 1, "ACCEPT", 38],
                     [HAND, 0, "REQUEST", 38]], "different numbered owners")
    _same(setters, [[MAIL, 1, 38], [HAND, 0, 37]], "alternate flag writer")
    _same(unknown, [["quiz/equiz_03", 0, "GetRandItem"]], "unknown grant scope")
    _same(refs, [[MAIL, 0, "GetItem", 2687], [HAND, 0, "GetItem", 2697], [HAND, 0, "DelItem", 2687],
                 [HAND, 1, "GetItem", 2697], [HAND, 2, "GetItem", 2697]] +
          [[p, 0, "DelItem", 2697] for p in BAGS], "different item source or sink")
    require(index[HAND, 1]["raw_type"] == "MESSAGE" and index[HAND, 2]["raw_type"] == "ACCEPT"
            and all(index[HAND, i]["event_number"] == -1 for i in (1, 2))
            and all(index[p, 0]["event_number"] == -1 and index[p, 0]["raw_type"] == "ACCEPT"
                    and "GetRandItem" in index[p, 0]["source_operations"] for p in BAGS), "wrong section kind")
    return dict(setters=setters, numbered=numbered, numeric_operations=refs, unresolved_grants=unknown,
                sections={p: {str(i): index[p, i][decisions.SECTION] for i in ordinals}
                          for p, ordinals in [(MAIL, (0, 1)), (HAND, (0, 1, 2)), *((p, (0,)) for p in BAGS)]})


@cache
def _sources():
    unpaired = writers.load_report()
    require(unpaired["sources"]["previous_blob"] == prior.BLOB and unpaired["summary"]["reused"] == [37]
            and "37/0" in unpaired["summary"]["overlap"], "unpaired receipt provenance")
    scope = _scope(frozen_catalogue()["source_event_blocks"], unpaired["sources"]["multi_setters"])
    observations = unpaired["observations"]
    replay = [observations["requests"]["37"], observations["writers"]["37/0"]]
    refill = [r for r in credits.load_report()["entries"] if r["script"] == HAND]
    # Both matrices share the same ordered decision inputs.
    inputs = decisions.cases()
    doc = _load(decisions.NAME, decisions.BLOB)
    rebuilt, rows = decisions._package(inputs, doc["trials"])
    _same(rebuilt, doc, "decision receipt")
    doc = _load(variants.NAME, variants.BLOB)
    rebuilt, controls = variants._package(variants._variants(inputs, rows), variants.codec._expand(doc))
    _same(rebuilt, doc, "service controls")
    return serialize(dict(scope=scope, original=prior.load_report()["observations"], replay=replay,
                          refill=refill, decisions=[r for r in rows if r["script"] in (MAIL, *BAGS)],
                          controls=[r for r in controls if r["script"] in (MAIL, *BAGS)]))


def _origins(original, replay):
    first, second = original["prefix"]
    _same([first, second], replay, "reused conflict counted as separate history")
    _same(first, prior._expected()["prefix"][0], "letter start")
    _same(second, prior._letter([5], decline=True), "changed conflict return")
    controls = original["controls"]
    for name, slots in (("duplicate", [5, 6]), ("full_38", [19])):
        _same(controls[name], prior._letter(slots), "changed conflict control")
    inputs = {name: state for name, p, state, _ in prior.controls() if p == HAND}
    issues = {}
    for name in ("other_issue", "low_38", "no_letter"):
        state, r = inputs[name], controls[name]
        _same(r, dict(selected=[[2, 1]] * 3, headers=[[12, 235], [1, 430]], replies=[4, 1],
                      decline=False, stop="return", changes=[[2, [["create"], ["insert"]]]],
                      requested=[2697], cleared=[], inserted=[5 + len(state.ids)],
                      post=_post(replace(state, ids=(*state.ids, 2697)))), "unexpected independent issue")
        require(not r["post"][2], "issue cannot establish completion")
        issues[name] = dict(before=_post(state), post=r["post"], selected=r["selected"][-1])
    _same(issues["other_issue"]["before"], _post(Start(level=40)), "wrong unflagged source")
    for fault in ("factory", "insert"):
        _same(controls[fault], prior._letter([5], fault=fault), "unearned retry")
        _same(controls[fault]["post"], issues["no_letter"]["before"], "fault comparison changed")
    return dict(start=_post(Start(level=50)), last_valid=first["post"], rejected=second["post"],
                calls=second["changes"], reused_by="37/0", independent_issues=issues,
                fault_post_equals_no_letter_input=["factory", "insert"], retry_observed=False)


def _owner(scope, row, path, ordinal, group=1):
    _same([row[k] for k in ("script", "ordinal", "group", "section")],
          [path, ordinal, group, scope["sections"][path][str(ordinal)]], "foreign section or group")


def _refills(scope, rows):
    result = []
    require(len(rows) == 2, "refill groups")
    for group, row in enumerate(rows, 1):
        _owner(scope, row, HAND, 1, group)
        state = Start(end=(37, 38) if group == 1 else (37,), level=50)
        _same(row["input"], _post(state), "refill requires independent completion")
        for free, r in ((15, row), (1, row["one_free"]), (0, row["full"])):
            before = credits._pad(state, free)
            post = replace(before, ids=before.ids + ((2697,) if free else ()))
            _same([r[k] for k in ("selected", "stop", "header", "requested", "inserted", "ops", "post")],
                  [[1, group], "return", [0, 4 if free else 1, 231], [2697] if free else [],
                   [20 - free] if free else [], [["create"], ["insert"]] if free else [], _post(post)],
                  "unverified refill or capacity")
            require("replies" not in r, "unobserved acknowledgement")
            result.append(dict(group=group, free=free, header=r["header"], before=_post(before),
                               opening_post=r["post"], inserted=r["inserted"]))
    return result


def _stops(data):
    scope = data["scope"]
    actual = data["decisions"]
    controls = data["controls"]
    _same([r["script"] for r in actual], [MAIL, *BAGS], "missing or repeated service input")
    require(len(controls) == 31, "service control count")
    confirmed, bags = [], []
    for row in actual:
        p = row["script"]
        mail = p == MAIL
        _owner(scope, row, p, int(mail))
        start = prior.BOUNDARIES["completed_37"] if mail else Start((2697,))
        _same(row["before"], _post(start), "wrong baseline inventory or flags")
        require(row["stop"] == decisions.RANDOM and "post" not in row and not row["roster"]
                and row["debit"] == ("not_entered" if mail else "slot_cleared"),
                "unverified reward or return")
        scans = row["scans"]
        _same([[s[0], s[3], s[4]] for s in scans],
              [[None, decisions.OFFER, "return"], [8, None, "return"], [4, decisions.FINAL, "return"],
               [1, None, decisions.RANDOM]], "wrong decision fork")
        calls = dict(ExChangeManEventCheck=[1, 1], EventFile=[1], ItemFullCheck=[1])
        if not mail:
            calls["EventDelItem"] = [1]
        effects = [[], [], []] if mail else [[["remove"]], [5], [1005]]
        _same([scans[-1][1], scans[-1][2], scans[-1][5:]], [[int(mail)] * 2, calls, effects],
              "unverified physical debit")
        inputs = [r for r in controls if r["script"] == p]
        choices = [("supplied_38", prior.BOUNDARIES["supplied_38"])] if mail else [
            ("later", Start((2416, 2697))), ("earlier", Start((2697, 2416))), ("two", Start((2697, 2697)))]
        for (tag, state), r in zip(choices, inputs, strict=True):
            _owner(scope, r, p, int(mail))
            before = _post(state)
            cleared = [] if mail else [s for s, n in before[0] if n == 2697]
            _same([r["control"], r["selection"], r["before"], r["cleared"], r["observed_remaining"]],
                  [tag, [int(mail), 1], before, cleared, [kv for kv in before[0] if kv[0] not in cleared]],
                  "changed independent control")
            require("post" not in r, "stopped control is not a successor")
        if mail:
            confirmed = [row["before"], inputs[0]["before"]]
            for key, before in zip(("completed_37", "supplied_38"), confirmed, strict=True):
                _same(data["original"]["independent"][key],
                      dict(start=before, selected=[[1, 1]] * 2, headers=[decisions.OFFER, decisions.FINAL],
                           decline=True, replies=[4, 1], stop=decisions.RANDOM), "independent confirmation")
        else:
            bags.append(dict(script=p, ordinal=0, group=1, section=row["section"], before=row["before"],
                             cleared=scans[-1][6], stop=row["stop"], controls=inputs))
    return confirmed, bags


def _review(data):
    origins = _origins(data["original"], data["replay"])
    refills = _refills(data["scope"], data["refill"])
    confirmed, bags = _stops(data)
    middle = next(r for r in refills if r["group"] == 2 and r["free"] == 15)
    _same(middle["before"], confirmed[0], "shared input, not a follow-up")
    flags = _differences(middle["opening_post"], confirmed[1])
    require(flags == ["now"], "missing active 38 distinction")
    issues = origins["independent_issues"]
    differences = {tag: _differences(r["post"], bags[0]["before"]) for tag, r in issues.items()}
    _same(differences, dict(other_issue=["level"], low_38=["slots", "now", "level"],
                            no_letter=["now", "level"]), "supply mismatch")
    posts = [r["post"] for r in issues.values()] + [r["opening_post"] for r in refills if r["inserted"]]
    starts = confirmed + [r["before"] for b in bags for r in [b, *b["controls"]]]
    require(all(_differences(a, b) for a in posts for b in starts), "review potential matching input")
    return dict(schema="stoneage.quest.request-mail-origins.r1", carrier=CARRIER,
                sources=dict(catalogue=CATALOGUE_BLOB, quest19=prior.REPORTS["19"], conflict=prior.BLOB,
                             reused=writers.BLOB, message=credits.BLOB, decisions=decisions.BLOB,
                             variants=variants.BLOB),
                counts=dict(numbered_writers=len(data["scope"]["setters"]), conflict_histories=1,
                            independent_issues=len(issues), refill_openings=len(refills),
                            refill_insertions=sum(len(r["inserted"]) for r in refills),
                            mail_stops=len(confirmed), bag_sections=len(bags),
                            bag_controls=sum(len(b["controls"]) for b in bags),
                            service_returns=0, continuous_completions=0),
                comparison=dict(issue_to_bag_differences=differences,
                                refill_to_supplied_38_differences=flags, shared_end37_input=True),
                limits=dict(complete_supply_census=False, overlapping_state_reused=False,
                            inputs_joined=False, refill_acknowledgement=False, service_return=False,
                            reward=False, player_write=False, gameplay_enabled=False),
                scope=data["scope"], origins=origins, refills=refills, mail_inputs=confirmed, bags=bags)


def report():
    return _review(json.loads(_sources()))


def summary():
    result = report()
    return {k: result[k] for k in ("schema", "counts", "comparison", "limits")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    print(serialize(report() if parser.parse_args().details else summary()))
