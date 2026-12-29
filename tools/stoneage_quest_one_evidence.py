"""Public CI audit of event 1. No private input, game process or player save.

The empty-bag callbacks, six-item creation drafts and modern birth walks
are distinct controls. Neither callback receipt retains integer read sets.
"""
import argparse
from hashlib import sha256
import json

from tools import stoneage_quest_exchange_initialization as tables
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_two_birth as birth
from tools import stoneage_quest_request_two_starter as starter
from tools.stoneage_quest_exchange_audit import CARRIER, REPORTS, require
from tools.stoneage_quest_exchange_inputs import EXPECTED
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize


Q28 = ("STONEAGE-QUEST28-HERB-MEDICINE-FOUR-SCENES-SOURCE-R1.json", REPORTS["28"])
BACKUP = "6d6d63fda59c6bda2f239fe18c9361b5c9da18c84f678b7cc95bde24544292fb"
PICKUP = "NOWEV=1&ITEM!=2401,NOWEV=87&ITEM!=2401,ENDEV=87&ITEM!=2401"
SECTIONS = {
    1: [(4, 1, "ACCEPT", "NOWEV=1&ITEM=2401", dict(DelItem=["2401"], GetItem=["2427"], EndSetFlg=["1"])),
        (16, 1, "REQUEST", "LV>0", {}), (27, -1, "MESSAGE", "ENDEV=1", {})],
    2: [(5, -1, "MESSAGE", "ITEM=2401", {}), (11, -1, "MESSAGE", "ITEM=1984", {}),
        (18, -1, "ACCEPT", "LV>0&ITEM=1983&ITEM=1982", dict(GetItem=["1984"], DelItem=["1983*1"])),
        (29, -1, "ACCEPT", PICKUP, dict(GetItem=["2401"]))],
}
STARTS = {3: [3006, 21, 16], 4: [4006, 14, 20]}
SIX = [[5, 3666], [6, 3678], [7, 3696], [8, 3708], [9, 3726], [10, 3738]]


def _check(actual, expected, label):
    # Keep condition groups, item IDs, booleans and reply offsets type-exact.
    require(serialize(actual) == serialize(expected), label)


def _sources(source, retained):
    sites, sections = [], []
    for n, floor, y, graphic in ((1, 3110, 15, 16065), (2, 20105, 20, 16024)):
        path = f"jaruga/event/event01_{n}"
        create, = [r for r in source["source_creates"] if r["script_path"] == path]
        script, = [r for r in source["source_scripts"] if r["path"] == path]
        _check([create["create_path"], create["create_ordinal"], create["floor"], create["graphic_alias"],
                create["borncorner"], create["direction"], create["functionset"]],
               ["jaruga/event/event.create", n-1, floor, graphic, [16, y]*2, 6, "ExChangeMan"], "wrong station")
        sites.append([n, floor, 16, y, create["block_sha256"], script["sha256"]])
        for ordinal, (event, wanted) in enumerate(zip(script["events"], SECTIONS[n], strict=True)):
            _check([event["ordinal"], event["type_line"], event["event_no"], event["type"],
                    event["condition_literal"], event["commands"], event["condition_sha256"],
                    event["exact_EventEnd_found"], event["malformed_EventEnd_prefix_lines"], event["bare_Break_lines"]],
                   [ordinal, *wanted, sha256(wanted[3].encode()).hexdigest(), True, [], 0], "changed section")
            sections.append([n, ordinal, event["event_no"], event["section_sha256"]])
    _check(retained, dict(report=Q28[1], sites=sites, sections=sections), "changed callback owner")
    _check([first.ORDER, first.SECTIONS, first.NUMBERS], [[1, 2, 1], [1, 3, 0], [1, -1, 1]], "wrong route")
    return [s[1:4] for s in sites]


def _items(source, shard):
    _check([shard["source_itemset_rows_sha256_provenance"], shard["source_itemset0710_rows_sha256_provenance"],
            shard["column_labels"][:8]],
           [EXPECTED["data/itemset.txt"][1], BACKUP, ["item_id", "source_a_complete_row_sha256_if_present",
            "source_b_complete_row_sha256", "source_a_image_no_if_present", "source_b_image_no",
            "source_b_cost_raw", "source_b_type_raw", "source_b_level_raw"]], "different item table index")
    items = []
    for n, main, backup, alias, kind, level, use, vanish in (
            (2401, 1984, 2379, 23030, 16, 0, "ITEM_useRecovery", 1),
            (2427, 2010, 2405, 22002, 15, 10, "", 0)):
        item, = [r for r in source["source_items"] if r["item_ID"] == n]
        pair, = [r for r in shard["rows"] if r[0] == n]
        digest = pair[1]
        require(type(digest) is str and len(digest) == 64, "missing item row digest")
        _check([item["item_ID"], pair[:5], pair[6:8], pair[10]],
               [n, [n, digest, digest, alias, alias], [str(kind), str(level)], []], "different item rows")
        rows = []
        for name, line in (("itemset.txt", main), ("itemset0710.txt", backup)):
            rows.append(dict(table=name, row=line, image_alias=alias, sha256=digest))
            info, = [r for r in source["source_item_control_columns"] if r["item_ID"] == n and r["table"] == name]
            _check([info["row_sha256"], info["column10_usefunc"], info["column79_vanishatdrop"],
                    info["actual_item_effect_executed"]], [digest, use, vanish, False], "item effect scope")
        _check(item["source_rows"], rows, "different item lines or aliases")
        items.append(dict(item=n, lines=[main, backup], image=alias, backup_type=kind, backup_level=level))
    return items


def _route(rows, prefix, field17):
    slot = 5 + len(prefix)
    active = [prefix, [1], [], 1, field17]
    carried = [prefix + [[slot, 2401]], [1], [], 1, field17]
    done = [prefix + [[slot, 2427]], [], [1], 1, field17]
    common = dict(decline=True, stop="return")
    _check(rows, [
        dict(common, selected=[[1, 1], [1, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
             changes=[[1, [["take", 1]]]], cleared=[], requested=[], inserted=[], post=active),
        dict(common, selected=[[3, 1], None] + [[3, 1]]*5, headers=[[32, 235], [12, 235]] + [[32, 430]]*3 + [[1, 430]],
             replies=[32, 4, 32, 32, 32, 1], changes=[[6, [["create"], ["insert"]]]],
             cleared=[], requested=[2401], inserted=[slot], post=carried),
        dict(common, selected=[[0, 1]]*3, headers=[[12, 235], [1, 430]], replies=[4, 1],
             changes=[[2, [["remove"], ["create"], ["insert"], ["clear", 1], ["finish", 1]]]],
             cleared=[slot], requested=[2427], inserted=[slot], post=done),
    ], "wrong event 1 selections, replies, physical effects or flags")


def _controls(obs):
    # All nineteen are contrasts. In particular an unnumbered ACCEPT does
    # not authorize the two event-87 groups or an arbitrary bag of the same ID.
    cases = obs["controls"]
    require(len(cases) == 19 and set(cases) == {k for k, *_ in first.controls()}, "different control population")
    for name, choice in (("low", [-1, -1]), ("premature", [-1, -1]), ("held", [0, 1]),
                         ("earlier_message", [1, 1]), ("repeat_first", [2, 1]), ("repeat_second", [-1, -1])):
        row = cases[name]
        _check([row["selected"][0], row["changes"], row["inserted"], row["cleared"]],
               [choice, [], [], []], "different idle selection")
    for name, group, now, end in (("other_now", 2, [87], []), ("other_end", 3, [], [87]),
                                  ("both_now", 1, [1, 87], [])):
        row = cases[name]
        _check([row["selected"], row["post"]], [[[3, group], None] + [[3, group]]*5,
                [[[5, 2401]], now, end, 1, 20]], "wrong alternate group")
    for cancel in (False, True):
        row = cases["missing_cancel" if cancel else "missing_keep"]
        _check([row["headers"], row["replies"], row["changes"], row["post"]],
               [[[12, 232], [1, 231]], [4 if cancel else 8, 1],
                [[1, [["clear", 1], ["field17", 19]]]] if cancel else [],
                [[], [] if cancel else [1], [], 1, 19 if cancel else 20]], "wrong abandon control")
    _check([cases["without_flag"]["changes"], cases["double"]["cleared"], cases["double"]["inserted"]],
           [[[1, [["take", 1]]]], [5, 6], [5]], "orphan or duplicate control")
    for name, choice in (("arrives", [0, 1]), ("lost", [1, 1])):
        row = cases[name]
        _check([row["selected"][-1], row["changes"], row["inserted"], row["cleared"]],
               [choice, [], [], []], "wrong last-reply drift")
    for stage in (1, 2):
        for fault in ("factory", "insert"):
            row = cases[f"{stage}_{fault}"]
            delivery = stage == 2
            ops = ([["remove"]] if delivery else []) + [["create"]]
            if fault == "insert":
                ops.append(["insert"])
            if delivery:
                ops.extend([["clear", 1], ["finish", 1]])
            _check([row["changes"], row["cleared"], row["inserted"], row["requested"], row["post"]],
                   [[[2 if delivery else 6, ops]], [5] if delivery else [], [], [2427 if delivery else 2401],
                    [[], [] if delivery else [1], [1] if delivery else [], 1, 20]], "wrong failure boundary")
    _route(obs["loaded"]["14"], [[i, 2479] for i in range(5, 19)], 20)
    take, full = obs["loaded"]["15"]
    state = [[[i, 2479] for i in range(5, 20)], [1], [], 1, 20]
    _check([take["post"], full["post"], full["changes"], full["inserted"]],
           [state, state, [], []], "full bag fallback")


def _audit(source, shard, first_doc, drafts, six, modern):
    require(first_doc["carrier_sha256"] == CARRIER and drafts["carrier_sha256"] == six["source_sha256"]
            == birth.EXE_EXPECTED_SHA and six["draft_sha256"] == drafts["observations_sha256"] == birth.OBS
            and six["contacts_sha256"] == starter.CONTACTS and six["settings_sha256"] == starter.q.ITEMS,
            "unrelated event 1 evidence")
    require(all(v is False for doc in (first_doc, drafts, six) for v in doc["limits"].values()),
            "changed observation limits")
    sites = _sources(source, first_doc["sources"])
    items = _items(source, shard)
    obs = first_doc["observations"]
    _route(obs["route"], [], 20)
    _controls(obs)
    _check([first_doc["balance"], first_doc["limits"]["field17_meaning"], first_doc["limits"]["native_rollback"],
            drafts["setup"]["GOLD"], birth.LIMIT, starter.q._Actor.fixture_gold, six["all_six_slots"],
            six["limits"]["actual_inventory"], modern["initial_stone"], modern["temporary_saves_only"],
            modern["native_execution_verified"], [i for i, _ in six["contacts"]]],
           [99, False, False, 10_000_000, 1_000_000, 1_000_000, SIX, False, 10_000_000, True, False, [3, 4]],
           "different wallet, bag or observation scope")
    for number, rows in six["contacts"]:
        draft, = [d for d in drafts["drafts"] if d["birth"] == number]
        start = STARTS[number]
        _check([draft["birth"], draft["start"], draft["level"], draft["gold"], draft["field17"]],
               [number, start, 1, birth.LIMIT, 60], "different birth draft")
        _route(rows[:3], SIX, draft["field17"])
        # These round trips establish modern starting balances, never a task run.
        _check([[t["birth"], t["start"], t["end"], t["balance"], t["charges"]] for t in modern["trips"]
                if t["birth"] == number], [[number, start, start, modern["initial_stone"], []]]*2,
               "different modern birth balance or position")
    rows = []
    for site, ordinal, row in zip(first.ORDER, first.SECTIONS, obs["route"], strict=True):
        phase = row["changes"][0][0]
        decline, = [i for i, header in enumerate(row["headers"], 1) if header[0] == 12]
        rows.append(dict(site=site, position=sites[site-1], ordinal=ordinal, group=1, replies=row["replies"],
                         decline_page=decline, change_page=phase, change_reply=row["replies"][phase-1]))
    # RequestProbe.stage checked wallet writes and prices. The compact route
    # projections do not say whether fields 9 or 17 were read at any step.
    return dict(schema="stoneage.quest.one-evidence.r1", rows=rows, items=items, births=list(STARTS),
                controls=len(obs["controls"]), fixture_gold=first_doc["balance"], fixture_field17=20,
                empty_slot=5, draft_gold=birth.LIMIT, draft_field17=60, draft_items=len(SIX), draft_slot=11,
                configured_gold=drafts["setup"]["GOLD"], modern_gold=modern["initial_stone"],
                configured_gold_observed=False, field_reads_verified=False, flag_reads_verified=False,
                gold_read=None, field17_read=None, gold_action=False, gameplay_verified=False)


def audit():
    return _audit(_load(*Q28), json.loads(tables.read(tables.SHARD)), first.load_report(),
                  birth.report(), starter.report(), _load(birth.home.BASE, birth.home.PIN)["result"])


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(serialize(audit()))
