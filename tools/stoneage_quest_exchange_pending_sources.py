"""Bind seven held PC sections to public source, window and CREATE records.

Original windows, altered delimiter controls and direct calls have different
denominators. A projected centre has no fixed site or live-presence warrant.
No private scripts, dialogue, player data or executable are read.
"""
from collections import Counter, defaultdict
import json

from tools import stoneage_quest_exchange_debit as debit
from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_exchange_ticket as ticket
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_exchange_comparison import PATHS
from tools.stoneage_quest_exchange_handoff_sources import SITE_BLOB, SITE_RECEIPT
from tools.stoneage_quest_exchange_outcomes import load_outcomes
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_remaining_probe import BOY, MARY, vectors
from tools.stoneage_quest_exchange_remaining_sources import source_report as remaining_sources
from tools.stoneage_quest_exchange_sites import (
    BOUNDARIES, GENERATION, PINS, WINDOWS, _load, audit_sites,
)

B, C = PATHS["17"][1:]
TARGETS = {(B, 7): "no_accept", **{(C, i): "ack_only" for i in (6, 7, 8)},
           (BOY, 0): "centre_only", (MARY, 0): "centre_only", (MARY, 1): "centre_only"}
NEIGHBORS = {(B, 6), (B, 8)}


def _key(r):
    return r["path"], r["ordinal"]


def _select(matrix):
    rows = {_key(r): r for r in matrix["rows"]}
    chosen = {k: r["decision"] for k, r in rows.items() if r["decision"] in TARGETS.values()}
    require(len(matrix["rows"]) == len(rows) == 51 and chosen == TARGETS
            and all(rows[k]["decision"] == "debit_conflict" for k in NEIGHBORS),
            "held section identities")
    return {k: rows[k] for k in sorted(TARGETS.keys() | NEIGHBORS)}


def _inventory_scan(path, outcomes):
    """Count overlapping item conditions on the two original no-pet grids."""
    groups, overlaps = defaultdict(list), Counter()
    for x in range(16):
        for y in range(16 - x):
            ids = (2591,) * x + (2590,) * y
            matches = [i for i, ok in enumerate((x >= 2, x >= 1 and y >= 2, y >= 4), 6) if ok]
            row = outcomes.get((path, ids))
            if not matches:
                require(row is None, "selector-only input counted as a window")
                continue
            require(row is not None and (row.ordinal, row.branch) == (matches[0], 1), "earlier section priority")
            groups[row.ordinal].append((ids, row))
            if len(matches) > 1:
                overlaps[tuple(matches)] += 1
    require(overlaps == {(6, 7): 23, (6, 7, 8): 55, (7, 8): 11}
            and sum(1 for p, _ in outcomes if p == path) == 130, "original inventory grid")
    return groups, [dict(ordinals=list(k), inputs=v) for k, v in sorted(overlaps.items())]


def _ranch(path, source, snapshots, receipts, outcomes, debit_rows):
    obs, = [r for r in receipts["observations"]
            if r["group"] == "17" and PATHS["17"][r["script_index"]] == path]
    groups, overlaps = _inventory_scan(path, outcomes)
    counts = obs["counts"]
    controls = 13 if path == B else 130
    require(counts["selector_only"] == 6 and counts["dialogues"] == 130
            and counts["insert_controls"] == controls and counts["reverse_controls"] == 0,
            "original and delimiter control scope")
    original = []
    for i, group in sorted(groups.items()):
        key = path, i
        section, prior = source[key], snapshots[key]
        expected = TARGETS.get(key, "accepted")
        require(len(group) == prior["windows"] and all(o.kind == expected for _, o in group)
                and prior["grant_zero"] == sum(o.grant == 0 for _, o in group), "window identity")
        original.append([i, expected, len(group)])
        ids, example = min(group, key=lambda pair: len(pair[0]))
        if key in NEIGHBORS:
            row = debit_rows[key]
            require(row["ids"] == list(ids) and row["section_sha256"] == section["section_sha256"]
                    and row["effects"][0] == ["original", 0, 2, 0, 0, [], [2592], list(example.inserted), 1, 1]
                    and example.kind == "accepted" and not example.cleared and example.requested == (2592,),
                    "debit neighbour")
        else:
            require(all(not (o.cleared or o.requested or o.inserted)
                        and o.outer is o.grant is None for _, o in group), "nonaccepting original effects")
        sequence = "acknowledge" if expected == "ack_only" else "confirm"
        headers, replies = receipts["windows"][sequence], receipts["responses"][sequence]
        require((headers, replies) == (([[0, 1, 231]], [1]) if path == C
                else ([[0, 12, 235], [0, 1, 430]], [4, 1])), "original window sequence")
        section.update(initial=len(group), ids=list(ids), outcome=expected, prior_grant_zero=prior["grant_zero"],
                       masks=[h[1] for h in headers], replies=replies)
    require(original == obs["section_counts"], "original section counts")
    prefix = "17-1-" if path == B else "17-2-"
    changes = {k[len(prefix):]: dict(choices=r["choices"], outcome=r["outcome"])
               for k, r in receipts["controls"].items() if k.startswith(prefix)}
    require(len(changes) == (6 if path == B else 3), "ranch change controls")
    return dict(path=path, selector_only=counts["selector_only"], original_windows=counts["dialogues"],
                delimiter_controls=controls, declines=counts["declines"], overlaps=overlaps,
                changes=changes, trace_sha256=obs["trace_sha256"])


def _centre(center, generation):
    row, = [r for r in generation["source_rows"] if r["key"] == center["key"]]
    require(all(center[k] == row[k] for k in ("block_sha256", "population_cap", "floor", "graphic", "direction"))
            and row["role"] == "ExChangeMan" and row["time_status"] == "MISSING"
            and not row["time_field_occurrences"] and center["time"] is row["time_value"] is None
            and row["birth_rect"] == center["borncenter"][:2] * 2 and row["move_rect"] is None
            and row["issues"] == ["RESPAWN_UNRESOLVED_OR_DISABLED"]
            and not generation["native_loader_default_verified"]
            and not generation["original_gate_execution_verified"], "centre generation projection")
    return dict(center, projected_birth_rect=row["birth_rect"], time_status=row["time_status"],
                issues=row["issues"], move_rect=row["move_rect"])


def _poru(path, source, previous, data):
    window, = [w for w in data["windows"] if w["path"] == path]
    groups = defaultdict(list)
    for v, raw in zip(vectors(path), window["rows"], strict=True):
        row = remaining._fields(raw)
        require(row["tag"] == v.tag, "Poru vector order")
        i = row["selection"][0][0]
        if i == -1:
            require(not v.ids and row["stop"] == "_rand", "Poru fallback")
            continue
        groups[i].append((v, row))
    for i, group in sorted(groups.items()):
        key = path, i
        section, snapshot = source[key], previous[key]
        same = sum(r["grant"] == 1 and all(c == r["selection"][0] for c in r["selection"]) for _, r in group)
        require(snapshot["initial"] == len(group) and snapshot["inserted_same_selection"] == same
                and snapshot["decision"] == "centre_only" and not snapshot["replay_inputs"]
                and not snapshot["sites"] and snapshot["section_sha256"] == section["section_sha256"],
                "Poru previous decision")
        v, row = next((v, r) for v, r in group if len(v.ids) == 1 and not v.failure and v.changed is None)
        require(row["masks"] == [12, 1] and row["grant"] == row["outer"] == 1
                and row["selection"] == [row["selection"][0]] * 3, "Poru example")
        section.update(initial=len(group), ids=list(v.ids), outcome="accepted", masks=row["masks"],
                       replies=[4, 1], inserted_same_selection=same,
                       prior_grant_zero=sum(r["grant"] == 0 for _, r in group))
    rows = [pair for group in groups.values() for pair in group]
    return dict(path=path, inputs=len(window["rows"]), initial=len(rows),
                declines=sum(r["declined"] for _, r in rows), inserted=sum(r["grant"] == 1 for _, r in rows),
                capacity_stops=sum(r["check"] == 0 for _, r in rows),
                changed=sum(v.changed is not None for v, _ in rows),
                failed_insertions=sum(v.failure == "insert" and r["grant"] == 0 for v, r in rows),
                trace_sha256=window["trace_sha256"])


def source_report():
    current, previous = ticket.load_report(), remaining.load_report()
    direct, generation = debit.load_report(), _load(GENERATION)["result"]
    prior = remaining_sources()
    snapshots = _load(SITE_RECEIPT, SITE_BLOB)
    inputs, windows = _load(BOUNDARIES), _load(WINDOWS)
    require(current["previous_blob"] == direct["prior_blob"] == remaining.BLOB
            and previous["sources_sha256"] == digest(prior)
            and current["carrier_sha256"] == direct["carrier_sha256"] == previous["carrier_sha256"]
            == snapshots["carrier_sha256"] == inputs["inputs"]["carrier_sha256"] == CARRIER
            and generation["original_exe_sha256"] == windows["exe_sha256"] == inputs["exe_sha256"],
            "pending source chain")
    chosen = _select(remaining.catalogue())
    paths = {p for p, _ in chosen}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]
              if b["script_path"] in paths}
    require(len(blocks) == 23, "pending script coverage")
    raw = {(f["sha256"], s["ordinal"]): s for f in inputs["inputs"]["files"] for s in f["sections"]}
    fields = {tuple(s["key"]): s for s in snapshots["create_fields"]}
    old = {_key(s): s for s in snapshots["matrix"]["rows"]}
    remaining_rows = {_key(s): s for s in previous["sections"]}
    centers = {_key(s): s["center_only"] for s in prior["sections"] if s["path"] in (BOY, MARY)}
    bindings = audit_sites()
    records = {}
    for key, record in chosen.items():
        path, i = key
        b = blocks[key]
        section = raw[b["source_file_sha"], i]
        require(b["source_section_decoded_cp950_normalized_UTF8_sha256"] == record["section_sha256"]
                == old[key]["section_sha256"] == section["section_sha256"]
                and section["prior"] == old[key]["prior"]
                and record["evidence"] == ("site_checks" if path in (B, C) else "remaining")
                and record["sites"] == old[key]["sites"] == [list(s.key) for s in bindings[key]]
                and bool(bindings[key]) == (path in (B, C)), "pending section binding")
        for site in bindings[key]:
            config = fields[site.key]
            require(config["block_sha256"] == site.block_sha and config["file_sha256"] == site.file_sha
                    and config["time"] == 0 and config["population_cap"] == 1, "fixed CREATE correspondence")
        sites = [dict(fields[s.key], floor=s.floor, x=s.x, y=s.y, graphic=s.graphic) for s in bindings[key]]
        records[key] = dict(section, path=path, decision=record["decision"], evidence=record["evidence"],
                            condition_sha256=b["condition_expression_decoded_cp950_UTF8_sha256"],
                            script_sha256=b["source_file_sha"], sites=sites, center_only=centers.get(key))
    outcomes = load_outcomes()
    debit_rows = {_key(row): row for row in direct["sections"]}
    ranch = [_ranch(p, records, old, windows, outcomes, debit_rows) for p in (B, C)]
    poru = [_poru(p, records, remaining_rows, previous) for p in (BOY, MARY)]
    centres = [dict(_centre(centers[p, 0], generation), path=p) for p in (BOY, MARY)]
    context = []
    for path in (B, C):
        before = [blocks[path, i] for i in range(6)]
        tail = blocks[path, 9]
        require(all(b["condition_keywords"]["PET"] and b["raw_type"] == "ACCEPT" for b in before)
                and tail["raw_type"] == "MESSAGE", "earlier pet predicates")
        context.append(dict(path=path, earlier_pet_ordinals=[b["script_block_ordinal"] for b in before],
                            earlier_predicate_ids=sorted({n for b in before for n in b["item_numeric_refs"]["predicate_ITEM"]}),
                            message_ordinal=9, message_predicate_ids=tail["item_numeric_refs"]["predicate_ITEM"]))
    sections = [records[k] for k in sorted(TARGETS)]
    neighbors = [records[k] for k in sorted(NEIGHBORS)]
    summary = dict(scripts=len(paths), type_sections=len(blocks), sections=len(sections),
                   decisions=dict(Counter(r["decision"] for r in sections)),
                   ranch_target_windows=sum(r["initial"] for r in sections if r["sites"]),
                   ranch_neighbor_windows=sum(r["initial"] for r in neighbors),
                   delimiter_controls=sum(r["delimiter_controls"] for r in ranch),
                   poru_inputs=sum(r["inputs"] for r in poru), poru_initial=sum(r["initial"] for r in poru),
                   fixed_sites=len({tuple(s["key"]) for r in sections for s in r["sites"]}),
                   center_only_sites=len(centres), replay_inputs=0)
    return dict(schema="stoneage.quest.exchange.pending-sources.r1", carrier_sha256=CARRIER,
                prior_blob=ticket.BLOB, debit_blob=debit.BLOB, remaining_blob=remaining.BLOB,
                site_blob=SITE_BLOB, windows_blob=PINS[WINDOWS], boundaries_blob=PINS[BOUNDARIES],
                generation_blob=PINS[GENERATION], sections=sections, neighbors=neighbors, context=context,
                ranch=ranch, poru=poru, generation=centres, summary=summary,
                limits=dict(altered_windows_included=False, pet_inventory_verified=False,
                            live_presence_verified=False, centers_are_fixed=False,
                            respawn_verified=False, native_inventory_verified=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(source_report(), sort_keys=True, indent=1))
