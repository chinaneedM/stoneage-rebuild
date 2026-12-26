"""Check which different-number writers follow the actual REQUEST receipt.

Separate predicate satisfaction from observed continuity. A conflicting
callback image, declined offer or independently confirmed service entry
cannot provide a completed state for the original request.
"""
import argparse
from collections import defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_unpaired as event
from tools import stoneage_quest_request_unpaired_lab as lab
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, request_index
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SHARED = "other_lab.shared"
NUMBERS = (29, 30, 37, 54, 66, 67, 68, 69, 70, 72, 173)
CLASSES = dict(same_sequence_conflict=[29, 30], reused_conflict=[37], independent_mixed=[54],
               same_sequence_decline=[66, 67, 68], different_request_conflict=[69],
               independent_decline=[70, 72], missing_writer=[173])


def _same(actual, expected, label):
    require(serialize(actual) == serialize(expected), label)


@cache
def _sources():
    index = request_index()
    receipt = event.load_report()
    saves = lab.report()
    require(index["catalogue_blob"] == receipt["sources"]["catalogue_blob"] == CATALOGUE_BLOB
            and receipt["carrier_sha256"] == index["carrier_sha256"] == CARRIER
            and saves["event_blob"] == event.BLOB and saves["reused"] == {"37": SHARED}
            and receipt["sources"]["previous_blob"] == event.previous.BLOB, "receipt history")
    groups = [g for g in index["groups"] if g["status"] == "no_same_number_accept"]
    refs = [r for r in index["requests"] if r["event_number"] in NUMBERS]
    targets = {(w["path"], w["ordinal"]) for g in groups for w in g["other_flag_writers"]}
    trials = [r for r in decisions.report()["entries"] if (r["script"], r["ordinal"]) in targets]
    return serialize(dict(groups=groups, requests=refs, receipt=receipt, trials=trials,
                          profiles=saves["profiles"], shared=lab.lab.report()["profiles"]["shared"],
                          previous=event.previous.load_report()["observations"]["prefix"]))


def _missing(spec, state):
    """Evaluate only the single, numeric item/flag/level groups in this scope."""
    slots, active, done, level, field17 = state
    require(not set(active) & set(done) and type(level) is type(field17) is int,
            "inadmissible condition input")
    fields = dict(ITEM=[v for _, v in slots], NOWEV=active, ENDEV=done)
    terms, = spec["conditions"]
    missing = []
    for kind, op, n, interval, count in terms:
        require(type(n) is int and interval is count is None and
                ((kind == "LV" and op == ">") or (kind in fields and op in ("=", "!="))),
                "unknown writer predicate")
        satisfied = level > n if kind == "LV" else (n in fields[kind]) == (op == "=")
        if not satisfied:
            missing.append([kind, op, n])
    return missing


def _requests(data, profiles):
    doc = data["receipt"]
    obs = doc["observations"]
    refs = {r["event_number"]: r for r in data["requests"]}
    groups = {g["event_number"]: g for g in data["groups"]}
    require(len(groups) == len(data["groups"]) == len(refs) == len(data["requests"]) == 11
            and set(groups) == set(refs) == set(NUMBERS), "unpaired catalogue scope")
    _same([obs["requests"]["37"], obs["writers"]["37/0"]], data["previous"], "different mail history")
    require(doc["summary"]["reused"] == [37] and "37" not in profiles, "double-counted mail profile")
    entries = {}
    for n in NUMBERS:
        info = doc["sources"]["events"][str(n)]
        group, ref = groups[n], refs[n]
        path, i, _, start = event.REQUESTS[n]
        _same([group["request_keys"], group["accept_keys"], group["same_number_flag_writers"]],
              [[[path, i]], [], []], "request has an unrelated endpoint")
        _same(info["request"], dict(script=path, ordinal=i, role="REQUEST", event_no=n,
                                    conditions=ref["conditions"]), "request condition owner")
        _same([ref["path"], ref["ordinal"], info["start"]], [path, i, event._post(start)], "wrong request")
        require(not _missing(info["request"], info["start"]), "request conditions not met")
        ask = obs["requests"][str(n)]
        _same(ask, data["previous"][0] if n == 37 else event._request(n, start), "changed request callback")
        post = ask["post"]
        require(n not in start.now + start.end and n in post[1] and n not in post[2], "missing activation")
        name = SHARED if n == 37 else str(n)
        profile = profiles[name]
        _same(profile["outcomes"][0], "returned", "request did not persist in lab")
        retained = post
        if n == 30:
            # The same section 54 also has a separate empty-inventory request.
            extra = obs["carried_54"]
            _same(extra, event._request(54, decisions._start(post)), "lost 2549 on carried 54")
            require(not _missing(doc["sources"]["events"]["54"]["request"], post)
                    and profile["outcomes"][1] == "returned", "missing intermediate request")
            retained = extra["post"]
        _same(profile["post"], retained, "writer leaked into the retained profile")
        entries[n] = dict(number=n, request=[path, i], request_section=ref["section_sha256"],
                          start=info["start"], request_post=post, profile=name,
                          retained=retained, writers=[])
    return entries, groups


def _confirmation(ref, trial, offer, before):
    _same([trial[k] for k in ("script", "ordinal", "group", "section", "before")],
          [ref["path"], ref["ordinal"], 1, ref["section_sha256"], before], "different confirmation input")
    scans = trial["scans"]
    cuts = [i for i, scan in enumerate(scans) if scan[0] == 8]
    _same(cuts, [len(offer["headers"])], "missing independent decline")
    _same([s[3] for s in scans[:cuts[0]]], offer["headers"], "changed offer pages")
    _same(scans[cuts[0]], [8, [], {}, None, "return", [], [], []], "decline did not close")
    last = scans[-1]
    require(trial["stop"] == last[4] == decisions.PET and "post" not in trial and last[3] is None
            and scans[-2][3] == decisions.FINAL and "AcceptDel" not in last[2]
            and not any(any(scan[5:]) for scan in scans), "assumed pet transfer or reward")
    _same([last[0], last[1][-1], last[2]["ExChangeManEventCheck"][-1], last[2]["EventFile"]],
          [1, ref["ordinal"], 1, [1]], "wrong final group")
    return dict(stop=last[4], headers=[s[3] for s in scans if s[3]],
                replies=[s[0] for s in scans[1:] if s[0] != 8], same_trace=False,
                trace_sha256=digest(scans))


def _writer(n, ref, spec, context):
    doc, entries, profiles, trials, seen = context
    i = ref["ordinal"]
    key = f"{n}/{i}"
    _same([spec["script"], spec["ordinal"], spec["role"], spec["event_no"]],
          [ref["path"], i, ref["type"], ref["event_number"]], "wrong flag writer")
    require(ref["event_number"] != n and key not in seen and
            (key in doc["independent_inputs"]) != (key in doc["writer_prefixes"]), "ambiguous origin")
    seen.add(key)
    prefix = doc["writer_prefixes"].get(key, [])
    if prefix:
        name = entries[prefix[0]]["profile"]
        expected = [30, 54] if n == 30 else [70] if n == 69 else [n]
        _same(prefix, expected, "substituted request history")
        before = entries[prefix[0]]["retained"]
    else:
        name = f"independent-{n}-{i}"
        before = doc["independent_inputs"][key]
        _same(before, event._post(event.INDEPENDENT[n, i]), "independent state drift")
    require(n in before[1] and n not in before[2] and not _missing(spec, before), "writer not enabled")
    profile = profiles[name]
    _same(profile["post"], before, "writer changed retained state")
    row = doc["observations"]["writers"][key]
    post = row["post"]
    overlap = sorted(set(post[1]) & set(post[2]))
    changed = n in post[2] and n not in before[2]
    result = dict(ref, group=1, profile=name, prefix=prefix, follows_request=n in prefix,
                  before=before, post=post, missing_after_request=_missing(spec, entries[n]["request_post"]),
                  end_added=changed, overlap=overlap, trace_sha256=digest(row))
    if (n, i) in event.PET:
        _same([row["section"], row["decline"], post], [i, True, before], "changed refusal")
        trial = trials.pop((ref["path"], i), None)
        require(trial is not None, "missing independent confirmation")
        result["independent_confirmation"] = _confirmation(ref, trial, row, before)
        outcome = "unchanged"
    else:
        _same(row["selected"][0], [i, 1], "wrong writer selection")
        finishes = [op[1] for _, ops in row["changes"] for op in ops if op[0] == "finish"]
        _same(finishes, [n], "wrong completion operand")
        require(row["stop"] == "return" and changed and overlap == [n], "unverified completion state")
        outcome = "overlap"
    _same(profile["outcomes"], ["returned"] * len(prefix) + [outcome], "wrong lab history")
    result.update(outcome=outcome, clean_return=changed and not overlap and n not in post[1])
    return result


def _status(writers):
    if not writers:
        return "missing_writer"
    if len(writers) == 2:
        _same([[w["prefix"], w["outcome"]] for w in writers],
              [[[], "unchanged"], [[], "overlap"]], "mixed branches collapsed")
        return "independent_mixed"
    w, = writers
    if w["profile"] == SHARED and w["outcome"] == "overlap":
        return "reused_conflict"
    if w["follows_request"]:
        return "same_sequence_conflict" if w["overlap"] else "same_sequence_decline"
    return "different_request_conflict" if w["prefix"] else "independent_decline"


def _join(data):
    require(len(data["profiles"]) == 14 and SHARED not in data["profiles"], "profile count")
    profiles = {**data["profiles"], SHARED: data["shared"]}
    entries, groups = _requests(data, profiles)
    trials = {(r["script"], r["ordinal"]): r for r in data["trials"]}
    require(len(trials) == len(data["trials"]) == 6, "missing or repeated confirmation")
    doc, seen, classes, rows = data["receipt"], set(), defaultdict(list), []
    context = doc, entries, profiles, trials, seen
    for n, entry in entries.items():
        info = doc["sources"]["events"][str(n)]
        refs = groups[n]["other_flag_writers"]
        require(info["missing_setter"] is (not refs), "unlinked writer")
        for ref, spec in zip(refs, info["setters"], strict=True):
            entry["writers"].append(_writer(n, ref, spec, context))
        rows.extend(entry["writers"])
        entry["status"] = _status(entry["writers"])
        classes[entry["status"]].append(n)
    _same(classes, CLASSES, "changed unpaired assessment")
    require(not trials and len(seen) == len(rows) == 11 and seen == set(doc["observations"]["writers"])
            == set(doc["independent_inputs"]) | set(doc["writer_prefixes"]), "unconsumed evidence")
    # Request 69 itself supplied no 19623. The 70 trace already started with
    # active 69 and this item. It cannot witness a continuous 69 handoff.
    missing = _missing(doc["sources"]["events"]["70"]["request"], entries[69]["request_post"])
    _same(missing, [["ITEM", "=", 19623]], "unverified 69 to 70 transition")
    entries[69]["missing_for_request_70"] = missing
    require(serialize(data) == _sources(), "changed source evidence")
    return dict(schema="stoneage.quest.request-unpaired-status.r1", catalogue=CATALOGUE_BLOB,
                sources=[event.BLOB, event.previous.BLOB, decisions.BLOB], denominator=len(entries),
                classes=dict(classes), entries=list(entries.values()),
                counts=dict(writers=len(rows), same_request_prefixes=sum(w["follows_request"] for w in rows),
                            end_added=sum(w["end_added"] for w in rows),
                            clean_returns=sum(w["clean_return"] for w in rows),
                            continuous_completions=sum(w["follows_request"] and w["clean_return"] for w in rows),
                            independent_pet_stops=sum("independent_confirmation" in w for w in rows)),
                limits=dict(earned_inputs=False, independent_inputs_joined=False, overlapping_state_reused=False,
                            service_return=False, actual_travel=False, player_write=False, gameplay_enabled=False))


def report():
    return _join(json.loads(_sources()))


def summary():
    result = report()
    del result["entries"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    print(serialize(report() if parser.parse_args().details else summary()))
