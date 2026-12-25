"""Verify the public handoff observations and replay only the pinned upstream inputs.

The evidence is tied to one PC carrier. No character data or map is imported.
Controlled parameters, original windows, and the old model remain separate.
"""
from collections import Counter
import json

from tools.stoneage_local_runtime_save import encode_local_runtime_save
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_fixture import confirm, fixture, propose
from tools.stoneage_quest_exchange_handoff_items import verify as verify_items
from tools.stoneage_quest_exchange_handoff_probe import inventory, slots, vectors
from tools.stoneage_quest_exchange_handoff_sources import (
    SITE_BLOB, SITE_RECEIPT, cases, source_report,
)
from tools.stoneage_quest_exchange_lab import CONTRACT, SLOT, Trial
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_reconcile import CONFLICT, MISSING, REPLAY, sample_index
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_window import check_scans, passive

NAME = "STONEAGE-QUEST-EXCHANGE-HANDOFF-20261225.json"
COLUMNS = ["tag", "scans", "masks", "stop", "declined", "deletion_flags", "cleared",
           "requested", "inserted", "grant", "outer", "post"]
LIMITS = dict(native_flags=False, native_inventory=False, live_presence=False, route=False,
              downstream_replay=False, player_write=False, completion=False)


def _scan(phase):
    checks = phase["checks"]
    result = phase["returns"].get("ExChangeManEventCheck", [])
    require(len(checks) == len(result) and set(result) <= {-1, 1}, "unexpected scan")
    # Zero-based section. Null means no scan and -1 means no match.
    return (checks[-1] if result[-1] > 0 else -1) if checks else None


def _row(tag, trace):
    phases = trace["phases"]
    last = phases[-1]
    require(last["header"] is None and all(p["stop"] == "return" for p in phases[:-1]),
            "unfinished interaction")
    masks = [p["header"][1] for p in phases[:-1]]
    require([p["response"] for p in phases] == [None] + [4 if m == 12 else m for m in masks],
            "wrong reply order")
    decline = trace["decline"]
    if decline:
        require(decline["response"] == 8 and decline["stop"] == "return"
                and not any(decline[k] for k in ("header", "cleared", "retired", "requested", "inserted")),
                "decline effect")
    def status(name):
        values = last["returns"].get(name, [])
        require(values in ([], [0], [1]), "ambiguous return")
        return values[0] if values else None
    return [tag, list(map(_scan, phases)), masks, last["stop"], decline is not None,
            last["deletion_flags"], last["cleared"], last["requested"], last["inserted"],
            status("EventAddItem"), status("AcceptDel"), trace["post"]]


def _project(case, raw):
    require(raw.keys() == {t for t, *_ in vectors(case)}, "probe coverage")
    original = {k: v for k, v in raw.items() if k != "control"}
    flags = {tuple(f) for v in original.values() for p in v["phases"] for f in p["flags"]}
    return dict(path=case.path, ordinal=case.ordinal, section_sha256=case.section_sha,
                original_sha256=digest(original), control_sha256=digest(raw["control"]),
                zeroed_flag_queries=list(map(list, sorted(flags))),
                baseline=raw["baseline"],
                original=[_row(k, original[k]) for k in sorted(original)],
                break_control=_row("control", raw["control"]))


def _link(count, pair):
    first, second = pair
    return dict(count=count, sha256=digest(pair), upstream=_row("upstream", first),
                downstream=_row("downstream", second), reopen=_scan(second["reopen"]))


def _fields(row):
    return dict(zip(COLUMNS, row, strict=True))


def _legacy(case, ids, control):
    """Re-run each old section with the same initial order at each bound CREATE."""
    compared = []
    for site in case.sites:
        session = fixture(case, site)
        visible = {site.key}
        offer = propose(case, site, session, visible)
        require(offer and offer.branch == 1, "legacy branch")
        after, status = confirm(case, site, session, visible, offer, confirmed=True)
        def carried(player):
            return [[s.value + 5, v.template_id.value] for s, v in
                    sorted(player.inventory.items(), key=lambda x: x[0].value)]
        require(status == "settled" and carried(session.player_state) == slots(inventory(ids))
                and carried(after.player_state) == control["post"]
                and [s.value + 5 for s in offer.remove] == control["cleared"]
                and [s.value + 5 for s in offer.insert] == control["inserted"], "legacy effect")
        compared.append(list(site.key))
    return compared


def _fallback(case, present):
    """Only the five observed paths, with the flag-query substitutes set to zero."""
    if case.report == "11":
        if {2503, 2504} <= present:
            return 1
        if 2414 in present:
            return 12 if case.path.endswith("ev3") else 14
    elif case.report == "16" and 2464 in present:
        return 0
    elif case.credit[0] == 1984:
        if 2401 in present:
            return 0
        if 1984 in present:
            return 1
    elif case.credit[0] == 1264:
        return 1
    return -1


def _check_case(case, record):
    require((record["path"], record["ordinal"], record["section_sha256"]) ==
            (case.path, case.ordinal, case.section_sha), "window binding")
    rows = [_fields(r) for r in record["original"]]
    require([r["tag"] for r in rows] == sorted(t for t, *_ in vectors(case) if t != "control"),
            "missing, duplicate or mixed vector")
    original = {r["tag"]: r for r in rows}
    control = _fields(record["break_control"])
    require(control["tag"] == "control" and record["control_sha256"] != record["original_sha256"],
            "control identity")
    baseline = record["baseline"]
    require(_fields(_row("baseline", baseline)) == original["baseline"], "baseline projection")
    masks = [32, 12, 1] if case.report == "11" else [12, 1]
    chosen = [case.ordinal] + ([None] if case.report == "11" else []) + [case.ordinal] * 2
    reopened = {2464: 0, 1984: 1}.get(case.credit[0], case.ordinal)
    first, *_, decision, last = baseline["phases"]
    for phase, repeat in ((first, 2), (decision, 1), (last, 2)):
        require(check_scans(phase, repeat) == [case.ordinal, 1], "baseline prefix")
    require(all(passive(p) for p in baseline["phases"][:-1] + [baseline["decline"]]),
            "early effect")
    # Two MESSAGE openings call AcceptDel, without any inventory callbacks.
    require(not any(baseline["reopen"][k] for k in ("cleared", "retired", "requested", "inserted"))
            and check_scans(baseline["reopen"], 2) == [reopened, 1]
            and baseline["reopen"]["header"][1] == (4 if reopened != case.ordinal else masks[0]),
            "reopen selection")
    ids = next(vectors(case))[1]
    compared = _legacy(case, ids, control)
    reward = case.credit[0]
    for tag, items, change, failure in vectors(case):
        altered = tag == "control"
        row = control if altered else original[tag]
        before = dict(change[1] if change else inventory(items))
        present = {n for n, q in before.values()}
        earlier = (reward == 2464 and reward in present) or (reward == 1984 and bool(present & {2401, 1984}))
        eligible = set(ids) <= present and not earlier
        require(row["declined"] == (12 in row["masks"]) and row["masks"] in ([], [4], masks)
                and len(row["scans"]) == 1 + len(row["masks"])
                and row["stop"] == ("return" if row["masks"] else "_rand"), "window path")
        if not eligible:
            require(not any(row[k] for k in ("requested", "inserted", "cleared", "deletion_flags"))
                    and row["grant"] is row["outer"] is None and row["post"] == slots(before),
                    "ineligible effect")
            fallback = _fallback(case, present)
            if change:
                cut = -1 if change[0] == 1 else -2
                expected = chosen[:cut] + [fallback] * -cut
                require(row["masks"] == masks and row["scans"] == expected, "stale scan")
            else:
                require(row["scans"] == ([-1] if fallback == -1 else [fallback, None])
                        and row["masks"] == ([] if fallback == -1 else [4]), "initial fallback")
            continue
        cleared = [k for k, (v, _) in before.items() if altered and v in dict(case.debit)]
        for k in cleared:
            del before[k]
        inserted = []
        if failure is None and len(before) < 15:
            dest = min(set(range(5, 20)) - before.keys())
            before[dest] = reward, 1
            inserted.append(dest)
        require(row["masks"] == masks and row["scans"] == chosen
                and row["deletion_flags"] == [int(altered)] and row["cleared"] == cleared
                and row["requested"] == [reward] and row["inserted"] == inserted
                and row["post"] == slots(before) and row["outer"] == 1
                and row["grant"] == int(bool(inserted)), "unexpected result")
    return compared


def review(lab, target, pair, link):
    """Read-only join of a reloaded precursor to one contested downstream site.

    Player position is the synthetic upstream neighbour. No walk, teleport,
    downstream Step, or save operation is implied by this join.
    """
    sample, session = lab.sample, lab.snapshot.session
    site, pos = sample.site, session.player_position
    require(encode_local_runtime_save(lab.snapshot) == lab.store.load(SLOT)
            and session.contract_id == CONTRACT and all(
                s == v.slot and v.view == {"fixture": CONTRACT}
                for s, v in session.player_state.inventory.items()), "unverified persisted inventory")
    require(type(target) is tuple and len(target) == 2 and type(target[1]) is int,
            "invalid target key")
    downstream, = [s for s in cases()[-1].sites if list(s.key) == pair["downstream_key"]]
    require(target == downstream.key and list(site.key) == pair["upstream_key"]
            and site.floor == downstream.floor == pair["floor"] == pos.floor_id
            and [site.x, site.y] == pair["upstream_xy"]
            and [downstream.x, downstream.y] == pair["downstream_xy"]
            and (pos.x, pos.y) == (site.x + 1, site.y), "mismatched pair")
    carried = [[s.value + 5, v.template_id.value] for s, v in session.player_state.inventory.items()]
    first, second = _fields(link["upstream"]), _fields(link["downstream"])
    require(sample.decision == REPLAY and sample.ids == (2446,) * link["count"]
            and first["post"] == carried == [[5, 2449]] and second["requested"] == [1264]
            and not second["cleared"] and second["post"] == [[5, 2449], [6, 1264]],
            "unsupported handoff")
    return CONFLICT


def _reload(pair, link):
    key, target = tuple(pair["upstream_key"]), tuple(pair["downstream_key"])
    sample = sample_index()[key, (2446,) * link["count"]]
    with Trial(sample) as lab:
        last = lab.respond(key, lab.open(key), 4)
        require(lab.respond(key, last, 1) == "replayed", "precursor not committed")
        lab.reload()
        saved = lab.store.load(SLOT)
        require(saved != lab.initial and review(lab, target, pair, link) == CONFLICT,
                "unexpected persisted handoff")
        require(lab.respond(key, last, 1) == lab.open(target) == "stale"
                and lab.pending is None and lab.store.load(SLOT) == saved, "lab isolation")


def _overlay(records):
    old = _load(SITE_RECEIPT, SITE_BLOB)["matrix"]["rows"]
    decisions = Counter(r["decision"] for r in old)
    changes = []
    for case, record in zip(cases(), records, strict=True):
        sites = _check_case(case, record)
        prior, = [r for r in old if (r["path"], r["ordinal"]) == (case.path, case.ordinal)]
        require(prior["decision"] == MISSING and prior["sites"] == sites, "prior evidence changed")
        decisions[MISSING] -= 1
        decisions[CONFLICT] += 1
        changes.append(dict(path=case.path, ordinal=case.ordinal, sites=sites, decision=CONFLICT))
    require(decisions == {MISSING: 24, CONFLICT: 18, REPLAY: 5, "ack_only": 3, "no_accept": 1},
            "section accounting")
    return dict(changes=changes, counts=dict(decisions))


def _summarize(report):
    records = report["windows"]
    overlay = _overlay(records)
    pairs = report["sources"]["q28_pairs"]
    links = report["links"]
    require([r["count"] for r in links] == report["sources"]["upstream"]["observed_counts"],
            "missing precursor count")
    baseline, = [r for r in records[-1]["original"] if r[0] == "baseline"]
    for link in links:
        require(link["upstream"] == ["upstream", [0, 0, 0], [12, 1], "return", True, [0],
                                    list(range(5, 5 + link["count"])), [2449], [5], 1, 1, [[5, 2449]]]
                and link["downstream"] == ["downstream"] + baseline[1:]
                and link["reopen"] == 0, "chain projection")
        for pair in pairs:
            _reload(pair, link)
    rows = [_fields(r) for v in records for r in v["original"]]
    return dict(overlay=overlay, original=len(rows), controls=len(records),
                configurations=sum(len(c.sites) for c in cases()),
                decline_forks=sum(r["declined"] for r in rows),
                removed_before_response=sum(r["tag"].startswith("remove-") for r in rows),
                requests=sum(bool(r["requested"]) for r in rows),
                inserted=sum(bool(r["inserted"]) for r in rows),
                failed_grant_with_outer_one=sum(r["outer"] == 1 and r["grant"] == 0 for r in rows),
                cleared=sum(bool(r["cleared"]) for r in rows),
                inherited=len(links), reloads=len(links) * len(pairs))


def collect(items, rows, links):
    verify_items(items)
    report = dict(schema="stoneage.quest.exchange.handoff.r1", sources=source_report(),
                  items=items, columns=COLUMNS, limits=LIMITS,
                  windows=[_project(c, r) for c, r in zip(cases(), rows, strict=True)],
                  links=[_link(int(n), links[n]) for n in sorted(links, key=int)])
    report["summary"] = _summarize(report)
    return report


def verify(report):
    require(report["schema"] == "stoneage.quest.exchange.handoff.r1"
            and report["columns"] == COLUMNS and digest(report["limits"]) == digest(LIMITS)
            and digest(report["sources"]) == digest(source_report()), "source or scope changed")
    verify_items(report["items"])
    summary = _summarize(report)
    require(digest(report["summary"]) == digest(summary), "summary drift")
    return summary


def load_report():
    return _load(NAME, "8e1ea74dabee2c2a4936be31d72ca1e8d75f5d4e")


if __name__ == "__main__":
    print(json.dumps(verify(load_report()), sort_keys=True, indent=1))
