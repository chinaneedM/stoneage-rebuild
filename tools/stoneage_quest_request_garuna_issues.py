"""Compare event 25 and 26 issue controls without borrowing MESSAGE writes."""
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_issue_openings as openings
from tools import stoneage_quest_request_material_contacts as materials
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _compare(window, step, raw):
    n = window["number"]
    selected = [8, window["group"]]
    require(step["source"] == garuna.NAME and step["script"] == window["script"]
            and digest(raw) == step["trace"] and _same(raw["selected"][0], selected)
            and _same(step["selected"], selected) and raw["stop"] == "return"
            and all(_same(step[k], raw[k]) for k in ("changes", "requested", "inserted", "post", "replies")),
            "changed numeric control")
    before = step["before"]
    require(_same(window["before"], [[], [], [22+window["group"]], 1, 20])
            and window["field30"] is None and window["has_same_input"] is False
            and _same(before[3:], [31, 20]), "different level control")
    differences = [k for k, a, b in zip(openings.FIELDS[:5], window["before"], before, strict=True)
                   if not _same(a, b)]
    pos = step["position"]
    recorded = [w for w in window["issues"] if _same(w["position"], pos) and w["source"] == garuna.NAME]
    route = pos[1] == "routes"
    require(len(recorded) == int(route) and (not route or (step["trace"] == recorded[0]["trace"]
            and _same(before, recorded[0]["before"]))), "changed primary route")
    control = "route" if route else pos[-1]
    expected = {"route": "taken", "no_2414": "taken", "0_factory": "factory", "0_insert": "insert",
                "full": "full", "abandon": "abandon"}
    require(control in expected, "unknown control")
    case = expected[control]
    same_header = _same([0, *raw["headers"][0]], window["header"])
    require(same_header == (case != "abandon") and "level" in differences, "unexpected opening")
    item = 2499 if n == 25 else 2500
    if case == "taken":
        slot = 6 if route else 5
        require(_same(before[0], [[5, 2414]] if route else [])
                and _same(raw["changes"], [[1, [["create"], ["insert"], ["take", n]]]])
                and _same(raw["requested"], [item]) and _same(raw["inserted"], [slot])
                and _same(raw["post"], [[*before[0], [slot, item]], [n], *before[2:]]),
                "different take or physical issue")
    elif case == "abandon":
        require(_same(before[1], [n]) and _same(raw["post"][1], [])
                and _same(raw["changes"], [[1, [["clear", n], ["field17", 19]]]]), "wrong withdrawal")
    else:
        ops = {"factory": [["create"]], "insert": [["create"], ["insert"]], "full": []}[case]
        require(_same(raw["changes"], [[1, ops]] if ops else []) and _same(before, raw["post"])
                and not raw["inserted"] and (case == "full") == (len(before[0]) == 15),
                "different failed issue")
    return dict(**{k: step[k] for k in ("source", "position", "before", "trace", "post", "requested",
                                        "inserted", "changes", "replies")}, blob=garuna.BLOB,
                control=control, outcome=case, indexed=route, same_header=same_header,
                same_input=not differences, differences=differences)


def _reassertions(samples):
    for sample in samples:
        for s in sample["contacts"]:
            if s["source"] not in (materials.history.credits.NAME, materials.history.flags.NAME):
                continue
            for phase, ops in s["changes"]:
                for op in ops:
                    if op not in (["take", 25], ["take", 26]):
                        continue
                    n = op[1]
                    require(_same(phase, 0) and s["replies"] is None and s["selected"][0] in (2, 4, 7)
                            and _same(s["header"], [0, 4, 231]) and n in s["before"][1]
                            and _same(s["post"][1:], s["before"][1:]), "different MESSAGE reassertion")
                    yield dict(number=n, **{k: s[k] for k in ("source", "position", "trace", "script",
                                                              "selected", "header", "before", "post")})


def _join(windows, samples, doc):
    targets = {(e["script"], e["group"]): e for e in windows if e["number"] in (25, 26)}
    require(len(targets) == 4 and [r["position"][-1] for r in targets.values()] == [40, 43, 71, 74],
            "different issue group order")
    rows = {key: dict(r, replies=[]) for key, r in targets.items()}
    seen = set()
    for sample in samples:
        for s in sample["contacts"]:
            if s["source"] != garuna.NAME or not s["selected"] or s["selected"][0] != 8:
                continue
            group = s["selected"][1]
            key = s["script"], group
            if key not in targets:
                continue  # Other scripts also have ordinal 8.
            pos = s["position"]
            require(serialize(pos) not in seen, "reused control")
            seen.add(serialize(pos))
            rows[key]["replies"].append(_compare(targets[key], s, _at(doc, pos)))
    for r in rows.values():
        expected = {"route"}
        if (r["number"], r["group"]) in ((25, 1), (26, 2)):
            expected.update(("full", "abandon", "no_2414", "0_factory", "0_insert"))
        require({v["control"] for v in r["replies"]} == expected and len(r["replies"]) == len(expected),
                "missing trial")
    return list(rows.values())


@cache
def _public():
    parent, history = openings.report(), materials.report()
    samples = history["samples"]
    rows = _join(parent["entries"], samples, garuna.load_report())
    repeated = list(_reassertions(samples))
    replies = [w for r in rows for w in r["replies"]]
    require(len(repeated) == 8 and len({(s["source"], serialize(s["position"])) for s in repeated}) == 8,
            "incomplete independent MESSAGE records")
    summary = dict(groups=len(rows), replies=len(replies), indexed=sum(w["indexed"] for w in replies),
                   same_input=sum(w["same_input"] for w in replies), same_header=sum(w["same_header"] for w in replies),
                   outcomes=dict(Counter(w["outcome"] for w in replies)), reasserted=len(repeated))
    return serialize(dict(schema="stoneage.quest.request-garuna-issues.r1",
                          sources=dict(openings=parent["sha256"], contacts=history["sha256"], garuna=garuna.BLOB),
                          summary=summary, entries=rows, reassertions=repeated, sha256=digest([rows, repeated]),
                          limits=dict(level_one_confirmed=False, initial_items_earned=False,
                                      player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("summary", "sha256")}))
