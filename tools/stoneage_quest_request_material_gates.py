"""Compare static material declarations, two guards and ten site-11 observations.

No predicate is executed. A matching location or inventory never connects
separate trials, establishes travel or authorizes a debit or reward.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_random_operands as random_operands
from tools.stoneage_character_npc_exchange_reference import CATALOGUE, CATALOGUE_BLOB
from tools.stoneage_character_npc_world_census import PINS
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

MINING = "STONEAGE-QUEST12-MINING-COMPETITION-ORIGINAL-SOURCE-R1.json"
EVENTS = "STONEAGE-QUEST22-HEKISEI-ORIGINAL-SOURCE-AND-THREE-SCENES-R1.json"
WARP = "STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json"
GUARDS = "STONEAGE-INTEGRATION96-DUNGEON01-SEVEN-WARPMAN-ORIGINAL-SOURCE-R1.json"
SOURCES = {NPC: PINS[NPC], CATALOGUE: CATALOGUE_BLOB, split.NAME: split.BLOB, EVENTS: REPORTS["22"],
           MINING: REPORTS["12"], random_operands.WORLD: random_operands.WORLD_BLOB,
           random_operands.NAME: random_operands.BLOB,
           WARP: "006f47a7aed7a565a643d6bf0d1f477a584d63db", GUARDS: "f98ebaad7c730df91737f293f109dc4eda7a3bc3"}
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
ROWS_SHA256 = "37a364a81f0caaa6ba414fe6cb00821d12c553be5d6e345a4c9ca06feda48063"


def _create(npc, filename, ordinal, script, kind):
    (pos, row), = ((i, r) for i, r in enumerate(npc["create_rows"]) if _same(r[:2], [filename, ordinal]))
    file_sha, = (s[2] for s in npc["source_files"] if s[0] == script)
    require(type(row[7]) is list and len(row[7]) == 4 and row[11] == kind and _same(row[15], [[script, "EXACT_SAME_NPC_SUBTREE_PATH", file_sha]])
            and _same(row[7], row[7][:2]*2), "different CREATE target")
    return dict(create_file=filename, ordinal=ordinal, create_index=pos, block=row[4], script=script,
                sha256=file_sha, point=[row[5], *row[7][:2]], graphic=row[6])


def _guards(npc, event, warp, guards):
    custody = guards["source_custody"]
    filename = custody["original_CREATE_relpath"]
    file_sha, = (r[2] for r in npc["source_files"] if r[0] == filename)
    require(custody["private_zip_sha256"] == event["private_verified_carriers"]["NPC_sha256"]
            and custody["original_CREATE_sha256"] == file_sha
            and guards["bounds"]["native_warp_or_party_gate_execution_verified"] is False
            and guards["bounds"]["FREE_expression_evaluated_in_native_server"] is False, "guard provenance")
    for ordinal, active, ended, items in ((252, [46], [4], [2767, 2768]), (254, [], [46], [2766])):
        (gi, g), = ((i, r) for i, r in enumerate(guards["seven_guardians"])
                    if _same(r["create_index_0based"], ordinal))
        path = g["handler_relpath"]
        record = _create(npc, filename, ordinal, path, "npcgen_warpman")
        (ri, ref), = ((i, r) for i, r in enumerate(warp["source_create_references"])
                     if _same([r["source_create_path"], r["source_create_brace_ordinal"]], [filename, ordinal]))
        (wi, seg), = ((i, r) for i, r in enumerate(warp["source_control_segments"]) if r["script_path"] == path)
        point, target = ([g[k][x] for x in ("floor", "x", "y")] for k in ("source", "handler_target"))
        require(path == ref["original_source_script_path"] and ref["source_create_sha256"] == file_sha
                and record["block"] == g["create_block_sha256"]
                and record["sha256"] == g["handler_sha256"] == ref["original_source_script_sha256"]
                == seg["original_file_sha256"] and _same(record["point"], point)
                and _same([ref["floor_id"], ref["graphic_alias_numeric"]], [point[0], record["graphic"]])
                and _same(seg["source_warp_coordinate_triples"], [target]), "unbound guard or location")
        terms = ["LV>64", *[f"ENDEV={n}" for n in ended], *[f"NOWEV={n}" for n in active],
                 *[f"ITEM={n}" for n in items]]
        require(g["handler_free_literal"].split("&") == terms and g["handler_money_literal"] == "-1"
                and _same([seg["source_segment_ordinal"], seg["source_NOWEV_number_values"],
                           seg["source_ENDEV_number_values"], seg["source_item_numbers_by_operation"],
                           seg["source_misc_numeric_fields"]], [0, active, ended, {"condition_ITEM": items}, {"MONEY": -1}]),
                "different static guard fields")
        yield dict(**record, guardian_index=gi, reference_index=ri, segment_index=wi, segment=0,
                   section=seg["source_segment_decoded_cp950_utf8_sha256"], target=target,
                   level_above=64, active=active, ended=ended, items=items, money_literal=-1)


def _locations(npc, event, doc, blocks):
    # The older event report and NPC table use distinct CREATE block hash formats.
    # Match the entire file and the ordinal before comparing their placement fields.
    filename = "jaruga/event/hekisei.create"
    sha, = (s[2] for s in npc["source_files"] if s[0] == filename)
    require(any(s["path"] == filename and s["sha256"] == sha for s in event["source_manifest"]),
            "unrelated event sources")
    for site in (9, 10, 11, 12):
        owner, = (r for r in doc["sources"]["owners"] if _same(r[0], site))
        record = _create(npc, filename, owner[2], split.PATHS[site], "changeevent")
        (pos, place), = ((i, r) for i, r in enumerate(event["source_creates"]) if _same(r["ordinal"], owner[2]))
        require(_same(owner[1:], [filename, place["ordinal"], place["floor"], record["block"], record["sha256"]])
                and place["script_ref"] == record["script"] and _same(place["graphic_alias"], record["graphic"])
                and _same([place["floor"], *place["borncorner"]], [*record["point"], *record["point"][1:]]),
                "different task location")
        script, = (s for s in event["source_scripts"] if s["path"] == record["script"])
        for row in script["events"]:
            b = blocks[script["path"], row["ordinal"]]
            require(b["source_file_sha"] == script["sha256"] == record["sha256"]
                    and _same([row["ordinal"], row["event_no"], row["type"], row["section_sha256"]],
                              [b["script_block_ordinal"], b["event_number"], b["raw_type"], b[SECTION]]),
                    "different task section")
        yield dict(**record, site=site, location_index=pos)


def _declarations(event, blocks):
    for item in range(2766, 2771):
        refs = event["full_2205_NPC_GetItem_literal_occurrences"][str(item)]
        matches = [b for b in blocks.values() if item in b["item_numeric_refs"].get("GetItem", [])]
        require(len(refs) == len(matches) == int(item >= 2768), "direct grant scope")
        if refs:
            ref, = refs
            b, = matches
            require(ref["path"] == b["script_path"] and _same(b["item_numeric_refs"]["GetItem"], [item]),
                    "unrelated item declaration")
            yield dict(item=item, script=ref["path"], line=ref["physical_line"], line_sha256=ref["source_line_sha256"],
                       ordinal=b["script_block_ordinal"], section=b[SECTION])


def _mining(doc, blocks):
    """Keep static operands separate from physical debits, even for the same section."""
    scans = doc["get_item_source_occurrences_across_all_2205_files"]
    key = "item_numeric_refs"
    require(_same(doc["verified_original_NPC_members"], 2205), "different grant scan")
    locations = []
    for item in (2527, 2533, 2534, 2535, 2536):
        seen = []
        for ref in scans[str(item)]:
            script, = (s for s in doc["scripts"] if s["path"] == ref["path"])
            line = ref["source_line"]
            section, = (s for s in script["events"] if s["source_start_line"] <= line <= s["source_end_line"])
            block = blocks[ref["path"], section["ordinal"]]
            require(script["sha256"] == block["source_file_sha"] and _same(section["source_start_line"],
                    block["source_eventno_line"]) and _same(section["event_number"], block["event_number"])
                    and _same(block[key]["GetItem"], [item]), "different mining section")
            grants, = (c for c in section["commands"] if c["key"] == "GetItem")
            debits = [op for c in section["commands"] if c["key"] == "DelItem" for op in c["operands"]]
            require(_same([v["item_id"] for v in grants["operands"]], [item])
                    and _same([v["item_id"] for v in debits], block[key].get("DelItem", [])),
                    "changed mining operands")
            seen.append((script["path"], section["ordinal"]))
            locations.append(dict(script=script["path"], ordinal=section["ordinal"], line=line,
                                  number=section["event_number"], item=item, section=block[SECTION],
                                  debit_terms=debits, predicate_items=block[key].get("predicate_ITEM", [])))
        require(sorted(seen) == sorted(k for k, b in blocks.items() if item in b[key].get("GetItem", [])),
                "different direct declaration coverage")
    return locations


def _absent(blocks):
    """Only the two named operation families can be excluded by these tables."""
    missing = [2533, 2534, 2766, 2767]
    require(not any(set(missing).intersection(b["item_numeric_refs"].get("GetItem", [])) for b in blocks.values()),
            "unexpected literal declaration")
    scan = random_operands.report()
    positions = [v for row in scan["entries"] for v in row["slots"]]
    require(not set(missing).intersection(positions), "unexpected random candidate")
    return dict(items=missing, random_sections=scan["summary"]["sections"], positions=len(positions),
                numeric=scan["summary"]["numeric_positions"], distinct=scan["summary"]["distinct_ids"])


def _inputs(doc, blocks):
    for case, (tag, start, order, flag, fault) in enumerate(split.cases()):
        if 11 not in order:
            continue
        require(serialize(doc["cases"][case]) == serialize([tag, asdict(start), order, flag, fault]),
                "different case")
        step = order.index(11)
        history = doc["observations"][tag]
        require(len(history) == len(order) and history[step]["stop"] == "return", "unreturned contact")
        row, first = history[step], _post(start)
        previous, before = None, first
        if step:
            prior = history[step-1]
            require(prior["stop"] == "return" and "post" in prior, "no prior return")
            previous = dict(contact=step-1, script=split.PATHS[order[step-1]], trace=digest(prior))
            before = prior["post"]
        ordinal, group = row["selected"][0]
        b = blocks[split.PATHS[11], ordinal]
        require(_same(ordinal, b["script_block_ordinal"]) and type(group) is int, "selection")
        yield dict(case=tag, case_index=case, contact=step, order=list(order), fault=fault, initial=first,
                   previous=previous, before=before, script=split.PATHS[11], section=b[SECTION], number=b["event_number"],
                   ordinal=ordinal, group=group, type=b["raw_type"], trace=digest(row), replies=row["replies"],
                   cleared=row["cleared"], requested=row["requested"], inserted=row["inserted"], post=row["post"])


def _validate(details):
    require(digest(details) == ROWS_SHA256, "changed material gate record or source position")
    rows = details["inputs"]
    return dict(guards=len(details["guards"]), locations=len(details["locations"]), inputs=len(rows),
                selections=dict(Counter(r["type"] for r in rows)), with_insertion=sum(bool(r["inserted"]) for r in rows),
                fault_controls=sum(r["fault"] is not None for r in rows),
                missing_direct_and_random=details["absent"]["items"])


@cache
def _public():
    npc, cat, doc = read(NPC), frozen_catalogue(), split.load_report()
    event, warp, guards = (_load(name, SOURCES[name]) for name in (EVENTS, WARP, GUARDS))
    require(npc["original_rar_sha256"] == cat["source"]["original_RAR_sha256"]
            == event["private_verified_carriers"]["parent_RAR_sha256"] == warp["source"]["parent_RAR_sha256"]
            == CARRIER, "different source archives")
    mining = _load(MINING, SOURCES[MINING])
    require(mining["parent_RAR_sha256"] == CARRIER
            and mining["source_archive_sha256"] == event["private_verified_carriers"]["NPC_sha256"],
            "different mining archive")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]}
    require(len(blocks) == len(cat["source_event_blocks"]), "duplicate section")
    details = dict(mining=_mining(mining, blocks), absent=_absent(blocks),
                   guards=list(_guards(npc, event, warp, guards)), locations=list(_locations(npc, event, doc, blocks)),
                   direct=list(_declarations(event, blocks)), inputs=list(_inputs(doc, blocks)))
    return serialize(dict(schema="stoneage.quest.request-material-gates.r1", sources=SOURCES,
                          carrier=CARRIER, sha256=ROWS_SHA256, summary=_validate(details), **details,
                          limits=dict(gate_passage=False, mandatory_route=False, charge=False, drops=False,
                                      service_return=False, linked_trials=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    print(serialize(report() if parser.parse_args().details else report()["summary"]))
