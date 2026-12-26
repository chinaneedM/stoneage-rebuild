"""Two isolated PC counter selections with unpopulated tax records.

Only the local return path of the supplied sample is measured. Original
records are not supplied or fabricated. External calls cannot be reached.
These draft orders are never used for travel or persisted.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_joint as joint
from tools.stoneage_quest_exchange_audit import NPC as FILES, read, require
from tools.stoneage_quest_exchange_probe import NPC, PERSON, Probe, RAM, SIZE, STACK, digest
from tools.stoneage_quest_request_relay import serialize

stock, service = joint.items, joint.shop.service
TAX, WORK = "_addNpcFamilyTax", "__CHAR_getWorkInt"
PART, SELECT = "_getStringFromIndexWithDelim_body", "_NPC_SetNewItem"
SITES = (4000, 1100)
RECORD = 0x1efc880
INPUT = "d053f95e8e350f38fc725f1f9de548c510526d13aea0c6b8b16adb9897777bfe"
OBS = "e59de63b571edd0eca295f286ae101e8fc5726ee668a1ab620ea7133c64e8c6d"


class _Selection(service._Counter):
    native_functions = frozenset((SELECT, PART, "_NPC_Util_GetStrFromStrWithDelim", "_strcpysafe"))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name not in (joint.BUY, stock.GET, "__ITEM_CHECKINDEX"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, lo, hi = struct.unpack("<7I", cpu.mem_read(sp, 28))
        require(ret in self.allowed, "unexpected selector caller")
        if name == stock.GET:
            require(c == PERSON and d == len(self.visited)+5 and d < 20, "slot order")
            self.visited.append(d)
            result = self.order.invoke(stock.GET, 0, 0, joint.ACTOR, d)
            if d < 12:
                require(0 < result < self.order.capacity and self.order.writes[d-5] == [d, result]
                        and self.order.invoke(stock.factory.READBACK, 0, 0, result, 0) == stock.IDS[d-5],
                        "different registered item or slot")
            else:
                require(result == stock.EMPTY, "unexpected occupied slot")
            self.last = result
        elif name == "__ITEM_CHECKINDEX":
            require(self.visited and c == self.last, "different checked item")
            result = self.order.invoke(name, 0, 0, c)
            require(result == int(c != stock.EMPTY), "unexpected item state")
        else:
            args = (a, joint.ACTOR, c, d, lo, hi)
            require(b == PERSON and args == self.requested and self.result is None and
                    self.visited == list(range(5, 20)), "selection did not match quantity, item or rate")
            self.result = result = self.order.purchase(*args)
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def select(self, order, args):
        self.reset(order.argument, {})
        self.order, self.requested = order, args
        self.keys, self.visited, self.result = [], [], None
        self.write(service.OUT, ("1|%d" % args[3]).encode() + b"\0")
        self.invoke(SELECT, NPC, PERSON, service.OUT)
        require(self.boundary == "return" and self.keys == [b"buy_rate", b"ItemList"]
                and self.result == self.cpu.reg_read(self.ax), "unconfirmed selector result")
        return self.result


class _Order(joint._Joint):
    native_functions = joint._Joint.native_functions | {TAX, PART, WORK}

    def start(self, draft, capacity):
        from unicorn import UC_PROT_READ
        super().start(draft, capacity)
        npc = stock.starter.OBJ + (NPC-joint.ACTOR)*len(draft)
        require(RAM+SIZE <= npc < npc+len(draft) <= RAM+SIZE+0x40000, "shop draft range")
        self.cpu.mem_map(RAM+SIZE, 0x40000, UC_PROT_READ)
        self.cpu.mem_write(npc, stock._words([1]))
        self.cpu.mem_write(npc+20, stock._words([self.floor, *service.crossing.STORES[self.floor]]))
        self.cpu.mem_write(0x5ab500, stock._words([NPC+1]))
        self.follow, self.receipt, self.lookups, self.fields = None, None, [], []
        require(not any(self.cpu.mem_read(RECORD, 4096)), "expected unpopulated records")

    def invoke(self, name, *args):
        if name == joint.BUY:
            return self.selector.select(self, args)
        return super().invoke(name, *args)

    def purchase(self, *args):
        return super().invoke(joint.BUY, *args)

    def visit(self, cpu, pc, size, user):
        if not getattr(self, "joint", False):
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        if pc == self.follow:
            self.follow, self.receipt = None, cpu.reg_read(self.ax)
        if name != TAX and self.follow is None:
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        if name == TAX:
            require(ret in self.allowed and self.receipt is None and self.follow is None
                    and (a, b) == (NPC, joint.ACTOR) and c in (80, 160), "different local tax call")
            self.tax_inputs.append(c)
            self.follow = ret
        elif name == WORK:
            require(c == joint.ACTOR and d == 80, "different work field")
            self.fields.append(d)
        elif name == joint.wallet.birth.GET:
            require((a, b) == (NPC, 4), "different counter field")
            self.fields.append(b)
        elif name == PART:
            require(a == RECORD+1024*len(self.lookups) and c == 9 and e == 256
                    and not self.string(a) and len(self.lookups) < 4, "different table access")
            self.lookups.append(c)
        if pc in self.allowed:
            return
        require(ret in self.allowed, "unexpected helper caller")
        if name in ("_strlen", "_strcpy"):
            return Probe.visit(self, cpu, pc, size, user)
        require(name == "_sprintf" and self.string(b) == b"%d" and self.tax_inputs == [c]
                and sp < a < STACK-4, "unexpected tax dependency")
        digits = str(c).encode()
        self.write(a, digits+b"\0")
        cpu.reg_write(self.ax, len(digits))
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def try_order(self, floor, argument, selector, case, draft):
        self.floor, self.argument, self.selector = floor, argument, selector
        # No simulated return is passed. The receipt must come from TAX itself.
        i, _, qty, capacity = case
        observation = self.observe_order((i, None, qty, capacity), draft)
        require(self.response is None and self.follow is None and self.receipt == 0 and self.fields == [80, 4]
                and not any(self.cpu.mem_read(RECORD, 4096)), "missing or changed local reading")
        observation["case"][1] = self.receipt
        return dict(floor=floor, field9_reads=len(self.lookups), **observation)


def _bindings():
    rows, _, _, _ = service.crossing._sources()
    sources = {r[0]: tuple(r[1:3]) for r in read(FILES)["source_files"]}
    result = []
    for f in SITES:
        row = rows[service.crossing.SHOPS[f]]
        (name, match, pin), = row[15]
        require(match == "EXACT_SAME_NPC_SUBTREE_PATH" and row[5] == f and row[11] == "npcgen_shop"
                and row[7] == list(service.crossing.STORES[f])*2 and sources[name][1] == pin,
                "unbound store")
        result.append((row, sources[row[0]], name, sources[name]))
    return result


def _measure(root, bindings):
    from hashlib import sha256
    raw, functions, table, drafts = stock._sources(root)
    selector = _Selection(raw, functions)
    results = []
    for f, (row, create_pin, name, pin) in zip(SITES, bindings, strict=True):
        create = service.checked(root, "data/npc/"+row[0], create_pin)
        require(sha256(create[row[2]:row[3]]).hexdigest() == row[4], "wrong counter placement")
        argument = service.checked(root, "data/npc/"+name, pin)
        service.crossing._reject_offer(f, argument)
        script = service.merge_file(root / "data/npc" / name)
        require(len(script) < 4096 and b"\0" not in script, "argument size")
        for case in joint.CASES:
            if case[1] == 0:
                order = _Order(raw, functions, table)
                results.append(order.try_order(f, script, selector, case, drafts[case[0]]))
    return results


def _expected():
    return [dict(floor=f, field9_reads=(4 if f == 4000 else 0), **v)
            for f in SITES for v in joint._expected() if v["case"][1] == 0]


def _inputs(bindings, previous):
    return digest([bindings, service.crossing.OFFERS, SITES, joint.shop.OBS,
                   previous["observations_sha256"], previous["source_sha256"], previous["inventory_sha256"]])


def report(root=None):
    bindings, previous = _bindings(), joint.report()
    require(_inputs(bindings, previous) == INPUT and not any(previous["limits"].values()), "counter sources")
    reference = _expected()
    actual = reference if root is None else _measure(Path(root).resolve(), bindings)
    require(digest(actual) == OBS and serialize(actual) == serialize(reference), "counter receipt drift")
    for f in SITES:
        seen = [{k: v for k, v in row.items() if k not in ("floor", "field9_reads")}
                for row in actual if row["floor"] == f]
        require(seen == [v for v in previous["rows"] if v["case"][1] == 0], "independent receipt mismatch")
    return dict(schema="stoneage.quest.request-gate-counter.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, prior_sha256=joint.OBS, rows=actual,
                case_columns=previous["case_columns"], item_columns=previous["item_columns"],
                initial_gold=previous["initial_gold"], field_reads=["player_work_80", "npc_4"],
                ordinary_offer_errors=service.crossing.OFFERS, empty_records=4,
                limits=dict(populated_tax_records=False, tax_return_interpreted=False, live_services=False,
                            offer_accepted=False, earned_reward=False, real_purchase=False, save=False,
                            crossing=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
