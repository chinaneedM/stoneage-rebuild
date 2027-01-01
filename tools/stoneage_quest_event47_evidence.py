"""Read-only cross-check of archived event 44/47 receipts and the 812 gate.

No native execution or inferred event transitions. Run from the repository root
with python -m tools.stoneage_quest_event47_evidence.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research" / "recovered"
PINS = {
    "tables": ("STONEAGE-PET-MODULE-10-ORIGINAL-MIXED25-SERVER-TABLES-R1.json",
                  "25a37aeb134fb180e322e7dc335029b7374452d8"),
    "links": ("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-05-GETPET-INSTANCE-TEMPLATE-SPR-R1.json",
                  "e4496d75236ef1050c4761fab8dcb3a2719da884"),
    "later": ("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-07-GETPET-HANDLER-SOURCE-SEMANTICS-R1.json",
                  "766e58f36ae93965cb26e866ae609aef08cdcecf"),
    "scripts": ("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-21-GETPET-QUEST-BRANCHES-R1.json",
                  "f8614b9e90e548efb6d61e269d725d17ea173a74"),
    "offer": ("STONEAGE-QUEST-REQUEST-OTHER-ACCEPT-20261226.json",
              "b5a2f900028e7fd94cc1ba5aa1839dfca645b68e"),
    "warp": ("STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json",
             "006f47a7aed7a565a643d6bf0d1f477a584d63db"),
    "legacy": ("STONEAGE-INTEGRATION36-QUIZ-THREE-BROTHERS-ORIGINAL-SOURCE-R1.json",
                  "21c1ad6a2f69891d93adbc9869230a8a5c0c9e48"),
    "credit": ("STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json",
                  "751d991d1cdbf0fa1c6ff2a2c267a2c4688dba1a"),
    "catalogue": ("STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json",
                  "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"),
    "request": ("STONEAGE-QUEST-REQUEST-QUIZ-20261226.json",
                  "b48d21a9146b8cee5c5ff07ee13ec66c52428431"),
    "gates": ("STONEAGE-QUEST-QUIZ-CORRIDOR-FREE-20261231.json",
                  "0cce3a956dc884dc1567b38b6365340d21e7407a"),
    "params": ("STONEAGE-QUEST-STORY-MODULE-03-QUIZ-TIMEMAN-ORIGINAL-SOURCE-R1.json",
                  "f5f3581460e642c64a3dc71626cf0cba3d4a768e"),
    "local": ("STONEAGE-QUEST-QUIZ-LOCAL-TRANSACTION-20261231.json",
                  "effe20238b72538d4d43a0e25777020128fa9316"),
    "world": ("STONEAGE-QUEST-QUIZ-WORLD-TRANSACTIONS-20261231.json",
                  "14a7fa644001a073a59e48f24871d5e0980761eb"),
    "score": ("STONEAGE-QUEST-QUIZ-SCORE-COVERAGE-20261230.json",
                  "b68c032903221b41a93f37ddada66ba913ad672d"),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(filename, blob):
    raw = (ROOT / filename).read_bytes()
    header = f"blob {len(raw)}\0".encode()
    require(hashlib.sha1(header + raw).hexdigest() == blob, f"archive drift: {filename}")
    return json.loads(raw)


def receipt_812():
    record = pinned("STONEAGE-QUEST-QUIZ-812-CONTACTS-20270101.json",
                    "db701b9993a36ff6695312e85b8412ba6e178211")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5
            and record["observation"]["verified"], "812 visits not accepted")
    return record["observation"]


def exit_receipt():
    return pinned("STONEAGE-QUEST-QUIZ-812-EXIT-20270101.json",
                  "5381bd41e228aa25674f5f668b5eda43176ee186")


def exit_results(receipt, visits):
    """Keep original service observations separate from modern filesystem outcomes."""
    original, observed = receipt["original"], receipt["observation"]
    encoded = json.dumps(original, sort_keys=True, separators=(",", ":")).encode()
    require(receipt["checks_passed"] == 7 and receipt["workflow_conclusion"] == "success"
            and original["verified"] and observed["original_verified"]
            and hashlib.sha256(encoded).hexdigest() == observed["original_digest"],
            "different exit source observation")
    cb = original["callback"]
    require(cb["key"] == ["genout/quiz.create",0] and cb["source_sha256"] == original["source_sha256"]
            and [(r["case"],r["passed"]) for r in cb["selectors"]] == [("zero",0),("empty",1),("mixed",1)]
            and cb["cancel"]["choice"] == 8 and not cb["cancel"]["effects"], "original exit controls")
    bad = one(cb["invalid_coordinates"], case="mixed")
    require(bad["effects"][-2:] == [["delete_return",1],["coordinate",False]]
            and bad["removed"] == [[5,2751],[19,2751],[7,2752],[13,2754]]
            and not bad["after"] and not bad.get("requested"), "invalid target cleanup evidence")
    outcomes = observed["outcomes"]
    require(len(outcomes) == observed["temporary_exit_readbacks"] == 2
            and not any(observed[k] for k in ("actual_original_warp", "event_triggered", "pet_granted",
                                              "production_handler_enabled", "player_save_modified")),
            "different exit scope")
    for mode in ("threshold_met", "threshold_missed"):
        prior = one(visits["rows"], mode=mode)
        result = one(outcomes, mode=mode)
        require(result["source_readback"] == prior["source_readback"] and result["before"] == prior["inventory"]
                and prior["legs"][-1]["owner"] == cb["key"] and result["destination"] == [811,32,26]
                and result["after"] == ([[5,2759]] if mode == "threshold_met" else [])
                and all(result[k] for k in ("hidden_refused","cancelled","occupied_held","viewport_held",
                                            "replay_refused","prior_unchanged","readback")),
                "exit lost its predecessor, item or failure guard")
    return dict(modern_readbacks=2, original_warp_executed=False, original_cleanup_before_invalid_target=True,
                destination=[811,32,26], passed_inventory=[[5,2759]], missed_inventory=[])


def sources():
    result = {}
    for key, (filename, blob) in PINS.items():
        data = pinned(filename, blob)
        if key in ("local", "world", "gates"):
            require(data["workflow_conclusion"] == "success", "unaccepted observation")
            data = data["observation"]
        result[key] = data
    return result


def one(rows, **wanted):
    matches = [row for row in rows if all(row[k] == value for k, value in wanted.items())]
    require(len(matches) == 1, f"ambiguous evidence for {wanted}")
    return matches[0]


def blocks(d):
    rows = d["catalogue"]["source_event_blocks"]
    require(len(rows) == 1349, "exchange catalogue size")
    targets = {
        ("quiz/equiz_01", 3): ("REQUEST", 44, "GetItem", 2753, None),
        ("quiz/equiz_02", 4): ("ACCEPT", 44, "DelItem", 2753, 14),
        ("quiz/equiz_02", 2): ("MESSAGE", 47, "GetItem", 2753, None),
        ("quiz/equiz_04", 1): ("ACCEPT", 47, "DelItem", 2759, 351),
    }
    refs = d["legacy"]["eleven_CREATE_refs"]
    fragments = d["legacy"]["exact_original_ascii_control_fragments"]
    subset = [r for r in rows if r["event_number"] in (44, 47)]
    require(len(subset) == len(targets), "changed numbered event population")
    for (script, ordinal), (role, number, action, item, pet) in targets.items():
        block = one(subset, script_path=script, script_block_ordinal=ordinal)
        ctrl = one(fragments, path=script, ordinal=ordinal)
        digest = hashlib.sha256(ctrl["event"].encode("ascii")).hexdigest()
        require(block["raw_type"] == ctrl["type"] == role and block["event_number"] == number
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == digest
                and block["item_numeric_refs"][action] == [item] and ctrl[action] == str(item),
                "mismatched script, condition, role or item")
        if pet is not None:
            require(ctrl["GetPet"] == str(pet) and block["source_operations"]["GetPet"] == 1
                    and block["end_set_flags"] == [number] and ctrl["EndSetFlg"] == str(number),
                    "wrong active reward or end flag")
        owners = [r for r in refs if r["original_script_path"] == script]
        require(sorted(r["floorid"] for r in owners) == ([812] if script.endswith("04") else [810,850])
                and all(r["original_script_sha"] == block["source_file_sha"] for r in owners),
                "wrong owner scope")
    return one(subset, raw_type="MESSAGE", event_number=47)


def warp_links(archive, gates):
    segments = archive["source_control_segments"]
    owners = archive["source_create_references"]
    entrances = [r for r in segments if any(p[0] == 812 for p in r["source_warp_coordinate_triples"])]
    require(sorted(s["script_path"] for s in entrances) == sorted(g["path"] for g in gates),
            "target 812 has a different WarpMan population")
    for gate in gates:
        segment = one(segments, script_path=gate["path"])
        owner = one(owners, source_create_path=gate["key"][0], source_create_brace_ordinal=gate["key"][1])
        require(owner["original_source_script_path"] == gate["path"]
                and owner["floor_id"] == gate["position"][0]
                and owner["original_source_script_sha256"] == segment["original_file_sha256"] == gate["source_sha256"]
                and segment["original_FREE_decoded_cp950_utf8_sha256"] ==
                    hashlib.sha256(gate["free"].encode("ascii")).hexdigest()
                and segment["source_warp_coordinate_triples"] == [gate["target"]]
                and segment["source_item_numbers_by_operation"] == {"condition_ITEM": [2753,2759]}
                and not segment["source_unparsed_numeric_fields"], "special gate source mismatch")
    owner = one(owners, floor_id=812)
    out = one(segments, script_path=owner["original_source_script_path"])
    require(owner["original_source_script_sha256"] == out["original_file_sha256"]
            and out["original_FREE_decoded_cp950_utf8_sha256"] == hashlib.sha256(b"LV>0").hexdigest()
            and out["source_warp_coordinate_triples"] == [[811,32,26]]
            and out["source_item_numbers_by_operation"] == {"DelItem": [2751,2752,2754], "condition_ITEM": []}
            and out["source_misc_numeric_fields"] == {"MONEY": -1}
            and not out["source_unparsed_numeric_fields"], "812 exit scope mismatch")
    return {"target": out["source_warp_coordinate_triples"][0],
            "delete_literals": out["source_item_numbers_by_operation"]["DelItem"], "executed": False}


def delivery_offer(receipt, carrier):
    path = "quiz/equiz_04"
    terms = receipt["supplements"][path]
    require(receipt["carrier_sha256"] == carrier
            and terms == [["ENDEV", "=", 44, None, None], ["NOWEV", "=", 47, None, None],
                          ["ITEM", "=", 2759, None, None]], "delivery prerequisites changed")
    samples = [(case[3], obs) for case, obs in zip(receipt["cases"], receipt["observations"], strict=True)
               if case[:3] == [path,1,1]]
    require([name for name, _ in samples] == ["full", "miss-0", "miss-1", "miss-2"],
            "incomplete delivery controls")
    full = samples[0][1]
    require(full["selected"] == [1,1] and full["headers"] == [[0,12,235]]
            and full["declined"] and full["stop"] == "return"
            and not any(receipt["limits"][k] for k in ("confirmed", "material_debit", "pet_transfer")),
            "delivery is an offer and decline only")
    for _, miss in samples[1:]:
        require(miss["selected"] == [-1,-1] and miss["stop"] == "_rand"
                and not miss["declined"] and miss["headers"] == [None],
                "missing term did not stop before observed offer")
    return {"declined": True, "single_omission_random_stops": 3, "confirmed": False}


def reward_sources(d, roster):
    """Compare identifiers across both instance tables and their paired templates."""
    graph, scripts, later = d["links"], d["scripts"], d["later"]
    tables = d["tables"]["source_rows"]
    require(d["tables"]["preserved_original_rar"]["sha256"] ==
            scripts["upstream_private_original_RAR_sha256"] == d["request"]["carrier"]
            and later["source_derived_crosscheck"]["prior_WORLD05_source_Git_blob_sha"] == PINS["links"][1]
            and later["critical_boundaries"]["no_mixed25_original_server_GETPET_handler_disassembly_verified"]
            and not scripts["boundaries"]["GetPet_reward_delivered_in_original_runtime"],
            "cross-carrier or unqualified execution claim")
    rows = []
    for path, number, literal, template, graphic, floors in (
        ("quiz/equiz_02", 44, 14, 12, 100255, [810,850]),
        ("quiz/equiz_04", 47, 351, 302, 100372, [812]),
        ("quiz/equiz_04.BAK", 45, 352, 303, 100373, []),
    ):
        script = one(scripts["source_GetPet_scripts_and_event_blocks"], path=path)
        cmd, = script["commands"]
        fields = cmd["raw_action_and_gate_fields"]
        line = one(later["original_GETPET_source_lines"], original_source_path=path)
        owners = [o for o in graph["CREATE_QUEST_GETPET_rows"] if o["QUEST_script_path"] == path]
        require(script["is_named_backup"] == (not floors)
                and sorted(o["CREATE_floor_id"] for o in owners) == floors
                and all(o["QUEST_script_original_sha256"] == script["source_sha256"] for o in owners)
                and line["original_file_sha256"] == script["source_sha256"]
                and line["original_line_1based"] == cmd["getpet_line"]
                and line["original_line_sha256"] == cmd["getpet_line_sha256"]
                and line["original_GETPET_integer_literals_in_order"] == cmd["raw_integer_tokens_in_order"] == [literal],
                "wrong source placement, backup or command")
        require(one(fields, field="EventNo")["value"] == one(fields, field="EndSetFlg")["value"] == str(number)
                and one(fields, field="GetPet")["value"] == str(literal)
                and f"NOWEV={number}" in one(fields, field="EVENT")["value"].split("&"),
                "event and reward must belong to the same block")
        primary = one(scripts["original_enemy_instance_to_template_lookups"], getpet_integer=literal)
        require(primary["template_id_via_enemy_field4"] == template
                and primary["original_template_graphic_id"] == graphic, "primary lookup mismatch")
        link = one(graph["GETPET_instance_template_graph"], source_GETPET_literal_numeric=literal)
        for label, suffix in (("A", ""), ("B", "2")):
            instance, = [r for r in tables[f"enemy{suffix}.txt"] if r[1] == literal]
            target, = [r for r in tables[f"enemybase{suffix}.txt"] if r[1] == instance[2]]
            a, b = link["enemy_instance_" + label], link["template_" + label]
            require(instance[2:4] == [template,1] and target[1:4] == [template,graphic,1]
                    and instance[0] == a["source_row_1based"] and target[0] == b["source_row_1based"]
                    and instance[-1] == a["normalized_fields_sha256"]
                    and target[-1] == b["normalized_fields_sha256"], "instance/template pairing mismatch")
        direct, = [r for r in tables["enemybase.txt"] if r[1] == literal]
        require(direct[2] != graphic, "direct template control is no longer distinct")
        rows.append(dict(event=number, instance=literal, template=template, graphic=graphic,
                         direct_template_graphic=direct[2], owner_floors=floors, backup=not floors))
    require(rows[0]["template"] == roster[0][0], "roster number mismatch")
    return dict(rows=rows, template_matches_roster_number=True, field53_identity_proved=False,
                actual_pet_created=False, natural_roster_verified=False)


def reissue_receipt():
    record = pinned("STONEAGE-QUEST-EVENT47-REISSUE-20270101.json",
                    "7fc3fa37df3b0339ee51cb829d0ae95f0e941a9c")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5,
            "unaccepted reissue record")
    return record["observation"]


def retry_summary(report, prior):
    rows = report["rows"]
    require(report["verified"] and len(rows) == 14 and report["synthetic_roster"]
            and report["synthetic_inventory"] and not report["natural_acquisition"]
            and not report["player_save_modified"], "wrong reissue scope")
    lookup = {r["case"]: r for r in rows}
    initial = lookup["initial"]
    require(initial["before"] == prior["input"] and initial["roster"] == prior["roster"]
            and all(v == prior[k] for k,v in initial["observation"].items()),
            "initial issue did not reproduce")
    good = [[12,0,77]]
    member = {"no_member": [], "direct_template_control": [[14,0,77]], "field67_one": [[12,1,77]],
              "level76": [[12,0,76]], "level78": [[12,0,78]], "fifth": [[14,0,77]]*4 + good}
    bags = {"last_free": [2479]*14, "full": [2479]*15, "ticket_present": [2753],
            "proof_present": [2759], "both_present": [2753,2759]}
    issue = {"initial": 5, "active": 5, "last_free": 19, "fifth": 5}
    other = {"ended": 0, "proof_present": 1, "both_present": 1, "ticket_present": 3,
             "level76": 3, "level78": 3, "no_member": 3, "direct_template_control": 3, "field67_one": 3}
    require(set(lookup) == set(issue) | set(other) | {"full"}, "wrong reissue controls")
    for name, row in lookup.items():
        bag = [[i,v] for i,v in enumerate(bags.get(name, []), 5)]
        now = [] if name in ("initial","ended") else [47]
        end = [44,47] if name == "ended" else [44]
        obs = row["observation"]
        require(row["before"] == [bag,now,end,1,20] and row["roster"] == member.get(name,good)
                and obs["stop"] == "return" and obs["selected"] == [other.get(name,2),1],
                "different reissue input or selected section")
        if name in issue:
            slot = issue[name]
            require(row["outcome"] == ("initial_issue" if name == "initial" else "reissued")
                    and obs["ops"] == [["create"],["insert"],["take",47]] and obs["requested"] == [2753]
                    and obs["inserted"] == [slot] and obs["post"] == [bag+[[slot,2753]],[47],[44],1,20],
                    "wrong reissue delta")
        else:
            require(row["outcome"] == ("selected_no_grant" if name == "full" else "other_section")
                    and obs["post"] == row["before"] and not obs["inserted"]
                    and not obs["requested"] and not obs["ops"], "unexpected reissue side effect")
    return dict(reissued=["active","last_free","fifth"], adjacent_levels_without_issue=[76,78],
                first_issue_reproduced=True, no_grant=10, natural_route_verified=False)


def return_receipt():
    record = pinned("STONEAGE-QUEST-QUIZ-RETURN-ACCESS-20270101.json",
                    "70b691f5e9cad0afbe36f21f128b0945ac376c63")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5,
            "unaccepted return access")
    return record["observation"]


def return_summary(data):
    exits = exit_receipt()["observation"]["outcomes"]
    first = pinned("STONEAGE-QUEST-QUIZ-CONTINUOUS-20270101.json",
                   "eae9f7a8c9dde05906584f4d549cc40edb688726")["observation"]
    rows = data["rows"]
    require(len(rows) == 5 and data["verified"] and data["controlled_predecessors"]
            and not any(data[k] for k in ("resupply","position_replaced","event_triggered","battle_executed",
                                          "natural_route_verified","player_save_modified","production_handler_enabled"))
            and sum(r["steps"] for r in rows) == data["walk_commands"] == 143
            and sum(r["readbacks"] for r in rows) == data["temporary_readbacks"] == 11,
            "return scope mismatch")
    for r in rows:
        require(sum(e.get("commands",0) for e in r["events"]) == r["steps"], "return movement mismatch")
    for prior in exits:
        row = one(rows, mode=prior["mode"])
        require(row["source_save"] == f"quiz-812-exit-{prior['source_readback']}"
                and row["events"][0]["source"] == prior["destination"] and row["bag"] == prior["after"]
                and row["gold"] == 99 and row["readbacks"] == 1 and row["steps"] == 19
                and [g["key"][1] for g in row["gates"]] == [12,13]
                and [g["key"][1] for g in row["sellers"]] == [7,8]
                and all(g["refused"] for g in row["gates"] + row["sellers"])
                and row["searches"] == [dict(commands=0, expanded=150, status="EXHAUSTED", target=t)
                                        for t in (800,820)], "wrong low-level return")
    balances = []
    for prior in first["branches"]:
        branch = prior["branch"]
        row = one(rows, mode="repeat", branch=branch)
        sale = one(row["events"], kind="purchase")
        entry = one(row["events"], kind="entrance")
        original_sale = one(prior["events"], kind="purchase")
        require(row["source_save"] == f"quiz-continuous-{branch}-22-exit"
                and row["events"][0]["source"] == prior["final_position"]
                and row["steps"] == 35 and row["readbacks"] == 3
                and sale["item"] == original_sale["item"] and sale["fee"] == original_sale["fee"]
                and row["gold"] == prior["final_gold"] - sale["fee"] == sale["wallet_after"]
                and entry["removed"] == [[5,sale["item"]]] and entry["destination"][0] == branch
                and entry["after"] == row["bag"] == prior["final_bag"] and row["missing"] == 2752
                and row["final"] == row["refused_at"] == [branch,29,20], "repeat entry accounting")
        balances.append(row["gold"])
    return dict(saved_returns=5, walk_commands=143, readbacks=11, repeat_balances=balances,
                first_missing_item=2752, natural_resupply=False)


def voucher_prefix_receipt():
    record = pinned("STONEAGE-QUEST-QUIZ-VOUCHER-PREFIX-20270101.json",
                    "9febc63e0fca75e9a79b78ed9a1cdc74d7797ffb")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5,
            "unaccepted voucher prefix")
    return record["observation"]


def interrupted_vouchers(observed, visits, decisions):
    """The interrupted service cannot supply a successor bag or a reward."""
    require(observed["verified"] and observed["reference_trials"] == len(observed["rows"]) == 3
            and observed["interrupted_trials"] == 6 and observed["synthetic_non_inventory_fields"]
            and not any(observed[k] for k in ("reward_service_executed","voucher_committed",
                "reward_granted","natural_route_verified","player_save_modified","private_text_exported",
                "production_handler_enabled")), "voucher service scope")
    traces = set()
    for branch, level, ordinal in ((800,30,2), (820,50,1), (840,70,0)):
        desk = one(visits["rows"], branch=branch)
        trial = one(observed["rows"], branch=branch)
        require(trial["owner"] == desk["owner"] and trial["level"] == level == desk["level"]
                and trial["ordinal"] == ordinal == desk["comparison_section"]
                and trial["bag"] == desk["bag"] == [[5,2754],[17,2479]]
                and trial["reference_index"] == 48 + ordinal, "interrupted voucher input")
        original, _ = decisions["trials"][trial["reference_index"]]
        require([s[0] for s in original] == [None,8,4,1] and original[1][3:] == [None,"return",[],[],[]]
                and original[-1][4:] == ["_NPC_RandItemGet", [["remove"]],[5],[1005]]
                and trial["cleared_before_stop"] == [5] and trial["attempts"] == 2
                and trial["save_unchanged"] and trial["declined_without_effect"]
                and trial["stopped_before_service"] and not trial["successor_available"],
                "voucher interruption or decline")
        trace = trial["trace_sha256"]
        require(len(trace) == 64 and set(trace) <= set("0123456789abcdef") and trace not in traces,
                "duplicate or malformed voucher trace")
        traces.add(trace)
    return dict(reference_trials=3, repeated_stops=6, interrupted_clear_slot=5,
                carried_slot_17_preserved_on_disk=True, issued_rewards=0, committed_debits=0)


def voucher_prefix_summary():
    return interrupted_vouchers(voucher_prefix_receipt(), voucher_visits(),
        pinned("STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json",
               "dd110114ec810447b541d713a0fba389a13abc53"))


def terminal_receipt():
    record = pinned("STONEAGE-QUEST-QUIZ-TERMINAL-CHECKS-20270101.json",
                    "a03b32407ba6e7c6a510ba7cabb4978ea666200e")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5
            and record["observation"]["lanes"]["verified"]
            and record["observation"]["voucher"]["verified"], "unaccepted terminal checks")
    return record["observation"]


def voucher_visits():
    return terminal_receipt()["voucher"]


def lane_receipt():
    return terminal_receipt()["lanes"]


def terminal_summary(observations, special):
    lanes, vouchers = observations["lanes"], observations["voucher"]
    require(len(lanes["rows"]) == 6 and lanes["readbacks"] == 12 and lanes["verified"]
            and not any(lanes[k] for k in ("modified_topology","natural_route_verified",
                                            "player_save_modified","event_triggered")),
            "terminal walk scope changed")
    require(vouchers["verified"] and vouchers["temporary_readbacks"] == len(vouchers["rows"]) == 3
            and not any(vouchers[k] for k in ("voucher_debited","reward_granted","random_service_called",
                                              "player_save_modified","natural_route_verified")),
            "voucher contact scope changed")
    for branch, source, end, back, owner, level, gold, section in (
        (800,809,810,809,3,30,9400,2), (820,829,810,809,3,50,8000,1), (840,849,850,849,6,70,7200,0)
    ):
        desk = one(vouchers["rows"], branch=branch)
        prior = one(special["approaches"], branch=branch)
        require(desk["stand"] == [end,27,17] and desk["steps"] == 1 and desk["readback"]
                and desk["owner"] == ["quiz/quiz.create", owner] and desk["level"] == level
                and desk["source_save"] == prior["source_save"] == f"quiz-owners-{branch}-1"
                and desk["bag"] == prior["bag"] == [[5,2754],[17,2479]]
                and desk["comparison_section"] == section and desk["comparable_level_trials"] == 4
                and desk["exact_bag_trials"] == 0, "different voucher contact or control")
        for offset in (0,1):
            row = one(lanes["rows"], approach=[source,18+offset,13])
            require(row["source_save"] == f"quiz-budget-exact-{branch}-20-quiz-{source}"
                    and row["bag"] == desk["bag"] and row["gold"] == gold
                    and row["landing"] == [end,28+offset,27] and row["returned"] == [back,18+offset,13]
                    and (row["reciprocal"] == row["selected"]) == (branch != 820)
                    and row["outbound"]["steps"] > 0 and row["reverse"]["steps"] >= 2,
                    "different terminal lane or reverse direction")
    return dict(terminal_lane_readbacks=12, return_floors={"809":809,"829":809,"849":849},
                voucher_desk_readbacks=3, voucher_contact_only=True, exact_old_bag_trials=0)


def special_receipt():
    record = pinned("STONEAGE-QUEST-QUIZ-SPECIAL-ACCESS-20270101.json",
                    "8996bbcd1f9697f0ec1b13ae5c570dc8de9489c7")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5
            and record["observation"]["verified"], "unaccepted special access")
    return record["observation"]


def opening_comparison(request, reissue, gates):
    """Compare recorded post-states against declarations, not native decisions."""
    require(len(gates) == 3 and all(g["free"].split(",") ==
            [f"LV>0&ENDEV=44&NOWEV=47&ITEM={n}" for n in (2753,2759)] for g in gates),
            "unknown special entrance conditions")
    states = [(f"44_slot_{i+5}", request["observations"]["trials"][str(i)][0]["post"]) for i in (0,14)]
    states.extend((r["case"], r["observation"]["post"]) for r in reissue["rows"])
    groups = {"neither": [], "ticket": [], "proof": [], "both": []}
    for name, (bag, now, ended, level, _) in states:
        ids = {v for k,v in bag if 5 <= k <= 19}
        flags = 44 in ended and 47 in now
        slot = (int(2753 in ids) + 2*int(2759 in ids)) if flags and level > 0 else 0
        groups[("neither", "ticket", "proof", "both")[slot]].append(name)
    require(len(states) == len({name for name,_ in states}) == 16
            and sorted(groups["ticket"]) == ["active","fifth","initial","last_free","ticket_present"]
            and groups["proof"] == ["proof_present"] and groups["both"] == ["both_present"]
            and len(groups["neither"]) == 9, "unexpected state-to-clause comparison")
    return dict(groups=groups, recorded_states=len(states), per_gate=True,
                native_selector_executed=False, admission_inferred=False)


def inspect(d):
    msg = blocks(d)
    req, credit, gates = d["request"], d["credit"], d["gates"]
    require(d["catalogue"]["source"]["original_RAR_sha256"] == req["carrier"]
            == credit["carrier_sha256"] == d["params"]["source"]["previous_parent_RAR_sha256_not_reread_here"]
            and credit["catalogue_blob"] == PINS["catalogue"][1]
            and gates["carrier_sha256"] == d["score"]["carrier_sha256"], "mixed source identities")
    for n in (0, 14):
        issued, declined, repeat = req["observations"]["trials"][str(n)]
        require(issued["post"] == declined["post"] == repeat["post"] and declined == repeat
                and issued["post"][1:3] == [[44], []] and issued["post"][0][-1] == [5+n,2753]
                and issued["inserted"] == [5+n] and declined["replies"] == [8]
                and not declined["changes"] and not req["limits"]["pet_grant"],
                "event 44 refusal cannot prove completion")
    row = one(credit["entries"], script=msg["script_path"], ordinal=msg["script_block_ordinal"])
    require(row["section"] == msg["source_section_decoded_cp950_normalized_UTF8_sha256"]
            and row["input"] == [[], [], [44], 1, 20] and row["roster"] == [[12,0,77]]
            and not credit["limits"]["natural_inputs"], "wrong synthetic roster or precondition")
    for sample, slot in ((row, 5), (row["one_free"], 19)):
        require(sample["selected"] == [2,1] and sample["requested"] == [2753]
                and sample["ops"] == [["create"], ["insert"], ["take",47]]
                and sample["inserted"] == [slot] and sample["post"][0][-1] == [slot,2753]
                and sample["post"][1:3] == [[47],[44]], "event 47 issue mismatch")
    full = row["full"]
    require(full["selected"] == [2,1] and not full["ops"] and not full["requested"]
            and not full["inserted"] and full["post"] == [[[i,2479] for i in range(5,20)],[],[44],1,20],
            "full inventory is not a successful event 47 opening")

    special = [g for g in gates["configurations"] if g["kind"] == "event_held"]
    require(sorted(g["position"][0] for g in special) == [810,830,850]
            and not gates["event_gate_executed"], "special gate scope")
    # Compare only the two archived clauses. No call into a gate or gameplay code.
    clauses = ["LV>0&ENDEV=44&NOWEV=47&ITEM=" + str(item) for item in (2753,2759)]
    for gate in special:
        require(gate["target"] == [812,29,20] and gate["free"].split(",") == clauses
                and gate["delitem"] is None, "different 812 gate declaration")
    exit_record = warp_links(d["warp"], special)
    source = one(d["params"]["source_parameter_files"], source_parameter_path="genout/quz_812_28_14")
    score = one(d["score"]["configurations"], floor=812)
    require(score["source_sha256"] == source["original_sha256"]
            and source["original_entryitem_literal_digit_sequence"] == [2753,1]
            and score["entry_item"] == 2753 and score["questions"] == score["threshold"] == 100
            and score["reward_literal"] == source["original_getitem_literal_digit_sequence"] == [100,2759]
            and not source["source_has_warp_literal"], "different 812 admission or result")
    for mode, reward in (("threshold_met", 2759), ("threshold_missed", None)):
        local = one(d["local"]["rows"], floor=812, mode=mode)
        world = one(d["world"]["rows"], floor=812, mode=mode)
        require(local["ticket_debited"] and local["reward_intent"] == reward
                and local["credited"] == world["credited"] == (reward is not None)
                and local["readback"] and world["readback"] and local["answers"] == world["answers"] == 100
                and not world["moved"] and world["source"] == world["destination"] == [812,27,14]
                and not d["world"]["natural_route_verified"], "different isolated 812 outcome")
    return {
        "event44_after_decline": {"active": [44], "ended": [], "item": 2753},
        "event47_synthetic_opening": {"active": [47], "ended": [44], "item": 2753,
                                      "slots": [5,19], "full_bag_changed": False},
        "special_declarations": opening_comparison(req, reissue_receipt(), special),
        "held_gate_floors": sorted(g["position"][0] for g in special),
        "gate_alternatives": [2753,2759], "quiz_entry": 2753, "quiz_success_item": 2759,
        "return_access": return_summary(return_receipt()),
        "terminal_checks": terminal_summary(terminal_receipt(), special_receipt()),
        "voucher_interruption": voucher_prefix_summary(),
        "event47_retry": retry_summary(reissue_receipt(), row),
        "reward_sources": reward_sources(d, row["roster"]),
        "delivery_offer": delivery_offer(d["offer"], req["carrier"]),
        "exit_declaration": exit_record,
        "exit_evidence": exit_results(exit_receipt(), receipt_812()),
        "quiz_miss_debited": True, "quiz_auto_transfer": False,
        "open": ["event44_completion_and_roster", "special_gate_execution",
                 "natural_return_to_issuer_after_miss", "event47_delivery_and_pet",
                 "voucher_random_service_result", "natural_internal_ticket_acquisition"],
        "natural_route_verified": False, "player_save_modified": False,
    }


if __name__ == "__main__":
    print(json.dumps(inspect(sources()), sort_keys=True, indent=2))
