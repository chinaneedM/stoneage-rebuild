"""Reconcile each PC item-only section with the exact retained observations.

Only the original window projections can enter the isolated replay. Fixed
CREATE positions identify test sites, not reachability on a playable map.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from functools import cache
import json
from types import MappingProxyType

from tools.stoneage_quest_exchange_audit import Case, Site, audit, frozen_catalogue, require
from tools.stoneage_quest_exchange_initialization import read as read_pinned
from tools.stoneage_quest_exchange_fixture import confirm, fixture, propose, unit
from tools.stoneage_quest_exchange_outcomes import BOUNDARIES, SHA256, WINDOWS, Outcome, load_outcomes
from tools.stoneage_quest_exchange_sites import audit_sites, site_summary
from tools.stoneage_singleplayer_domain import InventorySlot

REPLAY = "observed_bag_only"
CONFLICT = "debit_conflict"
MISSING = "no_window_evidence"


@dataclass(frozen=True)
class Sample:
    path: str
    site: Site
    ids: tuple[int, ...]
    outcome: Outcome
    decision: str


def legacy_effect(case, site, ids, outcome):
    """Run the previous explicit-section experiment, detached from the lab."""
    start = fixture(case, site)
    start.player_state.inventory = {InventorySlot(i): unit(InventorySlot(i), n)
                                    for i, n in enumerate(ids)}
    visible = {site.key}
    offer = propose(case, site, start, visible)
    require(offer and offer.branch == outcome.branch, "legacy branch disagreement")
    after, status = confirm(case, site, start, visible, offer, confirmed=True)
    require(status == "settled" and after is not start, "legacy comparison failed")
    # Offset 5 is specific to the pinned carried-slot experiment.
    return (tuple(s.value + 5 for s in offer.remove), (case.credit[0],) * case.credit[1],
            tuple(s.value + 5 for s in offer.insert))


def classify(case, site, ids, row, section):
    if isinstance(case, Case):
        require(site in case.sites and case.section_sha == section["section_sha256"],
                "different source or placement")
        debit, reward, destinations = legacy_effect(case, site, ids, row)
        if row.kind != "accepted":
            require(row.kind in ("ack_only", "no_accept") and not any(
                (row.cleared, row.inserted, row.requested)) and row.grant is row.outer is None,
                "display-only effect")
            return row.kind
        # The explicit fixtures would clear input slots here. Keep the
        # difference even for samples whose simulated grant fully succeeded.
        require(debit and not row.cleared and row.outer == 1 and row.requested
                and row.requested == reward[:len(row.requested)]
                and (row.grant == 0 or len(row.inserted) == len(destinations)), "unexpected explicit effect")
        return CONFLICT
    require(case == "implicit_or_complex_deletion" and row.kind == "accepted"
            and row.grant == row.outer == 1 and ids and len(set(ids)) == 1
            and section["DelItem"] == [[ids[0], None]] and len(section["GetItem"]) == 1,
            "unreviewed implicit candidate")
    reward, amount = section["GetItem"][0]
    require(row.cleared == tuple(range(5, 5 + len(ids)))
            and row.requested and set(row.requested) == {reward}
            and (amount is None or amount == len(row.requested))
            and row.inserted == tuple(range(5, 5 + len(row.requested)))
            and len(row.inserted) <= 15, "incomplete measured effect")
    return REPLAY


def reconcile():
    _, candidates = audit()
    sites = audit_sites()
    outcomes = load_outcomes()
    require(sites.keys() == candidates.keys(), "site coverage")
    catalogue = frozen_catalogue()
    paths = {v["path"]: v["original_sha256"] for v in catalogue["source_scripts"]}
    blocks = {(v["script_path"], v["script_block_ordinal"]): v for v in catalogue["source_event_blocks"]}
    inputs = json.loads(read_pinned(BOUNDARIES.name))["inputs"]
    sections = {(f["sha256"], s["ordinal"]): s for f in inputs["files"] for s in f["sections"]}
    require(len(sections) == len(candidates) == 51, "section coverage")
    grouped = defaultdict(list)
    for (path, bag), row in outcomes.items():
        grouped[path, row.ordinal].append((bag, row))
    require(grouped.keys() <= candidates.keys(), "unbound observations")
    samples, records = {}, []
    for key, candidate in sorted(candidates.items()):
        path, ordinal = key
        ref = sections[paths[path], ordinal]
        prior = "fixture" if isinstance(candidate, Case) else candidate
        require(ref["section_sha256"] == blocks[key]["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and prior == ref["prior"], "candidate identity")
        if isinstance(candidate, Case):
            require(tuple(candidate.sites) == sites[key], "legacy sites changed")
        rows, decisions = grouped[key], set()
        require(not rows or sites[key], "observed section without fixed site")
        for ids, outcome in rows:
            for site in sites[key]:
                decision = classify(candidate, site, ids, outcome, ref)
                decisions.add(decision)
                lookup = (site.key, ids)
                require(lookup not in samples, "ambiguous fixed-site inventory")
                samples[lookup] = Sample(path, site, ids, outcome, decision)
        require(len(decisions) == int(bool(rows)), "mixed decisions in one section")
        records.append(dict(path=path, ordinal=ordinal, section_sha256=ref["section_sha256"],
                            prior=prior, sites=[list(s.key) for s in sites[key]],
                            decision=next(iter(decisions), MISSING), windows=len(rows),
                            grant_zero=sum(r.grant == 0 for _, r in rows),
                            partial=sum(r.grant == 0 and bool(r.inserted) for _, r in rows)))
    return records, samples


@cache
def sample_index():
    return MappingProxyType(reconcile()[1])


def report():
    rows, samples = reconcile()
    placements = audit_sites()
    sites = {site.key: site for group in placements.values() for site in group}
    counts = Counter(row["decision"] for row in rows)
    windows = Counter()
    for r in rows:
        if r["windows"]:
            windows[r["decision"]] += r["windows"]
    return dict(schema="stoneage.quest.exchange.reconcile.r1",
                sources={p.name: SHA256[p] for p in (BOUNDARIES, WINDOWS)},
                sections=dict(counts), original_windows=dict(windows),
                site_cases=dict(Counter(s.decision for s in samples.values())),
                site_scope=site_summary(), placements=[asdict(sites[k]) for k in sorted(sites)],
                rows=rows, limits=dict(physical_route=False, production_write=False,
                                      synthetic_delimiter_variants_included=False,
                                      general_implicit_debit_rule=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    output = report()
    if not parser.parse_args().details:
        output = {k: v for k, v in output.items() if k not in ("placements", "rows")}
    print(json.dumps(output, sort_keys=True, indent=1))
