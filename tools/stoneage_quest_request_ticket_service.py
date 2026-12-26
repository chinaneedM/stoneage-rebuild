"""Offline diagnostics at the two 2422 counters and the two 10202 gates.

The parameter bytes are never repaired. Reuse the file merger and read the
actual parameter keys with the pinned PC routines. The item metadata, integer
balance, slots and UI state are fixtures. Stop before tax or window delivery.
A fresh, isolated reply check stops before the proposed change of position.
Neither the shop adapter nor the saved character is modified.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_two_crossing as crossing
from tools.stoneage_quest_exchange_audit import NPC as CATALOGUE, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, INDEX, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, RAM, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_inputs import PRESENT
from tools.stoneage_transport_usage_probe import merge_file

ARG, OUT = RAM + 4096, RAM + 8192
TICKET = crossing.TICKET
# ID -> graphic, cost, type, level. 2423 shares the graphic and type.
TABLE = {2422: (24222, 200, 16, 0), 2423: (24222, 10, 16, 0), 2427: (22002, 0, 15, 10)}
# Stock position, count requested, occupied slots, balance, count at balance
# comparison, amount compared, reached the tax call (never entered).
CASES = (
    (1, 1, 1, 99, 1, 200, False),
    (1, 1, 1, 199, 1, 200, False),
    (1, 1, 1, 200, 1, 200, True),
    (1, 1, 7, 1000000, 1, 200, True),
    (1, 1, 15, 1000000, None, None, False),
    (0, 1, 1, 200, None, None, False),
    (2, 1, 1, 200, None, None, False),
    (1, 0, 1, 200, None, None, False),
    (1, 2, 14, 200, 1, 200, True),
    (1, 2, 13, 399, 2, 400, False),
    (1, 2, 13, 400, 2, 400, True),
)
# Sell list outputs are separate from the single-slot return.
SELL = ((2422, 0, 100, 100), (2423, 1, 5, -1), (2427, 1, 0, -1))
OBS = "50e19f62b776355f8c25885140a5af27a0470587764fb54b97026c436875560c"
INPUT = "6fa23086c86453c8eea6aed2c56f78e1d4de7b441142ef6140749324c49b4a60"


def _gates():
    six = {5+i: n for i, n in enumerate((*PRESENT, 2427))}
    return [("empty", {}), ("reward", {5: 2427}), ("same_graphic", {5: 2423}),
            ("six_reward", six), ("six_reward_ticket", {**six, 12: TICKET}),
            *((f"slot_{i}", {i: TICKET}) for i in range(20))]


class _Counter(Probe):
    native_functions = frozenset({"_NPC_" + n for n in (
        "Util_GetStrFromStrWithDelim", "GetItemList", "ItemStrStr", "GetLimtItemList",
        "GetSellItemList", "SellItemstrsStr", "SetNewItem", "AddItemBuy",
        "WarpMan_selectWindow", "ActionPassCheck", "ActionBigSmallCheck", "ActionFreeIfCheck",
    )} | {"_getStringFromIndexWithDelim_body", "_strcpysafe"})

    @staticmethod
    def _rate(cpu, value):
        # Only three exact binary fractions occur here. Supply the C atof
        # result on the empty x87 stack. Preserve the carrier's own arithmetic.
        from unicorn.x86_const import UC_X86_REG_FP0, UC_X86_REG_FPSW, UC_X86_REG_FPTAG
        rates = {b"1.0": (1 << 63, 16383), b"0.5": (1 << 63, 16382), b"1.5": (3 << 62, 16383)}
        require(value in rates and (cpu.reg_read(UC_X86_REG_FPSW) >> 11) & 7 == 0, "rate input")
        cpu.reg_write(UC_X86_REG_FP0 + 7, rates[value])
        cpu.reg_write(UC_X86_REG_FPSW, 7 << 11)
        cpu.reg_write(UC_X86_REG_FPTAG, 0x3fff)

    def visit(self, cpu, pc, size, user):
        from unicorn.x86_const import UC_X86_REG_EDI
        name = self.names.get(pc)
        if pc in self.allowed and name is None:
            return
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        if pc in self.allowed:
            if name == "_NPC_ItemStrStr":
                require(a == TICKET and struct.unpack("<d", cpu.mem_read(sp+8, 8)) == (1.0,), "buy list rate")
            elif name == "_NPC_SellItemstrsStr":
                require(a in self.items and struct.unpack("<d", cpu.mem_read(sp+12, 8)) == (0.5,), "sell list rate")
            elif name == "_NPC_Util_GetStrFromStrWithDelim":
                require(self.string(a) == self.script, "wrong argument")
                self.keys.append(self.string(b))
            elif name == "_NPC_ActionPassCheck":
                require((a, b) == (NPC, PERSON) and self.string(c) == b"ITEM=2422", "wrong gate")
            elif name == "_NPC_AddItemBuy":
                require((a, b, c) == (NPC, PERSON, TICKET) and self.quantity is None
                        and struct.unpack("<d", cpu.mem_read(sp+20, 8)) == (1.0,), "different selection")
                self.quantity = d
            return super().visit(cpu, pc, size, user)

        require(ret in self.allowed, "unexpected caller")
        value = 0
        if name == "_atof":
            self._rate(cpu, self.string(a))
        elif name == "__ITEM_getNameFromNumber":
            require(c == TICKET, "different listed number")
            value = RAM + 64
        elif name in ("_ITEM_getcostFromITEMtabl", "_ITEM_getlevelFromITEMtabl",
                      "_ITEM_getgraNoFromITEMtabl", "_ITEM_getItemInfoFromNumber"):
            require(a == TICKET, "unexpected lookup")
            image, cost, _, level = TABLE[a]
            value = {"_ITEM_getcostFromITEMtabl": cost, "_ITEM_getlevelFromITEMtabl": level,
                     "_ITEM_getgraNoFromITEMtabl": image, "_ITEM_getItemInfoFromNumber": RAM+64}[name]
        elif name == "__ITEM_getInt" and d in (1, 2, 3):
            value = TABLE[self.items[c][0]][d-1]
        elif name == "_makeEscapeString":
            require(not self.string(a), "nonempty description fixture")
            self.write(b, b"\0")
            value = b
        elif name == "_sprintf":
            self.listing.append([d, e, f])
            self.write(a, b"\0")
        elif name == "_strncat":
            require(not self.string(b), "unexpected display material")
            value = a
        elif name == "_CHAR_getInt":
            require((a, b) == (PERSON, 9) and self.balance is not None and self.amount is None, "balance read")
            self.amount = cpu.reg_read(UC_X86_REG_EDI)
            value = self.balance
        elif name == "_addNpcFamilyTax":
            require((a, b) == (NPC, PERSON) and self.amount is not None, "unexpected tax boundary")
            self.boundary = "before_tax"
            cpu.emu_stop()
            return
        elif name == "_getfdFromCharaIndex":
            require(a == PERSON, "wrong actor")
            value = 31  # inert UI handle
        elif name in ("_CONNECT_set_pass", "_CONNECT_set_first_warp"):
            require(a == 31 and b in (0, 1), "unexpected UI flag")
            self.flags.append(b)
        elif name == "_lssproto_WN_send":
            require((a, b, d) == (31, 0, 271), "different window")
            self.buttons = c
            self.boundary = "before_window"
            cpu.emu_stop()
            return
        else:
            require(name in {"___chkstk", "_memset", "_strlen", "_strstr", "_strcpy", "_strchr",
                             "_atoi", "_strcmp", "_NPC_Util_GetArgStr", "__CHAR_getWorkInt",
                             "__CHAR_setWorkInt", "__CHAR_getItemIndex", "__ITEM_CHECKINDEX",
                             "__ITEM_getInt", "_ITEM_getChar"}, "unexpected service call")
            if name == "__CHAR_getItemIndex":
                self.visited.append(d)
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def observe(self, script, inventory, mode, balance=None, selection=None):
        from unicorn.x86_const import UC_X86_REG_EDX
        self.reset(script, {i: (n, 0) for i, n in inventory.items()})
        self.keys, self.listing, self.visited, self.flags = [], [], [], []
        self.balance, self.quantity, self.amount = balance, None, None
        self.write(ARG, script + b"\0")
        require(mode in ("gate", "select", "buy_list", "sell_list", "sell_slot"), "unexpected mode")
        if mode == "gate":
            # Original selector takes its two indices in registers.
            self.cpu.context_restore(self.saved)
            self.cpu.reg_write(self.ax, NPC)
            self.cpu.reg_write(UC_X86_REG_EDX, PERSON)
            previous = self.saved
            self.saved = self.cpu.context_save()
            try:
                self.invoke("_NPC_WarpMan_selectWindow")
            finally:
                self.saved = previous
            require(self.boundary == "before_window" and self.calls["_NPC_ActionPassCheck"] == 1,
                    "no gate decision")
            passed = self.work[PERSON, 96]
            require(self.flags == [passed]*2 and self.keys == ([b"FREE", b"FreeMsg"] if passed else
                    [b"FREE", b"PayMsg", b"MONEY"]), "different gate path")
            return [passed, self.buttons, self.visited]
        if mode == "select":
            self.write(OUT, ("%d|%d" % selection).encode() + b"\0")
            self.invoke("_NPC_SetNewItem", NPC, PERSON, OUT)
            require(self.boundary == "before_tax" or
                    self.boundary == "return" and self.cpu.reg_read(self.ax) == 0, "selection stop")
            require(self.visited == (list(range(5, 20)) if all(selection) else []), "slot coverage")
            require(self.keys == ([b"buy_rate", b"ItemList"] if all(selection) and len(inventory) < 15 else []),
                    "different selection inputs")
            return [self.quantity, self.amount, self.boundary == "before_tax"]
        if mode == "buy_list":
            self.invoke("_NPC_GetItemList", ARG, OUT)
            require(self.keys == [b"buy_rate", b"ItemList"], "different stock inputs")
        else:
            self.invoke("_NPC_GetLimtItemList", PERSON, ARG, OUT, 5 if mode == "sell_slot" else 0xffffffff)
            require(self.keys == [b"LimitItemType", b"LimitItemNo", b"special_item", b"special_rate",
                                  b"sell_rate"], "different sell inputs")
        require(self.boundary == "return", "incomplete list")
        if mode == "sell_slot":
            return struct.unpack("<i", struct.pack("<I", self.cpu.reg_read(self.ax)))[0]
        row, = self.listing
        return row


# Replay only choices offered by the observed window. Carry its work fields
# into a fresh CPU context, with the same inventory and no other transition.
# Inventory fixture, reply, distance, random control, slots re-read.
REPLIES = (
    ("reward", 1, 1, 0, 0),
    ("slot_5", 8, 1, 0, 0),
    ("slot_5", 4, 3, 0, 0),
    ("slot_5", 4, 1, 0, 1),
    ("slot_19", 4, 2, 32767, 15),
    ("six_reward_ticket", 4, 1, 0, 8),
)


class _Reply(_Counter):
    native_functions = _Counter.native_functions | {
        "_NPC_WarpManWindowTalked", "_Action_RunDoEventAction", "_ActionNpc_WarpPoint",
        "_NPC_WarpMsg", "_GetRand_WarpPoint", "_check_TimeTicketMap",
    }

    def visit(self, cpu, pc, size, user):
        if pc in self.allowed:
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        require(ret in self.allowed, "unexpected callback caller")
        value = 0
        if name == "_NPC_Util_CharDistance":
            require((a, b) == (PERSON, NPC), "distance actors")
            value = self.distance
        elif name in ("__CHAR_complianceParameter", "_CHAR_send_P_StatusString"):
            require(a == PERSON, "status fixture")
        elif name == "_CONNECT_getCharaindex":
            require(a == 31, "UI actor")
            value = PERSON
        elif name == "_rand":
            require(self.calls["_GetRand_WarpPoint"] == 1, "unexpected random request")
            value = self.draw
        elif name == "_MAP_IsValidCoordinate":
            require([a, b, c] == self.expected, "different proposed coordinate")
            self.coordinate = [a, b, c]
            value = 1
        elif name == "__CHAR_warpToSpecificPoint":
            require(c == PERSON and [d, e, f] == self.coordinate, "different movement request")
            self.boundary = "before_move"
            cpu.emu_stop()
            return
        else:
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def reply(self, script, target, case):
        label, button, self.distance, self.draw, _ = case
        bag = dict(_gates())[label]
        _, buttons, _ = self.observe(script, bag, "gate")
        require(button & buttons == button and button in (1, 4, 8), "choice not offered")
        work = self.work.copy()
        self.reset(script, {i: (n, 0) for i, n in bag.items()})
        self.work = work
        self.keys, self.visited = [], []
        self.coordinate, self.expected = None, target
        self.invoke("_NPC_WarpManWindowTalked", NPC, PERSON, 271, button, 0)
        if self.boundary == "before_move":
            require(self.calls["_NPC_ActionPassCheck"] == self.calls["_check_TimeTicketMap"] == 1
                    and self.keys[0] == b"FREE" and self.keys[-1] == b"WARP"
                    and b"DelItem" in self.keys and b"DelGold" in self.keys
                    and self.visited == list(range(5, 5+len(self.visited))), "different reply path")
        else:
            require(self.boundary == "return" and self.coordinate is None and not self.visited,
                    "unexpected reply stop")
        require(not self.removed and not self.ended and not self.added and self.amount is None,
                "reply inventory or balance")
        return [label, button, self.distance, self.draw, len(self.visited), self.coordinate]


def _shop(probe, script):
    listing = probe.observe(script, {}, "buy_list")
    sales = []
    for item in TABLE:
        bag = {5: item}
        flag, price, graphic = probe.observe(script, bag, "sell_list")
        require(graphic == TABLE[item][0], "different sell item")
        sales.append([item, flag, price, probe.observe(script, bag, "sell_slot")])
    checks = []
    for index, count, occupied, balance, *_ in CASES:
        ids = (*PRESENT, 2427) if occupied == 7 else (2427,)*occupied
        result = probe.observe(script, dict(enumerate(ids, 5)), "select", balance, (index, count))
        checks.append([index, count, occupied, balance, *result])
    require(listing[0] == TABLE[TICKET][3] and listing[2] == TABLE[TICKET][0], "different listing")
    return dict(buy_display=listing[1], sales=sales, checks=checks)


def _measure(root, bindings, pin, targets):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    table = parse_items(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]))[0]
    for item, values in TABLE.items():
        _, _, line, cells = table[item]
        require((item != TICKET or sha256(line).hexdigest() == pin)
                and tuple(int(cells[INDEX[k]]) for k in ("imagenumber", "cost", "type", "level")) == values
                and cells[INDEX["name"]] and not cells[INDEX["initfunc"]], "item metadata")
    probe = _Reply(raw, symbols(raw))
    shops, gates, replies = [], [], []
    for name, size, checksum in bindings:
        path = "data/npc/" + name
        data = checked(root, path, (size, checksum))
        script = merge_file(root / path)
        require(len(script) < 4096 and b"\0" not in script, "argument length")
        if len(shops) < 2:
            crossing._reject_offer(tuple(crossing.SHOPS)[len(shops)], data)
            shops.append(_shop(probe, script))
        else:
            gates.append([[label, *probe.observe(script, bag, "gate")] for label, bag in _gates()])
            target = targets[len(replies)]
            replies.append([probe.reply(script, target, case) for case in REPLIES])
    return shops, gates, replies


def _reference():
    shop = dict(buy_display=200, sales=list(map(list, SELL)), checks=list(map(list, CASES)))
    gates = []
    for label, bag in _gates():
        slot = next((i for i in range(5, 20) if bag.get(i) == TICKET), None)
        gates.append([label, int(slot is not None), 12 if slot else 1, list(range(5, (slot or 19)+1))])
    replies = [[[*case, target if case[-1] else None] for case in REPLIES]
               for target in ([10202, 21, 33], [10202, 21, 27])]
    return [shop, shop], [gates, gates], replies


def report(root=None):
    rows, _, _, facts = crossing._sources()
    files = {r[0]: r[1:3] for r in read(CATALOGUE)["source_files"]}
    keys = [*crossing.SHOPS.values(), *(("genout/10200npc.create", i) for i in range(2))]
    bindings = []
    for key in keys:
        (path, _, pin), = rows[key][15]
        require(files[path][1] == pin, "wrong argument owner")
        bindings.append([path, *files[path]])
    require(digest([bindings, facts["stock"], facts["gates"], TABLE, PRESENT, EXE_EXPECTED_SHA]) == INPUT,
            "changed service evidence")
    reference = _reference()
    targets = [s["target"] for s in facts["gates"]]
    actual = reference if root is None else _measure(
        Path(root).resolve(), bindings, facts["stock"]["row_sha256"], targets)
    require(digest(actual) == digest(reference) == OBS, "different service traces")
    shops, gates, replies = actual
    return dict(schema="stoneage.quest.request-ticket-service.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, item=TICKET,
                counters=facts["stock"]["shops"], ordinary_buy=crossing.OFFERS, **shops[0],
                buy_list_rate=1.0, sell_list_rate=0.5, same_graphic_and_type_control=2423,
                sale_columns=["item", "list_flag", "display", "slot_return"],
                check_columns=["index", "count", "occupied", "gold", "compared_count", "amount", "before_tax"],
                gate_sources=[s["source"] for s in facts["gates"]], window=271, per_gate=len(gates[0]),
                free_slots=[int(k[5:]) for k, passed, *_ in gates[0] if passed and k.startswith("slot_")],
                free_buttons=12, other_buttons=1, replies=replies,
                reply_columns=["fixture", "button", "distance", "draw", "slot_reads", "requested_target"],
                controls=[[k, passed, buttons] for k, passed, buttons, _ in gates[0] if not k.startswith("slot_")],
                limits=dict(adapter_quote=False, tax_called=False, settlement=False, ticket_obtained=False,
                            window_sent=False, live_gate_reply=False, ticket_consumption_verified=False,
                            debit_requested=False, inventory_mutation=False,
                            crossed=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
