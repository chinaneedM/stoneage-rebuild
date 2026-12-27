"""Compare eight held pairs to later, independently seeded service probes.

Even matching visible fields do not establish a carried callback or a return.
No service runs here. No intermediate changes are eligible for persistence.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_collections as items
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_roster as pets
from tools import stoneage_quest_request_service_decisions as base
from tools import stoneage_quest_request_service_variants as variants
from tools import stoneage_quest_request_team_checks as team
from tools import stoneage_quest_request_uncertain as region
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

DECLINED = (15, 16, 35, 44, 63, 64)
PAIRS = {
    15: (pets, pets.MAIN, 2, pets.MAIN, 0),
    16: (pets, pets.MAIN, 3, pets.MAIN, 1),
    35: (region, region.PET, 3, region.PET, 0),
    38: (region, region.HAND, 0, region.MAIL, 1),
    44: (quiz, quiz.ASK, 3, quiz.GIVE, 4),
    45: (items, items.PATHS[45], 1, items.PATHS[45], 0),
    63: (poru, poru.ASK[63], 3, poru.GIVE[63], 1),
    64: (poru, poru.ASK[64], 5, poru.GIVE[64], 0),
}
FIELDS = ("slots", "now", "end", "level", "field17")


def _same(a, b, message):
    require(serialize(a) == serialize(b), message)


@cache
def _owners():
    blocks = frozen_catalogue()["source_event_blocks"]
    result = {}
    for n, (source, p, i, q, j) in PAIRS.items():
        row = dict(number=n, blob=source.BLOB)
        for role, path, ordinal in (("request", p, i), ("accept", q, j)):
            b, = [b for b in blocks if b["raw_type"] == role.upper() and b["event_number"] == n]
            _same([b["script_path"], b["script_block_ordinal"]], [path, ordinal], "pair owner")
            row[role] = dict(script=path, ordinal=ordinal, group=1, section=b[base.SECTION])
        setters = [(b["script_path"], b["script_block_ordinal"]) for b in blocks
                   if n in b.get("end_set_flags", [])]
        require(setters == [(q, j)], "alternate completion declaration")
        result[str(n)] = row
    return serialize(result)


def _services():
    # Expand the 63 decision inputs once. The variants and the ordered team
    # controls use these very rows. Exclude the unrelated switch experiments.
    inputs = base.cases()
    doc = _load(base.NAME, base.BLOB)
    rebuilt, rows = base._package(inputs, doc["trials"])
    _same(rebuilt, doc, "decision receipt")
    controls = _load(variants.NAME, variants.BLOB)
    rebuilt, extra = variants._package(variants._variants(inputs, rows), variants.codec._expand(controls))
    _same(rebuilt, controls, "random controls")
    alt, = [r for r in extra if r["control"] == "supplied_38"]

    checks = _load(team.NAME, team.BLOB)
    fixed = [r for r in rows if r["stop"] == base.TEAM]
    require(len(fixed) == checks["summary"]["decision_groups"] == 12
            and checks["previous"][0] == base.BLOB and checks["carrier"] == CARRIER, "team source")
    wanted = {serialize(r["accept"]): k for k, r in json.loads(_owners()).items() if k != "45"}
    matched = [(wanted[key], r) for r in rows if (key := serialize(team._origin(r))) in wanted]
    decisions = dict(matched)
    require(len(matched) == len(decisions) == 7, "missing or duplicate paired confirmation")
    teams = {}
    for row, trials in zip(fixed, checks["observations"][:12], strict=True):
        key = serialize(team._origin(row))
        if key not in wanted:
            continue
        scans, roster = row["scans"], row["roster"]
        teams[wanted[key]] = [
            team._verify(row, tag, row["before"], roster, scans[-2][1:3], units,
                         scans[-1][1:3], [row["ordinal"], row["group"]], trial)
            for (tag, units), trial in zip(team._orders(roster), trials, strict=True)]
    require(set(decisions) == set(wanted.values()) and set(teams) == {"15", "16", "35"},
            "incomplete service coverage")
    return decisions, teams, alt


@cache
def _sources():
    decisions, teams, alt = _services()
    odd = region.load_report()["observations"]
    return serialize(dict(decisions=decisions, teams=teams, alternate=alt,
                          roster=pets.load_report()["observations"], region=odd,
                          quiz=quiz.load_report()["observations"]["trials"],
                          poru=poru.load_report()["observations"],
                          warp=items.load_report()["observations"]["45"]))


def _decision(owner, row):
    base.check_observation(row)
    _same(team._origin(row), owner["accept"], "foreign decision")
    n, scans = owner["number"], row["scans"]
    stop = base.TEAM if n in (15, 16, 35) else base.RANDOM if n == 38 else base.PET
    baseline = {15: [[74, 0, 15]], 16: [[191, 0, 30]], 35: [[221, 0, 25], [222, 0, 25]]}
    _same(row["roster"], baseline.get(n, []), "wrong confirmation roster")
    pages = 3 if n == 63 else 0
    _same([[s[0], s[3], s[4]] for s in scans],
          [[None, base.OFFER, "return"], [8, None, "return"]] +
          [[4 if i == 0 else 32, [0, 32, 430] if i < pages else base.FINAL, "return"]
           for i in range(pages + 1)] + [[1, None, stop]], "changed offer fork or page")
    require(row["stop"] == stop and "post" not in row and row["debit"] == "not_entered"
            and not any(any(s[5:]) for s in scans) and "AcceptDel" not in scans[-1][2],
            "inferred effect or service return")
    for scan in [scans[0], *scans[2:]]:
        _same([scan[1][-1], scan[2]["ExChangeManEventCheck"][-1]],
              [owner["accept"]["ordinal"], 1], "wrong final group")
    _same(scans[-1][2]["EventFile"], [1], "wrong confirmed group")
    return dict(before=row["before"], roster=row["roster"], decline=8,
                headers=[s[3] for s in scans if s[3]], replies=[s[0] for s in scans[2:]],
                stop=stop, trace_sha256=digest(scans))


def _transfer(owner, row, checks):
    controls = list(team._orders(row["roster"]))
    require(len(controls) == len(checks) == (7 if owner["number"] == 35 else 6), "team coverage")
    for (tag, units), trial in zip(controls, checks, strict=True):
        _same(team._origin(trial), owner["accept"], "foreign team check")
        _same([trial["case"], trial["before"], trial["initial"], trial["decision"], trial["final"]],
              [tag, row["before"], row["roster"], row["roster"], units], "changed team input")
        index = units.index(row["roster"][0])
        _same([trial["decision_selected"], trial["selected"], trial["results"], trial["stop"]],
              [[row["ordinal"], 1]] * 2 + [[0] * index + [1], team.TRANSFER], "wrong transfer stop")
        require("post" not in trial, "transfer did not return")
    return dict(stop=team.TRANSFER, controls=len(checks), baseline_sha256=checks[0]["trace_sha256"])


def _request(owner, ask):
    _same(ask["selected"][0], [owner["request"]["ordinal"], 1], "wrong request")
    require(ask["stop"] == "return" and ["take", owner["number"]] in
            [op for _, ops in ask["changes"] for op in ops], "missing request")
    return ask["post"]


def _offers(data, owner):
    n = owner["number"]
    if n in (15, 16):
        old = data["roster"][str(n)]
        _, _, _, code, bound = pets.CASES[n - 15]
        tags = ("above", "fifth")
        yield old["request"], [old["offers"][k] for k in tags], [pets._rosters(code, bound)[k] for k in tags]
    elif n == 35:
        old = data["region"]
        # Section 2 with 223/224 is a different, unnumbered offer.
        tags = ("both", "reverse")
        yield old["request35"], [old["offers35"]["221"][k] for k in tags], [region._rosters(221)[k] for k in tags]
    elif n == 44:
        for key in ("0", "14"):
            ask, first, repeat = data["quiz"][key]
            yield ask, [first, repeat], []
    else:
        old = data["poru"][str(n)]
        ask, revisit = (old["request"], old["active"]) if n == 63 else (old["preloaded"], old["ready"])
        _same([revisit["headers"], revisit["replies"], revisit["post"], revisit["changes"]],
              [[[4, 231]], [4], ask["post"], [] if n == 63 else [[0, [["take", 64]]]]],
              "changed interposed message")
        yield ask, [old["offer"]], []


def _declined(data, owner, decision):
    n = owner["number"]
    selected = [owner["accept"]["ordinal"], 1]
    comparisons = []
    for request, offers, rosters in _offers(data, owner):
        post = _request(owner, request)
        for offer in offers:
            if n == 44:
                _same([offer["selected"], offer["headers"], offer["replies"], offer["changes"],
                       offer["stop"]], [[selected, None], [[12, 235]], [8], [], "return"], "quiz decline")
            else:
                _same(offer["header"], base.OFFER, "not an offer")
                if n == 35:
                    require(offer["declined"] is True, "missing regional decline")
                    _same(offer["selected"], selected, "unnumbered offer")
                else:
                    _same([offer["section"], offer["declined_header"]], [selected, None], "decline")
            _same(offer["post"], offers[0]["post"], "inconsistent repeated decline")
        before = decision["before"]
        differences = [name for name, a, b in zip(FIELDS, post, before, strict=True)
                       if serialize(a) != serialize(b)]
        if rosters:
            _same(rosters[0], decision["roster"], "unrelated team baseline")
        comparisons.append(dict(request_post=post, declined_post=offers[0]["post"],
                                supplied_rosters=[list(map(list, units)) for units in rosters],
                                declines=len(offers), differences=differences))
    expected = {15: [[]], 16: [[]], 35: [["slots"]], 44: [[], ["slots"]], 63: [[]], 64: [["end"]]}
    _same([c["differences"] for c in comparisons], expected[n], "changed independent input")
    # Check full ordered states, not merely membership or the name of the changed field.
    for c in comparisons:
        _same(c["declined_post"], decision["before"] if n == 35 else c["request_post"], "offer drift")
    if n == 35:
        _same(comparisons[0]["request_post"], _post(Start(now=(35,))), "material already supplied")
        _same(decision["before"], _post(Start((2607,), (35,))), "regional delivery")
    elif n == 44:
        _same([r["request_post"] for r in comparisons],
              [_post(Start((2479,) * k + (2753,), (44,))) for k in (0, 14)], "quiz physical slots")
    elif n == 64:
        _same(comparisons[0]["request_post"], _post(poru.LOADED[64]), "missing END63")
        _same(decision["before"], _post(Start(poru.MATERIALS[64], (64,))), "altered independent flags")
    row = dict(owner, kind="offer_declined", comparisons=comparisons, confirmation=decision)
    if n == 64:
        row["empty_request_post"] = _request(owner, data["poru"]["64"]["request"])
        _same(row["empty_request_post"], _post(poru.ACTIVE[64]), "preloaded request used as empty")
    if n in (15, 16, 35):
        row["team"] = _transfer(owner, data["decisions"][str(n)], data["teams"][str(n)])
    return row


def _mail(data, owner, decision):
    old, alt = data["region"], data["alternate"]
    first, conflict = old["prefix"]
    _same(first["post"], _post(region.LETTER), "changed last safe prefix")
    bad = _request(owner, conflict)
    _same(bad, [[[5, 2697]], [37], [37], 50, 20], "overlap was repaired")
    _same(conflict["changes"], [[1, [["remove"], ["create"], ["insert"], ["take", 38],
                                    ["clear", 38], ["finish", 37]]]], "conflict order")
    _same(team._origin(alt), owner["accept"], "foreign variant")
    require("post" not in alt and alt["control"] == "supplied_38", "variant returned")
    _same([alt["selection"], alt["cleared"], alt["observed_remaining"]], [[1, 1], [], [[5, 2697]]],
          "altered variant")
    for tag, before in (("completed_37", decision["before"]), ("supplied_38", alt["before"])):
        r = old["independent"][tag]
        _same(before, _post(region.BOUNDARIES[tag]), "overlapping state reused")
        _same(r, dict(start=before, selected=[[1, 1]] * 2, headers=decision["headers"], decline=True,
                      replies=decision["replies"], stop=base.RANDOM), "wrong independent stop")
    return dict(owner, kind="conflicting_flags", safe_prefix=first["post"], rejected=bad,
                confirmation=decision, alternate=dict(alt, stop=old["independent"]["supplied_38"]["stop"]))


def _warp(data, owner):
    old = data["warp"]
    initial = _request(owner, old["request"])
    _same(initial, _post(items.subset(45, 1)), "wrong issued material")
    sources = [("complete", items.subset(45, 31), old["matrix"]["31"])]
    sources.extend((tag, state, old["controls"][tag]) for tag, state, _ in items.controls(45)
                   if tag in ("without_flag", "full_delivery", "duplicate", "delivery_factory", "delivery_insert"))
    trials = []
    for tag, state, r in sources:
        items._check_service(r, tag)
        before = _post(state)
        slots = [slot for wanted in items.ITEMS[45] for slot, item in before[0] if wanted == item]
        _same(r["cleared"], slots, "warp removal order")
        _same(r["selected"], [[owner["accept"]["ordinal"], 1]] * 2, "warp decision owner")
        require("post" not in r and before != initial, "warp joined to request")
        trials.append(dict(case=tag, before=before, **r))
    require(len(trials) == 6 and sum(not t["inserted"] for t in trials) == 2, "warp controls")
    return dict(owner, kind="service_stop", request_post=initial, trials=trials)


def _review(data):
    rows = []
    for key, owner in json.loads(_owners()).items():
        if owner["number"] == 45:
            rows.append(_warp(data, owner))
            continue
        decision = _decision(owner, data["decisions"][key])
        rows.append(_mail(data, owner, decision) if owner["number"] == 38 else _declined(data, owner, decision))
    by_number = {r["number"]: r for r in rows}
    require(len(rows) == len(by_number) == len(PAIRS) and set(by_number) == set(PAIRS), "pair scope")
    require(by_number[15]["team"]["baseline_sha256"] == by_number[35]["team"]["baseline_sha256"]
            and by_number[15]["accept"] != by_number[35]["accept"], "lost trace collision")
    classes = {kind: sorted(r["number"] for r in rows if r["kind"] == kind)
               for kind in ("offer_declined", "conflicting_flags", "service_stop")}
    _same(classes, dict(offer_declined=DECLINED, conflicting_flags=[38], service_stop=[45]), "changed census")
    stops = Counter()
    for row in rows:
        if "team" in row:
            stops[row["team"]["stop"]] += row["team"]["controls"]
        elif "trials" in row:
            stops.update(r["stop"] for r in row["trials"])
        else:
            stops[row["confirmation"]["stop"]] += 1
            if "alternate" in row:
                stops[row["alternate"]["stop"]] += 1
    declines = sum(c["declines"] for r in rows for c in r.get("comparisons", []))
    require(declines == 12 and stops == {team.TRANSFER: 19, base.PET: 3, base.RANDOM: 2, items.SERVICE: 6},
            "boundary controls")
    return dict(schema="stoneage.quest.request-pair-stops.r1", carrier=CARRIER, classes=classes,
                counts=dict(pairs=len(rows), earlier_declines=declines, independent_stops=dict(stops),
                            verified_service_returns=0, new_same_sequence=0),
                sources=[base.BLOB, team.BLOB, variants.BLOB],
                limits=dict(confirmation_joined=False, award=False, transfer=False, rollback=False,
                            player_write=False, gameplay_enabled=False),
                entries=sorted(rows, key=lambda r: r["number"]))


def report():
    return _review(json.loads(_sources()))


def summary():
    result = report()
    del result["entries"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    print(serialize(report() if parser.parse_args().details else summary()))
