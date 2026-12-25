"""Public source audit for five older fixtures with no window in the site receipt.

The five Case records retain the old model's quantities. Source quantities
omitted by the writer are preserved separately. No private parameters, NPC
strings, save, native execution or map route are needed for this audit.
"""
from dataclasses import asdict
from functools import cache
from hashlib import sha256
import json

from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, SPECS, Case, audit, frozen_catalogue, indexed, read,
    require, verify_site,
)
from tools.stoneage_quest_exchange_initialization import SHARD, read as read_item
from tools.stoneage_quest_exchange_outcomes import load_outcomes
from tools.stoneage_quest_exchange_sites import BOUNDARIES, _load, audit_sites

SITE_RECEIPT = "STONEAGE-QUEST-EXCHANGE-SITE-CHECKS-20261225.json"
SITE_BLOB = "fc8465c351ead5bd136c7268e22025d6d13e13f2"
FIRST_SHARD = "item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-01-R1.json"
FIRST_BLOB = "d39ef58c88f1326d227b2844ca06ed5e23e2965a"
UPSTREAM = "sainasu/event/nevent02_2"
DOWNSTREAM = "sainasu/event/nevent02_3"
TARGETS = (
    ("giiru/event/garunaev3", 0), ("giiru/event/garunaev6", 0),
    ("jaruga/event/20501ev2", 1), ("jaruga/event/event01_2", 2), (DOWNSTREAM, 0),
)


def _select(receipt, candidates):
    matrix = receipt["matrix"]
    rows = {(r["path"], r["ordinal"]): r for r in matrix["rows"]}
    require(receipt["carrier_sha256"] == CARRIER and len(rows) == len(matrix["rows"]) == 51
            and rows.keys() == candidates.keys() and not any(matrix["limits"].values()), "site scope")
    keys = sorted(k for k, r in rows.items()
                  if r["prior"] == "fixture" and r["decision"] == "no_window_evidence")
    require(tuple(keys) == TARGETS, "unobserved fixture set")
    result = []
    for k in keys:
        c, r = candidates[k], rows[k]
        require(isinstance(c, Case) and (c.path, c.ordinal) == k and c.section_sha == r["section_sha256"]
                and r["windows"] == r["grant_zero"] == r["partial"] == 0
                and r["sites"] == [list(s.key) for s in c.sites], "legacy fixture identity")
        result.append(c)
    return tuple(result)


@cache
def cases() -> tuple[Case, ...]:
    """Select by the frozen receipt, not by assuming every explicit debit has a window."""
    return _select(_load(SITE_RECEIPT, SITE_BLOB), audit()[1])


def _context(blocks, ordinal):
    require([b["script_block_ordinal"] for b in blocks] == list(range(len(blocks))),
            "catalogue order")
    # TYPE order and EventNo order are not interchangeable on garunaev6.
    return dict(type_sections=len(blocks),
                missing_event_numbers=[i for i, b in enumerate(blocks) if b["source_eventno_line"] is None],
                earlier_message_items=[b["item_numeric_refs"]["predicate_ITEM"] for b in blocks[:ordinal]
                                       if b["raw_type"] == "MESSAGE"],
                later_accept_ordinals=[i for i, b in enumerate(blocks)
                                       if i > ordinal and b["raw_type"] == "ACCEPT"],
                later_flag_writes=[i for i, b in enumerate(blocks)
                                   if i > ordinal and "EndSetFlg" in b["source_operations"]],
                later_grants=[i for i, b in enumerate(blocks)
                              if i > ordinal and "GetItem" in b["source_operations"]])


def _section(c, blocks, source):
    b = blocks[c.ordinal]
    predicates = source["predicate_ITEM"]
    order = [r[1] for r in predicates]
    level = 0 if c.report == "28" else None
    require(predicates == [[1, n, None, False] for n in order]
            and tuple(sorted((n, 1) for n in order)) == c.required
            and c.condition == ("LV>0&" if level == 0 else "") + "&".join(f"ITEM={n}" for n in order)
            and sha256(c.condition.encode()).hexdigest() == b["condition_expression_decoded_cp950_UTF8_sha256"],
            "predicate order or level")
    require(source["prior"] == "fixture" and source["ordinal"] == c.ordinal
            and source["section_sha256"] == c.section_sha == b["source_section_decoded_cp950_normalized_UTF8_sha256"]
            and not any(source[k] for k in ("unparsed_lines", "extra_condition_keys", "extra_fields"))
            and source["DelItem"] == [list(pair) for pair in c.debit]
            and source["GetItem"] == [[c.credit[0], 1 if c.report == "16" else None]]
            and c.credit[1] == 1, "source operands")
    return dict(path=c.path, ordinal=c.ordinal, report=c.report, script_sha256=b["source_file_sha"],
                section_sha256=c.section_sha, level_gt=level, predicate_order=order,
                required=[list(p) for p in c.required], debit=source["DelItem"], credit=list(c.credit),
                source_credit_quantity=source["GetItem"][0][1],
                condition_only=sorted(dict(c.required).keys() - dict(c.debit).keys()),
                context=_context(blocks, c.ordinal))


def _items(reports, inputs, selected):
    required = {n: c.report for c in selected for n, _ in (*c.required, c.credit)}
    require(len(required) == 11, "target item count")
    required.update({2446: "28", 2401: "28"})
    shards = (_load(FIRST_SHARD, FIRST_BLOB), json.loads(read_item(SHARD)))
    index = {}
    for shard in shards:
        require(shard["source_itemset_rows_sha256_provenance"] == inputs["itemset_sha256"]
                and shard["column_labels"][1:4:2] ==
                ["source_a_complete_row_sha256_if_present", "source_a_image_no_if_present"], "item table")
        for row in shard["rows"]:
            if row[0] in required:
                require(row[0] not in index, "duplicate item ID")
                index[row[0]] = row[1], row[3]
    require(index.keys() == required.keys(), "missing item row")
    result = []
    for n, q in sorted(required.items()):
        group = reports[q][{"11": "source_item_evidence", "16": "items", "28": "source_items"}[q]]
        item, = [i for i in group if i.get("item_id", i.get("item_ID")) == n]
        records = item.get("source_rows", item.get("source_row_reconstructions"))
        row, = [r for r in records if r["table"] == "itemset.txt"]
        image = row.get("image_alias", row.get("graphic_alias", item.get("source_image_alias")))
        require((row["sha256"], image) == index[n], "configured item identity")
        if n in (2446, 2449):
            old, = [r for r in inputs["table"]["items"] if r["id"] == n]
            require((old["sha256"], old["imagenumber"]) == index[n], "upstream item identity")
        result.append(dict(id=n, image=image, sha256=row["sha256"],
                           role={2446: "upstream_input", 2401: "earlier_message"}.get(n, "target")))
    return result


def _site(q, path, site, report, row, placement, fields):
    verify_site(q, report, site, path)
    expected = dict(asdict(site), key=list(site.key))
    require(placement == expected and fields["key"] == list(site.key)
            and (fields["file_sha256"], fields["block_sha256"]) == (site.file_sha, site.block_sha)
            and fields["direction"] == row[10] and fields["population_cap"] == row[9] == 1
            and type(fields["time"]) is int and fields["time"] == 0
            and row[7] == [site.x, site.y] * 2 and row[8] is None
            and row[15][0][0] == path, "CREATE fields")
    manifest = report["source_manifest" if q == "28" else "source_files"]
    for name, digest in ((site.key[0], site.file_sha), (path, row[15][0][2])):
        require([r["sha256"] for r in manifest if r["path"] == name] == [digest], "manifest identity")
    if q == "16":
        # Older Q16 stops one byte earlier. Never equate the slice hashes.
        ref, = [r for r in report["source_creates"] if r["script_ref"] == path]
        require([ref["source_offset_start"], ref["source_offset_end_exclusive"] + 1] == row[2:4]
                and ref["function"] == row[11], "Q16 CREATE range")
    else:
        ref, = [r for r in report["source_creates"] if r["block_sha256"] == site.block_sha]
        if q == "11":
            require([ref["start_byte"], ref["end_byte"]] == row[2:4]
                    and ref["parameter_references"] == row[15]
                    and ref["template_bindings"] == row[13], "Q11 CREATE reference")
        else:
            require([[ref["template_path"], ref["template_ordinal"]]] == row[13]
                    and ref["functionset"] == "ExChangeMan", "Q28 CREATE reference")
    require(ref.get("direction", ref.get("direction_raw")) == row[10], "CREATE direction")
    return dict(fields, floor=site.floor, x=site.x, y=site.y, graphic=site.graphic)


def _pairs(before, after):
    left = {s["floor"]: s for s in before}
    right = {s["floor"]: s for s in after}
    require(len(before) == len(after) == 2 and left.keys() == right.keys() == {3105, 3305},
            "Q28 same-floor coverage")
    result = []
    for floor, first, last in ((3305, 1, 0), (3105, 3, 2)):
        a, b = left[floor], right[floor]
        require(a["key"][0] == b["key"][0] and a["file_sha256"] == b["file_sha256"]
                and (a["key"][1], b["key"][1]) == (first, last), "Q28 CREATE pair")
        result.append(dict(floor=floor, upstream_key=a["key"], downstream_key=b["key"],
                           upstream_xy=[a["x"], a["y"]], downstream_xy=[b["x"], b["y"]]))
    return result


def source_report():
    receipt = _load(SITE_RECEIPT, SITE_BLOB)
    matrix = receipt["matrix"]
    inputs = _load(BOUNDARIES)["inputs"]
    selected = cases()
    reports = {q: _load(f"STONEAGE-QUEST{q}-{name}-R1.json", REPORTS[q])
               for q, name, _ in SPECS if q in {"11", "16", "28"}}
    blocks = frozen_catalogue()["source_event_blocks"]
    files = {f["sha256"]: f for f in inputs["files"]}
    sites, rows = audit_sites(), indexed(read(NPC)["create_rows"])
    placements = {tuple(r["key"]): r for r in matrix["placements"]}
    fields = {tuple(r["key"]): r for r in receipt["create_fields"]}

    def locations(path, ordinal, q):
        return [_site(q, path, s, reports[q], rows[s.key], placements[s.key], fields[s.key])
                for s in sites[path, ordinal]]

    sections = []
    for c in selected:
        group = [b for b in blocks if b["script_path"] == c.path]
        source, = files[group[c.ordinal]["source_file_sha"]]["sections"]
        record = _section(c, group, source)
        require(sites[c.path, c.ordinal] == c.sites, "fixture placement")
        sections.append(dict(record, sites=locations(c.path, c.ordinal, c.report)))
    upstream, = [r for r in matrix["rows"] if r["path"] == UPSTREAM]
    script, = [f for f in files.values() if f["focus"] == "28"]
    src, = script["sections"]
    bags = {ids: o for (p, ids), o in load_outcomes().items() if p == UPSTREAM}
    require(upstream["decision"] == "observed_bag_only" and upstream["ordinal"] == src["ordinal"] == 0
            and upstream["section_sha256"] == src["section_sha256"]
            and src["GetItem"] == [[2449, None]] and sections[-1]["debit"] == [[2449, 1]]
            and sections[-1]["credit"] == [1264, 1] and upstream["windows"] == len(bags) == 6
            and bags.keys() == {(2446,) * n for n in range(10, 16)}
            and all(o.ordinal == 0 and o.kind == "accepted" and o.grant == 1
                    and o.requested == (2449,) and o.inserted == (5,)
                    and o.cleared == tuple(range(5, 5 + len(ids))) for ids, o in bags.items()),
            "upstream inventory evidence")
    before = locations(UPSTREAM, 0, "28")
    require(upstream["sites"] == [s["key"] for s in before], "upstream CREATE references")
    return dict(schema="stoneage.quest.exchange.handoff-sources.r1", prior_blob=SITE_BLOB,
                carrier_sha256=CARRIER, itemset_sha256=inputs["itemset_sha256"], sections=sections,
                item_rows=_items(reports, inputs, selected),
                upstream=dict(path=UPSTREAM, ordinal=0, script_sha256=script["sha256"],
                              section_sha256=src["section_sha256"], sites=before, input_id=2446,
                              observed_counts=sorted(map(len, bags)), observed_credit=[2449, 1]),
                q28_pairs=_pairs(before, sections[-1]["sites"]),
                limits=dict(target_windows_in_prior_receipt=False, live_presence_verified=False,
                            condition_only_retention_verified=False, route_verified=False,
                            native_chain_verified=False, production_write=False))


if __name__ == "__main__":
    print(json.dumps(source_report(), sort_keys=True, indent=1))
