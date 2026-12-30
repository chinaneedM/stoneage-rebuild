"""Source-qualified PC quiz reward helper with synthetic service responses.

The caller's four actual reward-entry observations and the pre-existing binary
call witnesses must match. The original helper and qualified pure parsers run
in private scratch only; factory/insertion services are not executed. A value
supplied to a stub is not proof of the original service's return contract.
"""
import re
import struct
from pathlib import Path

from tools import stoneage_quest_station_three_five_native as native
from tools import stoneage_quiz_item_source as static
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import (
    EXE_EXPECTED_SHA, PERSON, RAM, SIZE, Probe, digest, symbols,
)
from tools.stoneage_quest_exchange_sites import _load

HELPER = "_NPC_QuizAddItem"
FACTORY = "_ITEM_makeItemAndRegist"
INSERT = "_CHAR_addItemSpecificItemIndex"
CHECK = "__CHAR_CHECKITEMINDEX"
CLEANUP = "__ITEM_endExistItemsOne"
HANDLE = 2001
# Slot and guard outcomes are independent synthetic inputs; the slot number
# alone is not assumed to determine the original guard's result.
MODES = ("factory_minus1", "insert5", "insert20", "insert5_guard0")
CONTROLS = {"insert5": (5, 1), "insert20": (20, 0), "insert5_guard0": (5, 0)}
ITEMS = (2754, 2759)
SITE_ITEMS = [(800, 2754), (812, 2759), (820, 2754), (840, 2754)]
SOURCE = "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-25-QUIZ-ITEM-ROLE-R1.json"
SOURCE_BLOB = "781f9de204d11c2181e28b0c9dbd3a44ca2e837e"


class _Delivery(native._Parser):
    def __init__(self, raw, funcs):
        from unicorn import UC_HOOK_MEM_WRITE

        self.native_functions = (native.PURE | {HELPER}) & {f["symbol"] for f in funcs}
        require(HELPER in self.native_functions, "missing original reward helper")
        helper, = [f for f in funcs if f["symbol"] == HELPER]
        self.reward_hash = digest(helper["instructions"])
        Probe.__init__(self, raw, funcs)
        self.callsites = {}
        for address, target, purpose in static.CALLS:
            if purpose in ("attempt_make_reward_item", "attempt_add_reward_to_inventory",
                           "cleanup_after_bad_inventory_slot"):
                require(target in self.names, "missing reward service symbol")
                self.callsites[self.names[target]] = address+5
        require(set(self.callsites) == {FACTORY, INSERT, CLEANUP}, "different reward call inventory")
        code = helper["instructions"]
        guard_calls = [code[i+1][0] for i, (_, op) in enumerate(code[:-1])
                       if op.startswith("call") and op.endswith("<" + CHECK + ">")]
        require(len(guard_calls) == 1, "different slot guard call inventory")
        self.callsites[CHECK] = guard_calls[0]

        def write_guard(cpu, access, address, size, value, user):
            require(RAM <= address and address + size <= RAM + SIZE,
                    "reward helper write outside scratch")
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, write_guard)

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name:
            self.last = name if re.fullmatch(r"[A-Za-z0-9_@$?.]+", name) else "unknown"
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self, cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b = struct.unpack("<3I", cpu.mem_read(sp, 12))
        require(ret in self.allowed, "unqualified reward helper caller")
        if name == FACTORY:
            require(ret == self.callsites[name] and a == self.item and not self.events,
                    "unexpected factory request")
            result = -1 if self.mode == "factory_minus1" else HANDLE
            self.events.append(["factory_stub", a, result])
        elif name == INSERT:
            require(ret == self.callsites[name] and (a, b) == (PERSON, HANDLE)
                    and self.events == [["factory_stub", self.item, HANDLE]]
                    and self.mode in CONTROLS, "unexpected insertion request")
            result, _ = CONTROLS[self.mode]
            self.events.append(["insert_stub", result])
        elif name == CHECK:
            require(self.mode in CONTROLS, "unexpected slot guard mode")
            slot, result = CONTROLS[self.mode]
            c, d = struct.unpack("<2I", cpu.mem_read(sp+12, 8))
            require(ret == self.callsites[name] and (c, d) == (PERSON, slot)
                    and self.events == [["factory_stub", self.item, HANDLE], ["insert_stub", slot]],
                    "unexpected slot guard request")
            self.events.append(["slot_guard_stub", slot, result])
        elif name == CLEANUP:
            require(self.mode in CONTROLS, "unexpected cleanup mode")
            slot, guard = CONTROLS[self.mode]
            require(ret == self.callsites[name] and a == HANDLE and guard == 0
                    and self.events == [["factory_stub", self.item, HANDLE], ["insert_stub", slot],
                                        ["slot_guard_stub", slot, guard]],
                    "unexpected cleanup request")
            self.events.append(["before_cleanup", HANDLE])
            self.boundary = "before_cleanup"
            cpu.emu_stop()
            return
        else:
            # Do not emulate network, item data, logging, message, randomness,
            # inventory or any other unreviewed service.
            self.events.append(["before_external", self.last])
            self.boundary = "before_external"
            cpu.emu_stop()
            return
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def measure(self, item, mode):
        from unicorn import UcError
        require(item in ITEMS and mode in MODES, "unqualified reward control")
        self.reset(b"", {})
        self.events, self.item, self.mode, self.last = [], item, mode, HELPER
        operand = RAM + 1024
        self.write(operand, str(item).encode("ascii")+b"\0")
        try:
            self.invoke(HELPER, PERSON, operand)
            status = self.boundary
        except (ValueError, UnicodeError, UcError, native._Boundary):
            status = "unmeasured:" + self.last
        returned = self.cpu.reg_read(self.ax) if status == "return" else None
        return dict(item=item, mode=mode, status=status, events=self.events, returned=returned,
                    actual_factory=False, actual_insert=False, actual_cleanup=False,
                    original_inventory_modified=False)


def matches(row, item, mode):
    if not (row["item"] == item and row["mode"] == mode
            and all(row[k] is False for k in ("actual_factory", "actual_insert",
                                               "actual_cleanup", "original_inventory_modified"))):
        return False
    events = row["events"]
    returned = row.get("returned")
    if row["status"] == "return":
        if type(returned) is not int or not 0 <= returned <= 0xffffffff:
            return False
    elif returned is not None:
        return False
    if mode == "factory_minus1":
        return row["status"] == "return" and events == [["factory_stub", item, -1]]
    if mode not in CONTROLS:
        return False
    slot, guard = CONTROLS[mode]
    prefix = [["factory_stub", item, HANDLE], ["insert_stub", slot], ["slot_guard_stub", slot, guard]]
    if guard == 0:
        return row["status"] == "before_cleanup" and events == prefix + [["before_cleanup", HANDLE]]
    if row["status"] == "return":
        return events == prefix
    return (row["status"] == "before_external" and events[:len(prefix)] == prefix
            and len(events) == len(prefix)+1 and len(events[-1]) == 2
            and events[-1][0] == "before_external" and isinstance(events[-1][1], str)
            and events[-1][1] not in ("unknown", FACTORY, INSERT, CHECK, CLEANUP, "_rand")
            and re.fullmatch(r"[A-Za-z0-9_@$?.]+", events[-1][1]) is not None)


def verify(rows):
    expected = [(item, mode) for item in ITEMS for mode in MODES]
    return len(rows) == len(expected) and all(matches(r, i, m) for r, (i, m) in zip(rows, expected))


def private_check(root, result):
    require(result["carrier_sha256"] == EXE_EXPECTED_SHA and result["all_sites_verified"]
            and result["reward_followups_verified"], "unqualified reward caller observations")
    sites = [(r["floor"], r["events"][-1][1]) for r in result["all_sites"]
             if r["status"] == "before_reward" and r["events"][-2] == ["reward_candidates", [0], [1]]]
    require(sites == SITE_ITEMS, "different source reward sites")
    raw = checked(Path(root).resolve(), "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    pinned = _load(SOURCE, SOURCE_BLOB)["compiled_server"]
    require(static.compiled_quiz(raw) == pinned, "different original reward call witnesses")
    probe = _Delivery(raw, symbols(raw))
    require(probe.reward_hash == result["reward_helper_sha256"], "different caller/helper identity")
    rows = []
    for item in ITEMS:
        for mode in MODES:
            row = probe.measure(item, mode)
            require(row == probe.measure(item, mode), "nondeterministic synthetic reward outcome")
            rows.append(row)
    return dict(carrier_sha256=EXE_EXPECTED_SHA, helper_sha256=probe.reward_hash,
                sites=sites, rows=rows, verified=verify(rows),
                original_item_services_executed=False, actual_reward=False,
                save_modified=False, original_runtime_verified=False)
