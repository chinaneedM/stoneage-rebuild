"""Cross-check public event 2 receipts for the two local empty-bag starts.

CI only. No root argument, executable, private records or player storage.
The empty and post-event-1 fixtures remain separate from the creation drafts.
"""
import argparse
from hashlib import sha256

from tools import stoneage_quest_request_birth_readback as readback
from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_two_birth as birth
from tools import stoneage_quest_request_two_inputs as inputs
from tools import stoneage_quest_request_two_windows as windows
from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, bindings, frozen_catalogue, indexed, item_ids, read, require,
)
from tools.stoneage_quest_exchange_sites import _check_report, _load
from tools.stoneage_quest_request_relay import serialize


Q26 = ("STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json", REPORTS["26"])
SP = {21: [1, 2], 22: [0, 3]}
ITEM = {21: 2414, 22: 2415}
CREATE = "sainasu/event/event02.create"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _check(actual, expected, label):
    # Ordinary equality would silently accept True and 1.0 as group 1.
    require(serialize(actual) == serialize(expected), label)


def _sections(cat, script, key):
    local, remote = ITEM[key], ITEM[windows.OTHER[key]]
    other = SP[windows.OTHER[key]]
    clean = ",".join(f"ENDEV=2&ITEM!={local}&SP={v}" for v in other)
    request = ",".join(f"LV>0&SP={v}" for v in SP[key])
    expected = [
        (-1, "CLEAN", clean, other, dict(CleanFlg=["2"]), []),
        (2, "ACCEPT", f"NOWEV=2&ITEM={remote}", [],
         dict(GetItem=[str(local)], DelItem=[str(remote)], EndSetFlg=["2"]), [2]),
        (2, "REQUEST", request, SP[key], dict(GetItem=[str(local)]), []),
    ]
    blocks = [b for b in cat["source_event_blocks"] if b["script_path"] == script["path"]]
    for i, (row, block, shape) in enumerate(zip(script["events"], blocks, expected, strict=True)):
        number, kind, expression, sp, commands, flags = shape
        digest = sha256(expression.encode()).hexdigest()
        _check([row["ordinal"], row["event_no"], row["type"], row["condition_literal"],
                row["source_SP_literals_in_order"], row["commands"], row["condition_sha256"],
                row["exact_EventEnd_found"], row["bare_Break_lines"], row["malformed_EventEnd_prefix_lines"]],
               [i, number, kind, expression, sp, commands, digest, True, 0, []], "different QUEST26 section")
        _check([block["script_block_ordinal"], block["event_number"], block["event_number_literals"], block["raw_type"],
                block["source_file_sha"], block[SECTION], block["source_type_line"], block["source_End_found"],
                block["condition_expression_decoded_cp950_UTF8_sha256"], block["end_set_flags"],
                block["condition_present"], block["has_noninteger_operation_arguments"]],
               [i, number, [number], kind, script["sha256"], row["section_sha256"], row["type_line"], True,
                digest, flags, True, []], "different catalogue section")


def _sites(cat, npc, source, branches):
    sites = bindings(cat, npc)[0]
    actors = indexed(npc["create_rows"])
    require(item_ids("26", source) == set(ITEM.values()), "missing item source")
    _check(windows.OTHER, {21: 22, 22: 21}, "different station pairing")
    result = []
    for key, floor, x, y, graphic in ((21, 2000, 55, 92, 16027), (22, 1000, 57, 124, 16030)):
        path = f"sainasu/event/event02_{key-20}"
        site, = sites[path]
        actor = actors[site.key]
        _check_report("26", source, site, path, actor)
        create, = [r for r in source["source_creates"] if r["block_sha256"] == site.block_sha]
        script, = [s for s in source["source_scripts"] if s["path"] == path]
        archived, = [s for s in cat["source_scripts"] if s["path"] == path]
        _check([site.key, site.floor, site.x, site.y, site.graphic, create["script_path"],
                create["create_ordinal"], create["borncorner"], script["sha256"], script["bytes"],
                archived["create_source_references"], windows.PATHS[key], windows.MASK[key]],
               [[CREATE, key-21], floor, x, y, graphic, path, key-21, [x, y]*2,
                archived["original_sha256"], archived["original_size"], 1, path,
                sum(1 << bit for bit in SP[key])], "changed event 2 station")
        _check([r for r in branches["sources"]["sites"] if r[0] == key],
               [[key, floor, x, y, site.block_sha, script["sha256"]]], "wrong callback source")
        _sections(cat, script, key)
        result.append(dict(site=key, position=[floor, x, y], graphic=graphic, path=path,
                           create_ordinal=key-21, request_sp=SP[key].copy(), item=ITEM[key]))
    return result


def _matrix(observations):
    # SP operands are bit indices. Multiple matching groups select the first.
    expected = {}
    for value in range(16):
        row = []
        for bits in SP.values():
            group = next((g for g, bit in enumerate(bits, 1) if value & (1 << bit)), None)
            row.append([[2, group], [0, 12, 234], "return", True] if group
                       else [[-1, -1], None, "_rand", True])
        expected[str(value)] = row
    _check(observations["matrix"], expected, "different SP opening or group precedence")


def _pair(pair, issued, returned, field17, *, prior=False, fields=True):
    # The original empty-bag branching receipt omits the read sets altogether.
    bag, end, slot = ([[5, 2427]], [1], 6) if prior else ([], [], 5)
    common = dict(replies=[4, 1], decline=True, stop="return", inserted=[slot])
    request = dict(common, selected=[[2, 1], [2, 1], None], headers=[[12, 234], [1, 231]],
                   changes=[[1, [["create"], ["insert"], ["take", 2]]]], cleared=[], requested=[issued],
                   post=[bag + [[slot, issued]], [2], end, 1, field17])
    delivery = dict(common, selected=[[1, 1]]*3, headers=[[12, 235], [1, 430]],
                    changes=[[2, [["remove"], ["create"], ["insert"], ["clear", 2], ["finish", 2]]]],
                    cleared=[slot], requested=[returned], post=[bag + [[slot, returned]], [], end + [2], 1, field17])
    if fields:
        request["fields"] = [[8, 30], [8, 30], []]
        delivery["fields"] = [[], [], []]
    _check(pair, [request, delivery], "different contact, fields, effects or post-state")


def _readback(records, draft, origin):
    # These openings used six items. They check field 30, never an empty restore.
    ids = (3666, 3678, 3696, 3708, 3726, 3738)
    bag = [[i+5, i+2, item] for i, item in enumerate(ids)]
    for mode in ("original", "reverse_keys", "no_field30"):
        missing = mode == "no_field30"
        fields = [*draft["start"], 1, draft["gold"], 60, 0 if missing else draft["field30"], draft["elder"]]
        _check([r for r in records if r["birth"] == draft["birth"] and r["mode"] == mode],
               [dict(birth=draft["birth"], mode=mode, changed=[30] if missing else [],
                     fields=fields, bits=[0]*4 if missing else draft["bits"], unpack=6, registrations=6,
                     bag=bag, openings=[] if missing else [[origin, 1]])], "different SP readback control")


def _audit(cat, npc, source, branches, drafts, contacts, prior, restored):
    require(branches["carrier_sha256"] == prior["carrier_sha256"] == CARRIER
            and prior["branching_blob"] == branch.BLOB
            and drafts["carrier_sha256"] == restored["carrier_sha256"] == birth.EXE_EXPECTED_SHA
            and drafts["observations_sha256"] == contacts["actor_sha256"] == birth.OBS
            and contacts["cases_sha256"] == restored["event_sha256"] == inputs.OBS
            and prior["cases_sha256"] == windows.TRACE and restored["observations_sha256"] == readback.OBS,
            "unrelated receipt")
    configured = drafts["setup"]["GOLD"]
    _check([configured, birth.LIMIT, inputs._Actor.fixture_gold, branches["balance"], prior["balance"],
            prior["initial"], restored["getter_columns"], restored["item_change"], contacts["limits"]["walked"],
            prior["limits"]["natural_field30"], restored["limits"]["live_save"]],
           [10_000_000, 1_000_000, 1_000_000, 99, 99, [[[5, 2427]], [], [1], 1, 20],
            [4, 5, 6, 8, 9, 17, 30, 59], [59, 1, 0], False, False, False], "different fixture scope")
    sites = _sites(cat, npc, source, branches)
    observations = branches["observations"]["2"]
    _matrix(observations)
    rows = []
    for number, start, origin, target in ((1, [1006, 15, 22], 22, 21), (2, [2006, 20, 16], 21, 22)):
        sp = SP[origin][0]
        value = 1 << sp
        issued, returned = ITEM[origin], ITEM[target]
        draft, = [d for d in drafts["drafts"] if d["birth"] == number]
        _check(draft, dict(birth=number, start=start, level=1, gold=birth.LIMIT, field17=60,
                           field30=value, elder=number-1, bits=[int(i == sp) for i in range(4)]), "different draft")
        _readback(restored["rows"], draft, origin)
        local, = [c for c in contacts["cases"] if c["birth"] == number and c["bag"] == "empty"]
        _check([local["birth"], local["origin"], local["target"]], [number, origin, target], "wrong direction")
        _pair(local["pair"], issued, returned, draft["field17"])
        _pair(observations["routes"][str(value)], issued, returned, 20, fields=False)
        hit, = [r for r in prior["cases"] if r["field30"] == value and "delivery" in r]
        _check([hit["field30"], hit["origin"]], [value, origin], "wrong event 1 continuation")
        _pair([hit["request"], hit["delivery"]], issued, returned, 20, prior=True)
        _check(hit["revisit"], [[origin, [-1, -1], None, "_rand", [30]],
                                [target, [-1, -1], None, "_rand", []]], "different post-delivery opening")
        rows.append(dict(birth=number, start=start, field30=value, sp=sp, origin=origin, target=target,
                         issued=issued, returned=returned))
    # In the two field-bearing receipts the exact checks above exclude field 9
    # and wallet actions. Neither receipt tests the configured balance directly.
    return dict(schema="stoneage.quest.two-station-evidence.r1", rows=rows, sites=sites,
                configured_gold=configured, draft_gold=birth.LIMIT, fixture_gold=branches["balance"],
                configured_gold_observed=False, gold_read=False, gold_action=False,
                empty_slot=5, after_event1_slot=6, readback_items=6, empty_readback=False,
                flag_reads_verified=False, gameplay_verified=False)


def audit():
    return _audit(frozen_catalogue(), read(NPC), _load(*Q26), branch.load_report(), birth.report(),
                  inputs.report(), windows.report(), readback.report())


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(serialize(audit()))
