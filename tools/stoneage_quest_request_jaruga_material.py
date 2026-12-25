"""Finite Q16 material inputs and observed wallet calls on a supplied PC carrier.

Each physical slot is preloaded with one unit. Only the next opening is inspected
after settlement. No material acquisition, spendable balance or player change.
"""
import argparse
from pathlib import Path
import re
import struct

from tools import stoneage_quest_request_jaruga_follow as follow
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import RequestProbe, Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-JARUGA-MATERIAL-20261226.json"
BLOB = "e2a790513685a79e912687d731948093e82fe22d"
PATH = follow.PATHS[5]
AMOUNTS = {1: 400, 2: 1600, 3: 2400, 4: 3200, 5: 4000, 6: 4800, 7: 5600,
           8: 6400, 9: 7200, 10: 8000, 11: 10000, 12: 12000, 13: 16000, 14: 20000}


def cases():
    for qty in AMOUNTS:
        yield f"count_{qty}", (2478,) + (2468,) * qty
    for qty in (11, 12, 13):
        yield f"tool_{qty}", (2467, 2478) + (2468,) * qty
    for qty in (0, 1, 2, 11):
        yield f"carried_{qty}", (*follow.END.ids, 2478) + (2468,) * qty
    yield "token_only", (2478,)
    yield "material_only", (2468,)
    yield "empty", ()


class _MaterialProbe(RequestProbe):
    allowed_flags = frozenset((18, 19))

    def visit(self, cpu, pc, size, user):
        # Same isolated decimal display as the fixed-price probe. The original
        # callback must already have issued the matching field-9 write.
        if self.names.get(pc) == "_sprintf":
            sp = cpu.reg_read(self.sp)
            ret, dest, fmt, value = struct.unpack("<4I", cpu.mem_read(sp, 16))
            if value == self.amount and value in AMOUNTS.values():
                require(ret in self.allowed and self.writes == [99 + value]
                        and re.findall(rb"%[0-9]*[A-Za-z]", self.string(fmt)) == [b"%d"],
                        "unreviewed material display")
                self.prices.append(value)
                self.write(dest, b"\0")
                cpu.reg_write(self.ax, 0)
                cpu.reg_write(self.sp, sp + 4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)

    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        if header != [0, 1, 430] or reply != 1 or self.amount is None:
            return super().stage(script, bag, work, header, reply, fault)
        require(self.gold == 99 and fault is None, "material balance before confirmation")
        row, post, work = self.step(script, bag, work, header, reply, fault)
        require(row["stop"] == "return" and row["header"] is None and row["writes"] == [99 + self.amount]
                and row["prices"] == [self.amount] and self.gold == row["writes"][0], "material balance change")
        row.update(ops=self.ops, state=self.state(post))
        return row, post, work


def _observe(root):
    raw, scripts = sources(root, (PATH,))
    probe = _MaterialProbe(raw, symbols(raw))
    results = {}
    for key, ids in cases():
        probe.fixture_gold = 99
        probe.amount = AMOUNTS.get(ids.count(2468)) if 2478 in ids else None
        require(len(ids) <= 15, "material capacity")
        start = Start(ids, (), (18, 19), 15)
        trace, bag, work = talk(probe, scripts[PATH], *probe.start(start), decline=2478 in ids)
        row = compact(trace)
        row.update(gold=probe.gold, **{k: [v for p in trace["phases"] for v in p[k]]
                                     for k in ("prices", "writes", "deletion_flags")})
        # No replenishment. Observe the next selection without a second confirmation.
        probe.fixture_gold = probe.gold
        opening, after, _ = probe.stage(scripts[PATH], bag, work)
        require(after == bag and not opening["ops"] and not opening["writes"], "repeat changed state")
        row.update(reopen=[_selected(opening), opening["header"], opening["stop"]])
        results[key] = row
    return results


def _scope(root=None):
    prior = follow.load_report()
    require(prior["sources"] == follow._scope(root) and prior["balance"] == 99
            and prior["observations"]["carried"][1]["post"] ==
            [[[5, 2465], [6, 2467], [7, 2484], [8, 2478]], [], [18, 19], 15, 20], "prior token state")
    q = _report("16")
    script, = (r for r in q["source_event_blocks"] if r["path"] == PATH)
    tiers = q["original_getstone_wood_tiers"]
    result = []
    for quantity, value in AMOUNTS.items():
        ordinal = 15 - quantity
        tier = tiers[quantity - 1]
        block = script["events"][ordinal]
        debits = [2468, 2478] if quantity == 12 else [2468, 2478, 2467]
        controls = dict(GetStone=[str(value)], DelItem=[",".join(map(str, debits))])
        if quantity == 14:
            controls["GetItem"] = ["2481"]
        require(block["ordinal"] == ordinal and block["event_no"] == -1 and block["type"] == "ACCEPT"
                and block["predicate"] == f"ITEM=2478&ITEM=2468*{quantity}" and block["controls"] == controls
                and tier == dict(quantity_literal=quantity, source_getstone_literal=str(value),
                                 original_delitem_literals=controls["DelItem"], event_ordinal=ordinal),
                "quantity, debit or amount")
        result.append([ordinal, quantity, value, debits, block["section_sha256"]])
    return dict(follow_blob=follow.BLOB, tiers=result)


def _expected(ids):
    bag = dict(enumerate(ids, 5))
    quantity = ids.count(2468)
    selected, headers, replies = [[-1, -1]], [], []
    reopen = [[-1, -1], None, "_rand"]
    actions, cleared, requested, inserted = [], [], [], []
    writes, prices, deletion = [], [], []
    balance = 99
    if 2478 not in ids:
        if quantity:
            selected, headers, replies = [[0, 1], None], [[4, 231]], [4]
            reopen = [[0, 1], [0, 4, 231], "return"]
    else:
        selected = [[15 - quantity, 1]] * 3
        headers, replies, deletion = [[12, 235], [1, 430]], [4, 1], [0]
        if quantity:
            balance += AMOUNTS[quantity]
            writes, prices = [balance], [AMOUNTS[quantity]]
        debits = [2468, 2478]
        if quantity not in (0, 12):
            debits.append(2467)
        cleared = [slot for item in debits for slot, value in bag.items() if value == item]
        for slot in cleared:
            del bag[slot]
        ops = [["remove"]] * len(cleared)
        if quantity == 14:
            require(not bag, "fourteen-unit capacity")
            requested, inserted, bag = [2481], [5], {5: 2481}
            ops += [["create"], ["insert"]]
        actions = [[2, ops]]
        if 2467 in bag.values():
            reopen = [[16, 1], [0, 12, 234], "return"]
    return dict(selected=selected, headers=headers, replies=replies, decline=2478 in ids,
                changes=actions, cleared=cleared, requested=requested, inserted=inserted,
                stop="return" if headers else "_rand", deletion_flags=deletion, prices=prices, writes=writes,
                post=[[[k, v] for k, v in bag.items()], [], [18, 19], 15, 20], gold=balance, reopen=reopen)


def _package(observations, scope):
    inputs = dict(cases())
    expected = {tag: _expected(ids) for tag, ids in inputs.items()}
    require(digest(observations) == digest(expected), "material observation mismatch")
    paid = [row for row in observations.values() if row["writes"]]
    summary = dict(tiers=len(AMOUNTS), inputs=len(inputs), writes=len(paid),
                   declined=sum(r["decline"] for r in observations.values()),
                   reopens=len(observations), preserved_tool_quantities=[
                       n for n in (11, 12, 13) if observations[f"tool_{n}"]["post"][0] == [[5, 2467]]],
                   carried_capacity=15 - len(inputs["carried_0"]), tested_units_per_slot=1)
    return dict(schema="stoneage.quest.request-jaruga-material.r1", carrier_sha256=CARRIER, sources=scope,
                inputs=inputs, initial_balance=99, level=15, end=[18, 19], observations=observations,
                summary=summary, limits=dict(material_acquisition=False, native_wallet=False,
                    native_inventory=False, native_flags=False, stack_semantics=False, movement=False,
                    actual_earnings=False, player_write=False, second_confirmation=False))


def private_check(root):
    root = Path(root).resolve()
    source = _scope(root)
    return _package(_observe(root), source)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "material receipt")
    return data["summary"]


def load_report():
    return _load(NAME, BLOB)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    report = private_check(args.root) if args.root else load_report()
    summary = verify(report)
    print(serialize(report if args.root else summary))
