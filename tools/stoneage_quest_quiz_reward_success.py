"""Continue the original reward helper only after its measured allowed-slot read.

All item, actor, logging and notification services are synthetic. The
previous eight observations remain unchanged. This is not item delivery.
"""
import struct
from pathlib import Path

from tools import stoneage_quest_quiz_reward_delivery as d
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, PERSON, RAM, STACK, Probe, symbols

TEXT = RAM + 128
SLOT = 5
ACTOR_FIELDS = {4: 809, 5: 18, 6: 20, 8: 1}
LOG = "_LogItem"
NOTICE = "_CHAR_sendItemDataOne"


def prefix(item):
    return [["factory_stub", item, d.HANDLE], ["insert_stub", SLOT],
            ["slot_guard_stub", SLOT, 1]]


class _Success(d._Delivery):
    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name in native.STUBS:
            return super().visit(cpu, pc, size, user)
        if name != d.ITEM_READ and self.item_read is None:
            return super().visit(cpu, pc, size, user)
        self.last = name or "unknown"
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, f, e, g = struct.unpack("<7I", cpu.mem_read(sp, 28))
        require(ret in self.direct.get(name, ()), "unexpected success service caller")
        require(self.mode == "insert5" and self.events[:3] == prefix(self.item)
                and len(self.events) < 40, "unexpected allowed-slot continuation")
        value = 0
        if name == d.ITEM_READ:
            require(c == d.HANDLE and f in (0, 8), "unexpected success item field")
            if self.item_read is None:
                require(f == 0 and self.events == prefix(self.item), "different first field")
                self.item_read = [d.HANDLE, 0]
            value = self.item if f == 0 else 0
            self.events.append(["item_int_stub", f, value])
        elif name in ("_CHAR_getInt", "__CHAR_getInt"):
            actor, field = (c, f) if name.startswith("__") else (a, b)
            require(actor == PERSON and field in ACTOR_FIELDS, "unexpected success actor field")
            value = ACTOR_FIELDS[field]
            self.events.append(["actor_int_stub", field, value])
        elif name in ("_CHAR_getChar", "__CHAR_getChar", "_ITEM_getChar", "__ITEM_getChar"):
            index, field = (c, f) if name.startswith("__") else (a, b)
            role = "item" if "ITEM" in name else "character"
            require(index == (d.HANDLE if role == "item" else PERSON) and 0 <= field < 1024,
                    "unexpected success text field")
            self.write(TEXT, b"isolated\0")
            value = TEXT
            self.events.append(["text_stub", role, field])
        elif name == LOG:
            require(["log_stub"] not in self.events, "repeated success log")
            self.events.append(["log_stub"])
        elif name == NOTICE:
            require((a, b) == (PERSON, SLOT) and ["notice_stub", SLOT] not in self.events,
                    "unexpected success inventory notification")
            self.events.append(["notice_stub", SLOT])
        elif name == d.TALK:
            require(a == PERSON and ["talk_stub"] not in self.events, "unexpected success message")
            self.events.append(["talk_stub"])
        elif name == "_sprintf":
            require(RAM <= a < STACK and a != TEXT, "format destination outside scratch")
            self.events.append(["format_stub"])
            return Probe.visit(self, cpu, pc, size, user)
        else:
            self.events.append(["before_external", self.last])
            self.boundary = "before_external"
            cpu.emu_stop()
            return
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)


def accepted_prefix(row, baseline):
    return (baseline["item"] == row["item"] and baseline["mode"] == row["mode"] == "insert5"
            and d.matches(baseline, row["item"], "insert5")
            and row["item_read"] == baseline["item_read"] == [d.HANDLE, 0]
            and baseline["events"] == prefix(row["item"]) + [["before_external", d.ITEM_READ]]
            and row["events"][:4] == prefix(row["item"]) + [["item_int_stub", 0, row["item"]]]
            and all(row[k] is False for k in ("actual_factory", "actual_insert", "actual_cleanup",
                                               "original_inventory_modified")))


def valid_event(e, item):
    if e == ["log_stub"] or e == ["notice_stub", SLOT] or e == ["talk_stub"] or e == ["format_stub"]:
        return True
    if len(e) == 3:
        if e[0] == "item_int_stub":
            return (e[1], e[2]) in ((0, item), (8, 0))
        if e[0] == "actor_int_stub":
            return e[1] in ACTOR_FIELDS and ACTOR_FIELDS[e[1]] == e[2]
        if e[0] == "text_stub":
            return e[1] in ("item", "character") and type(e[2]) is int and 0 <= e[2] < 1024
    return False


def verify(rows, baselines):
    if len(rows) != 2 or [r["item"] for r in rows] != list(d.ITEMS):
        return False
    for row in rows:
        prior = [r for r in baselines if r["item"] == row["item"] and r["mode"] == "insert5"]
        if len(prior) != 1 or not accepted_prefix(row, prior[0]):
            return False
        if not (row["status"] == "return" and type(row["returned"]) is int and row["returned"] == 1
                and len(row["events"]) < 40 and all(valid_event(e, row["item"]) for e in row["events"][4:])
                and row["events"].count(["notice_stub", SLOT]) == 1
                and row["events"].count(["log_stub"]) <= 1 and row["events"].count(["talk_stub"]) <= 1):
            return False
    return True


def private_check(root, delivery):
    require(delivery["verified"] and d.verify(delivery["rows"]) and d.matches_guard_receipt(delivery["rows"])
            and delivery["carrier_sha256"] == EXE_EXPECTED_SHA
            and not any(delivery[k] for k in ("actual_reward", "original_item_services_executed", "save_modified")),
            "unqualified reward predecessor")
    raw = checked(Path(root).resolve(), "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Success(raw, symbols(raw))
    require(probe.reward_hash == delivery["helper_sha256"], "different original reward helper")
    rows = []
    for item in d.ITEMS:
        row = probe.measure(item, "insert5")
        require(row == probe.measure(item, "insert5"), "nondeterministic success continuation")
        rows.append(row)
    return dict(carrier_sha256=EXE_EXPECTED_SHA, helper_sha256=probe.reward_hash,
                rows=rows, verified=verify(rows, delivery["rows"]), actual_reward=False,
                original_item_services_executed=False, actual_notification=False, save_modified=False)
