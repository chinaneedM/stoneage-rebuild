"""Two original 2422 parameters and isolated leave-one-line-out controls.

Only the first case at each counter uses the unchanged argument. All other
cases are in-memory comparisons. Discard any adapter quote after recording
its numeric value. The PC routines stop before tax, creation or settlement.
"""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct

from tools import stoneage_character_npc_purchase_runtime as purchase
from tools import stoneage_quest_request_gate_counter as counter
from tools.stoneage_item05_shop_stock import parse_argument, parse_table
from tools.stoneage_preserved_item_shop_r44 import arg_fields
from tools.stoneage_quest_exchange_inputs import EXPECTED, INDEX, check_setup, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, Probe, digest, require, symbols
from tools.stoneage_quest_request_relay import serialize

service = counter.service
TICKET = service.TICKET
BLOCKERS = {4000: (6,), 1100: (7, 9)}
LIST_LINE = {4000: 16, 1100: 17}
MERGED = {4000: "7efa51815771ffc4eae81ee5e281390b4a12c866c0ff945a3136f21a435bc9b3",
          1100: "9fa68d3151f03edfe326ea8c3e0646110f9575f89ddcbd36327dade842e015cb"}
# Line number, colon present, bytes before colon (whole line if absent),
# non-ASCII byte count there, complete physical line digest.
ISSUES = {
    4000: [[6, 1, 10, 2, "e14aa4d0799ed9ea1445385abf852aaef6be1dce32f2f671ac6d055f78598974"]],
    1100: [[7, 0, 16, 5, "1b9281e7077f96c55c40a2479f903e311a70c061114a7ef2f3d630d17bae2c09"],
           [9, 1, 3, 0, "514f25c404632f7892e73ea3e86d91609cc7dc9d953a27922265f310ba8e113d"]],
}
INPUT = "7d769c2b446ba206065c7d0ff6615ef2bd1cc0dedd93166dbb97247333df401c"
OBS = "3801c281ff9bc6806ec223b87b023016adf840b16d7946047fcb61fe105b7e99"


def _cases(floor):
    # The one-line omissions include the trailing empty physical lines.
    blocked = BLOCKERS[floor]
    yield (), None
    for i in range(1, 24):
        yield (i,), None
    if len(blocked) > 1:
        yield blocked, None
    for i in range(1, 24):
        if i not in blocked:
            yield tuple(sorted((*blocked, i))), None
    for omitted in ((), blocked):
        for percent in (50, 150):
            yield omitted, percent


def _reference(floor, omitted, percent):
    # Compact encoding of the retained measurements for these two files.
    listed = LIST_LINE[floor] not in omitted
    if BLOCKERS[floor][0] not in omitted:
        reason = "unknown_argument_grammar"
    elif floor == 1100 and 9 not in omitted:
        reason = "unknown_or_special_fields"
    elif 3 in omitted or not listed:
        reason = "no_explicit_buy_route"
    elif 1 in omitted:
        reason = "unqualified_rate"
    else:
        reason = "ordinary"
    rate = percent or 100
    display = {50: 100, 100: 200, 150: 300}[rate]
    dependency = {50: 40, 100: 80, 150: 120}[rate]
    return [reason, display if reason == "ordinary" else None, int(1 not in omitted),
            rate if listed else None, display if listed else None,
            [display, 2*display] if listed else [None, None],
            [dependency, 2*dependency] if listed else [None, None]]


class _Memory:
    """Supply byte copies to the same line merger as the untouched source."""
    def __init__(self, raw):
        self.raw = raw

    def open(self, mode):
        require(mode == "rb", "read-only input")
        return BytesIO(self.raw)


class _Prices(service._Counter):
    native_functions = frozenset({"_NPC_Util_GetStrFromStrWithDelim", "_NPC_GetItemList",
                                  "_NPC_ItemStrStr", "_NPC_SetNewItem", "_NPC_AddItemBuy",
                                  "_getStringFromIndexWithDelim_body", "_strcpysafe"})

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc not in self.allowed:
            require(name in {"___chkstk", "_memset", "_strlen", "_strstr", "_strcpy", "_strchr",
                             "_atoi", "_strcmp", "_atof", "_NPC_Util_GetArgStr", "__CHAR_getItemIndex",
                             "__ITEM_CHECKINDEX", "__ITEM_getNameFromNumber", "_ITEM_getcostFromITEMtabl",
                             "_ITEM_getlevelFromITEMtabl", "_ITEM_getgraNoFromITEMtabl",
                             "_ITEM_getItemInfoFromNumber", "_makeEscapeString", "_sprintf", "_strncat",
                             "_CHAR_getInt", "_addNpcFamilyTax"}, "unreviewed quote dependency")
        if name == "_atof":
            self.conversions += 1
        if name not in ("_NPC_ItemStrStr", "_NPC_AddItemBuy", "_addNpcFamilyTax"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d = struct.unpack("<5I", cpu.mem_read(sp, 20))
        require(ret in self.allowed, "unexpected caller")
        if name == "_addNpcFamilyTax":
            require((a, b) == (NPC, PERSON) and self.amount is not None, "unexpected tax boundary")
            self.tax = c
            self.boundary = "before_tax"
            cpu.emu_stop()
            return
        require(self.rate is None, "multiple selections")
        if name == "_NPC_ItemStrStr":
            require(a == TICKET, "different listed item")
            offset = 8
        else:
            require((a, b, c) == (NPC, PERSON, TICKET), "different selection")
            self.quantity = d
            offset = 20
        rate, = struct.unpack("<d", cpu.mem_read(sp+offset, 8))
        require(rate in (0.5, 1.0, 1.5), "unobserved rate")
        self.rate = int(rate*100)
        return Probe.visit(self, cpu, pc, size, user)

    def _run(self, script, quantity=0, balance=None):
        self.reset(script, {i: (n, 0) for i, n in enumerate((*service.PRESENT, 2427), 5)})
        self.keys, self.listing, self.visited = [], [], []
        self.balance, self.conversions = balance, 0
        self.rate = self.quantity = self.amount = self.tax = None
        self.write(service.ARG, script + b"\0")
        if quantity:
            self.write(service.OUT, ("1|%d" % quantity).encode() + b"\0")
            self.invoke("_NPC_SetNewItem", NPC, PERSON, service.OUT)
            require(self.visited == list(range(5, 20)) and not self.listing, "selector coverage")
        else:
            self.invoke("_NPC_GetItemList", service.ARG, service.OUT)
        require(self.keys == [b"buy_rate", b"ItemList"] and
                (self.boundary == "before_tax" or self.boundary == "return" and self.cpu.reg_read(self.ax) == 0),
                "different parameter reads or stop")

    def prices(self, script):
        require(0 < len(script) < service.OUT-service.ARG and b"\0" not in script, "argument size")
        self._run(script)
        conversions, rate = self.conversions, self.rate
        display = self.listing[0][1] if self.listing else None
        require(self.listing == ([] if rate is None else [[0, display, 24222]]) and self.tax is None,
                "display mismatch")
        compared, tax = [], []
        for count in (1, 2):
            # Even an empty list is tested with ample funds for both counts.
            amount = display*count if display is not None else None
            for short in (1, 0):
                self._run(script, count, (amount or 1000000)-short)
                require((self.conversions, self.rate, self.amount) == (conversions, rate, amount)
                        and self.quantity == (count if amount is not None else None)
                        and (self.tax is not None) == (amount is not None and not short),
                        "different balance cutoff or quantity")
            compared.append(self.amount)
            tax.append(self.tax)
        return [conversions, rate, display, compared, tax]


def _inspect(floor, raw):
    service.crossing._reject_offer(floor, raw)
    lines = raw.splitlines(keepends=True)
    require(len(lines) == 23 and b"".join(lines) == raw, "different physical lines")
    issues, positions = [], {}
    for i, line in enumerate(lines, 1):
        try:
            keys = arg_fields(line)
        except ValueError:
            keys = None
        if keys is None or set(keys)-purchase.ALLOWED:
            key, sep, _ = line.strip().partition(b":")
            issues.append([i, int(bool(sep)), len(key), sum(v > 127 for v in key), sha256(line).hexdigest()])
        elif keys:
            name, = keys
            require(name not in positions, "duplicate key")
            positions[name] = i
    n = LIST_LINE[floor]
    require(issues == ISSUES[floor] and len(positions) == 19 and
            [positions[k] for k in ("buy_rate", "sell_rate", "buy_msg", "itemlist", "limititemno",
                                    "special_rate")] == [1, 2, 3, n, n+2, n+3], "different field positions")
    if floor == 4000:
        key = lines[5].partition(b":")[0]
        require([j for j, v in enumerate(key, 1) if v > 127] == [5, 6]
                and (key[:4]+key[6:]).lower() == b"hint_msg", "different key shape")
    else:
        require(lines[6][:8].lower() == b"sellonly" and
                len(purchase.unknown_argument_keys(b"".join(lines[:6]+lines[7:]))) == 1,
                "different second rejection")
    return lines


def _control(lines, omitted, percent):
    sample = b"".join(line for i, line in enumerate(lines, 1) if i not in omitted)
    if percent is not None:
        require(percent in (50, 150) and sample.count(b"buy_rate:1.0") == 1, "rate control")
        sample = sample.replace(b"buy_rate:1.0", b"buy_rate:" + (b"0.5" if percent == 50 else b"1.5"))
    return sample


def _strict(sample, record, full):
    parsed = parse_argument(sample)
    require(parsed is None or parsed["tokens"] == [TICKET], "changed stock identity")
    items = [] if parsed is None else [dict(item_id=TICKET, status="DEFINED", source=record)]
    offers, reason = purchase.offers_for(dict(items=items), sample, full, sha256(sample).hexdigest())
    price = purchase.quote(dict(ordinary_offers=offers), TICKET)
    require((price is not None) == (reason == "ordinary"), "quote disposition")
    return [reason, price]


def _measure(root, bindings, row_pin):
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    table = checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    full = parse_items(table)[0]
    record = parse_table(table)[TICKET]
    _, _, line, cells = full[TICKET]
    require(not record["marked"] and record["sha256"] == sha256(line).hexdigest() == row_pin
            and not cells[INDEX["initfunc"]] and tuple(int(cells[INDEX[k]]) for k in
            ("imagenumber", "cost", "type", "level")) == service.TABLE[TICKET], "ticket source")
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Prices(raw, symbols(raw))
    results = []
    for row, create_pin, name, pin in bindings:
        floor = row[5]
        create = checked(root, "data/npc/"+row[0], create_pin)
        require(sha256(create[row[2]:row[3]]).hexdigest() == row[4], "placement identity")
        argument = checked(root, "data/npc/"+name, pin)
        lines = _inspect(floor, argument)
        script = service.merge_file(root / "data/npc" / name)
        require(script == service.merge_file(_Memory(argument)) and sha256(script).hexdigest() == MERGED[floor],
                "original line merger")
        for omitted, percent in _cases(floor):
            sample = _control(lines, omitted, percent)
            result = _strict(sample, record, full) + probe.prices(service.merge_file(_Memory(sample)))
            results.append([floor, list(omitted), percent, *result])
    return results


def _sources():
    bindings = counter._bindings()
    ticket = service.crossing._stock({tuple(row[:2]): row for row, *_ in bindings})
    identity = digest([bindings, ticket, EXE_EXPECTED_SHA, EXPECTED["setup.cf"], EXPECTED["data/itemset.txt"],
                       service.TABLE[TICKET], service.OBS, service.PRESENT, sorted(purchase.ALLOWED), ISSUES, MERGED])
    return identity, bindings, ticket["row_sha256"]


def report(root=None):
    identity, bindings, row_pin = _sources()
    require(identity == INPUT, "different parameter inputs")
    reference = [[floor, list(omitted), percent, *_reference(floor, omitted, percent)]
                 for floor in counter.SITES for omitted, percent in _cases(floor)]
    actual = reference if root is None else _measure(Path(root).resolve(), bindings, row_pin)
    require(digest(actual) == digest(reference) == OBS, "parameter observations")
    sites = [dict(floor=r[5], argument_sha256=pin[1], merged_sha256=MERGED[r[5]], lines=23,
                  buy_rate_line=1, buy_message_line=3, list_line=LIST_LINE[r[5]],
                  limit_number_line=LIST_LINE[r[5]]+2, issues=[v[:] for v in ISSUES[r[5]]])
             for r, _, _, pin in bindings]
    return dict(schema="stoneage.quest.request-ticket-parameters.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, item=TICKET,
                item_sha256=row_pin, sites=sites, cases=len(actual), original_cases=2,
                issue_columns=["line", "separator", "prefix_bytes", "non_ascii_bytes", "line_sha256"],
                columns=["floor", "omitted_lines", "control_rate_percent", "adapter", "quote",
                         "rate_conversions", "effective_percent", "display", "compared", "tax_inputs"],
                quantities=[1, 2], occupied=7, rows=actual,
                one_below_reached_tax=0, limits=dict(original_quote=False, source_edit=False,
                adapter_change=False, tax_called=False, tax_as_debit=False, purchase=False,
                item_delivery=False, live_service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
