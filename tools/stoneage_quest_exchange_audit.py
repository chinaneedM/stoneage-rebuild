"""Reconcile retained PC exchange metadata. No archive, native callback or player save.

A case is one independently inspectable section. It says nothing about which
section would win in a full NPC conversation. Use --details for the disposition
of every ITEM_ONLY_ACCEPT_REVIEW section, including the unresolved ones.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import re

from tools.stoneage_character_npc_exchange_reference import (
    classify_block, corrected_additional_create, frozen_catalogue,
)
from tools.stoneage_character_npc_world_census import CARRIER, indexed, read, require
from tools.stoneage_quest32_module_audit import REC, ROOT, SPECS, git_blob, source_sha

NPC = "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
# The catalogue hashes the condition, but does not encode all command operands.
# Pin the independent reports as well, including the earlier byte-block format.
REPORTS = {
    "08": "df08a4d4eb5fafee227748d91ec7dffb4b888077",
    "09": "6e4606c26256f93875362326d2005cfa68a8d68e",
    "10": "2c8ecb15f68b931e3578897c92ab552313ae1e65",
    "11": "d1248d3a1976332f57eab46d7a09d854075c3805",
    "12": "95631cbaeea40260bfc14f7c37039950b495e000",
    "13": "660a9fb36e0ee5bb83d57e191c797c689b77314b",
    "14": "7df2db9dd475ece5497bcd58e7486347532799bf",
    "15": "e18743c702ee979cc96f009bed4d4f62a27f5bbc",
    "16": "b72c208b02c07e9d8f98cd2fda0248a4b975cd8e",
    "17": "20bae57956e9b3a25df94a71f47fff0641b81b4d",
    "18": "3924e900e265a957429aff2fbc7d51ac3dd5d937",
    "19": "ea0dc007016e4857550b76a1073cdbbd7975f00c",
    "20": "b7f4c7309bf4ae173994ee3ef8b7bd8301081d34",
    "21": "c5c3fb2901f496a6f6bbf826d2ba74262cb87092",
    "22": "b68107f63acd624f6c07b8eb490ab64961a8afed",
    "23": "303bafb317e5d5911c4a9bc23ac4ab90066b9b80",
    "24": "c7150d08cace8da3d6b5411036818e1baacb46dc",
    "25": "a52b4e5519912ac7e46e1f892cc01515861cf2e8",
    "26": "c106547ab9228c9505d84f69d8198743a6c2c17c",
    "27": "0054d4d716f99f56d58fc1a1729d70275b823e44",
    "28": "0cdd6b8f63c9620e47259d8f0b74649e1efb25b0",
    "29": "97edf42813e4457efcae3f28b58d15dead8aff03",
    "30": "22315fb6b4363aaafc98375a4fcda9498b608246",
    "31": "0a17857fc55fd5884963d1c00ffeb292ebc9f59b",
}


@dataclass(frozen=True)
class Site:
    key: tuple[str, int]
    file_sha: str
    block_sha: str
    floor: int
    x: int
    y: int
    graphic: int


@dataclass(frozen=True)
class Case:
    path: str
    ordinal: int
    report: str
    section_sha: str
    condition: str
    required: tuple[tuple[int, int], ...]
    debit: tuple[tuple[int, int], ...]
    credit: tuple[int, int]
    args: str
    sites: tuple[Site, ...]


def bindings(catalogue, npc):
    """Use both ordinal systems. Never fall back to a nearest row or a name."""
    source = catalogue["source"]
    require(source["original_RAR_sha256"] == npc["original_rar_sha256"] == CARRIER,
            "different carriers")
    rows = indexed(npc["create_rows"])
    files = {r[0]: r for r in npc["source_files"]}
    templates = indexed(npc["template_rows"])
    creates = {(r["create_source_path"], r["create_brace_ordinal"]): r
               for r in catalogue["source_creation_references"]}
    require(len(creates) == len(catalogue["source_creation_references"]) == 315,
            "duplicate or missing reference")
    sites = defaultdict(list)
    seen, counts = set(), Counter()
    for key, row in rows.items():
        if row[11] != "changeevent":
            continue
        require(len(row[13]) == len(row[15]) == 1, "ambiguous NPC source")
        template = tuple(row[13][0])
        require(templates[template][3:5] == ["changeevent", "ExChangeMan"]
                and files[template[0]][2] == source["qualifying_template_source_sha256"],
                "template mismatch")
        path, resolution, digest = row[15][0]
        require(resolution == "EXACT_SAME_NPC_SUBTREE_PATH" and files[path][2] == digest,
                "parameter identity")
        file_sha = files[key[0]][2]
        ref, corrected = corrected_additional_create(creates, key, row, file_sha, path, digest)
        if ref is None:
            counts["unindexed"] += 1
            continue
        identity = (ref["create_source_path"], ref["create_brace_ordinal"])
        require(identity not in seen and ref["create_source_sha"] == file_sha
                and (ref["original_script_path"], ref["original_script_sha"]) == (path, digest)
                and (ref["floorid"], ref["graphic_alias_numeric"]) == (row[5], row[6]),
                "NPC reference mismatch")
        seen.add(identity)
        counts["corrected" if corrected else "direct"] += 1
        center = ref["borncenter_numeric"]
        if center and len(center) == 2:
            require(row[8] is None, "unexpected center representation")
            counts["short_center"] += 1
            continue
        require(row[8] == center, "center mismatch")
        rect = row[7]
        if rect and rect[:2] == rect[2:] and row[9] == 1:
            sites[path].append(Site(key, file_sha, row[4], row[5], *rect[:2], row[6]))
    pending = sorted(set(creates) - seen)
    require(counts["unindexed"] == len(pending), "unbalanced NPC references")
    return sites, dict(counts), pending


def detail_index(blocks, scripts, *, include_world27=False):
    """Match earlier byte blocks and later normalized sections without equating hashes."""
    index, counts, extra = {}, Counter(), Counter()
    for q, name, field in SPECS:
        raw = (ROOT / REC / f"STONEAGE-QUEST{q}-{name}-R1.json").read_bytes()
        require(git_blob(raw) == REPORTS[q], "review changed report Q" + q)
        report = json.loads(raw)
        group = report[field]
        for script in [group] if isinstance(group, dict) else group:
            path = script["path"]
            if path not in scripts:
                counts["outside_paths"] += 1
                continue
            require(source_sha(script) == scripts[path], "source script changed")
            if "events" not in script:
                counts["aggregate_paths"] += 1
                continue
            for event in script["events"]:
                key = (path, event["ordinal"])
                b = blocks[key]
                condition = next(event[k] for k in ("condition_literal", "predicate", "event", "raw_condition")
                                 if k in event)
                digest = sha256(condition.encode()).hexdigest()
                require(digest == b["condition_expression_decoded_cp950_UTF8_sha256"]
                        and event.get("event_number", event.get("event_no")) == b["event_number"]
                        and event["type"] == b["raw_type"], "section identity")
                if "section_sha256" in event:
                    require(event["section_sha256"] == b["source_section_decoded_cp950_normalized_UTF8_sha256"]
                            and event.get("condition_sha256", event.get("predicate_sha256")) == digest,
                            "normalized section mismatch")
                    commands = next(event[k] for k in ("commands", "actions", "controls") if k in event)
                    extra.update(k for k, v in commands.items() if v and k not in b["source_operations"])
                    counts["normalized"] += 1
                else:
                    start = event.get("start_line", event.get("source_start_line"))
                    require(start == b["source_eventno_line"] or b["source_eventno_line"] is None,
                            "byte block header")
                    counts["byte_blocks"] += 1
                if key in index:
                    require((index[key][0], q, path) == ("10", "29", "king/event69_1"),
                            "unexpected repeated section")
                    counts["repeated"] += 1
                index[key] = q, event, condition, report
    if include_world27:
        # WORLD27 independently preserves exact line-hashed ACCEPT controls for
        # older handover scripts absent from the QUEST08-31 detail-report family.
        world27_path = "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-27-PET-HANDOVER-QUEST-BRANCHES-R1.json"
        world27_blob = "0a058e859d08c2a3ee72933193e2983cdf7fec4e"
        catalog_blob = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
        raw = (ROOT / REC / world27_path).read_bytes()
        require(git_blob(raw) == world27_blob, "WORLD27 source report blob changed")
        world27 = json.loads(raw)
        require(world27["input_git_blobs"].get(
            "research/recovered/STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
        ) == catalog_blob, "WORLD27 catalogue binding changed")
        for source in world27["source_scripts"]:
            path = source["path"]
            if path not in scripts:
                continue
            require(source["source_sha256"] == scripts[path], "WORLD27 source file SHA mismatch")
            for branch in source["branches"]:
                first = branch["scope_first_line"]
                matches = [b for (p, _), b in blocks.items()
                           if p == path and b["source_eventno_line"] == first]
                require(len(matches) == 1, "WORLD27 branch has no unique catalogue section")
                block = matches[0]
                fields = branch["ordered_control_fields"]
                values = {field["key"]: field["value"] for field in fields}
                condition = branch["event_predicate_literal"]
                require(branch["type_literal"] == block["raw_type"] == values.get("TYPE")
                        and int(values["EventNo"]) == block["event_number"]
                        and condition == values.get("EVENT")
                        and sha256(condition.encode()).hexdigest() ==
                            block["condition_expression_decoded_cp950_UTF8_sha256"],
                        "WORLD27 branch/catalogue control mismatch")
                commands = {}
                for field in fields:
                    if field["key"] not in ("EventNo", "TYPE", "EVENT"):
                        commands.setdefault(field["key"], []).append(field["value"])
                derived_counts = {k: len(v) for k, v in commands.items()}
                inventory_counts = {**derived_counts, "EventNo": 1, "TYPE": 1, "EVENT": 1}
                require(all(inventory_counts.get(k) == v for k, v in block["source_operations"].items()),
                        "WORLD27 catalogue operation subset mismatch: " + path + " line=" + str(first)
                        + " derived=" + str(inventory_counts) + " catalogue=" + str(block["source_operations"]))
                extra.update(k for k in inventory_counts if k not in block["source_operations"])
                event = dict(type=branch["type_literal"], event_number=int(values["EventNo"]),
                             condition_literal=condition,
                             section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                             commands=commands)
                key = (path, block["script_block_ordinal"])
                if key in index:
                    continue
                index[key] = ("WORLD27", event, condition, world27)
                counts["WORLD27"] += 1
        # INTEGRATION64 is a separately pinned source report for the
        # Hougyoku ACCEPT/REQUEST/MESSAGE script; its schema is not QUEST08-31.
        hougyoku_blob = "e30d42ef610f76b427777318bdc41261e663f7a7"
        raw = (ROOT / REC / "STONEAGE-INTEGRATION64-HOUGYOKU-SIX-ITEMS-ORIGINAL-SOURCE-R1.json").read_bytes()
        require(git_blob(raw) == hougyoku_blob, "INTEGRATION64 source report blob changed")
        hougyoku = json.loads(raw)
        source = hougyoku["source"]
        path = "extra/event/hougyoku"
        require(source["original_event_script_path"] == "npc/" + path
                and source["original_event_script_sha256"] == scripts[path],
                "INTEGRATION64 source script identity changed")
        for branch in hougyoku["four_original_TYPE_blocks"]:
            first = branch["source_TYPE_line"] - 1
            matches = [b for (p, _), b in blocks.items()
                       if p == path and b["source_eventno_line"] == first]
            require(len(matches) == 1, "INTEGRATION64 branch has no unique catalogue section")
            block = matches[0]
            commands = {}
            for row in branch["commands"]:
                commands.setdefault(row["op"], []).append(row["numeric_literal"])
            condition = next(iter(commands.get("EVENT", [])), None)
            require(condition is not None and branch["type"] == block["raw_type"]
                    and int(branch["event_number_literal"]) == block["event_number"]
                    and sha256(condition.encode()).hexdigest() ==
                        block["condition_expression_decoded_cp950_UTF8_sha256"],
                    "INTEGRATION64 branch/catalogue control mismatch")
            derived_counts = {k: len(v) for k, v in commands.items()}
            inventory_counts = {**derived_counts, "EventNo": 1, "TYPE": 1}
            require(all(inventory_counts.get(k) == v for k, v in block["source_operations"].items()),
                    "INTEGRATION64 catalogue operation subset mismatch")
            extra.update(k for k in inventory_counts if k not in block["source_operations"])
            event = dict(type=branch["type"], event_number=int(branch["event_number_literal"]),
                         condition_literal=condition,
                         section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                         commands=commands)
            key = (path, branch["ordinal"])
            if key not in index:
                index[key] = ("INTEGRATION64", event, condition, hougyoku)
                counts["INTEGRATION64"] += 1
    
        # QUEST19 lifecycle and WORLD09 GetRandItem evidence jointly bind
        # the marju ACCEPT section. Keep the two source reports independently pinned.
        q19_blob = "ea0dc007016e4857550b76a1073cdbbd7975f00c"
        w09_blob = "0c0841b43cfb6b3964b7f1f2753fc8405b004bfb"
        q19_raw = (ROOT / REC / "STONEAGE-QUEST19-MARJU-POST-TREASUREBAG-SOURCE-R1.json").read_bytes()
        w09_raw = (ROOT / REC / "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-09-GETRANDITEM-SOURCE-SLOTS-R1.json").read_bytes()
        require(git_blob(q19_raw) == q19_blob and git_blob(w09_raw) == w09_blob,
                "QUEST19/WORLD09 source report blob changed")
        q19, w09 = json.loads(q19_raw), json.loads(w09_raw)
        path = "extra/event/marju"
        require(q19["script_lifecycle_literal"]["promised_reward"] == {
            "script": path, "EventNo": 38, "predicates": ["ENDEV=37", "LV>49"],
            "GetRandItem_pool": "MAIL", "EndSetFlg": 38
        }, "QUEST19 promised reward lifecycle changed")
        source = next(s for s in q19["original_scripts"] if s["path"] == path)
        require(source["sha256"] == scripts[path] and source["source_event_block_count"] == 3,
                "QUEST19 marju source identity changed")
        random_row, = [r for r in w09["original_getranditem_blocks"]
                       if r["script_path"] == path and r["block_ordinal"] == 1]
        require(random_row["source_file_sha256"] == scripts[path]
                and random_row["source_type"] == "ACCEPT"
                and random_row["source_section_sha256"] ==
                    blocks[path, 1]["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and random_row["original_item_candidates_ordered"] == [2688, 2689, 2690],
                "WORLD09 marju reward block identity changed")
        block = blocks[path, 1]
        condition = "&".join(q19["script_lifecycle_literal"]["promised_reward"]["predicates"])
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == 38
                and sha256(condition.encode()).hexdigest() ==
                    block["condition_expression_decoded_cp950_UTF8_sha256"],
                "QUEST19 marju condition/catalogue identity mismatch")
        commands = {"EVENT": [condition], "GetRandItem": ["2688,2689,2690"],
                    "EndSetFlg": ["38"]}
        derived_counts = {k: len(v) for k, v in commands.items()}
        inventory_counts = {**derived_counts, "EventNo": 1, "TYPE": 1}
        require(all(inventory_counts.get(k) == v for k, v in block["source_operations"].items()),
                "QUEST19 marju command inventory mismatch")
        extra.update(k for k in inventory_counts if k not in block["source_operations"])
        event = dict(type="ACCEPT", event_number=38, condition_literal=condition,
                     section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                     commands=commands)
        key = (path, 1)
        if key not in index:
            index[key] = ("QUEST19+WORLD09", event, condition, q19)
            counts["QUEST19+WORLD09"] += 1
        # WORLD09 carries exact source-file and normalized-section identities
        # plus ordered GetRandItem candidates, but deliberately not EVENT text.
        w09_blob = "0c0841b43cfb6b3964b7f1f2753fc8405b004bfb"
        raw = (ROOT / REC / "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-09-GETRANDITEM-SOURCE-SLOTS-R1.json").read_bytes()
        require(git_blob(raw) == w09_blob, "WORLD09 source report blob changed")
        w09 = json.loads(raw)
        for row in w09["original_getranditem_blocks"]:
            path, ordinal = row["script_path"], row["block_ordinal"]
            key = (path, ordinal)
            block = blocks.get(key)
            if block is None or key in index:
                continue
            require(row["source_file_sha256"] == scripts[path]
                    and row["source_type"] == block["raw_type"] == "ACCEPT"
                    and row["source_section_sha256"] ==
                        block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                    "WORLD09 source section identity mismatch")
            candidates = row["original_item_candidates_ordered"]
            require(candidates and all(type(v) is int and v > 0 for v in candidates),
                    "WORLD09 candidate list invalid")
            commands = {"GetRandItem": [",".join(map(str, candidates))]}
            event = dict(type="ACCEPT", event_number=block["event_number"],
                         condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                         section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                         commands=commands)
            index[key] = ("WORLD09", event, None, w09)
            counts["WORLD09"] += 1
        # WORLD21 independently records original GetPet ACCEPT branches,
        # including their source-file SHA, EVENT literal and ordered action fields.
        world21_blob = "f8614b9e90e548efb6d61e269d725d17ea173a74"
        raw = (ROOT / REC / "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-21-GETPET-QUEST-BRANCHES-R1.json").read_bytes()
        require(git_blob(raw) == world21_blob, "WORLD21 source report blob changed")
        world21 = json.loads(raw)
        for source in world21["source_GetPet_scripts_and_event_blocks"]:
            path = source["path"]
            if path not in scripts:
                continue
            require(source["source_sha256"] == scripts[path],
                    "WORLD21 source file SHA mismatch: " + path)
            for branch in source["commands"]:
                if branch["source_type_literals"] != ["ACCEPT"]:
                    continue
                eventno_fields = [field for field in branch["raw_action_and_gate_fields"]
                                   if field["field"] == "EventNo"]
                require(len(eventno_fields) == 1, "WORLD21 EventNo line is ambiguous: " + path)
                matches = [(key, block) for key, block in blocks.items()
                           if key[0] == path and block["source_eventno_line"] == eventno_fields[0]["line"]]
                require(len(matches) == 1, "WORLD21 branch has no unique catalogue section: " + path)
                key, block = matches[0]
                if key in index:
                    continue
                require(block["raw_type"] == "ACCEPT",
                        "WORLD21 branch does not bind ACCEPT catalogue section: " + path)
                condition, = branch["event_condition_literals"]
                fields = {field["field"]: field["value"]
                          for field in branch["raw_action_and_gate_fields"]}
                require(fields.get("TYPE") == "ACCEPT"
                        and fields.get("EVENT") == condition
                        and sha256(condition.encode()).hexdigest() ==
                            block["condition_expression_decoded_cp950_UTF8_sha256"]
                        and int(fields["EventNo"]) == block["event_number"],
                        "WORLD21 branch/catalogue control mismatch: " + path)
                commands = {}
                for field in branch["raw_action_and_gate_fields"]:
                    if field["field"] not in ("EventNo", "TYPE", "EVENT"):
                        commands.setdefault(field["field"], []).append(field["value"])
                inventory_counts = {k: len(v) for k, v in commands.items()}
                inventory_counts.update(EventNo=1, TYPE=1, EVENT=1)
                require(all(inventory_counts.get(k) == v
                            for k, v in block["source_operations"].items()),
                        "WORLD21 command inventory mismatch: " + path)
                extra.update(k for k in inventory_counts if k not in block["source_operations"])
                event = dict(type="ACCEPT", event_number=int(fields["EventNo"]),
                             condition_literal=condition,
                             section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                             commands=commands)
                if key not in index:
                    index[key] = ("WORLD21", event, condition, world21)
                    counts["WORLD21"] += 1
        # QUEST18 pins the sink01 NpcWarp candidate list and exact script SHA.
        # Its summary does not disclose EVENT text; preserve the catalogue hash only.
        q18_blob = "3924e900e265a957429aff2fbc7d51ac3dd5d937"
        raw = (ROOT / REC / "STONEAGE-QUEST18-GIIRU-SINK-SOURCE-R1.json").read_bytes()
        require(git_blob(raw) == q18_blob, "QUEST18 source report blob changed")
        q18 = json.loads(raw)
        path = "giiru/event/sink/sink01"
        source, = [r for r in q18["original_script_rows"] if r["path"] == path]
        warp, = [r for r in q18["repeated_NpcWarp_lists"] if r["script"] == path]
        require(source["original_sha256"] == scripts[path]
                and source["event_blocks"] == 4 and warp["literal_NpcWarp_count"] == 1
                and warp["all_lists_in_this_script_equal"] is True,
                "QUEST18 sink01 source identity changed")
        key = (path, 1)
        block = blocks[key]
        candidates = warp["one_verified_repeated_candidate_list"]
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == -1
                and block["source_operations"].get("NpcWarp") == 1
                and len(candidates) == 4 and all(len(v) == 3 for v in candidates),
                "QUEST18 sink01 transfer section mismatch")
        commands = {"NpcWarp": [json.dumps(candidates, separators=(",", ":"))]}
        event = dict(type="ACCEPT", event_number=-1,
                     condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                     section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                     commands=commands)
        if key not in index:
            index[key] = ("QUEST18", event, None, q18)
            counts["QUEST18"] += 1
        # QUEST18's six sink44/sink55 siblings share one ordered candidate
        # list across repeated NpcWarp occurrences in each original script.
        q18_blob = "3924e900e265a957429aff2fbc7d51ac3dd5d937"
        raw = (ROOT / REC / "STONEAGE-QUEST18-GIIRU-SINK-SOURCE-R1.json").read_bytes()
        require(git_blob(raw) == q18_blob, "QUEST18 source report blob changed")
        q18 = json.loads(raw)
        for warp in q18["repeated_NpcWarp_lists"]:
            path = warp["script"]
            if not path.endswith(("sink044", "sink044a", "sink044b", "sink044c", "sink055", "sink055a")):
                continue
            source, = [r for r in q18["original_script_rows"] if r["path"] == path]
            require(source["original_sha256"] == scripts[path]
                    and warp["all_lists_in_this_script_equal"] is True,
                    "QUEST18 sibling source identity changed: " + path)
            candidates = warp["one_verified_repeated_candidate_list"]
            require(len(candidates) >= 1 and all(len(v) == 3 for v in candidates),
                    "QUEST18 sibling candidate tuple malformed: " + path)
            matching = [(key, block) for key, block in blocks.items()
                        if key[0] == path and block["raw_type"] == "ACCEPT"
                        and block["source_operations"].get("NpcWarp") == 1]
            require(len(matching) == warp["literal_NpcWarp_count"],
                    "QUEST18 sibling NpcWarp occurrence count mismatch: " + path)
            for key, block in matching:
                if key in index:
                    continue
                commands = {"NpcWarp": [json.dumps(candidates, separators=(",", ":"))]}
                event = dict(type="ACCEPT", event_number=block["event_number"],
                             condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                             section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                             commands=commands)
                index[key] = ("QUEST18", event, None, q18)
                counts["QUEST18"] += 1
        # INTEGRATION73 independently pins the two Samugiru original event
        # scripts and every normalized block; it contains static operands only.
        integration73_blob = "89dd58d9c9282981fdc87ca012dc4b7e156226aa"
        raw = (ROOT / REC / "STONEAGE-INTEGRATION73-SAMUGIRU-SOURCE-12-ORIGINAL-ITEM-PIXELS-R1.json").read_bytes()
        require(git_blob(raw) == integration73_blob, "INTEGRATION73 source report blob changed")
        integration73 = json.loads(raw)
        source_files = {r["path"]: r for r in integration73["original_source_files"]}
        for row in integration73["original_event_blocks_static_source"]:
            path, ordinal = row["source_script"], row["source_ordinal"]
            if path not in ("poru/samugiru", "poru/girl") or path not in scripts:
                continue
            source = source_files[path]
            require(source["sha256"] == scripts[path],
                    "INTEGRATION73 original script SHA mismatch: " + path)
            key = (path, ordinal)
            block = blocks.get(key)
            require(block is not None
                    and block["source_eventno_line"] == row["source_line_start_1based"]
                    and block["raw_type"] == row["literal_type"]
                    and block["event_number"] == row["literal_eventno"],
                    "INTEGRATION73 event block identity mismatch: " + path + "#" + str(ordinal))
            condition = row["literal_event_condition"]
            require(sha256(condition.encode()).hexdigest() ==
                    block["condition_expression_decoded_cp950_UTF8_sha256"]
                    and row["original_block_sha256"],
                    "INTEGRATION73 condition/block digest mismatch: " + path + "#" + str(ordinal))
            commands = {}
            for command, field in (("GetItem", "literal_GetItem"),
                                   ("DelItem", "literal_DelItem"),
                                   ("NpcWarp", "literal_NpcWarp")):
                values = row[field]
                if values:
                    commands[command] = list(values)
            inventory = {name: len(values) for name, values in commands.items()}
            inventory.update(EVENT=1, EventNo=1, TYPE=1)
            require(all(inventory.get(name) == count
                        for name, count in block["source_operations"].items()),
                    "INTEGRATION73 command inventory mismatch: " + path + "#" + str(ordinal))
            extra.update(name for name in inventory if name not in block["source_operations"])
            event = dict(type=row["literal_type"], event_number=row["literal_eventno"],
                         condition_literal=condition,
                         section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                         commands=commands)
            if key not in index:
                index[key] = ("INTEGRATION73", event, condition, integration73)
                counts["INTEGRATION73"] += 1
    return index, dict(counts), dict(extra)


def operands(q, event):
    if q in ("08", "11"):
        pairs = []
        for cmd in event["commands"]:
            if q == "08":
                qty = cmd["explicit_quantity"]
                value = str(cmd["item_id"]) + (f"*{qty}" if qty is not None else "")
            else:
                value = cmd["raw_operand"]
            pairs.append((cmd["name"], value))
        require(len(pairs) == len(dict(pairs)), "repeated command")
        return dict(pairs)
    raw = event["controls"] if q == "16" else event["commands"]
    require(all(len(values) == 1 for values in raw.values()), "action cardinality")
    return {name: values[0] for name, values in raw.items()}


def item_ids(q, report):
    if q == "08":
        return {r[0] for r in report["prior_item01_numeric_rows_2469_to_2474"]}
    key = {"11": "source_item_evidence", "16": "items"}.get(q, "source_items")
    ids = set()
    for item in report[key]:
        rows = item.get("source_rows", item.get("source_row_reconstructions"))
        if any(r["table"] == "itemset.txt" and re.fullmatch("[0-9a-f]{64}", r["sha256"])
               for r in rows):
            ids.add(item.get("item_id", item.get("item_ID")))
    return ids


def amounts(tokens, *, explicit=False):
    out = {}
    for token in tokens:
        match = re.fullmatch(r"([1-9][0-9]*)(?:\*([1-9][0-9]*))?", token)
        if not match or (explicit and not match[2]):
            return ()
        number = int(match[1])
        if number in out:
            return ()
        out[number] = int(match[2] or "1")
    return tuple(sorted(out.items()))


def verify_site(q, report, site, path):
    # Two older parsers cut CREATE at different boundaries. Never compare
    # their brace-slice hashes to the NPC index as if the ranges were equal.
    if q in ("16", "17"):
        files = report["source_files" if q == "16" else "source_manifest"]
        require([v["sha256"] for v in files if v["path"] == site.key[0]] == [site.file_sha],
                "CREATE file mismatch")
        rows = [v for v in report["source_creates"] if v["script_ref"] == path]
    else:
        field = "source_block_sha256" if q == "08" else "block_sha256"
        rows = [v for v in report["source_creates"] if v[field] == site.block_sha]
    require(len(rows) == 1, "missing or ambiguous CREATE evidence")
    r = rows[0]
    ordinal = r.get("ordinal", r.get("source_block_ordinal", r.get("create_ordinal")))
    corner = r.get("borncorner", r.get("borncorner_raw"))
    require((r["floor"], r["graphic_alias"], ordinal) == (site.floor, site.graphic, site.key[1])
            and corner == [site.x, site.y] * 2, "CREATE placement mismatch")
    if q == "08":
        require((r["source_file"], r["parameter_file"]) == (site.key[0], path), "Q08 placement")
    if q == "11":
        require(r["file"] == site.key[0] and [a[0] for a in r["parameter_references"]] == [path],
                "Q11 placement")
    if q == "28":
        require((r["create_path"], r["script_path"]) == (site.key[0], path), "Q28 placement")


def qualify(block, detail, sites):
    if detail is None:
        return "missing_detail"
    q, event, condition, report = detail
    if not block["source_End_found"] or block["source_eventno_line"] is None or any(
            event.get(k) for k in ("bare_Break_lines", "malformed_EventEnd_prefix_lines",
                                   "other_numeric_controls", "extra_controls")):
        return "control"
    actions = operands(q, event)
    if (set(actions) != {"DelItem", "GetItem"} or block["source_operations"] !=
            {"TYPE": 1, "EventNo": 1, "EVENT": 1, "DelItem": 1, "GetItem": 1}):
        return "other_action"
    if "," in condition:
        # Only the same-item threshold lists can share one fixture with
        # an explicit debit. Preserve source order for first-match testing.
        branches = [re.fullmatch(r"ITEM=([1-9][0-9]*)\*([1-9][0-9]*)", t)
                    for t in condition.split(",")]
        if not all(branches) or len({m[1] for m in branches}) != 1:
            return "mixed_alternatives"
        needed = ((int(branches[0][1]), min(int(m[2]) for m in branches)),)
    else:
        terms = condition.split("&")
        if terms[0] == "LV>0":
            terms = terms[1:]
        if not terms or any(not t.startswith("ITEM=") for t in terms):
            return "condition"
        needed = amounts(t[5:] for t in terms)
    debit = amounts(actions["DelItem"].split(","), explicit=True)
    credit = amounts(actions["GetItem"].split(","))
    if not debit:
        return "implicit_or_complex_deletion"
    if not needed or len(credit) != 1 or not set(debit) <= set(needed):
        return "unmatched_amount"
    refs = block["item_numeric_refs"]
    for name, pairs in (("predicate_ITEM", needed), ("DelItem", debit), ("GetItem", credit)):
        require(sorted(refs[name]) == [k for k, _ in pairs], "catalogue item disagreement")
    require({i for i, _ in needed + credit} <= item_ids(q, report), "missing report item")
    if not sites:
        return "no_fixed_site"
    for site in sites:
        verify_site(q, report, site, block["script_path"])
    args = f"EVENT:{condition}|DelItem:{actions['DelItem']}|GetItem:{actions['GetItem']}"
    return Case(block["script_path"], block["script_block_ordinal"], q,
                block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                condition, needed, debit, credit[0], args, tuple(sites))


def audit():
    cat = frozen_catalogue()
    scripts = {r["path"]: r["original_sha256"] for r in cat["source_scripts"]}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]}
    require(len(scripts) == 295 and len(blocks) == 1349 and
            all(scripts[p] == b["source_file_sha"] for (p, _), b in blocks.items()) and
            all(scripts[r["original_script_path"]] == r["original_script_sha"]
                for r in cat["source_creation_references"]), "catalogue keys")
    sites, joins, pending = bindings(cat, read(NPC))
    index, coverage, extra = detail_index(blocks, scripts)
    candidates = {key: qualify(b, index.get(key), sites[key[0]]) for key, b in blocks.items()
                  if classify_block(b) == "ITEM_ONLY_ACCEPT_REVIEW"}
    cases = [c for c in candidates.values() if isinstance(c, Case)]
    report = dict(scope="PC_MIXED25_SECTION_FIXTURES_ONLY", scripts=len(scripts), sections=len(blocks),
                  npc=joins, unmatched_catalogue_keys=pending, report_sections=coverage,
                  unique_matched_sections=len(index), additional_commands=extra,
                  candidates=len(candidates), holds=dict(Counter(c for c in candidates.values() if isinstance(c, str))),
                  fixture_sections=len(cases), fixture_scripts=len({c.path for c in cases}),
                  fixture_sites=len({s.key for c in cases for s in c.sites}),
                  section_site_pairs=sum(len(c.sites) for c in cases))
    return report, candidates


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    summary, review = audit()
    if parser.parse_args().details:
        summary["review"] = [
            dict(script=p, section=i, disposition=c if isinstance(c, str) else "fixture",
                 sites=[] if isinstance(c, str) else [s.key for s in c.sites])
            for (p, i), c in sorted(review.items())]
    print(json.dumps(summary, indent=2, sort_keys=True))
