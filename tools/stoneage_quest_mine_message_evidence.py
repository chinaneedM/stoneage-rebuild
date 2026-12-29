"""Public CI evidence for two empty-bag MESSAGE openings on floor 1212.

No private input, callback or reply. QUEST08 hashes physical byte slices.
The catalogue hashes decoded, normalized sections. Keep both identities.
"""
from hashlib import sha256
import json

from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, bindings, frozen_catalogue, indexed, read, require,
)
from tools.stoneage_quest_exchange_sites import _check_report, _load


Q08 = ("STONEAGE-QUEST08-MINING-APPRAISAL-AND-LIMITSHOP-SOURCE-R1.json", REPORTS["08"])
INDEX = ("STONEAGE-QUEST-REQUEST-MESSAGE-INDEX-20261226.json", "d186e8f02370a034a4c67654ec9191fa29ef7148")
OPENINGS = ("STONEAGE-QUEST-REQUEST-MESSAGE-OPENINGS-20261226.json", "ac5b8b1dcdfc38ba2920ca0ac77be63c91858832")
CREATE = "sainasu/event/nevent03.create"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
META = {"EventNo": 1, "TYPE": 1, "EVENT": 1}


def _canonical(value):
    # Equality on Python containers would admit e.g. level True or group 1.0.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _addresses(catalogue, index, openings):
    """Rebuild the ordinary opening order. Pattern indices alone are shared."""
    messages = sorted((b["script_path"], b["script_block_ordinal"], b)
                      for b in catalogue["source_event_blocks"] if b["raw_type"] == "MESSAGE")
    require(index["catalogue_blob"] == CATALOGUE_BLOB and openings["index_blob"] == INDEX[1]
            and index["carrier_sha256"] == openings["carrier"] == CARRIER
            and len(messages) == len(index["shapes"]) == 769
            and openings["limits"]["reply"] is False and openings["limits"]["player_write"] is False,
            "different MESSAGE evidence scope")
    keys, sections = [], {}
    for n, ((path, ordinal, block), shape) in enumerate(zip(messages, index["shapes"], strict=True)):
        kind, widths, _ = shape
        if (block["event_number"] == -1 and block["source_operations"] == META
                and kind == "parsed" and 1 <= len(widths) <= 10
                and "PET" not in block["condition_keywords"] and n not in index["keywords"]):
            sections[path, ordinal] = block, shape
            keys.extend((path, ordinal, group) for group in range(1, len(widths)+1))
    require(len(sections) == 568 and len(keys) == len(openings["inputs"]) == len(openings["indices"]) == 1046
            and sha256(_canonical(keys).encode()).hexdigest() == openings["keys_sha256"],
            "ordinary opening order changed")
    return keys, sections


def _check_opening(doc, keys, address, path, ordinal, group, bag):
    require(keys[address] == (path, ordinal, group), "different opening owner")
    pattern = doc["indices"][address]
    require(type(pattern) is int and 0 <= pattern < len(doc["patterns"]), "invalid pattern address")
    checks = list(range(ordinal+1))
    groups = [-1]*ordinal + [group]
    # Both passes must reject all preceding sections and agree on the group.
    # None is the recorded absence of an operation or a post-state delta.
    expected = [checks*2, groups*2, [0, 4, 231], "return", None]
    require(_canonical(doc["inputs"][address]) == _canonical([bag, [], [], 1])
            and _canonical(doc["patterns"][pattern]) == _canonical(expected),
            "changed opening input, scan, window or effect")
    return pattern


def _section(script, event, ordinal, items, sections):
    path = script["path"]
    block, shape = sections[path, ordinal]
    expression = ",".join(f"LV>0&ITEM={n}" for n in items) if items else "LV>0"
    conditions = {"LV": 3, "ITEM": 3} if items else {"LV": 1}
    require(event["event"] == expression and event["type"] == block["raw_type"] == "MESSAGE"
            and event["commands"] == [] and block["source_file_sha"] == script["sha256"]
            and block["source_End_found"] is True and block["condition_present"] is True
            and block["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(expression.encode()).hexdigest()
            and _canonical([event["ordinal"], event["event_number"], block["event_number_literals"],
                            block["source_operations"], block["condition_keywords"], block["item_numeric_refs"],
                            block["end_set_flags"], block["has_noninteger_operation_arguments"], shape])
            == _canonical([ordinal, -1, [-1], META, conditions, {"predicate_ITEM": items}, [], [],
                           ["parsed", [2, 2, 2] if items else [1], False]]),
            "different mining MESSAGE or action")
    line = event["start_line"]
    require(type(line) is int and block["source_eventno_line"] == line
            and block["source_type_line"] == line+1 and event["end_line"] == line+4
            and 0 <= event["start_byte"] < event["end_byte"] <= script["bytes"],
            "different section location")
    return block


def _audit(cat, npc, mining, index, openings):
    require(mining["parent_rar_sha256"] == CARRIER, "different QUEST08 carrier")
    keys, sections = _addresses(cat, index, openings)
    sites, _, _ = bindings(cat, npc)
    actors = indexed(npc["create_rows"])
    rows = []
    for source, x, y, graphic, size, span, pos in (
            (4, 17, 15, 16025, 956, [737, 951], 763),
            (5, 11, 4, 16066, 462, [194, 458], 764)):
        path = f"sainasu/event/nevent03_{source+1}"
        site, = sites[path]
        actor = actors[site.key]
        _check_report("08", mining, site, path, actor)
        script, = [s for s in mining["source_scripts"] if s["path"] == path]
        archived, = [s for s in cat["source_scripts"] if s["path"] == path]
        # Only the final empty-bag branch is a display candidate. The six
        # single-item controls demonstrate why it cannot be used for all bags.
        controls = [[2472, 2473, 2474], [2469, 2470, 2471]] if source == 4 else []
        events = script["events"]
        require(site.key == (CREATE, source) and (site.floor, site.x, site.y, site.graphic) == (1212, x, y, graphic)
                and script["sha256"] == archived["original_sha256"] == actor[15][0][2]
                and script["bytes"] == archived["original_size"] == size
                and archived["actual_block_type_counts"] == {"MESSAGE": len(events)}
                and archived["create_source_references"] == 1
                and len(events) == len(controls)+1, "different mining source")
        for i, items in enumerate(controls):
            _section(script, events[i], i, items, sections)
            for group, number in enumerate(items, 1):
                _check_opening(openings, keys, 757+3*i+group-1, path, i, group, [number])
        ordinal, event = len(controls), events[-1]
        block = _section(script, event, ordinal, [], sections)
        pattern = _check_opening(openings, keys, pos, path, ordinal, 1, [])
        require(_canonical([event["start_byte"], event["end_byte"]]) == _canonical(span),
                "different empty-bag source slice")
        rows.append(dict(key=list(site.key), site=[site.floor, site.x, site.y], graphic=graphic,
                         script=path, ordinal=ordinal, source_line=block["source_type_line"], group=1,
                         opening=pos, pattern=pattern, byte_range=span, raw_sha256=event["block_sha256"],
                         section_sha256=block[SECTION], script_sha256=script["sha256"], script_bytes=size,
                         create_sha256=site.file_sha, create_block_sha256=site.block_sha, create_range=actor[2:4]))
    return dict(schema="stoneage.quest.mine-message-evidence.r1", rows=rows, item_controls=6,
                header=[0, 4, 231], opening_changes=0, reply_verified=False, gameplay_verified=False)


def audit():
    return _audit(frozen_catalogue(), read(NPC), _load(*Q08), _load(*INDEX), _load(*OPENINGS))


if __name__ == "__main__":
    print(_canonical(audit()))
