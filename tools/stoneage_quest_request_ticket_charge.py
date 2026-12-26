"""Follow two original numeric 2422 selectors into the local point lookup.

Use only read-only scalar fixtures and the existing table projection. Stop at
the call instruction, before the first connection lookup or item factory.
No actor is constructed, no return is synthesized for either dependency and
no stopped order is resumed. Later call order is static evidence only.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_points as points
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import EXPECTED, INDEX, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, Probe, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize

counter, TAX, PART, RECORD = points.counter, points.TAX, points.PART, points.RECORD
shop, service = counter.joint.shop, counter.service
SELECT, BUY = counter.SELECT, counter.joint.BUY
FACTORY, INSERT = counter.stock.factory.FACTORY, counter.stock.ADD
DEBIT = counter.joint.wallet.DEBIT
SIGNATURES = {
    SELECT: "9d998c0eb90cd575414acc0d25e20d67743541bb959043145ec191f55702acaf",
    BUY: "a7ea49e635dc400aaecf6734f2c1e0ac30cb8e57652c8da726dab0be5f3993db",
    TAX: points.STATIC[TAX],
}
TABLES = ("projected", "empty")
INPUT = "1a223dfec803ec5892ac98bc89c2714b6af07f683b1114efd90af9003f70de19"
OBS = "6125d1a1abe828ddc0aa3aeef50d3971e329372bdd630787c228340999b6bc55"


def _flow(functions):
    routines = {f["symbol"]: f["instructions"] for f in functions if f["symbol"] in SIGNATURES}
    require({name: digest(body) for name, body in routines.items()} == SIGNATURES, "changed order routines")
    for name, site, target in (
            (SELECT, 228, BUY), (BUY, 27, "_CHAR_getInt"), (BUY, 53, TAX),
            (TAX, 175, "_CONNECT_getFdid"), (BUY, 72, FACTORY), (BUY, 79, INSERT),
            (BUY, 86, "_CHAR_sendItemDataOne"), (BUY, 95, DEBIT), (BUY, 126, "__ITEM_endExistItemsOne")):
        ins = routines[name][site][1]
        require(ins.startswith("call") and ins.endswith("<"+target+">"), "changed order dependency")
    # Both local return branches join before the loop. The loop counts
    # insertions, returns early on failures, and requests one debit at exit.
    body = routines[BUY]
    for at, op, dest in ((30, "jge", 38), (55, "jne", 105), (113, "jmp", 64), (67, "jge", 89),
                         (75, "je", 127), (81, "ja", 114), (88, "jl", 70), (128, "jmp", 31)):
        require(body[at][1].split()[:2] == [op, format(body[dest][0], "x")], "changed order branch")
    require(body[54][1].split() == ["test", "eax,eax"] and body[64][1].split() == ["xor", "esi,esi"]
            and body[66][1] == body[87][1] and body[66][1].endswith("[ebp+0x14]")
            and body[73][1].endswith("eax,0xffffffff") and body[80][1].endswith("eax,0x13")
            and body[83][1].split() == ["inc", "esi"] and body[89][1].endswith("[esp+0xc],edi")
            and all(body[i][1].startswith("ret") for i in (37, 103)), "changed count or debit")
    return routines[TAX][175][0], body[72][0]


class _Order(service._Counter):
    native_functions = counter._Selection.native_functions | {BUY, TAX}
    primitives = frozenset(("___chkstk", "_memset", "_strlen", "_strstr", "_strcpy", "_strchr",
                            "_atoi", "_strcmp", "_NPC_Util_GetArgStr", points.WORK,
                            "__CHAR_getItemIndex", "__ITEM_CHECKINDEX", "_atof", counter.joint.COST,
                            "_CHAR_getInt", "_sprintf", "___getreent", "_fwrite"))

    def __init__(self, raw, functions):
        from unicorn import UC_HOOK_CODE
        super().__init__(raw, functions)
        self.lookup, self.factory = _flow(functions)
        for address in (self.lookup, self.factory):
            self.cpu.hook_add(UC_HOOK_CODE, self.stop, begin=address, end=address)

    def stop(self, cpu, pc, size, user):
        if pc == self.lookup:
            require(self.follow is not None and self.local_return is None, "outside tax routine")
            self.boundary = "before_connection_lookup"
        else:
            require(pc == self.factory and self.follow is None and self.local_return == 0
                    and struct.unpack("<I", cpu.mem_read(cpu.reg_read(self.sp), 4)) == (service.TICKET,),
                    "unconfirmed first factory request")
            self.boundary = "before_factory"
        cpu.emu_stop()

    def visit(self, cpu, pc, size, user):
        if pc == self.follow:
            self.local_return, self.follow = cpu.reg_read(self.ax), None
        name = self.names.get(pc)
        if pc in self.allowed and not name:
            return
        require(pc in self.allowed or name in self.primitives, "unreviewed order dependency")
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        if name == TAX:
            require((a, b) == (NPC, PERSON) and self.amount == 200*self.quantity
                    and c == 80*self.quantity and self.tax is None and ret in self.allowed, "tax argument")
            self.follow, self.tax = ret, c
        elif name == PART and self.follow is not None:
            index, offset = divmod(a-RECORD, 1024)
            require(0 <= index < 4 and offset == 0 and self.string(b) == b"|" and e == 256, "table field")
            self.reads_local.append([index+1, c])
        elif name == points.WORK:
            require(self.follow and (c, d) == (PERSON, 80), "unexpected work field")
            self.fields.append(d)
        elif name in ("_CHAR_getInt", "_sprintf") and self.follow is not None:
            if name == "_CHAR_getInt":
                require((a, b) == (NPC, 4), "unexpected NPC field")
                self.fields.append(b)
                result = self.floor
            else:
                require(self.string(b) == b"%d" and c == self.tax and sp < a <= STACK-4, "amount format")
                data = str(c).encode()
                self.write(a, data+b"\0")
                result = len(data)
            require(ret in self.allowed, "unexpected field caller")
            cpu.reg_write(self.ax, result)
            cpu.reg_write(self.sp, sp+4)
            cpu.reg_write(self.ip, ret)
            return
        elif name in ("___getreent", "_fwrite"):
            return Probe.visit(self, cpu, pc, size, user)
        return super().visit(cpu, pc, size, user)

    def inspect(self, floor, script, profile, rows):
        requested, occupied, balance, compared, tax = profile
        bag = (*service.PRESENT, 2427) if occupied == 7 else (2427,)*occupied
        self.reset(script, {i: (n, 0) for i, n in enumerate(bag, 5)})
        initial = self.slots.copy(), self.items.copy()
        self.floor, self.balance = floor, balance
        self.amount = self.quantity = self.tax = self.local_return = self.follow = None
        self.keys, self.visited, self.reads_local, self.fields = [], [], [], []
        self.work[PERSON, 80] = 0
        table = b"".join(r.ljust(1024, b"\0") for r in rows)
        require(len(rows) == 4 and all(len(r) < 1024 for r in rows) and len(table) == 4096, "table extent")
        self.cpu.mem_write(RECORD, table)
        self.write(service.OUT, ("1|%d" % requested).encode()+b"\0")
        self.invoke(SELECT, NPC, PERSON, service.OUT)
        require(self.visited == list(range(5, 20)) and self.keys == ([b"buy_rate", b"ItemList"] if occupied < 15 else [])
                and (self.quantity, self.tax) == (compared, tax) and self.fields == ([80, 4] if tax else [])
                and self.calls[TAX] == int(tax is not None) and self.calls[BUY] == int(compared is not None),
                "different selector or tax path")
        require(initial == (self.slots, self.items) and self.work == {(PERSON, 80): 0}
                and self.cpu.mem_read(RECORD, 4096) == table and self.balance == balance
                and not self.requested and not self.added and not self.removed, "unexpected pre-stop change")
        rc = self.cpu.reg_read(self.ax) if self.boundary == "return" else None
        return [self.quantity, self.amount, self.tax, self.reads_local, self.local_return, self.boundary, rc]


def _sources():
    point, earlier, selection = points.report(), counter.report(), shop.report()
    require(point["observations_sha256"] == points.OBS and earlier["observations_sha256"] == counter.OBS
            and selection["observations_sha256"] == shop.OBS and selection["item"] == service.TICKET == 2422
            and not any(v for doc in (point, earlier, selection) for v in doc["limits"].values()),
            "different prior scope")
    bindings = counter._bindings()
    controls = []
    for v in earlier["rows"]:
        birth, reply, qty, capacity = v["case"]
        if capacity != 24:
            continue
        require(reply == 0 and v["result"] == 1 and v["debit"] == [1] and v["tax_input"] == qty*80
                and v["added"] == [[12+i, 9+i, 2422] for i in range(qty)]
                and v["gold"] == 1000000-200*qty, "changed prior empty-table control")
        controls.append([v["floor"], birth, qty, v["inserted"], v["gold"]])
    # Use only the selector comparison and the first amount argument from
    # settlement. Its artificial tax replies never enter the new probe.
    for requested, occupied, balance, compared, tax in shop.PROFILES:
        trials = [r for r in selection["trials"] if r["fault"] == "none" and
                  (r["quantity"], r["occupied"], r["before"]) == (requested, occupied, balance)]
        require(trials and all(t["compared"] == compared and
                t["amount"] == (200*compared if compared else None) and
                (t["calls"][0][:2] if t["calls"] else None) == (["tax", tax] if tax else None)
                for t in trials), "changed selection controls")
    pin = digest([points.INPUT, points.OBS, counter.OBS, shop.OBS, shop.PROFILES, TABLES, SIGNATURES,
                  EXE_EXPECTED_SHA, bindings, controls, points.POINTS, EXPECTED["data/itemset.txt"]])
    require(pin == INPUT, "changed charge inputs")
    return bindings, point["rows"], controls


def _measure(root, source, bindings):
    # Only the pinned point data is read here. Source-to-local field
    # provenance is separately pinned by ticket_points.
    raw_points = checked(source, "data/fmpointdir/db_fmpoint", points.POINTS)
    variants = dict(zip(points.CASES, points._projections(raw_points), strict=True))
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    item = parse_items(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]))[0][service.TICKET]
    require(sha256(item[2]).hexdigest() == counter.stock.PINS[service.TICKET]
            and int(item[3][INDEX["cost"]]) == service.TABLE[service.TICKET][1] == 200, "different price")
    probe = _Order(raw, symbols(raw))
    rows = []
    for floor, (row, create_pin, name, pin) in zip(counter.SITES, bindings, strict=True):
        create = checked(root, "data/npc/"+row[0], create_pin)
        require(sha256(create[row[2]:row[3]]).hexdigest() == row[4], "changed placement")
        arg = checked(root, "data/npc/"+name, pin)
        service.crossing._reject_offer(floor, arg)
        script = service.merge_file(root/"data/npc"/name)
        require(0 < len(script) < 4096 and b"\0" not in script, "invalid counter parameters")
        for label in TABLES:
            for profile in shop.PROFILES:
                rows.append([floor, label, *profile[:3], *probe.inspect(floor, script, profile, variants[label])])
    return rows


def _reference(prior):
    rows = []
    for floor in counter.SITES:
        for label in TABLES:
            for requested, occupied, balance, compared, tax in shop.PROFILES:
                amount = 200*compared if compared else None
                reads, local, boundary, result = [], None, "return", 0
                if tax is not None:
                    record, = [r for r in prior if r[:3] == [label, floor, tax]]
                    reads, stop, local = record[3:]
                    require((stop, local) in (("return", 0), ("before_connection_lookup", None)), "tax boundary")
                    boundary, result = ("before_factory" if stop == "return" else stop), None
                rows.append([floor, label, requested, occupied, balance, compared, amount, tax,
                             reads, local, boundary, result])
    return rows


def _check(rows, expected):
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "different order receipt")
    return rows


def report(root=None, source=None):
    require((root is None) == (source is None), "both source directories required")
    bindings, prior, controls = _sources()
    expected = _reference(prior)
    observed = expected if root is None else _measure(Path(root).resolve(), Path(source).resolve(), bindings)
    rows = _check(observed, expected)
    return dict(schema="stoneage.quest.request-ticket-charge.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                carrier_sha256=EXE_EXPECTED_SHA, points_sha256=points.OBS, selector_sha256=shop.OBS,
                empty_counter_sha256=counter.OBS, item=service.TICKET, stock_position=1, unit_price=200,
                sites=[[f, *service.crossing.STORES[f]] for f in counter.SITES], work_field_80=0,
                columns=["floor", "table", "requested", "occupied", "balance", "compared", "amount",
                         "tax_argument", "record_field_reads_1_based", "local_tax_return", "stop", "selector_return"],
                rows=rows, stops={s: sum(r[-2] == s for r in rows)
                                  for s in ("before_connection_lookup", "before_factory", "return")},
                static_order=dict(before_loop=["balance", "tax"], per_item=["factory", "insert", "notice"],
                                  completed_loop=["debit"], factory_or_insert_failure_reaches_debit=False),
                previous_empty_columns=["floor", "birth", "quantity", "inserted", "gold_after"],
                previous_empty_controls=controls,
                limits=dict(actor_constructed=False, table_observed_live=False, service_response=False,
                            connection=False, order_resumed=False, tax_charged=False, factory_entered=False,
                            insertion=False, debit=False, purchase=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--points", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.points)))
