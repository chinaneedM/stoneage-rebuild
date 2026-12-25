"""Close the one-request/one-accept census without inflating runtime coverage."""
from collections import Counter
import json

from tools import stoneage_quest_request_fixed_coverage as fixed
from tools import stoneage_quest_request_other_lab as guarded
from tools import stoneage_quest_request_quiz_lab as quiz
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_relay_lab as relay_lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_index import request_index

KINDS = {"same_sequence": 16, "independent_input": 4, "offer_declined": 6,
         "service_stop": 1, "conflicting_flags": 1}


def _additional():
    trace = relay.replay_steps()
    trials = relay_lab.lab_report()
    require(trials["site_combinations"] == 8 and trials["terminal"]["end"] == [4,32,33,34],
            "desk choices")
    for i,n in enumerate((32,33,34)):
        ask, hand = trace[2*i:2*i+2]
        require(ask["event"] == hand["event"] == n and n in ask["post_now"]
                and n in hand["post_end"] and n not in hand["post_now"], "relay handoff")
        yield n, ask["ordinal"], hand["ordinal"], "same_sequence", relay.BLOB

    odd, poru = guarded.u.load_report()["observations"], guarded.p.load_report()["observations"]
    lab = guarded.report()["profiles"]
    ask = odd["request35"]
    both = odd["offers35"]["221"]["both"]
    require(ask["post"][1] == [35] and both["declined"] and both["post"][1] == [35]
            and both["post"][0] == [[5,2607]], "region offer input")
    yield 35, ask["selected"][0][0], both["selected"][0], "offer_declined", guarded.u.BLOB

    prefix, bad = odd["prefix"]
    stop = odd["independent"]["supplied_38"]
    require(bad["post"][1] == bad["post"][2] == [37]
            and lab["shared"] == dict(outcomes=["returned", "overlap"], post=prefix["post"])
            and stop["stop"] == guarded.u.RANDOM and "post" not in stop, "overlap or random stop")
    yield 38, bad["selected"][0][0], stop["selected"][0][0], "conflicting_flags", guarded.u.BLOB

    q = quiz.quiz.load_report()["observations"]["trials"]["0"]
    floors = quiz.report()["profiles"]
    require({v["floor"] for v in floors.values()} == {810,850} and all(v["declined"] == 2 for v in floors.values())
            and q[0]["post"] == q[1]["post"] == q[2]["post"] and q[0]["post"][1] == [44],
            "multi-location offer")
    yield 44, q[0]["selected"][0][0], q[1]["selected"][0][0], "offer_declined", quiz.quiz.BLOB

    for n in (63,64,65):
        d = poru[str(n)]
        require(n in d["request"]["post"][1], "missing request")
        if n == 65:
            offer = d["independent"]
            require(lab["both"]["post"] == offer["post"] and 65 in offer["post"][2]
                    and lab["empty"]["outcomes"][-1] == "service", "unsupported material supply")
            section, kind = offer["selected"][0][0], "independent_input"
        else:
            offer = d["offer"]
            require(offer["post"] == d["request" if n == 63 else "preloaded"]["post"]
                    and offer["declined_header"] is None and n in offer["post"][1], "offer changed state")
            section, kind = offer["section"][0], "offer_declined"
        yield n, d["request"]["selected"][0][0], section, kind, guarded.p.BLOB


def _combine(catalogue, places, base, additional):
    pairs = {p["number"]: p for p in places["pairs"]}
    require(len(pairs) == len(places["pairs"]) == 28 and digest(places) == base["site_sha256"],
            "pair denominator")
    tags = {}
    for row in base["rows"]:
        n = row["number"]
        require(n not in tags and pairs[n]["qualification"] == "unique_fixed", "wrong fixed class")
        tags[n] = row["kind"], row["blob"]
    for n, request, accept, kind, blob in additional:
        require(type(n) is type(request) is type(accept) is int and n not in tags
                and n in pairs and pairs[n]["qualification"] != "unique_fixed"
                and (request, accept) == (pairs[n]["request"]["ordinal"], pairs[n]["accept"]["ordinal"]),
                "incorrect endpoint")
        tags[n] = kind, blob
    require(set(tags) == set(pairs) and Counter(k for k,_ in tags.values()) == KINDS, "incomplete census")
    rows, pending = [], {"multiple": [], "no_same_number_accept": []}
    seen = set()
    for group in catalogue["groups"]:
        n = group["event_number"]
        require(type(n) is int and n >= 0 and n not in seen, "repeated number")
        seen.add(n)
        if group["status"] != "one_each":
            require(n not in tags and group["status"] in pending, "overlapping class")
            pending[group["status"]].append(n)
            continue
        require(n in tags, "missing case")
        pair = pairs[n]
        for role in ("request", "accept"):
            r = pair[role]
            require(group[role+"_keys"] == [[r["path"], r["ordinal"]]], "catalogue key drift")
        rows.append(dict(number=n, location=pair["qualification"], kind=tags[n][0], blob=tags[n][1],
                         closed=[pair[k]["closed"] for k in ("request","accept")]))
    summary = catalogue["summary"]
    require(len(rows) == 28 and len(seen) == summary["event_numbers"] == 52
            and [len(v) for v in pending.values()] == [13,11]
            and summary["requests"] == summary["numbered_requests"] + summary["explicit_minus_one"] == 81
            and summary["explicit_minus_one"] == 23, "catalogue denominator")
    return dict(schema="stoneage.quest.request-pair-coverage.r1", pairs=rows, classes=dict(KINDS),
                others=pending, minus_one_sections=23, catalogue_blob=catalogue["catalogue_blob"],
                limits=dict(all_numbered=False, all_locations=False, all_rewards=False, all_routes=False,
                            official_version=False, player_write=False, runtime_enabled=False, stage_frozen=False))


def report():
    return _combine(request_index(), fixed.sites.site_report(), fixed.report(), _additional())


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
