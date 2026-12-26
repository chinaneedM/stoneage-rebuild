"""Stop the 4000 draft before lookup. Check 1100 readback separately.

The slot reader at the gate uses the new item array, never the order writer's
array. Stand, object list, and complete order input are numerical fixtures.
The no-lookup counter cannot substitute for the 4000 stop. No service,
account, real travel, returned profile or user persistence participates.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_landing as land
from tools import stoneage_quest_request_ticket_points as points
from tools import stoneage_quest_request_ticket_charge as charge
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

counter, inv = points.counter, land.inv
codec, prefix = inv.codec, inv.IDS[:-1]
PAID = land.birth.LIMIT - 200
OBS = "2f42302949b63ab7ee51e136b8fad55de388b47c1e796d20edb5a9092d20afb1"


def _orders():
    return [r for r in counter._expected() if r["floor"] == 1100]


def _modes(order):
    qty, size = order["case"][2:]
    if size != 24:
        return ("original",)
    return codec.MODES if qty == 1 else ("original", "no_last_item")


def _projection(order, gold, field30, ids):
    """Only the exact single, settled, complete control has gate evidence."""
    birth, local, qty, capacity = order["case"]
    if (order["floor"], order["field9_reads"], local) != (1100, 0, 0):
        return "different_counter"
    if not order["result"]:
        return "partial_unpaid" if order["added"] else "no_order"
    if order["debit"] != [1] or order["gold"] != gold or gold != land.birth.LIMIT - 200*qty:
        return "balance_mismatch"
    if field30 != 1 << (birth-1):
        return "missing_origin"
    if ids != prefix + (2422,)*qty:
        return "incomplete_bag"
    if qty != 1:
        return "unmeasured_quantity"
    if capacity != 24 or not any(serialize(order) == serialize(v) for v in _orders()):
        return "unmeasured_order"
    return "single_control"


def _row(order, mode, gold, origin, ids):
    return dict(case=order["case"], mode=mode, gold=gold, field30=origin, ids=list(ids),
                registration_calls=len(prefix)+len(order["added"])-int(mode == "no_last_item"),
                status=_projection(order, gold, origin, ids), gates=[])


def _work(order, draft):
    # The fresh drafts carry a signed -1 here. The earlier selector-only
    # experiment used 0. Neither is a post-login observation.
    value = codec._signed(order.invoke(counter.WORK, 0, 0, inv.ACTOR, 80))
    require(value == struct.unpack_from("<i", draft, 0x1f74+80*4)[0] == -1, "different work field")
    return value


class _Stopped(Exception):
    """The original call has not executed. There is no selector return."""


class _Pending(counter._Order):
    def start(self, draft, capacity):
        super().start(draft, capacity)
        self.cpu.mem_write(counter.RECORD, self.projection)

    def purchase(self, *args):
        self.prior = bytes(self.cpu.mem_read(inv.starter.OBJ, 0x24a4))
        self.work80 = _work(self, self.prior)
        return super().purchase(*args)

    def visit(self, cpu, pc, size, user):
        if getattr(self, "joint", False):
            if pc == self.stop_pc:
                require(self.follow is not None and self.receipt is None, "unexpected lookup")
                raise _Stopped
            name = self.names.get(pc)
            if self.follow and name in ("_atoi", "_memset") and pc not in self.allowed:
                return counter.Probe.visit(self, cpu, pc, size, user)
            if self.follow and name == counter.PART:
                sp = cpu.reg_read(self.sp)
                ret, a, b, c, _, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
                i, offset = divmod(a-counter.RECORD, 1024)
                require(pc in self.allowed and ret in self.allowed and 0 <= i < 4 and not offset
                        and self.string(b) == b"|" and e == 256, "field read")
                self.lookups.append([i+1, c])
                return
            require(name not in (charge.FACTORY, charge.INSERT, charge.DEBIT), "mutation attempt")
        return super().visit(cpu, pc, size, user)

    def observe(self, birth, qty, draft, projection, script, selector, address):
        from unicorn import UC_HOOK_CODE
        self.floor, self.argument, self.selector = 4000, script, selector
        self.projection, self.stop_pc = projection, address
        self.cpu.hook_add(UC_HOOK_CODE, self.visit, begin=address, end=address)
        try:
            self.observe_order((birth, None, qty, 24), draft)
        except _Stopped:
            require(self.cpu.reg_read(self.ip) == address, "wrong stop")
        else:
            raise ValueError("missing lookup boundary")
        after = bytes(self.cpu.mem_read(inv.starter.OBJ, len(draft)))
        require(self.prior == after and after[:508] == draft[:508] and self.response is self.receipt is None
                and not any(self.results[k] for k in (charge.FACTORY, charge.INSERT, charge.DEBIT))
                and self.notices == [11] and self.writes == [[i, i-3] for i in range(5, 12)]
                and self.selector.visited == list(range(5, 20)) and self.fields == [80, 4]
                and self.cpu.mem_read(counter.RECORD, 4096) == projection, "draft drift before stop")
        return [birth, qty, self.work80, self.tax_inputs, self.lookups, struct.unpack_from("<I", after, 40)[0],
                len(self.writes), self.receipt]


def _stops():
    reads = [[1, 9], [2, 9], [3, 9], [4, 9], [4, 5], [4, 6], [4, 8]]
    return [[i, n, -1, [80*n], reads, 1000000, 7, None] for i in (3, 4) for n in (1, 2)]


class _Order(counter._Order):
    def start(self, draft, capacity):
        super().start(draft, capacity)
        require(self.floor == 1100 and len(self.projection) == 4096, "different table or counter")
        self.cpu.mem_write(counter.RECORD, self.projection)

    def encode_order(self, case, draft, projection, script, selector):
        self.floor, self.argument, self.selector, self.projection = 1100, script, selector, projection
        birth, _, qty, size = case
        row = self.observe_order((birth, None, qty, size), draft)
        self.joint = False
        _work(self, draft)
        require(self.response is None and self.follow is None and self.receipt == 0 and not self.lookups
                and self.fields == [80, 4] and self.cpu.mem_read(counter.RECORD, 4096) == projection,
                "unexpected table access or call")
        row["case"][1] = self.receipt
        order = dict(floor=self.floor, field9_reads=len(self.lookups), **row)
        require(order in _orders(), "unknown control order")
        self.prepare(land.DRAFT)
        count = len(prefix) + len(order["added"])
        require(self.invoke(codec.ENC, land.DRAFT) == codec.OUT and self.counts[codec.PACK] == count
                and self.counts["_fopen"] == 1, "unexpected packing")
        lines = self.string(codec.OUT).splitlines(keepends=True)
        require(len(lines) == 140+count and [r.partition(b"=")[0] for r in lines[-count:]]
                == [b"item%d" % i for i in range(5, 5+count)], "different serialized slots")
        before = self.items_at_slots()
        require(tuple(v[1][0] for v in before.values()) == prefix + (2422,)*len(order["added"]),
                "different order inventory")
        return order, lines, before, bytes(self.cpu.mem_read(land.DRAFT, 508))


class _Callback(land._Callback):
    expected_gold = PAID


class _Reload(land._Movement):
    # All eight items have already passed through the reader once.
    item_changes = ()

    def inspect(self, order, lines, before, fields, mode):
        data, bag = self.decode(lines, mode)
        self.ready = False
        first = bytearray(fields)
        if mode == "no_field30":
            first[124:128] = bytes(4)
        expected_calls = len(before) - int(mode == "no_last_item")
        require(data[:508] == first and expected_calls == self.counts[codec.UNPACK] == self.counts[inv.factory.REGISTER]
                and len(bag) == (5 if mode == "short_array" else expected_calls)
                and list(bag) == list(range(5, 5+len(bag))), "readback slots or role drift")
        for slot, (_, values) in bag.items():
            changed = [(i, a, b) for i, (a, b) in enumerate(zip(before[slot][1], values, strict=True)) if a != b]
            require(changed == [(59, 1, 0)], "different item change")
        gold, origin = (struct.unpack_from("<I", data, 4+4*k)[0] for k in (9, 30))
        ids = tuple(v[1][0] for v in bag.values())
        row = _row(order, mode, gold, origin, ids)
        if row["status"] == "single_control":
            require(mode in ("original", "reverse_keys") and list(bag) == list(range(5, 13))
                    and [v[0] for v in bag.values()] == list(range(2, 10)), "unverified readback")
            # Relocate the decoded struct within this reader only. Its registered
            # items stay in the reader's array, including integer field 59 = 0.
            self.capacity = 24
            self.write(land.DRAFT, data)
            self.cpu.mem_write(0x6c63f0, inv._words([land.DRAFT-len(data)]))
            self.cpu.mem_write(0x5ab500, inv._words([land.A+1]))
            self.attach_floor()
            require(self.bag() == dict(enumerate(ids, 5)), "lost restored slots")
        return row, data


def _argument(root, floor):
    (row, create_pin, name, pin), = [v for v in counter._bindings() if v[0][5] == floor]
    create = points.checked(root, "data/npc/"+row[0], create_pin)
    require(sha256(create[row[2]:row[3]]).hexdigest() == row[4], "different shop")
    service = counter.service
    service.crossing._reject_offer(floor, points.checked(root, "data/npc/"+name, pin))
    script = service.merge_file(root / "data/npc" / name)
    require(len(script) < 4096 and b"\0" not in script, "argument size")
    return script


def _measure(root, source):
    raw, functions, table, drafts = inv._sources(root)
    rows = points._projections(points.checked(source, "data/fmpointdir/db_fmpoint", points.POINTS))
    projection = b"".join(r.ljust(1024, b"\0") for r in rows[points.CASES.index("projected")])
    require(len(projection) == 4096, "different projection length")
    address, _ = charge._flow(functions)
    script = _argument(root, 4000)
    stops = [_Pending(raw, functions, table).observe(i, n, drafts[i], projection, script,
                                                   counter._Selection(raw, functions), address)
             for i in (3, 4) for n in (1, 2)]
    script = _argument(root, 1100)
    gates, output = land._scripts(root), []
    for expected in _orders():
        case = expected["case"]
        order, lines, before, fields = _Order(raw, functions, table).encode_order(
            case, drafts[case[0]], projection, script, counter._Selection(raw, functions))
        require(serialize(order) == serialize(expected), "different order receipt")
        for mode in _modes(order):
            motion = _Reload(raw, functions, table)
            result, data = motion.inspect(order, lines, before, fields, mode)
            if result["status"] == "single_control":
                for k, (gate, argument) in enumerate(gates):
                    dialog = _Callback(raw, functions, data, case[0])
                    moved = dialog.trial(k, gate, argument, motion, "single")
                    readback, _ = motion.readback(raw, functions, table)
                    result["gates"].append([moved, readback])
            output.append(result)
    return output, stops


def _expected():
    output = []
    for order in _orders():
        birth, _, qty, size = order["case"]
        for mode in _modes(order):
            ids = prefix + (2422,)*len(order["added"])
            if mode == "no_last_item":
                ids = ids[:-1]
            elif mode == "short_array":
                ids = ids[:5]
            origin = 0 if mode == "no_field30" else 1 << (birth-1)
            row = _row(order, mode, order["gold"], origin, ids)
            if qty == 1 and size == 24 and mode in ("original", "reverse_keys"):
                row["gates"] = [[r, [r["target"], 1, 8]] for r in land._expected()["rows"]
                                if r["birth"] == birth and r["mode"] == "single"]
            output.append(row)
    return output


def report(root=None, source=None):
    require((root is None) == (source is None), "two input roots required")
    orders, regions = counter.report(), points.report()
    require(digest(orders["rows"]) == counter.OBS and digest(regions["rows"]) == points.OBS
            and land._inputs() == land.INPUT and digest(land._expected()) == land.OBS, "changed controls")
    reference = _expected()
    actual, stops = ((reference, _stops()) if root is None else
                     _measure(Path(root).resolve(), Path(source).resolve()))
    require(serialize(stops) == serialize(_stops()), "changed 4000 boundary")
    require(digest(actual) == OBS and serialize(actual) == serialize(reference), "readthrough changed")
    return dict(schema="stoneage.quest.request-ticket-readthrough.r1", observations_sha256=OBS,
                counter_sha256=counter.OBS, points_sha256=points.OBS, landing_sha256=land.OBS,
                pending_floor=4000, pending_columns=["birth", "quantity", "work80", "tax_inputs", "reads",
                                                    "gold", "count", "tax_return"], pending=stops,
                signed_draft_work80=-1, floor=1100, orders=_orders(), rows=actual, case_columns=orders["case_columns"],
                first_item_change=[59, 1, 0], second_item_changes=[],
                limits=dict(completed_4000=False, real_purchase=False, real_services=False, real_walk=False,
                            origin_reached_shop=False, gate_admission=False, same_item_identity=False,
                            player_write=False, native_save=False, returned_character=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--points", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.points)))
