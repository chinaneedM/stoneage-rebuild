"""Joint PC item and balance checks on wholly independent draft copies.

The tax routine is never called. Its two numeric fixtures have no assigned
success meaning. No returned quest profile, shop session, live service, player
file or world transition is available. This is a diagnostic, not a purchase.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_inventory as items
from tools import stoneage_quest_request_ticket_settlement as shop
from tools import stoneage_quest_request_ticket_wallet as wallet
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import NPC, digest
from tools.stoneage_quest_request_relay import serialize

BUY = "_NPC_AddItemBuy"
COST = "_ITEM_getcostFromITEMtabl"
TICKET = shop.service.TICKET
ACTOR = items.ACTOR
CASES = [(i, tax, qty, size) for i in (3, 4) for tax in (0, 1)
         for qty, size in ((1, 24), (2, 24), (1, 8), (2, 9))]
OBS = "4852cb07a73e86f8b7800bef794482e7efe731c7e979fef57fe2ffb8da16e677"


class _Joint(items._Sender):
    native_functions = items._Sender.native_functions | {BUY, COST, wallet.DEBIT}

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if not getattr(self, "joint", False) or name not in ("_addNpcFamilyTax", "_fwrite", wallet.STATUS):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c = struct.unpack("<4I", cpu.mem_read(sp, 16))
        require(ret in self.allowed, "different callback site")
        value = 0
        if name == "_addNpcFamilyTax":
            require((a, b) == (NPC, ACTOR), "recipient")
            self.tax_inputs.append(c)
            value = self.response
        elif name == wallet.STATUS:
            require((a, b) == (ACTOR, 0x200000), "status target")
            self.status_calls += 1
        else:
            require((b, c) == (1, 16), "different diagnostic output")
            self.logs += 1
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def observe_order(self, case, draft):
        i, self.response, count, capacity = case
        self.start(draft, capacity)
        handle = self.invoke(items.factory.FACTORY, 2427)
        require(handle != items.EMPTY and self.invoke(items.ADD, ACTOR, handle) == 11,
                "seventh-slot fixture")
        self.tax_inputs, self.status_calls, self.logs = [], 0, 0
        self.joint = True
        self.results[wallet.DEBIT] = []
        self.results[items.ADD] = []
        self.results[items.factory.FACTORY] = []
        require(self.invoke(COST, TICKET) == 200, "table price")
        # Same scalar inputs as the seven-occupied selector observations.
        rate = struct.unpack("<2I", struct.pack("<d", 1.0))
        result = self.invoke(BUY, NPC, ACTOR, TICKET, count, *rate)
        self.roll = None
        require(not self.pending and self.logs == 1 and self.tax_inputs == [80*count],
                "unexpected callback balance")
        balance = self.invoke(wallet.birth.GET, ACTOR, 9)
        after = bytes(self.cpu.mem_read(items.starter.OBJ, len(draft)))
        require(after[:40] == draft[:40] and after[40:44] == items._words([balance])
                and after[44:0x4c0] == draft[44:0x4c0] and after[0x510:] == draft[0x510:],
                "unrelated character change")
        bag = []
        for j in range(20):
            h = self.invoke(items.GET, 0, 0, ACTOR, j)
            if h != items.EMPTY:
                require(0 < h < capacity, "invalid slot handle")
                bag.append([j, h, self.invoke(items.factory.READBACK, 0, 0, h, 0)])
        require([r[:2] for r in bag] == self.writes and [r[2] for r in bag[:7]] == list(items.IDS[:-1])
                and self.notices == [r[0] for r in bag[6:]], "unexpected original bag projection")
        return dict(case=list(case), result=result, created=self.results[items.factory.FACTORY],
                    inserted=self.results[items.ADD], added=bag[7:], debit=self.results[wallet.DEBIT],
                    status=self.status_calls, gold=balance, tax_input=self.tax_inputs[0])


def _measure(root):
    raw, functions, rows, drafts = items._sources(root)
    return [_Joint(raw, functions, rows).observe_order(case, drafts[case[0]]) for case in CASES]


def _expected():
    result = []
    for case in CASES:
        _, _, qty, capacity = case
        full = capacity == 24
        handles = list(range(9, 9+qty)) if full else ([1] if qty == 2 else [])
        slots = list(range(12, 12+len(handles)))
        result.append(dict(case=list(case), result=int(full), created=handles if full else handles+[-1],
                           inserted=slots, added=[[s, h, TICKET] for s, h in zip(slots, handles, strict=True)],
                           debit=[1] if full else [], status=int(full), gold=1000000-200*qty*int(full),
                           tax_input=80*qty))
    return result


def _check(rows, trials, balances, inventory):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "different joint evidence")
    for r in rows:
        i, reply, qty, capacity = r["case"]
        fault = {24: "none", 8: "create1", 9: "create2"}[capacity]
        matching = [t for t in trials if (t["quantity"], t["tax_return"], t["fault"],
                    t["occupied"], t["before"]) == (qty, reply, fault, 7, 1000000)]
        require(len(matching) == 1, "missing or ambiguous selector control")
        t = matching[0]
        require(t["compared"] == qty and t["amount"] == 200*qty and t["result"] == r["result"]
                and t["calls"][0] == ["tax", r["tax_input"], reply] and t["after"] == r["gold"]
                and t["slots"] == r["inserted"], "selector and joint call disagree")
        if capacity == 24:
            require([i, 1000000, t["amount"], 1, r["gold"]] in balances, "independent wallet mismatch")
            if qty == 1:
                require(any(o["birth"] == i and o["mode"] == "normal" and o["bag"][-1:] == r["added"]
                            and o["reads"][0][1][-1] == [12, TICKET] for o in inventory),
                        "independent ticket readback mismatch")
    return rows


def report(root=None):
    selection, balances, inventory = shop.report(), wallet.report(), items.report()
    rows = _measure(Path(root).resolve()) if root is not None else _expected()
    return dict(schema="stoneage.quest.request-ticket-joint.r1", observations_sha256=OBS,
                source_sha256=inventory["source_sha256"], inventory_sha256=items.OBS,
                selector_sha256=shop.OBS, debit_sha256=wallet.OBS,
                case_columns=["birth", "tax_return", "quantity", "array_length"],
                item_columns=["slot", "handle", "item"], initial_gold=1000000,
                rows=_check(rows, selection["trials"], balances["rows"], inventory["rows"]),
                limits=dict(tax_executed=False, tax_return_interpreted=False, live_services=False,
                            reward_earned=False, real_purchase=False, save=False, crossing=False,
                            item_callbacks=False, unique_code=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
