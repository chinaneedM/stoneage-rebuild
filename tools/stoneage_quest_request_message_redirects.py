"""Attribute the 321 outstanding MESSAGE redirects using public observations.

Keep a sibling's original first selection separate from later controls with
different bags. A physical scan outside the catalogue has no catalogue key.
No observation here establishes inaccessibility for other inputs.
"""
import argparse
from collections import Counter

from tools import stoneage_quest_request_message_alternates as alternates
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_message_priority as priority
from tools import stoneage_quest_request_message_special as special
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

# Sorted (path, ordinal, group, section) from event_coverage.gaps, restricted
# to the remaining MESSAGE redirects after all supplemental selections.
GAPS_SHA256 = "04e675f713e2b4b5a1a231a69b8455b38aaa4e5be7bcf3e9fcc33e6991791ca7"
ENTRIES_SHA256 = "de0bc264f0b1ffe05939ce1fc5ec7fc3c5380be81f94cc1c0dc00429d018d19b"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
CONDITION = "condition_expression_decoded_cp950_UTF8_sha256"
REASONS = dict(long_identical=274, long_additional_end=33, bait_sibling=8,
               contained=4, uncatalogued_physical=1, identical_roster_accept=1)


def _identity(r):
    return r["script"], r["ordinal"], r["group"]


def _long_rows(rows, evidence, blocks):
    relations = {_identity(r): r for r in evidence["relations"]}
    controls = {(r["base_group"], r["mask"]): r for r in evidence["controls"]}
    require(len(relations) == len(evidence["relations"]) == 307
            and digest(evidence["relations"]) == evidence["relations_sha256"]
            and set(controls) == {(i, j) for i in range(1, 5) for j in range(4)}
            and digest(evidence["controls"]) == evidence["controls_sha256"], "priority references")
    for (base, mask), trial in controls.items():
        p, i, _ = _identity(trial)
        chosen = blocks[p, trial["selected"][0]]
        require((p, i) == priority.BAIT and trial["section"] == blocks[p, i][SECTION]
                and chosen[SECTION] == trial["selected_section"]
                and chosen["raw_type"] == ("ACCEPT" if mask else "MESSAGE")
                and trial["status"] == ("redirected" if mask else "selected"), "sibling control source")
    for r in rows:
        if r["status"] != "redirected":
            continue
        key = _identity(r)
        p, i, j = key
        if (p, i) == priority.BAIT:
            base = (j-1) % 4 + 1
            initial = controls[base, 0]
            require(5 <= j <= 12 and j in initial["matching_groups"]
                    and r["selected"] == initial["selected"] == [i, base]
                    and controls[base, 1 if j <= 8 else 3]["group"] == j, "sibling selection")
            yield r, "bait_sibling"
        else:
            relation = relations.pop(key, None)
            require(relation and relation["section"] == r["section"] and relation["selected"] == r["selected"]
                    and relation["earlier_section"] == blocks[p, r["selected"][0]][SECTION]
                    and relation["relation"] in ("identical", "additional_end"), "long-group evidence")
            yield r, "long_" + relation["relation"]
    require(not relations, "unused priority evidence")


def _other_rows(ordinary, roster, blocks):
    for r in ordinary:
        if r["status"] != "redirected":
            continue
        require(r["selected"] == r["previous_selected"] and r["physical_selected"] == r["previous_physical"],
                "changed alternate destination")
        if r["selected"] is None:
            require(_identity(r) == ("poru/boy01", 2, 1) and r["physical_selected"] == [2, 1]
                    and r["control"] == "active64" and r["supplemented"], "non-catalogue selection")
            yield r, "uncatalogued_physical"
        else:
            require(r["control"] == "contained" and not r["supplemented"], "not a contained predicate")
            yield r, "contained"
    for r in roster:
        if r["status"] != "redirected":
            continue
        p, i, j = _identity(r)
        require((p, i, j) == (special.SHARED, 5, 1) and r["selected"] == [1, 1]
                and r["header"] == [0, 12, 235] and r["reason"] == "earlier_accept"
                and blocks[p, i][CONDITION] == blocks[p, 1][CONDITION], "earlier roster offer")
        yield r, "identical_roster_accept"


def _join(evidence, blocks):
    entries = []
    for r, reason in evidence:
        p, i, j = _identity(r)
        target, selected = blocks[p, i], r["selected"]
        require(target["raw_type"] == "MESSAGE" and target[SECTION] == r["section"]
                and type(i) is type(j) is int and j > 0, "redirect source")
        kind = section = None
        scope = "uncatalogued"
        if selected is not None:
            n, group = selected
            require(type(n) is type(group) is int and group > 0 and (n, group) < (i, j),
                    "not an earlier selection")
            earlier = blocks[p, n]
            kind, section = earlier["raw_type"], earlier[SECTION]
            require(kind == ("ACCEPT" if reason == "identical_roster_accept" else "MESSAGE"),
                    "wrong destination type")
            scope = "same_section" if n == i else "cross_section"
        require((selected is None) == (reason == "uncatalogued_physical"), "unknown physical destination")
        entries.append(dict(script=p, ordinal=i, group=j, section=r["section"], status="redirected",
                            reason=reason, scope=scope, selected=selected, selected_type=kind,
                            selected_section=section, physical_selected=r.get("physical_selected", selected),
                            header=r["header"]))
    entries.sort(key=_identity)
    require(digest([(*_identity(r), r["section"]) for r in entries]) == GAPS_SHA256
            and Counter(e["reason"] for e in entries) == REASONS
            and digest(entries) == ENTRIES_SHA256, "redirect scope, reason or destination")
    return entries


def report():
    blocks = {_key(b): b for b in frozen_catalogue()["source_event_blocks"]}
    evidence = priority.report()
    rows = list(_long_rows(long.collect()[1], evidence, blocks))
    rows.extend(_other_rows(alternates.report()["entries"], special.report()["entries"], blocks))
    entries = _join(rows, blocks)
    summary = dict(groups=len(entries), sections=len({(r["script"], r["ordinal"]) for r in entries}),
                   reasons=dict(Counter(r["reason"] for r in entries)),
                   scopes=dict(Counter(r["scope"] for r in entries)), controls=len(evidence["controls"]))
    return dict(schema="stoneage.quest.request-message-redirects.r1", carrier_sha256=CARRIER,
                sources=dict(catalogue=CATALOGUE_BLOB, priority=priority.BLOB, long=long.BLOB,
                             alternates=alternates.BLOB, special=special.BLOB, gaps_sha256=GAPS_SHA256),
                summary=summary, entries=entries, entries_sha256=digest(entries), controls=evidence["controls"],
                limits=dict(unreachable=False, new_selection=False, physical_is_catalogue=False,
                            field67_meaning=False, roster_transfer=False, reply=False, service_execution=False,
                            natural_route=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else result["summary"]))
