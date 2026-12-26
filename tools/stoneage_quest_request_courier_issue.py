"""Isolate four courier issuers at the action dispatcher and original bag.

Each case starts at a supplied section, independently of NPC selection. The
repeat and retry controls keep their previous bags. Level and field 79 variations,
array size and occupied slots are fixtures. Never call a window, resolve a
connection, send a notification, move a character, or read or write a save.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_courier_grant as grant
from tools import stoneage_quest_request_gate_issue_order as order
from tools import stoneage_quest_request_ticket_inventory as inv
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, Probe, RAM, STACK, digest
from tools.stoneage_quest_request_relay import serialize

handoff, factory = order.handoff, inv.factory
ACTOR, EMPTY, starter = inv.ACTOR, inv.EMPTY, inv.starter
ACTION, PASS = handoff.ticket.ACTION, handoff.PASS
ISSUE, WARP = "_NPC_ActionAddItem", "_ActionNpc_WarpPoint"
RETIRE = "__ITEM_endExistItemsOne"
WORK, READ = "__CHAR_setWorkInt", "__CHAR_getWorkInt"
BUFFER = RAM+1024
ROWS = {
    2622: (2205, "50d70cb29365a12b748ea0857132d21d934877d7e380ee6ac8293d3db2055b2c"),
    2623: (2206, "621f942d165625ad37825a7147acd6a74e4a3ba062c0ebf0a16fa3671ee8967e"),
    2624: (2207, "d1e19b129db07deeff192600d5d9a6a187823fda3d70546bef1f9d43b423aaa8"),
    2625: (2208, "df067ce2e0905b4a4c5cad2db00ea444a4424f7ee21ba22b825575ebca98a87c"),
}
CASES = ("initial", "repeat", "same", "other", "unrelated", "last_slot", "full", "short_array", "retry",
         "level9", "level10", "trans", "second10", "second19", "second20")
INPUT = "44a8be8c17955ba4de656d44f0ef0992560a83b5c5eaf59a97ede0203d1cdec5"
OBS = "2865da65fd534922a2bfeabe256ad80ebf353e455d7efbc24a0e279a3015d52e"


def _sources():
    enabled, held = grant.source_contract()
    c = handoff.courier
    sections = c.pinned(c.ROOT, c.WARP)["source_control_segments"]
    bindings, scripts = [], []
    for n in ROWS:
        first, other = [next(v for v in group.values() if v["item"] == n) for group in (enabled, held)]
        blocks = [v for v in sections if v["script_path"] == first["script"]]
        a, b = blocks[1:3]
        second, = b["source_item_numbers_by_operation"]["condition_ITEM"]
        require(first["script"] == other["script"] and first["floor"]+3 == other["floor"]
                and len(blocks) == 8 and all(r["original_file_sha256"] == first["script_sha256"] for r in blocks)
                and [a["source_header_marker"], b["source_header_marker"]] == ["TALKEVENT1", "TALKEVENT2"]
                and a["source_key_occurrences"] == {"FREE": 1, "AddItem": 1}
                and a["source_item_numbers_by_operation"] == {"AddItem": [n], "condition_ITEM": list(ROWS)}
                and b["source_key_occurrences"] == {"FREE": 1}, "changed issuer sections")
        scripts.append([n, first["floor"], other["floor"], second])
        bindings.append((first, other, a, b))
    pin = digest([bindings, scripts, _fixtures(), ROWS, inv.PINS[2427], inv.codec.inv.OBS,
                  inv.task.EXPECTED["data/itemset.txt"], EXE_EXPECTED_SHA])
    require(pin == INPUT, "changed issue inputs")
    return bindings, scripts


def _blocks(root, reader, sources):
    out = {}
    for first, other, a, b in sources[0]:
        for owner in (first, other):
            path = (root/"data/npc"/owner["key"][0]).resolve()
            require(path.is_relative_to(root) and path.is_file(), "CREATE source")
            raw = path.read_bytes()
            lo, hi = owner["byte_range"]
            require(sha256(raw).hexdigest() == owner["create_sha256"]
                    and sha256(raw[lo:hi]).hexdigest() == owner["block_sha256"], "issuer position")
        path = (root/"data/npc"/first["script"]).resolve()
        require(path.is_relative_to(root) and path.is_file()
                and sha256(path.read_bytes()).hexdigest() == first["script_sha256"], "issuer script")
        merged = handoff.timed.merge_file(path)
        conditions = [v[5:] for v in merged.split(b"|") if v.startswith(b"FREE:")]
        tests = reader.inspect(merged, conditions)
        n = first["item"]
        blocks = merged.split(b"OVER")
        require(tests[:2] == [(1, grant.EXPR.encode()), (2, conditions[2])]
                and all(sha256(conditions[i]).hexdigest() == r["original_FREE_decoded_cp950_utf8_sha256"]
                        for i, r in ((1, a), (2, b))) and merged.lower().count(b"additem") == 1
                and b"AddItem:"+str(n).encode() in blocks[1], "different original fields")
        out[n] = [(blocks[i], conditions[i]) for i in (1, 2)]
    return out


def _fixture(n, case):
    level = {"level9": 9, "level10": 10, "second10": 10, "second19": 19, "second20": 20}.get(case, 1)
    extra = {"same": n, "repeat": n, "other": 2622+(n-2621) % 4}.get(case, 2427)
    one = case in ("same", "other", "repeat", "unrelated", "short_array", "retry")
    count = {"last_slot": 8, "full": 9}.get(case, int(one))
    return [1+int(case.startswith("second")), level, int(case == "trans"), 9 if case in ("short_array", "retry") else 24,
            extra if count else None, count]


def _fixtures():
    return [[n, case, *_fixture(n, case)] for n in ROWS for case in CASES]


class _Issue(inv._Sender):
    # No codec, window or movement entry. WARP only looks up absent fields.
    native_functions = inv.codec.inv._Inventory.native_functions | {
        RETIRE, "_CHAR_getPlayerMaxNum", inv.ADD, "__ITEM_CHECKINDEX", handoff.birth.GET, WORK, READ, ACTION, ISSUE, WARP, order.FIELD,
        PASS, "_NPC_ActionBigSmallCheck", "_NPC_ActionFreeIfCheck",
    }

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if not getattr(self, "active", False) or name is None:
            return super().visit(cpu, pc, size, user)
        if name in ("_strchr", "_strcmp", "___chkstk"):
            return Probe.visit(self, cpu, pc, size, user)
        if name in (PASS, ISSUE, WORK, factory.FACTORY, "_sprintf", "_snprintf", "_CHAR_talkToCli"):
            sp = cpu.reg_read(self.sp)
            ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
            require(ret in self.allowed, "unexpected caller")
            if name == PASS:
                require((a, b) == (NPC, ACTOR) and self.string(c) == self.condition, "different predicate")
            elif name == ISSUE:
                require(a == ACTOR and self.string(b) == str(self.item).encode(), "different grant command")
            elif name == WORK:
                require((c, d) == (ACTOR, 96) and e in (0, 1), "different work flag")
                self.flags.append(e)
            elif name == factory.FACTORY:
                require(a == self.item, "different requested item")
            else:
                # Formatting stays in scratch. Suppress the notification itself.
                value = 0
                if name == "_CHAR_talkToCli":
                    require((a, b, c, d) == (ACTOR, EMPTY, self.message, 4), "unexpected notification")
                    self.notifications += 1
                else:
                    if name == "_sprintf":
                        fmt = self.string(b)
                        require(len(fmt) == 6 and fmt.count(b"%") == 1 and b"%s" in fmt, "item message")
                        data = fmt % self.string(c)
                    else:
                        data = self.string(c)
                        require(b == 64 and len(data) == 18 and b"%" not in data, "full message")
                    require(sp < a <= STACK-64 and len(data) < 64, "message bounds")
                    self.write(a, data+b"\0")
                    self.message, value = a, len(data)
                cpu.reg_write(self.ax, value)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)

    def bag(self):
        bag = []
        for i in range(20):
            handle = self.invoke(inv.GET, 0, 0, ACTOR, i)
            if handle != EMPTY:
                require(5 <= i < 20 and 0 < handle < self.capacity
                        and self.invoke("__ITEM_CHECKINDEX", 0, 0, handle) == 1
                        and self.invoke(inv.codec.inv.WORK, handle, 1) == ACTOR, "invalid inventory")
                bag.append([i, handle, self.invoke(factory.READBACK, 0, 0, handle, 0)])
        require([r[:2] for r in bag] == self.writes and [r[2] for r in bag[:6]] == list(inv.task.PRESENT),
                "different readback")
        return bag

    def inspect(self, n, case, section):
        _, level, trans, capacity, extra, count = _fixture(n, case)
        before = self.bag()
        require([r[2] for r in before[6:]] == [extra]*count and capacity == self.capacity
                and [self.invoke(handoff.birth.GET, ACTOR, i) for i in (8, 79)] == [level, trans],
                "wrong initial fixture")
        block, self.condition = section
        require(len(block) < 1024, "section extent")
        self.write(BUFFER, block+b"\0")
        self.item, self.active = n, True
        self.flags, self.notifications, self.message = [], 0, None
        self.results = {key: [] for key in (PASS, ISSUE, factory.FACTORY, factory.REGISTER, inv.ADD, inv.SET, WARP)}
        state = bytearray(self.cpu.mem_read(starter.OBJ, 0x24a4))
        registered, notices = len(self.staged), len(self.notices)
        result = self.invoke(ACTION, NPC, ACTOR, BUFFER)
        self.active = False
        require(not self.pending and self.flags == self.results[PASS] == [self.invoke(READ, 0, 0, ACTOR, 96)],
                "condition flag")
        after = self.bag()
        new = after[len(before):]
        state[0x20f4:0x20f8] = inv._words(self.flags)
        for slot, handle, _ in new:
            struct.pack_into("<I", state, 0x4c0+slot*4, handle)
        require(after[:len(before)] == before and state == self.cpu.mem_read(starter.OBJ, len(state))
                and self.staged[registered:] == [[n, 1, 0]]*len(self.results[factory.REGISTER])
                and self.results[factory.FACTORY] == self.results[factory.REGISTER]
                and self.results[inv.SET] == [-1]*len(new) and self.results[inv.ADD] == self.notices[notices:]
                == [r[0] for r in new], "unexpected inventory or actor change")
        return [n, case, self.flags[0], self.results[ISSUE], self.results[factory.REGISTER], new,
                self.notifications, self.results[WARP], result]


def _measure(root, sources):
    raw, funcs, rows, drafts = inv._sources(root)
    blocks = _blocks(root, order._Fields(raw, funcs), sources)
    table = inv.task.parse_items(inv.task.checked(root, "data/itemset.txt", inv.task.EXPECTED["data/itemset.txt"]))[0]
    del rows[2422]
    for n, pin in ROWS.items():
        line, _, data, cells = table[n]
        require((line, factory.digest(data)) == pin and not any(cells[6:16]), "parcel template or callback")
        rows[n] = data
    result = []
    for birth, n in enumerate(ROWS, 1):
        for case in CASES:
            section, level, trans, capacity, extra, count = _fixture(n, case)
            if case == "retry":
                # Only release the unowned reservation. Preserve every actor
                # byte, work flag, template and occupied slot from the failure.
                before = probe.cpu.mem_read(starter.OBJ, 0x24a4)
                require(result[-1][1] == "short_array" and result[-1][4:6] == [[-1], []]
                        and all(h != reserve for _, h, _ in probe.bag()), "unsafe capacity control")
                probe.invoke(RETIRE, reserve)
                require(probe.invoke("__ITEM_CHECKINDEX", 0, 0, reserve) == 0
                        and probe.cpu.mem_read(starter.OBJ, 0x24a4) == before, "changed retry actor")
            elif case != "repeat":
                ids = (*inv.task.PRESENT, n, extra if case == "other" else 2427)
                probe = _Issue(raw, funcs, {i: rows[i] for i in ids})
                probe.start(drafts[birth], capacity)
                for i in range(count):
                    handle = probe.invoke(factory.FACTORY, extra)
                    require(handle != EMPTY and probe.invoke(inv.ADD, ACTOR, handle) == 11+i, "seed slot")
                if case == "short_array":
                    reserve = probe.invoke(factory.FACTORY, 2427)
                    require(reserve == 1 and probe.invoke(factory.READBACK, 0, 0, reserve, 0) == 2427,
                            "unowned array reservation")
                if (level, trans) != (1, 0):
                    for field, value in ((8, level), (79, trans)):
                        probe.write(starter.OBJ+4+4*field, inv._words([value]))
            result.append(probe.inspect(n, case, blocks[n][section-1]))
    return result


def _expected():
    samples = []
    for n in ROWS:
        for case in CASES:
            stage, _, _, _, _, count = _fixture(n, case)
            passed = int(case not in ("repeat", "same", "other", "level10", "trans", "second20"))
            full, failed = case == "full", case == "short_array"
            requested = stage == 1 and not full
            handle = -1 if failed else 1 if case == "retry" else 8+count
            samples.append([n, case, passed, [int(not full)] if stage == 1 else [],
                            [handle] if requested else [],
                            [[11+count, handle, n]] if requested and not failed else [],
                            int(stage == 1 and not failed), [] if full else [0], int(not full)])
    return samples


def _check(samples):
    require(digest(samples) == OBS and serialize(samples) == serialize(_expected()), "changed issuer receipt")
    return samples


def report(root=None):
    sources = _sources()
    rows = _check(_expected() if root is None else _measure(Path(root).resolve(), sources))
    return dict(schema="stoneage.quest.request-courier-issue.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, starter_sha256=inv.codec.inv.OBS,
                itemset_sha256=inv.task.EXPECTED["data/itemset.txt"][1],
                script_columns=["item", "reference_floor", "held_floor", "second_condition_item"],
                scripts=sources[1], birth_by_script=[1, 2, 3, 4], starter_slots=[list(v) for v in enumerate(inv.task.PRESENT, 5)],
                case_columns=["item", "case", "section", "level", "field79", "array_size", "extra_item", "extra_count"],
                fixtures=_fixtures(), retained_after=dict(repeat="initial", retry="short_array"),
                retry_released_unowned=[1, 2427], roll=0,
                columns=["item", "case", "condition", "add_item", "factory_and_registration",
                         "new_slots", "suppressed_talk_requests", "warp_field_check", "dispatch"],
                new_slot_columns=["slot", "handle", "item"], rows=rows,
                stage_two_add_field=False, selected=None,
                limits=dict(live_presence=False, window=False, connection=False, selection=False,
                            second_item_granted=False, notifications_sent=False, full_table_loaded=False,
                            unique_code=False, item_callbacks=False, movement=False, player_write=False,
                            repeat_authorized=False, singleplayer_policy_changed=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
