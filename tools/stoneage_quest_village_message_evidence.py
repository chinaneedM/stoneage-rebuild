"""Public CI checks for two MESSAGE openings and five existing village actors.

One opening belongs to a script, even when four CREATE records use it.
No private files, text fields, callback execution, replies or travel tests.
"""
from hashlib import sha256

from tools.stoneage_quest_exchange_audit import CARRIER, NPC, bindings, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_sites import GENERATION, _load
from tools.stoneage_quest_mine_message_evidence import (
    CATALOGUE_BLOB, INDEX, META, OPENINGS, SECTION, _addresses, _canonical,
)


REUSE = ("STONEAGE-CHARACTER-NPC-GENERATION-REUSE-CI-20261223.json",
         "c18392f8b546aafe109137b964a8807af3cfb503")
INTERACTIONS = ("STONEAGE-CHARACTER-NPC-GENERATION-INTERACTIONS-CI-20261223.json",
                "1cda642e8413ed5d3b0b7a635514aa1827e26ab9")
DEFECTS = ("STONEAGE-QUEST-REQUEST-CONDITION-EXCEPTIONS-20261226.json",
           "15bc26d8a3267b4b0a6a79111cce10c14a863ffd")
SPECIAL = ("STONEAGE-QUEST-REQUEST-MESSAGE-SPECIAL-20261226.json",
           "079745924ab6dbf3e54ea72412bb32388853a584")
PORU, PET, HELD = "poru/samugiru04", "sa60/newbie/petmaster", "sa60/newbie/fighter"
GRANDFATHER, NEWBIE = "poru/samugiru_grandfather.create", "sa60/newbie/newbie.create"
SITES = (
    (GRANDFATHER, 0, 1000, 72, 48, 16001),
    (NEWBIE, 4, 1003, 19, 15, 16122),
    (NEWBIE, 5, 2003, 11, 12, 16127),
    (NEWBIE, 6, 3003, 16, 19, 16122),
    (NEWBIE, 7, 4003, 14, 17, 16122),
)
CONDITION = "condition_expression_decoded_cp950_UTF8_sha256"


def _expect(actual, expected, reason):
    require(_canonical(actual) == _canonical(expected), reason)


def _opening(doc, keys, n, script, ordinal, group, bag, end, level):
    _expect(keys[n], [script, ordinal, group], "wrong opening address")
    _expect(doc["inputs"][n], [bag, [], end, level], "different opening actor")
    pattern = doc["indices"][n]
    require(type(pattern) is int and 0 <= pattern < len(doc["patterns"]), "invalid window pattern")
    passes, button = (2, 4) if script == PORU else (1, 32)
    checks, groups = list(range(ordinal+1)), [-1]*ordinal+[group]
    header = [0, button, 231]
    _expect(doc["patterns"][pattern], [checks*passes, groups*passes, header, "return", None],
            "changed scan, selection, window or opening effect")
    return dict(opening=n, ordinal=ordinal, group=group, pattern=pattern, scan_passes=passes,
                header=header, checks=len(checks)*passes)


def _prior(first, defects, special):
    # The malformed first condition remains held. Its observed rejection in
    # the empty input is not a parser for the original condition.
    require(defects["carrier"] == special["carrier_sha256"] == CARRIER
            and defects["catalogue"] == CATALOGUE_BLOB and special["index_blob"] == INDEX[1],
            "different exception source")
    _expect(defects["entries"][3], dict(bytes=52, condition=first[CONDITION], kind="MESSAGE", ordinal=0,
            script=PORU, section=first[SECTION], defects=[[1, 3, "missing_comparator"],
            [1, 5, "number_only"], [1, 6, "number_only"]]), "changed malformed condition")
    _expect(special["entries"][18], dict(script=PORU, section=first[SECTION], ordinal=0, group=None,
            header=None, selected=None, stop=None, status="held", reason="malformed_preserved"),
            "unverified first section")


def _scripts(cat, index, doc, defects, special):
    keys, sections = _addresses(cat, index, doc)
    results = {}
    for path, size, lines, address in ((PORU, 1158, [4, 12, 20, 29, 38], 692),
                                       (PET, 1365, [7], 717), (HELD, 1432, [7], 716)):
        script, = [s for s in cat["source_scripts"] if s["path"] == path]
        blocks = sorted((b for b in cat["source_event_blocks"] if b["script_path"] == path),
                        key=lambda b: b["script_block_ordinal"])
        _expect([script["original_size"], script["create_source_references"], script["actual_block_type_counts"]],
                [size, 1 if path == PORU else 4, {"MESSAGE": len(lines)}], "different script scope")
        for i, (b, line) in enumerate(zip(blocks, lines, strict=True)):
            _expect([b["script_block_ordinal"], b["source_eventno_line"], b["source_type_line"],
                     b["source_file_sha"], b["raw_type"], b["event_number"], b["event_number_literals"],
                     b["source_operations"], b["end_set_flags"], b["has_noninteger_operation_arguments"],
                     b["source_End_found"], b["condition_present"]],
                    [i, line-1, line, script["original_sha256"], "MESSAGE", -1, [-1], META, [], [], True, True],
                    "changed village MESSAGE identity or operation")
        if path == PORU:
            _prior(blocks[0], defects, special)
            items = list(range(18538, 18543))
            terms = [",".join(f"ENDEV=63&ITEM={n}" for n in items), "ENDEV=63", "LV>79"]
            _expect([b[CONDITION] for b in blocks[1:4]], [sha256(s.encode()).hexdigest() for s in terms],
                    "changed earlier condition")
            for group, number in enumerate(items, 1):
                _opening(doc, keys, 684+group, path, 1, group, [number], [63], 1)
            _opening(doc, keys, 690, path, 2, 1, [], [63], 1)
            _opening(doc, keys, 691, path, 3, 1, [], [], 80)
        last, ordinal = blocks[-1], len(blocks)-1
        _expect([last[CONDITION], last["condition_keywords"], last["item_numeric_refs"], sections[path, ordinal][1]],
                [sha256(b"LV>0").hexdigest(), {"LV": 1}, {"predicate_ITEM": []}, ["parsed", [1], False]],
                "different final condition")
        trial = _opening(doc, keys, address, path, ordinal, 1, [], [], 1)
        results[path] = dict(trial, source_line=lines[-1], script=path, script_bytes=size,
                             script_sha256=script["original_sha256"], section_sha256=last[SECTION])
    require(results[HELD]["pattern"] == results[PET]["pattern"] == 119
            and results[HELD]["section_sha256"] != results[PET]["section_sha256"], "different alias control")
    return results


def _by_key(rows, count):
    result = {tuple(r["key"]): r for r in rows}
    require(len(result) == len(rows) == count, "duplicate or missing generation source")
    return result


def _sites(cat, npc, scripts, generation, reuse, interactions):
    bindings(cat, npc)  # Check carrier, role, template and both CREATE ordinal systems.
    actors = indexed(npc["create_rows"])
    files = {r[0]: r[1:3] for r in npc["source_files"]}
    refs = {(r["create_source_path"], r["create_brace_ordinal"]): r for r in cat["source_creation_references"]}
    generated = _by_key(generation["source_rows"], 148)
    visuals = _by_key(reuse["rows"], 56)
    active = _by_key(interactions["rows"], 54)
    for ordinal in range(4):
        key = NEWBIE, ordinal
        require(key not in visuals and key not in active and generated[key]["graphic"] == 16496
                and refs[key]["original_script_path"] == HELD
                and actors[key][15] == [[HELD, "EXACT_SAME_NPC_SUBTREE_PATH", scripts[HELD]["script_sha256"]]],
                "held fighter reference changed")
    rows = []
    for create, number, floor, x, y, graphic in SITES:
        key = create, number
        actor, ref, gen, visual, info = actors[key], refs[key], generated[key], visuals[key], active[key]
        poru = create == GRANDFATHER
        path = PORU if poru else PET
        script = scripts[path]
        center = [x, y, 1, 1] if poru else [x, y]
        binding = "QUALIFIED_TEMPORARY_ADDITION" if poru else "REUSED_EXISTING_SEED"
        _expect([actor[5:12], ref["borncenter_numeric"], gen["birth_rect"], gen["population_cap"],
                 gen["graphic"], visual["point"], visual["status"]],
                [[floor, graphic, None, center if poru else None, 1, 4, "changeevent"],
                 center, [x, y, x, y], 1, graphic, [x, y], binding], "different generation placement")
        require(all(r["role"] == "ExChangeMan" and r["floor"] == floor for r in (gen, visual, info))
                and actor[4] == gen["block_sha256"] == info["block_sha256"]
                and 0 <= actor[2] < actor[3] <= files[create][0] and files[create][1] == ref["create_source_sha"]
                and ref["original_script_path"] == info["argument_ref"] == path
                and files[path] == [script["script_bytes"], script["script_sha256"]]
                and script["script_sha256"] == info["argument_sha256"] == ref["original_script_sha"]
                and info["disposition"] == "CP950_STRICT" and info["callback_execution_verified"] is False,
                "different CREATE or script binding")
        count = 5 if poru else 1
        fields = {k: count for k in (*META, "NomalWindowMsg")}
        fields["NomalMainMsg"] = 1
        if not poru:
            fields.update({f"NomalWindowMsg{i}": 1 for i in range(1, 9)})
        _expect(info["field_keys"], fields, "unverified window fields")
        # No physical script section offsets are present in these receipts.
        rows.append(dict(script, key=list(key), site=[floor, x, y], graphic=graphic, binding=binding,
                         window_fields=5 if poru else 9, create_bytes=files[create][0], create_range=actor[2:4],
                         create_sha256=files[create][1], create_block_sha256=actor[4]))
    return rows


def audit():
    cat = frozen_catalogue()
    scripts = _scripts(cat, _load(*INDEX), _load(*OPENINGS), _load(*DEFECTS), _load(*SPECIAL))
    rows = _sites(cat, read(NPC), scripts, _load(GENERATION)["result"],
                  _load(*REUSE)["result"], _load(*INTERACTIONS)["result"])
    return dict(schema="stoneage.quest.village-message-evidence.r1", rows=rows, openings=2, sites=len(rows),
                earlier_controls=7, malformed_held=1, excluded_opening=716, excluded_sites=4,
                opening_changes=0, reply_verified=False, page_order_verified=False, travel_verified=False)


if __name__ == "__main__":
    print(_canonical(audit()))
