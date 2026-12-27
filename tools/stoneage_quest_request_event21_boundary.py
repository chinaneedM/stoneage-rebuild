"""Compare the numbered 20–22 receipts without joining independent trials.

The original interruption records two prompts, but no section selection.
The independently selected service group has no recorded service return.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_material_history as history
from tools import stoneage_quest_request_random_inputs as random_inputs
from tools import stoneage_quest_request_random_operands as operands
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_service_decisions_lab as lab
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SITE = split.PATHS[4]
SITES = {split.PATHS[i] for i in range(1, 7)}
CASES = ("initial", "without_22", "later")
FIELDS = ("slots", "active", "completed", "level", "field17")


def _diff(a, b):
    return [name for name, x, y in zip(FIELDS, a, b, strict=True) if not _same(x, y)]


def _routes(doc):
    routes = {h["case"]: h["steps"] for h in doc["histories"]
              if h["source"] == split.NAME and h["case"] in CASES}
    early, silent, later = (routes[name] for name in CASES)
    require([len(early), len(silent), len(later)] == [7, 1, 3], "missing encounter")
    for name, steps in routes.items():
        for i, step in enumerate(steps):
            require(_same(step["position"], ["observations", name, i])
                    and step["script"] in SITES and (i == 0 or _same(steps[i-1]["post"], step["before"])),
                    "discontinuous conversation")
    stop = early[6]
    require(stop["script"] == early[3]["script"] == SITE and stop["previous_visit"] == 3
            and early[3]["selected"] == [0, 1] and early[4]["removed"] == [[5, 2487, 2]]
            and early[4]["post"] == early[5]["post"] == stop["before"] == [[], [21], [20], 1, 20]
            and stop["stop"] == service.RANDOM and "post" not in stop and "selected" not in stop,
            "unknown selection or service result at original stop")
    require(silent[0]["script"] == later[0]["script"] == split.PATHS[6]
            and _same(silent[0]["before"], stop["before"]) and silent[0]["post"] == silent[0]["before"]
            and silent[0]["selected"] == [3, 1] and not silent[0]["headers"]
            and _diff(stop["before"], later[0]["before"]) == ["completed"]
            and later[0]["before"][2] == [20, 22]
            and later[0]["inserted"] == [[5, 2488]] and later[1]["before"] == later[1]["post"]
            and later[2]["removed"] == [[5, 2488, 0]] and later[2]["inserted"] == [[5, 2489]]
            and later[2]["post"] == [[[5, 2489]], [], [20, 21, 22], 1, 20], "unverified later input")
    return routes


def _openings(comparisons, routes):
    # Match on the actual selected block and group before comparing the five
    # input fields. Neither an unselected stop nor a similar bag is a match.
    for row in comparisons:
        if not row["id"].startswith("opening:") or row["script"] not in SITES:
            continue
        matches = []
        for name, steps in routes.items():
            for step in steps:
                if (step["script"] == row["script"] and step["stop"] == "return"
                        and _same(row["selected"], step.get("selected")) and step["headers"]
                        and _same(row["header"], [0, *step["headers"][0]])):
                    matches.append(dict(case=name, step=step["step"],
                                        different=_diff(row["before"], step["before"])))
        status = ("same_input" if any(not m["different"] for m in matches)
                  else "different_input" if matches else "no_selected_reply")
        yield dict(opening=row["position"][-1], script=row["script"], selected=row["selected"],
                   before=row["before"], comparisons=matches, status=status)


def _messages(rows):
    flags = [r for r in rows if r["script"] == SITE and r["id"].startswith("flag:")]
    require([r["id"] for r in flags] == [f"flag:{i}" for i in range(56, 63)]
            and all(_same(r["before"], r["post"]) and not r["inserted"] for r in flags),
            "message changed inventory or flags")
    base, ended = flags[3], flags[6]
    require(_diff(base["before"], ended["before"]) == ["completed"]
            and base["before"] == [[[5, 2488]], [21], [20], 1, 20] and ended["before"][2] == [20, 22]
            and base["target"] == ended["target"] == ended["selected"] == [3, 1]
            and base["selected"] == [1, 1] and base["header"] == service.OFFER
            and ended["header"] is None and ended["effect"] == "reasserted", "wrong message pair")
    return flags


def _offers(before):
    other = service.other
    doc = other.collect()
    terms = other._terms_for(other._targets(service.coverage.index.collect()[1]), doc["supplements"])
    controls = []
    for n, ((path, tag, state, roster), key, row) in enumerate(
            zip(other._cases(terms), doc["cases"], doc["observations"], strict=True)):
        if path == SITE:
            require(not roster and _same(key, [SITE, 1, 1, tag]), "other group at same site")
            controls.append(dict(index=n, case=tag, before=_post(state), different=_diff(before, _post(state)),
                                 selected=row["selected"], stop=row["stop"], declined=row["declined"]))
    require([(r["index"], r["different"], r["selected"], r["declined"], r["stop"]) for r in controls] ==
            [(8, [], [1, 1], True, "return"), (9, ["completed"], [-1, -1], False, "_rand"),
             (10, ["active"], [5, 1], False, "return")], "incorrect independent controls")
    return controls


def _decision(stop, row, sample, arg):
    blocks = [b for b in frozen_catalogue()["source_event_blocks"] if b["script_path"] == SITE]
    require([(b["script_block_ordinal"], b["event_number"], b["raw_type"]) for b in blocks] ==
            [(0, 20, "ACCEPT"), (1, 22, "ACCEPT"), (2, 21, "MESSAGE"), (3, 21, "MESSAGE"),
             (4, -1, "MESSAGE"), (5, -1, "MESSAGE")], "wrong source sections")
    case = service.cases()[28]
    cancel, confirm = lab._split(row)
    require(service._key(row) == service._key(case) == (SITE, 1, 1) and case["number"] == 22
            and lab._classify(cancel, case["state"]) == "cancelled"
            and lab._classify(confirm, case["state"]) == "service_refused", "wrong service caller")
    scans = confirm["scans"]
    projected = dict(headers=[s[3] for s in scans[:-1]], replies=[s[0] for s in scans[1:]],
                     stop=scans[-1][4])
    require(_same(stop["before"], row["before"]) and stop["script"] == row["script"]
            and all(_same(stop[k], v) for k, v in projected.items()) and not scans[-1][5]
            and stop["trace"] == digest(dict(projected, calls=[]))
            and set(stop) == {"step", "position", "trace", "script", "before", "previous_visit",
                              "headers", "replies", "stop"},
            "different prompts or fabricated service output")
    cleared, called, trace = random_inputs._prefix(row)
    require(not cleared and not called and _same(sample, random_inputs._record(
            "baseline", row["source"], row, cleared, called, trace)), "different random service sample")
    require((arg["script"], arg["ordinal"]) == (SITE, 1) and arg["section"] == row["section"] ==
            blocks[1][service.SECTION] and arg["line"] == 22 and arg["slots"] == list(range(2490, 2495)),
            "different declaration")
    return dict(trial=28, script=SITE, event=case["number"], selected=[row["ordinal"], row["group"]],
                before=row["before"], section=row["section"], cancel=[s[0] for s in cancel["scans"][1:]],
                confirmation=projected, debit=row["debit"], sample_sha256=digest(sample),
                declaration=dict(line=arg["line"], slots=arg["slots"]))


@cache
def _public():
    doc = history.report()
    routes = _routes(doc)
    stop = routes["initial"][-1]
    openings = list(_openings(doc["comparisons"], routes))
    flags = _messages(doc["comparisons"])
    controls = _offers(stop["before"])
    _, rows = service.collect()
    sample, = [r for r in random_inputs.cases().values() if r["script"] == SITE]
    independent = _decision(stop, rows[28], sample, operands.by_section()[SITE, 1])
    counts = dict(Counter(r["status"] for r in openings))
    require(counts == dict(same_input=4, different_input=2, no_selected_reply=2), "opening scope")
    evidence = dict(routes=routes, openings=openings, messages=flags, offers=controls, independent=independent)
    return serialize(dict(schema="stoneage.quest.request-event21-boundary.r1",
                          sources={m.NAME: m.BLOB for m in (split, history.flags, history.windows.openings,
                                                            service.other, service, operands)},
                          summary=dict(openings=counts, message_controls=len(flags), offer_controls=len(controls),
                                       original_selection_recorded=False, independent_event=independent["event"],
                                       extra_completed_input=[22], later_insertions=[2488, 2489]),
                          limits=dict(trials_joined=False, service_return=False, reward_observed=False,
                                      completion_22_observed=False, player_write=False, gameplay=False),
                          evidence_sha256=digest(evidence), **evidence))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else result["summary"]))
