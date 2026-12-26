"""Offline callback observations for the two 2422 counters.

Only replay the original selection and the immediate caller of the services.
Every tax, factory, insertion, retirement, notification and debit response
is synthetic. Missing fixture writes are adversarial unit-test controls,
not observed behavior of any real service. Never publish or apply a purchase.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_service as service
from tools.stoneage_quest_exchange_audit import NPC as CATALOGUE, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, INDEX, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize

# Requested, occupied, starting balance, count at comparison, tax argument.
# None in the last column means the callback is not reached.
PROFILES = (
    (1, 1, 200, 1, 80), (2, 1, 400, 2, 160),
    (1, 7, 1000000, 1, 80), (2, 7, 1000000, 2, 160),
    (2, 14, 200, 1, 80),
    (1, 1, 99, 1, None), (2, 1, 399, 2, None), (1, 15, 1000000, None, None),
)
FIRST = ("none", "create1", "insert1", "invalid1", "debit0", "no_slot1", "no_balance")
SECOND = ("create2", "insert2", "invalid2", "no_slot2")
OBS = "80eb9a34e0c8eb1a2ee98ee3cddb9e76409b787b9e66416d4c05ae3b5a37fbd9"


def _cases():
    for requested, occupied, balance, compared, tax in PROFILES:
        head = dict(quantity=requested, occupied=occupied, before=balance)
        if tax is None:
            yield dict(**head, tax_return=None, fault="none"), compared, tax
            continue
        for reply in (0, 1):
            for fault in FIRST + (SECOND if compared == 2 else ()):
                yield dict(**head, tax_return=reply, fault=fault), compared, tax


class _Settlement(service._Counter):
    native_functions = frozenset(("_NPC_Util_GetStrFromStrWithDelim", "_NPC_SetNewItem", "_NPC_AddItemBuy",
                                  "_getStringFromIndexWithDelim_body", "_strcpysafe"))

    def visit(self, cpu, pc, size, user):
        if pc in self.allowed:
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d = struct.unpack("<5I", cpu.mem_read(sp, 20))
        require(ret in self.allowed, "unexpected settlement caller")
        name = self.names.get(pc)
        value = 0
        if name == "_addNpcFamilyTax":
            require((a, b) == (NPC, PERSON) and self.tax in (0, 1) and not self.ops, "tax boundary")
            self.ops.append(["tax", c, self.tax])
            value = self.tax
        elif name == "___getreent":
            value = RAM
        elif name in ("_fprintf", "_fwrite"):
            pass  # suppress diagnostics, no original streams or buffers consumed
        elif name == "_ITEM_makeItemAndRegist":
            require(a == service.TICKET and self.n < self.quantity, "unexpected factory input")
            self.n += 1
            value = -1 if self.fault == f"create{self.n}" else 2000+self.n
            self.ops.append(["create", self.n, int(value != -1)])
        elif name == "_CHAR_addItemSpecificItemIndex":
            require(a == PERSON and b == 2000+self.n, "different item handle")
            candidate = self.base_slot+self.n-1
            require(5 <= candidate < 20 and candidate not in self.slots, "unexpected slot")
            value = {f"insert{self.n}": 20, f"invalid{self.n}": -1}.get(self.fault, candidate)
            self.ops.append(["insert", self.n, value])
            if 5 <= value < 20 and self.fault != f"no_slot{self.n}":
                self.slots[value] = b
        elif name == "_CHAR_sendItemDataOne":
            require(a == PERSON and 5 <= b < 20, "unexpected notification")
            self.ops.append(["notice", b])
        elif name == "__ITEM_endExistItemsOne":
            require(a == 2000+self.n and a not in self.slots.values(), "bad retirement")
            self.ops.append(["retire", self.n])
        elif name == "__CHAR_DelGold":
            require(c == PERSON and d == self.amount, "debit request")
            value = int(self.fault != "debit0")
            self.ops.append(["debit", d, value])
            if value and self.fault != "no_balance":
                self.after -= d
        else:
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def trial(self, script, case):
        count = case["occupied"]
        bag = (*service.PRESENT, 2427) if count == 7 else (2427,)*count
        self.reset(script, {i: (n, 0) for i, n in enumerate(bag, 5)})
        initial = self.slots.copy()
        self.base_slot = 5+count
        self.visited, self.keys, self.ops = [], [], []
        self.balance = self.after = case["before"]
        self.quantity = self.amount = None
        self.tax, self.fault, self.n = case["tax_return"], case["fault"], 0
        self.write(service.OUT, ("1|%d" % case["quantity"]).encode() + b"\0")
        self.invoke("_NPC_SetNewItem", NPC, PERSON, service.OUT)
        require(self.boundary == "return" and self.visited == list(range(5, 20))
                and self.keys == ([b"buy_rate", b"ItemList"] if count < 15 else [])
                and initial.items() <= self.slots.items(), "different selection or inventory damage")
        return dict(**case, compared=self.quantity, amount=self.amount, result=self.cpu.reg_read(self.ax),
                    slots=sorted(self.slots.keys() - initial.keys()), after=self.after, calls=self.ops)


def _reference(case, compared, tax):
    """Compact numeric expectations. Tax replies have no assigned success meaning."""
    price = None if compared is None else {1: 200, 2: 400}[compared]
    row = dict(**case, compared=compared, amount=price, result=0, slots=[], after=case["before"], calls=[])
    if tax is None:
        return row
    calls, fault = row["calls"], case["fault"]
    calls.append(["tax", tax, case["tax_return"]])
    for ordinal in range(1, compared+1):
        if fault == f"create{ordinal}":
            calls.append(["create", ordinal, 0])
            return row
        calls.append(["create", ordinal, 1])
        if fault in (f"insert{ordinal}", f"invalid{ordinal}"):
            calls.extend([["insert", ordinal, 20 if fault.startswith("insert") else -1], ["retire", ordinal]])
            return row
        slot = 4+case["occupied"]+ordinal
        calls.extend([["insert", ordinal, slot], ["notice", slot]])
        if fault != f"no_slot{ordinal}":
            row["slots"].append(slot)
    calls.append(["debit", price, int(fault != "debit0")])
    if fault not in ("debit0", "no_balance"):
        row["after"] -= price
    row["result"] = 1
    return row


def _measure(root):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    table = parse_items(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]))[0]
    rows, _, _, facts = service.crossing._sources()
    _, _, line, cells = table[service.TICKET]
    require(sha256(line).hexdigest() == facts["stock"]["row_sha256"] and int(cells[INDEX["cost"]]) == 200
            and not cells[INDEX["initfunc"]], "different ticket row")
    probe = _Settlement(raw, symbols(raw))
    files = {r[0]: r[1:3] for r in read(CATALOGUE)["source_files"]}
    shops = []
    for floor, key in service.crossing.SHOPS.items():
        (name, _, pin), = rows[key][15]
        path = "data/npc/" + name
        require(files[name][1] == pin, "different shop owner")
        argument = checked(root, path, tuple(files[name]))
        service.crossing._reject_offer(floor, argument)
        script = service.merge_file(root / path)
        require(len(script) < 4096 and b"\0" not in script, "argument extent")
        shops.append([probe.trial(script, case) for case, _, _ in _cases()])
    return shops


def _check(shops):
    expected = [_reference(*args) for args in _cases()]
    require(digest(shops) == digest([expected, expected]) == OBS, "changed settlement observations")
    rows = shops[0]
    # Compare the callback observations with the original request, including
    # the case in which capacity reduced two requested items to one.
    return dict(trials=rows, per_counter=len(rows),
                returned_one=sum(r["result"] for r in rows),
                returned_one_wrong_quantity=sum(r["result"] == 1 and len(r["slots"]) != r["quantity"]
                                                for r in rows),
                returned_one_unchanged_balance=sum(r["result"] == 1 and r["before"] == r["after"] for r in rows),
                returned_zero_partial=sum(r["result"] == 0 and bool(r["slots"]) for r in rows))


def report(root=None):
    prior = service.report()
    require(prior["buy_display"] == 200 and not any(prior["limits"].values()), "different service boundary")
    shops = _measure(Path(root).resolve()) if root is not None else [
        [_reference(*args) for args in _cases()] for _ in prior["counters"]]
    return dict(schema="stoneage.quest.request-ticket-settlement.r1", carrier_sha256=EXE_EXPECTED_SHA,
                inputs_sha256=prior["inputs_sha256"], service_sha256=prior["observations_sha256"],
                observations_sha256=OBS, item=service.TICKET, counters=prior["counters"], **_check(shops),
                limits=dict(tax_executed=False, tax_return_interpreted=False, original_factory=False,
                            original_insertion=False, original_debit=False, purchase=False, ticket_obtained=False,
                            notification_sent=False, real_money=False, crossing=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
