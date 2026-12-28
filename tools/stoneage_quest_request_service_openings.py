"""Trace interrupted ACCEPT observations back to their exact opening and call boundary.

The button-8 scan forks from the offer. It is not a step on the confirmation
path. Slot callbacks before a stop cannot stand in for a returned actor.
"""
from collections import Counter

from tools import stoneage_quest_request_carried_stops as carried
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_opening_outcomes import materials, service
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_exchange_audit import require

OWNER = ("script", "ordinal", "group", "section", "header", "before")
WARP = ["observations", "45", "controls", "without_flag"]


def _decision(e, witness, opening, doc, rows):
    path = witness["position"]
    require(type(path) is list and len(path) == 2 and path[0] == "trials"
            and type(path[1]) is int and 0 <= path[1] < len(rows), "decision address")
    i = path[1]
    row, trial = rows[i], doc["trials"][i]
    service.check_observation(row, position=i)
    require(all(_same(e[k], row[k]) for k in OWNER) and row["source"] == "paired"
            and not row["roster"] and e["field30"] is None, "different decision owner")
    scans = row["scans"]
    require(_same(trial, [scans, row["reads_sha256"]]), "decision payload")
    first, side, *continuation = scans
    require(_same(opening, [[row["ordinal"], row["group"]], first[3], first[1],
                            first[2]["ExChangeManEventCheck"]])
            and _same(first[0], None) and _same(side, [8, [], {}, None, "return", [], [], []]),
            "different initial scan or refusal fork")
    final = continuation[-1]
    keys = [s[0] for s in continuation]
    require(_same(keys, [4] + [32] * (len(keys)-2) + [1]) and
            all(s[4] == "return" for s in scans[:-1]) and final[4] == row["stop"]
            and row["stop"] in (service.RANDOM, service.PET) and "post" not in row
            and row["debit"] == "not_entered" and _same(final[5:], [[], [], []]),
            "decision crossed the service boundary")
    expected = dict(source=service.NAME, blob=service.BLOB, position=path, trace=digest(row),
                    status="service_stop", stop=row["stop"], replies=keys, side_decline=True)
    if "site" in e:
        expected["debit"] = row["debit"]
    require(_same(witness, expected), "different decision witness")
    return dict(scans=len(scans), trial_sha256=digest(trial), reads_sha256=row["reads_sha256"],
                headers=[first[3]] + [s[3] for s in continuation[:-1]], side_decline=True,
                last_checks=final[2], calls=final[5], cleared=final[6], retired=final[7])


def _warp(e, witness, row):
    actor, = (s for tag, s, fault in materials.controls(45) if tag == WARP[-1] and not fault)
    require(e["script"] == materials.PATHS[45] and e["field30"] is None
            and _same(e["number"], 45) and _same(_post(actor), e["before"])
            and _same(e["header"], service.OFFER) and _same([e["ordinal"], e["group"]], [0, 1]),
            "different warp owner")
    expected = dict(source=materials.NAME, blob=materials.BLOB, position=WARP, trace=digest(row),
                    status=outcomes._outcome(e, row))
    expected.update({k: row[k] for k in ("selected", "replies", "stop", "requested", "cleared", "inserted")})
    require(_same(witness, expected) and row["decline"] is True and row["stop"] == materials.SERVICE
            and _same(row["calls"], [["remove"]]*5 + [["create"], ["insert"], ["clear", 45], ["finish", 45]]),
            "different warp calls or witness")
    return dict(headers=row["headers"], side_decline=True, calls=row["calls"],
                cleared=row["cleared"], requested=row["requested"], inserted=row["inserted"])


def _carried(entries):
    """Keep all five alternate starts, including the three different physical inputs."""
    trials = carried._verify(carried._load(carried.NAME, carried.BLOB))["trials"]
    result = []
    for name, n, _, start, _, path in carried._inputs():
        trial = trials[name]
        b = trial["boundary"]
        require(_same(_post(start), trial["start"]) and _same(trial["contacts"][-1]["post"], b["before"])
                and b["declined"] is True and "post" not in b, "broken carried prefix")
        e, = (e for e in entries if e["script"] == path and e["number"] == n
              and _same([e["ordinal"], e["group"]], b["selected"][0])
              and _same(e["header"], b["headers"][0]))
        diffs = [k for k, x, y in zip(outcomes.FIELDS, [*e["before"], e["field30"]],
                                      [*b["before"], None], strict=True) if not _same(x, y)]
        pre = e["prefix"]
        require(all(_same(e[k], b[k]) for k in ("stop", "replies"))
                and _same(pre["headers"], b["headers"]), "different carried service")
        if not diffs:
            require(all(_same(pre.get(k, []), b[k]) for k in ("calls", "cleared", "inserted", "requested")),
                    "different same-input callback")
        result.append(dict(index=e["index"], name=name, position=["trials", name, "boundary"],
                           trace=digest(b), differs=diffs, before=b["before"], cleared=b["cleared"],
                           replies=b["replies"], stop=b["stop"]))
    return result


def report():
    prior = outcomes.report(status="service_stop")
    require(prior["scope_sha256"] == outcomes.ROWS_SHA256, "different opening baseline")
    windows = outcomes.openings.collect()["openings"]
    doc, rows = service.collect()
    warp = materials.load_report()["observations"]["45"]["controls"]["without_flag"]
    entries = []
    for e in prior["entries"]:
        w, = e["witnesses"]
        prefix = (_decision(e, w, windows[e["index"]], doc, rows) if w["source"] == service.NAME
                  else _warp(e, w, warp))
        entries.append(dict(**{k: e[k] for k in ("index", "number", *OWNER, "field30")},
                            **{k: w[k] for k in ("source", "blob", "position", "trace", "stop", "replies")},
                            prefix=prefix, service_return_observed=False, post_observed=False))
    carried_rows = _carried(entries)
    trials = [e["prefix"] for e in entries if e["source"] == service.NAME]
    summary = dict(inputs=len(entries), stops=dict(Counter(e["stop"] for e in entries)),
                   decision_trials=len(trials), decision_scans=sum(t["scans"] for t in trials),
                   distinct_trial_payloads=len({t["trial_sha256"] for t in trials}),
                   carried_inputs=len(carried_rows), carried_same=sum(not c["differs"] for c in carried_rows),
                   service_returns=0, verified_post_states=0)
    sources = dict(openings=outcomes.openings.BLOB, outcomes=prior["sha256"], decisions=service.BLOB,
                   collections=materials.BLOB, carried=carried.BLOB)
    return dict(schema="stoneage.quest.request-service-openings.r1", sources=sources, summary=summary,
                entries=entries, carried=carried_rows, sha256=digest([entries, carried_rows]),
                limits=dict(award=False, rollback=False, completion=False, player_write=False))


if __name__ == "__main__":
    data = report()
    print(serialize(dict(schema=data["schema"], summary=data["summary"], sha256=data["sha256"])))
