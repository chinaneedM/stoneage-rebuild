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
ITEM_READ = "__ITEM_getInt"
TALK = "_CHAR_talkToCli"
DIAGNOSTICS = ("___getreent", "_fprintf", "_fwrite")
GUARD_RECEIPT = "STONEAGE-QUEST-QUIZ-REWARD-DELIVERY-GUARD-20261230.json"
GUARD_RECEIPT_BLOB = "d88a203b6ead9e8ac9e7fafb70f51a2ac7206d61"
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
        self.direct = {}
        for i, (_, op) in enumerate(code[:-1]):
            target = re.search(r"<([^>]+)>$", op)
            if op.startswith("call") and target:
                self.direct.setdefault(target[1], set()).add(code[i+1][0])
        require(self.direct.get(ITEM_READ) and self.direct.get("___getreent") and self.direct.get(TALK),
                "different post-guard service inventory")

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
        elif name in DIAGNOSTICS:
            require(self.mode in CONTROLS and ret in self.direct.get(name, ()),
                    "unqualified diagnostic caller")
            slot, guard = CONTROLS[self.mode]
            prefix = [["factory_stub", self.item, HANDLE], ["insert_stub", slot],
                      ["slot_guard_stub", slot, guard]]
            previous = self.events[3:]
            require(guard == 0 and self.events[:3] == prefix and len(previous) < 6
                    and all(e[0] == "diagnostic_stub" for e in previous)
                    and (previous or name == "___getreent"),
                    "diagnostic outside rejected slot path")
            self.events.append(["diagnostic_stub", name])
            # Same inert reentrancy / logging services as the accepted
            # exchange probe. No original logging code or output runs.
            return Probe.visit(self, cpu, pc, size, user)
        elif name == ITEM_READ:
            require(self.mode in CONTROLS and ret in self.direct.get(name, ()),
                    "unqualified item field caller")
            slot, guard = CONTROLS[self.mode]
            c, d = struct.unpack("<2I", cpu.mem_read(sp+12, 8))
            require(guard == 1 and (c, d) == (HANDLE, 0)
                    and self.events == [["factory_stub", self.item, HANDLE], ["insert_stub", slot],
                                        ["slot_guard_stub", slot, guard]],
                    "unexpected item field request")
            self.item_read = [HANDLE, d]
            self.events.append(["before_external", name])
            self.boundary = "before_external"
            cpu.emu_stop()
            return
        elif name == CLEANUP:
            require(self.mode in CONTROLS, "unexpected cleanup mode")
            slot, guard = CONTROLS[self.mode]
            require(ret == self.callsites[name] and a == HANDLE and guard == 0
                    and self.events[:3] == [["factory_stub", self.item, HANDLE], ["insert_stub", slot],
                                            ["slot_guard_stub", slot, guard]]
                    and diagnostic_sequence(self.events[3:]),
                    "unexpected cleanup request")
            # Reuse the existing exchange probe's synthetic retirement
            # success value; the original cleanup service never runs.
            result = 1
            self.events.append(["cleanup_stub", HANDLE, result])
        elif name == TALK:
            require(self.mode in CONTROLS and ret in self.direct.get(name, ()) and a == PERSON,
                    "unexpected rejected-slot notice recipient")
            slot, guard = CONTROLS[self.mode]
            require(guard == 0 and self.events[:3] == [["factory_stub", self.item, HANDLE],
                                                      ["insert_stub", slot], ["slot_guard_stub", slot, guard]]
                    and self.events[-1:] == [["cleanup_stub", HANDLE, 1]]
                    and diagnostic_sequence(self.events[3:-1]),
                    "notice outside rejected-slot continuation")
            self.events.append(["talk_stub"])
            return Probe.visit(self, cpu, pc, size, user)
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
        self.item_read = None
        operand = RAM + 1024
        self.write(operand, str(item).encode("ascii")+b"\0")
        try:
            self.invoke(HELPER, PERSON, operand)
            status = self.boundary
        except (ValueError, UnicodeError, UcError, native._Boundary):
            status = "unmeasured:" + self.last
        returned = self.cpu.reg_read(self.ax) if status == "return" else None
        return dict(item=item, mode=mode, status=status, events=self.events, returned=returned,
                    item_read=self.item_read, actual_factory=False, actual_insert=False, actual_cleanup=False,
                    original_inventory_modified=False)


def diagnostic_sequence(events):
    return events == [["diagnostic_stub", "___getreent"], ["diagnostic_stub", "_fprintf"]]


def matches(row, item, mode):
    if not (row["item"] == item and row["mode"] == mode
            and all(row[k] is False for k in ("actual_factory", "actual_insert",
                                               "actual_cleanup", "original_inventory_modified"))):
        return False
    events = row["events"]
    returned, item_read = row.get("returned"), row.get("item_read")
    if mode == "factory_minus1":
        return (row["status"] == "return" and type(returned) is int and returned == 0
                and item_read is None and events == [["factory_stub", item, -1]])
    if mode not in CONTROLS:
        return False
    slot, guard = CONTROLS[mode]
    prefix = [["factory_stub", item, HANDLE], ["insert_stub", slot], ["slot_guard_stub", slot, guard]]
    if guard == 0:
        return (row["status"] == "return" and type(returned) is int and returned == 0
                and item_read is None and events[:3] == prefix
                and events[-2:] == [["cleanup_stub", HANDLE, 1], ["talk_stub"]]
                and diagnostic_sequence(events[3:-2]))
    return (row["status"] == "before_external" and returned is None
            and events == prefix + [["before_external", ITEM_READ]]
            and item_read == [HANDLE, 0] and type(item_read[1]) is int)


def verify(rows):
    expected = [(item, mode) for item in ITEMS for mode in MODES]
    return len(rows) == len(expected) and all(matches(r, i, m) for r, (i, m) in zip(rows, expected))


def matches_guard_receipt(rows):
    # Preserve the actual failed run, rather than turning it into a pass or
    # replacing the first-boundary evidence with later stub continuations.
    receipt = _load(GUARD_RECEIPT, GUARD_RECEIPT_BLOB)
    observed = receipt["observation"]
    if (receipt["workflow_conclusion"] != "failure" or observed["verified"] is not False
            or observed["carrier_sha256"] != EXE_EXPECTED_SHA
            or observed["sites"] != [list(site) for site in SITE_ITEMS]
            or not verify(rows)):
        return False
    later = receipt["post_cleanup_diagnostic"]
    later_observed = later["observation"]
    if (later["workflow_conclusion"] != "failure" or later_observed["verified"] is not False
            or later_observed["carrier_sha256"] != EXE_EXPECTED_SHA
            or later_observed["sites"] != [list(site) for site in SITE_ITEMS]):
        return False
    projected, post_cleanup = [], []
    for row in rows:
        old = {k: v for k, v in row.items() if k != "item_read"}
        after_cleanup = dict(row)
        if row["mode"] in CONTROLS and CONTROLS[row["mode"]][1] == 0:
            old.update(status="before_external", returned=None,
                       events=row["events"][:3] + [["before_external", "___getreent"]])
            after_cleanup.update(status="before_external", returned=None,
                                 events=row["events"][:-1] + [["before_external", TALK]])
        projected.append(old)
        post_cleanup.append(after_cleanup)
    accepted = receipt["accepted_delivery"]
    accepted_observed = accepted["observation"]
    return (projected == observed["rows"] and post_cleanup == later_observed["rows"]
            and accepted["workflow_conclusion"] == "success" and accepted_observed["verified"] is True
            and accepted_observed["carrier_sha256"] == EXE_EXPECTED_SHA
            and accepted_observed["sites"] == [list(site) for site in SITE_ITEMS]
            and rows == accepted_observed["rows"])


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
                sites=sites, rows=rows, verified=verify(rows) and matches_guard_receipt(rows),
                original_item_services_executed=False, actual_reward=False,
                save_modified=False, original_runtime_verified=False)
