"""Isolated action receipts for twelve supplied mammoth courier sections.

Each control calls the original dispatcher directly with one pinned section.
Use local numeric records for a role, NPC, optional pet and item handles.
Condition, wallet, deletion and record readers/writers execute in scratch.
No section selection, window, session, delivery, message, logging or save.
"""
import argparse
from copy import deepcopy
from pathlib import Path
import struct

from tools import stoneage_quest_courier_conditions as courier
from tools.stoneage_quest_courier_action_frontier import PINS
from tools.stoneage_quest_courier_action_replay import DISPATCH
from tools.stoneage_quest_exchange_audit import NPC as CATALOGUE, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, Probe, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words
from tools.stoneage_transport_usage_probe import merge_file

ACTORS, ITEMS, BODY = RAM+0x4000, RAM+0x10000, RAM+2048
STRIDE, ITEM_SIZE = 0x24a4, 0x784
PERSON, NPC, PET = 0, 1, 2
PASS, DELETE, CAP = "_NPC_ActionPassCheck", "_NPC_ActionDelItem", "_CHAR_getMaxHaveGold"
WARP, SET, GET = "_ActionNpc_WarpPoint", "__CHAR_setInt", "_CHAR_getInt"
CLEAR, DEL, END = "__CHAR_setItemIndex", "__CHAR_DelItem", "__ITEM_endExistItemsOne"
SLOT, LIVE, WORK = "__CHAR_getItemIndex", "__ITEM_CHECKINDEX", "__CHAR_getWorkInt"
KEY, BLOCK = "_NPC_Util_GetStrFromStrWithDelim", "_getStringFromIndexWithDelim_body"
LIMIT, OTHER = 1000000, 3666
INPUT = "02aa5cdeb133366b184a6e415468128f75e0b0c4ecaf44af9b6e804538507297"
OBS = "5b12b9a36e1b635fc11532095262a7f14e6b6e4f825e045785b13cc68ac58ca7"

# Frozen numeric observations shared by all four scripts. The digest above
# covers the complete ordered list, including the village of each trial.
# Each array is a sequence of calls on the same isolated record.
RECEIPTS = {
    4: {
        "match": [[1, 100, 1000000, 1100, 1, [5], 1, []],
                  [0, 1100, 1000000, 2100, 1, [], 1, []]],
        "missing": [[0, 100, 1000000, 1100, 1, [], 1, []]],
        "other": [[0, 100, 1000000, 1100, 1, [], 1, [5]]],
        "level_30": [[0, 100, 1000000, 1100, 1, [5], 1, []]],
        "trans_one": [[0, 100, 2800000, 1100, 1, [5], 1, []]],
        "exact_cap": [[1, 999000, 1000000, 1000000, 1, [5], 1, []]],
        "cap_plus_one": [[1, 999001, 1000000, 1000000, 1, [5], 1, []]],
        "one_free": [[1, 999999, 1000000, 1000000, 1, [5], 1, []]],
        "full": [[1, 1000000, 1000000, 1000000, 1, [5], 1, []]],
        "last": [[1, 100, 1000000, 1100, 1, [19], 1, []]],
        "two": [[1, 100, 1000000, 1100, 1, [5, 19], 1, []],
                [0, 1100, 1000000, 2100, 1, [], 1, []],
                [0, 2100, 1000000, 3100, 1, [], 1, []]],
        "outside_bag": [[0, 100, 1000000, 1100, 1, [], 1, [0]]],
    },
    5: {
        "match": [[1, 100, 1000000, 2100, 1, [5], 1, []],
                  [0, 2100, 1000000, 4100, 0, [], 0, []]],
        "missing": [[0, 100, 1000000, 2100, 0, [], 0, []]],
        "other": [[0, 100, 1000000, 2100, 0, [], 0, [5]]],
        "level_30": [[0, 100, 1000000, 2100, 1, [5], 1, []]],
        "trans_one": [[0, 100, 2800000, 2100, 1, [5], 1, []]],
        "exact_cap": [[1, 998000, 1000000, 1000000, 1, [5], 1, []]],
        "cap_plus_one": [[1, 998001, 1000000, 1000000, 1, [5], 1, []]],
        "one_free": [[1, 999999, 1000000, 1000000, 1, [5], 1, []]],
        "full": [[1, 1000000, 1000000, 1000000, 1, [5], 1, []]],
        "last": [[1, 100, 1000000, 2100, 1, [19], 1, []]],
        "two": [[1, 100, 1000000, 2100, 1, [5], 1, [19]],
                [1, 2100, 1000000, 4100, 1, [19], 1, []],
                [0, 4100, 1000000, 6100, 0, [], 0, []]],
        "outside_bag": [[0, 100, 1000000, 2100, 0, [], 0, [0]]],
    },
    6: {
        "match": [[1, 100, 1000000, 5100, None, [], 1, []],
                  [1, 5100, 1000000, 10100, None, [], 1, []]],
        "missing": [[0, 100, 1000000, 5100, None, [], 1, []]],
        "other": [[0, 100, 1000000, 5100, None, [], 1, []]],
        "level_30": [[0, 100, 1000000, 5100, None, [], 1, []]],
        "trans_one": [[0, 100, 2800000, 5100, None, [], 1, []]],
        "exact_cap": [[1, 995000, 1000000, 1000000, None, [], 1, []]],
        "cap_plus_one": [[1, 995001, 1000000, 1000000, None, [], 1, []]],
        "one_free": [[1, 999999, 1000000, 1000000, None, [], 1, []]],
        "full": [[1, 1000000, 1000000, 1000000, None, [], 1, []]],
        "last": [[1, 100, 1000000, 5100, None, [], 1, []]],
        "pet_level_two": [[0, 100, 1000000, 5100, None, [], 1, []]],
    },
}


def _cases(stage):
    n = stage["talkevent"]
    lo, hi = stage["source_level_literal_range"]
    amount = stage["AddGold_literal"]
    item = stage.get("source_required_ITEM")
    species = None if item else int(stage["source_required_PET_literal"].split("-")[1])
    cases = ["match", "missing", "other", "level_30", "trans_one", "exact_cap", "cap_plus_one", "one_free", "full", "last"]
    cases += ["two", "outside_bag"] if item else ["pet_level_two"]
    for case in cases:
        level = hi if case == "last" else 30 if case == "level_30" else lo
        gold = {"exact_cap": LIMIT-amount, "cap_plus_one": LIMIT-amount+1,
                "one_free": LIMIT-1, "full": LIMIT}.get(case, 100)
        bag, pet = [], None
        if case != "missing":
            if n == 6:
                pet = (4 if case == "last" else 0, species+int(case == "other"),
                       2 if case == "pet_level_two" else 1)
            else:
                slot = {"last": 19, "outside_bag": 0}.get(case, 5)
                bag.append((slot, OTHER if case == "other" else item))
                if case == "two":
                    bag.append((19, item))
        yield case, level, int(case == "trans_one"), gold, bag, pet, {"match": 2, "two": 3}.get(case, 1)


class _Effects(Probe):
    native_functions = frozenset((DISPATCH, PASS, DELETE, WARP, SET, GET, CAP, DEL, CLEAR, END, KEY, SLOT,
        LIVE, WORK, "__CHAR_setWorkInt", "_CHAR_getCharPet", "__ITEM_getInt", "__CHAR_CHECKINDEX",
        "_CHAR_getPlayerMaxNum", "_NPC_ActionBigSmallCheck", "_NPC_ActionFreeIfCheck",
        BLOCK, "_strcpysafe"))
    suppressed = frozenset(("_sprintf", "_LogItem", "_CHAR_sendItemDataOne", "_CHAR_send_P_StatusString",
                            "_CHAR_talkToCli", "__CHAR_getChar", "_ITEM_getChar"))
    primitives = frozenset(("___chkstk", "_memset", "_strlen", "_strcpy", "_strstr", "_strchr", "_strcmp", "_atoi"))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc not in self.allowed:
            require(name in self.primitives or name in self.suppressed, "unexpected courier dependency")
        if name in (PASS, DELETE, WARP, SET, GET, CAP, DEL, CLEAR, END, KEY, "__CHAR_setWorkInt"):
            _, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(self.sp), 24))
            if name == KEY:
                require(a == BODY, "wrong argument pointer")
                self.keys.append(self.string(b))
            elif name == PASS:
                require((a, b) == (NPC, PERSON) and self.string(c) == self.fields["FREE"].encode(), "changed FREE")
            elif name == DELETE:
                require(a == PERSON and self.string(b) == self.fields["DelItem"].encode(), "changed deletion")
            elif name == CAP:
                require(a == PERSON, "wrong cap actor")
            elif name == SET:
                require((c, d) == (PERSON, 9), "unexpected integer write")
                self.gold.append(e)
            elif name == "__CHAR_setWorkInt":
                require((c, d) == (PERSON, 96) and e in (0, 1), "unexpected work write")
            elif name in (DEL, CLEAR):
                require(c == PERSON and 5 <= d <= 19 and (name == DEL or e == 0xffffffff), "wrong slot")
                self.removed_slots.append(d)
            elif name == END:
                self.retired.append(a)
            elif name == GET:
                require(a == PERSON and b in (4, 5, 6, 8, 9, 79) or a == PET and b in (8, 53),
                        "unexpected character read")
            if name not in (GET, KEY):
                self.order.append(name)
        super().visit(cpu, pc, size, user)

    def section(self, merged, n):
        self.reset(b"", {})
        # Numbered OVER blocks are one-based. The default block precedes event one.
        require(len(merged) < 32768 and b"\0" not in merged, "merged script extent")
        self.write(RAM+0x10000, merged+b"\0")
        self.write(RAM+512, b"OVER\0")
        require(self.get(BLOCK, RAM+0x10000, RAM+512, n+1, BODY, 0x3000, 0, 0) == 1
                and self.string(BODY) == merged.split(b"OVER")[n], "different original block")
        return self.string(BODY)

    def start(self, section, fields, level, trans, balance, bag, pet):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.reset(b"", {})
        self.fields = fields
        self.cpu.mem_protect(0x61b000, 4096, UC_PROT_READ | UC_PROT_WRITE)
        require(len(section) < 1024 and b"\0" not in section, "section extent")
        self.write(BODY, section+b"\0")
        for addr, value in ((0x6c63f0, ACTORS), (0x5ab500, 3), (0x5ab510, 1),
                            (0x61b640, ITEMS), (0x61b650, 3), (0x61b630, len(bag))):
            self.cpu.mem_write(addr, _words([value]))
        for i in range(3):
            at = ACTORS+STRIDE*i
            self.write(at, _words([int(i != PET or pet is not None)]))
            self.write(at+0x4c0, b"\xff"*80)
            self.write(at+0x1cbc, b"\xff"*20)
            self.write(at+0xdc, _words([i+1]))
        for field, value in ((8, level), (9, balance), (79, trans), (17, 60)):
            self.write(ACTORS+4+4*field, _words([value]))
        self.handles = {slot: i for i, (slot, _) in enumerate(bag, 1)}
        for slot, item in bag:
            handle = self.handles[slot]
            self.write(ITEMS+ITEM_SIZE*handle, _words([1, item]))
            self.write(ACTORS+0x4c0+4*slot, _words([handle]))
        if pet is not None:
            index, species, pet_level = pet
            self.write(ACTORS+0x1cbc+4*index, _words([PET]))
            self.write(ACTORS+STRIDE*PET+4+4*53, _words([species]))
            self.write(ACTORS+STRIDE*PET+4+4*8, _words([pet_level]))

    def get(self, name, *args):
        self.boundary = None
        self.invoke(name, *args)
        require(self.boundary == "return", "incomplete action")
        return self.cpu.reg_read(self.ax)

    def measure(self, n):
        self.keys, self.gold, self.removed_slots, self.retired, self.order = [], [], [], [], []
        self.calls.clear()
        self.hooks.clear()
        self.results = {k: [] for k in (PASS, CAP, DELETE, SET, WARP)}
        actors = bytearray(self.cpu.mem_read(ACTORS, 3*STRIDE))
        items = bytearray(self.cpu.mem_read(ITEMS, 3*ITEM_SIZE))
        before = self.get(GET, PERSON, 9)
        rc = self.get(DISPATCH, NPC, PERSON, BODY)
        results, self.results = self.results, {}
        passed, = results[PASS]
        cap, = results[CAP]
        gold, = self.gold
        deleted = results[DELETE][0] if results[DELETE] else None
        expected = [PASS, "__CHAR_setWorkInt", CAP, SET]
        if n != 6:
            expected += [DELETE]+[DEL if n == 4 else CLEAR, END]*len(self.removed_slots)
        require(self.order == expected+([WARP] if rc else []) and results[WARP] == ([0] if rc else [])
                and results[SET] == [before] and results[DELETE] == ([] if n == 6 else [deleted])
                and self.keys.count(b"AddGold") == 1 and not any(b"exp" in k.lower() for k in self.keys)
                and self.hooks["_CHAR_send_P_StatusString"] == 1, "unexpected action order")
        struct.pack_into("<I", actors, 4+9*4, gold)
        struct.pack_into("<I", actors, 0x1f74+96*4, passed)
        for slot, handle in zip(self.removed_slots, self.retired, strict=True):
            require(self.handles.pop(slot) == handle, "wrong item identity")
            struct.pack_into("<i", actors, 0x4c0+4*slot, -1)
            struct.pack_into("<i", items, ITEM_SIZE*handle, 0)
            struct.pack_into("<i", items, ITEM_SIZE*handle+0x750, -1)
        require(self.cpu.mem_read(ACTORS, len(actors)) == actors and self.cpu.mem_read(ITEMS, len(items)) == items
                and self.cpu.mem_read(0x61b630, 4) == _words([len(self.handles)])
                and self.get(GET, PERSON, 9) == gold and self.get(WORK, 0, 0, PERSON, 96) == passed
                and all(self.get(SLOT, 0, 0, PERSON, k) == self.handles.get(k, 0xffffffff) for k in range(20))
                and all(self.get(LIVE, 0, 0, i) == int(i in self.handles.values()) for i in (1, 2)),
                "unexpected record changes")
        return [passed, before, cap, gold, deleted, self.removed_slots, rc, sorted(self.handles)]


def _private(root, scripts):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    fn = symbols(raw)
    for name in (DISPATCH, DELETE):
        body, = [r["instructions"] for r in fn if r["symbol"] == name]
        require(digest(body) == PINS[name], "dispatcher identity")
    pins = {r[0]: tuple(r[1:3]) for r in read(CATALOGUE)["source_files"]}
    inventory = parse_items(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]))[0]
    probe = _Effects(raw, fn)
    rows = []
    for index, (name, evidence) in enumerate(scripts.items(), 1):
        data = checked(root, "data/npc/"+name, pins[name])
        require(pins[name][1] == evidence["sha256"], "different courier source")
        sections = courier.parse_sections(data)
        merged = merge_file(root/"data/npc"/name)
        for stage in evidence["stages"]:
            n = stage["talkevent"]
            fields = sections[n]["fields"]
            courier.prove_stage(fields, stage)
            token = sections[n]["marker"].encode()
            section = probe.section(merged, n)
            require(merged.count(token) == section.count(token) == 1
                    and all(k.encode()+b":"+v.encode() in section.split(b"|")
                    for k, v in fields.items()), "different action fields")
            for case, level, trans, gold, bag, pet, attempts in _cases(stage):
                require(all(item in inventory for _, item in bag), "undefined fixture item")
                probe.start(section, fields, level, trans, gold, bag, pet)
                rows.append([index, n, case, [probe.measure(n) for _ in range(attempts)]])
    return rows


def _fixtures(scripts):
    return [[village, stage["talkevent"], case, level, trans, gold, [list(pair) for pair in bag],
             list(pet) if pet else None, count]
            for village, source in enumerate(scripts.values(), 1) for stage in source["stages"]
            for case, level, trans, gold, bag, pet, count in _cases(stage)]


def _identity(scripts, fixtures):
    return digest([list(scripts.items()), fixtures, EXE_EXPECTED_SHA, EXPECTED["data/itemset.txt"],
                   PINS[DISPATCH], PINS[DELETE]])


def _reference(fixtures):
    return [[v, n, case, deepcopy(RECEIPTS[n][case])] for v, n, case, *_ in fixtures]


def _collect(scripts, fixtures, rows):
    require(_identity(scripts, fixtures) == INPUT, "changed courier fixtures")
    require(digest(rows) == OBS and serialize(rows) == serialize(_reference(fixtures)), "changed action observations")
    profiles = []
    for v, source in enumerate(scripts.values(), 1):
        stages = source["stages"]
        profiles.append(dict(village=v, script_sha256=source["sha256"],
                             section_4_5_items=[s["source_required_ITEM"] for s in stages[:2]],
                             section_6_field53=int(stages[2]["source_required_PET_literal"].split("-")[1]),
                             level_ranges=[s["source_level_literal_range"] for s in stages],
                             gold_literals=[s["AddGold_literal"] for s in stages],
                             experience_literals=[s["AddExps_literal"] for s in stages]))
    calls = [r for *_, attempts in rows for r in attempts]
    return dict(schema="stoneage.quest.request-courier-effects.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, profiles=profiles, cases=len(rows), calls=len(calls),
                same_record_retries=len(calls)-len(rows), condition_false=sum(r[0] == 0 for r in calls),
                false_with_increase=sum(r[0] == 0 and r[3] > r[1] for r in calls),
                gold_writes=len(calls), unchanged_wallet=sum(r[1] == r[3] for r in calls),
                delete_calls=sum(r[4] is not None for r in calls), slots_cleared=sum(len(r[5]) for r in calls),
                failed_delete_with_increase=sum(r[4] == 0 and r[3] > r[1] for r in calls),
                full_wallet_with_deletion=sum(r[1] == r[2] and bool(r[5]) for r in calls),
                experience_key_reads=0, pet_record_changes=0, other_character_int_writes=0,
                order=["condition", "work_96", "wallet_cap", "set_field_9", "delete_if_present_in_section"],
                fixture_columns=["village", "section", "case", "level", "field79", "initial_wallet",
                                 "slot_item_pairs", "pet_slot_field53_field8", "attempts"],
                row_columns=["village", "section", "case", "calls"],
                call_columns=["condition", "before", "cap", "after", "delete_return", "cleared_slots",
                              "action_return", "remaining_slots"], fixtures=fixtures, rows=rows,
                limits=dict(connected=False, stage_selected=False, window_callback=False, message_sent=False,
                            original_item_factory=False, original_pet_factory=False, actual_delivery=False,
                            experience_reward_confirmed=False, repeat_eligibility_confirmed=False,
                            live_reward=False, player_write=False))


def report(root=None):
    scripts = courier.contract()
    fixtures = _fixtures(scripts)
    rows = _reference(fixtures) if root is None else _private(Path(root).resolve(), scripts)
    return _collect(scripts, fixtures, rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
