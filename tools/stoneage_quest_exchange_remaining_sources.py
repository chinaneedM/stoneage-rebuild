"""Reconcile the 24 still-unobserved PC sections from public numeric records.

Keep TYPE ordinals, negation, source order and omitted quantities. A CREATE
centre is evidence for a script binding but not a confirmed fixed corner.
No parameter text, private archive, runtime or player state is accessed.
"""
from collections import Counter
from dataclasses import asdict
import json

from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, SPECS, audit, frozen_catalogue, indexed, read, require,
)
from tools.stoneage_quest_exchange_handoff import load_report
from tools.stoneage_quest_exchange_handoff_sources import SITE_BLOB, SITE_RECEIPT, TARGETS
from tools.stoneage_quest_exchange_inputs import EXPECTED, ROLES, operands
from tools.stoneage_quest_exchange_sites import BOUNDARIES, PINS, _load, audit_sites

HANDOFF_BLOB = "8e1ea74dabee2c2a4936be31d72ca1e8d75f5d4e"
SHARDS = {
    "02": "b91bc8335db508998f4595144ce371979ea8c849",
    "04": "14c7816054375863c91e474b58d2202f76e821c5",
    "07": "dbb958e77aed796faf86570c7523d3f0dc5748fd",
}
MISSING = "no_window_evidence"
PORU = {"poru/mary12": "23", "poru/boy05": "24"}
SINK = "giiru/event/sink/sink03"


def _key(row):
    return row["path"], row["ordinal"]


def _pending(old, handoff):
    sources, overlay = handoff["sources"], handoff["summary"]["overlay"]
    require(sources["prior_blob"] == SITE_BLOB and sources["carrier_sha256"] == old["carrier_sha256"]
            == CARRIER and not any(handoff["limits"].values()), "handoff source chain")
    rows = {_key(r): r for r in old["matrix"]["rows"]}
    decisions = {k: r["decision"] for k, r in rows.items()}
    require(len(rows) == len(old["matrix"]["rows"]) == 51
            and Counter(decisions.values()) == old["matrix"]["sections"]
            and tuple(map(_key, overlay["changes"])) == tuple(map(_key, sources["sections"])) == TARGETS,
            "handoff section set")
    for change, section in zip(overlay["changes"], sources["sections"], strict=True):
        k = _key(change)
        r = rows[k]
        require(decisions[k] == MISSING and r["prior"] == "fixture" and not r["windows"]
                and change["decision"] == "debit_conflict"
                and change["sites"] == r["sites"] == [s["key"] for s in section["sites"]]
                and r["section_sha256"] == section["section_sha256"], "handoff section identity")
        decisions[k] = change["decision"]
    pending = {k: rows[k] for k in sorted(rows) if decisions[k] == MISSING}
    require(Counter(decisions.values()) == overlay["counts"]
            and Counter(r["prior"] for r in pending.values()) ==
            {"missing_detail": 21, "mixed_alternatives": 1, "implicit_or_complex_deletion": 2}
            and all(r["windows"] == r["partial"] == r["grant_zero"] == 0 for r in pending.values()),
            "pending section decisions")
    return pending


def _items(inputs, ids):
    table = {r["id"]: r for r in inputs["table"]["items"]}
    require(inputs["itemset_sha256"] == EXPECTED["data/itemset.txt"][1] and len(ids) == 43
            and len(table) == len(inputs["table"]["items"]) == 63 and ids <= table.keys(), "item set")
    result = {}
    for shard, pin in SHARDS.items():
        path = f"item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-{shard}-R1.json"
        data = _load(path, pin)
        require(data["source_itemset_rows_sha256_provenance"] == inputs["itemset_sha256"]
                and data["column_labels"][1:4:2] ==
                ["source_a_complete_row_sha256_if_present", "source_a_image_no_if_present"], "item columns")
        for row in data["rows"]:
            n = row[0]
            if n not in ids:
                continue
            ref = table[n]
            require(n not in result and (row[1], row[3]) == (ref["sha256"], ref["imagenumber"]),
                    "configured item identity")
            result[n] = dict(id=n, shard=shard, line=ref["line"], sha256=row[1], imagenumber=row[3])
    require(result.keys() == ids, "missing configured item")
    return [result[n] for n in sorted(result)]


def _centres(matrix, rows, fields, reports, scripts, catalogue):
    refs = {r["original_script_path"]: r for r in catalogue["source_creation_references"]
            if r["original_script_path"] in PORU}
    centres = {}
    for held in matrix["site_scope"]["held"]:
        path, key = held["script"], tuple(held["key"])
        row, ref, config = rows[key], refs[path], fields[key]
        report = reports[PORU[path]]
        manifest = {r["path"]: r["sha256"] for r in report["source_manifest"]}
        require(path not in centres and row[7] is None and row[8] == held["borncenter"]
                and config["time"] is None and held["time_status"] == "MISSING"
                and config["file_sha256"] == manifest[key[0]] == ref["create_source_sha"]
                and row[15][0][0] == path and row[15][0][2] == manifest[path] == scripts[path]
                and row[9] == config["population_cap"] == 1 and row[10] == config["direction"],
                "centre-only binding")
        raw = ref["create_brace_ordinal"]
        if path == "poru/mary12":
            record, = [v for v in report["source_creates"] if v["script_ref"] == path]
            require(record["ordinal"] == key[1] == 15 and record["raw_brace_match_ordinal"] == raw == 16
                    and [record["source_byte_start"], record["source_byte_end"]] == row[2:4]
                    and not record["actual_runtime_loader_verified"], "Q23 CREATE ordinal")
        else:
            record, = [v for v in report["source_creates"] if v["argument_paths"] == [path]]
            require(record["source_create_path"] == key[0] and record["source_create_ordinal"] == raw == key[1]
                    and record["original_direction"] == row[10] and not record["native_NPC_executed"],
                    "Q24 CREATE ordinal")
        require(record.get("source_block_sha256", record.get("original_block_sha256"))
                == row[4] == config["block_sha256"] and record["floor"] == held["floor"] == row[5]
                and record["graphic_alias"] == row[6] and record["borncenter"] == row[8]
                and record["borncorner"] is None, "Poru CREATE record")
        centres[path] = dict(config, floor=row[5], graphic=row[6], borncenter=row[8],
                             raw_brace_ordinal=raw, reason=held["reason"])
    require(centres.keys() == PORU.keys(), "Poru coverage")
    return centres


def _poru_section(reports, path, section, condition):
    script, = [s for s in reports[PORU[path]]["source_scripts"] if s["path"] == path]
    event, = [e for e in script["events"] if e["ordinal"] == section["ordinal"]]
    require(event["section_sha256"] == section["section_sha256"] and event["condition_sha256"] == condition
            and event["exact_EventEnd_found"] and not event["bare_Break_lines"]
            and not event["malformed_EventEnd_prefix_lines"], "Poru section")
    for field in ("DelItem", "GetItem"):
        value, = event["commands"][field]
        require(operands(value) == section[field], "Poru operands")
    if path == "poru/boy05":
        alt = reports["26"]["existing_QUEST24_alternative_item2414_grant"]
        require(alt["script"] == path and alt["condition"] == event["condition_literal"]
                and alt["commands"] == event["commands"]
                and not alt["original_boolean_or_deletion_semantics_verified"], "Q26 cross-reference")


def _sink(report, script, sites):
    entry, = [v for v in report["original_script_rows"] if v["path"] == SINK]
    pos, = [v for v in report["active_changeevent_npc_rows"] if v["script"] == SINK]
    site, = sites
    require(entry["original_sha256"] == script and entry["event_blocks"] == 6
            and report["existing_source_index"]["git_blob"] == CATALOGUE_BLOB
            and report["original_create"]["sha256"] == site.file_sha
            and (pos["floor"], pos["xy"], pos["source_graphic_alias"]) ==
            (site.floor, [site.x, site.y], site.graphic), "Q18 script or CREATE")


def _fixed(site, placement, config, row):
    require(placement == dict(asdict(site), key=list(site.key))
            and config["file_sha256"] == site.file_sha and config["block_sha256"] == site.block_sha
            and config["population_cap"] == row[9] == 1 and config["direction"] == row[10]
            and type(config["time"]) is int and config["time"] == 0
            and row[7] == [site.x, site.y] * 2 and row[8] is None, "fixed placement")
    return dict(config, floor=site.floor, x=site.x, y=site.y, graphic=site.graphic)


def _section(block, raw, prior, decision):
    require(block["raw_type"] == "ACCEPT" and block["event_number"] == -1 and block["source_End_found"]
            and block["script_block_ordinal"] == raw["ordinal"] == prior["ordinal"]
            and block["source_section_decoded_cp950_normalized_UTF8_sha256"] ==
            raw["section_sha256"] == prior["section_sha256"] and raw["prior"] == decision == prior["prior"]
            and raw["unparsed_lines"] == 0, "section provenance")
    refs = {k: sorted(v[0] for v in raw[k]) for k in ("DelItem", "GetItem")}
    refs["predicate_ITEM"] = sorted(v[1] for v in raw["predicate_ITEM"])
    require(refs == block["item_numeric_refs"]
            and len(raw["predicate_ITEM"]) == block["condition_keywords"].get("ITEM", 0),
            "section item references")
    return dict(raw, path=block["script_path"], script_sha256=block["source_file_sha"],
                condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                condition_keywords=block["condition_keywords"])


def source_report():
    old, handoff = _load(SITE_RECEIPT, SITE_BLOB), load_report()
    selected = _pending(old, handoff)
    matrix, inputs = old["matrix"], _load(BOUNDARIES)["inputs"]
    require(inputs["carrier_sha256"] == CARRIER and inputs["itemset_sha256"] == handoff["sources"]["itemset_sha256"],
            "input carrier")
    cat, links = frozen_catalogue(), audit_sites()
    _, candidates = audit()
    paths = {p for p, _ in selected}
    scripts = {s["path"]: s["original_sha256"] for s in cat["source_scripts"] if s["path"] in paths}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]
              if b["script_path"] in paths}
    raw = {(f["sha256"], r["ordinal"]): r for f in inputs["files"] for r in f["sections"]}
    require(len(paths) == len(scripts) == 15 and len(blocks) == 40 and len(raw) == 51
            and all(b["source_file_sha"] == scripts[p] and b["source_End_found"]
                    and b["source_eventno_line"] is not None for (p, _), b in blocks.items()),
            "complete script scope")
    rows = indexed(read(NPC)["create_rows"])
    placements = {tuple(r["key"]): r for r in matrix["placements"]}
    fields = {tuple(r["key"]): r for r in old["create_fields"]}
    reports = {q: _load(f"STONEAGE-QUEST{q}-{name}-R1.json", REPORTS[q])
               for q, name, _ in SPECS if q in ("18", "23", "24", "26")}
    centres = _centres(matrix, rows, fields, reports, scripts, cat)
    _sink(reports["18"], scripts[SINK], links[SINK, 1])
    ids, fixed, sections = set(), set(), []
    for key, prior in selected.items():
        path, ordinal = key
        section = _section(blocks[key], raw[scripts[path], ordinal], prior, candidates[key])
        for role in ROLES:
            ids.update(blocks[key]["item_numeric_refs"][role])
        sites = links[key]
        require([list(s.key) for s in sites] == prior["sites"] and bool(sites) == (path not in centres)
                and all(rows[s.key][15][0][0] == path for s in sites), "section placements")
        if path in centres:
            _poru_section(reports, path, section, section["condition_sha256"])
        fixed.update(s.key for s in sites)
        sections.append(dict(section, center_only=centres.get(path),
                             sites=[_fixed(s, placements[s.key], fields[s.key], rows[s.key]) for s in sites]))
    # These other sections may change the observed selection. The public
    # catalogue stores ID sets, not complete predicates or branch precedence.
    other = [dict(path=p, ordinal=i, type=b["raw_type"], item_numeric_refs=b["item_numeric_refs"],
                  condition_keywords=b["condition_keywords"],
                  condition_sha256=b["condition_expression_decoded_cp950_UTF8_sha256"],
                  section_sha256=b["source_section_decoded_cp950_normalized_UTF8_sha256"])
             for (p, i), b in sorted(blocks.items()) if (p, i) not in selected]
    summary = dict(scripts=len(scripts), type_sections=len(blocks), selected=len(sections),
                   prior=dict(Counter(r["prior"] for r in sections)),
                   other_types=dict(Counter(s["type"] for s in other)), item_ids=len(ids),
                   operand_counts={k: sum(len(r[k]) for r in sections) for k in ROLES},
                   extra_fields=dict(Counter(k for r in sections for k in r["extra_fields"])),
                   extra_condition_keys=dict(Counter(k for r in sections for k in r["extra_condition_keys"])),
                   fixed_sections=sum(bool(r["sites"]) for r in sections), fixed_sites=len(fixed),
                   fixed_floors=len({rows[k][5] for k in fixed}), center_only_sites=len(centres),
                   section_site_pairs=sum(len(r["sites"]) for r in sections))
    return dict(schema="stoneage.quest.exchange.remaining-sources.r1", carrier_sha256=CARRIER,
                prior_blob=HANDOFF_BLOB, site_blob=SITE_BLOB, boundaries_blob=PINS[BOUNDARIES],
                catalogue_blob=CATALOGUE_BLOB, itemset_sha256=inputs["itemset_sha256"],
                item_rows=_items(inputs, ids), operand_columns=inputs["operand_columns"],
                sections=sections, other_sections=other, summary=summary,
                limits=dict(level_and_dr_values_in_public_operands=False, keyword_values_in_public_operands=False,
                            stone_amounts_in_target_operands=False, fixed_centres_verified=False,
                            live_presence_verified=False, route_verified=False,
                            window_selection_verified=False, inventory_changes_verified=False))


if __name__ == "__main__":
    print(json.dumps(source_report(), sort_keys=True, indent=1))
