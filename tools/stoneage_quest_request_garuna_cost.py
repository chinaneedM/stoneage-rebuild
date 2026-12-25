"""Finite, independently funded Q11 callbacks. No player wallet or live purchases."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_exchange_handoff as handoff
from tools import stoneage_quest_request_garuna as base
from tools.stoneage_quest_exchange_audit import CARRIER, REPORTS, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import Start, checked, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize


NAME = "STONEAGE-QUEST-REQUEST-GARUNA-COST-20261225.json"
BLOB = "2d6d05faa50835a87bf53a352e033c617b6829cf"
PRICES = {2: (1200, 2414), 5: (1200, 2414), 7: (3000, 2504), 8: (3000, 2503)}
PATHS = {n: f"giiru/event/garunaev{n}" for n in (*PRICES, 3, 6)}
LIMITS = dict(earned_funds=False, movement=False, native_wallet=False, native_inventory=False,
              native_flag_writes=False, rollback_observed=False, production_write=False,
              player_reward=False, official_deployment=False)


class CostProbe(base.GarunaProbe):
    """Capture just the integer display for the four reviewed requests."""

    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) == "_sprintf":
            sp = cpu.reg_read(self.sp)
            ret, dest, fmt, value = struct.unpack("<4I", cpu.mem_read(sp, 16))
            if value == self.price and value in (1200, 3000):
                require(ret in self.allowed and re.findall(rb"%[0-9]*[A-Za-z]", self.string(fmt)) == [b"%d"],
                        "unexpected fixed price format")
                self.prices.append(value)
                self.write(dest, b"\0")
                cpu.reg_write(self.ax, 0)
                cpu.reg_write(self.sp, sp + 4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)

    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        if self.price == 0:
            return super().stage(script, bag, work, header, reply, fault)
        before = self.gold
        row, post, work = self.step(script, bag, work, header, reply, fault)
        if header == [0, 12, 234] and reply == 4:
            require((not row["writes"] and not row["prices"] and self.gold == before)
                    or (row["writes"] == [self.gold] and row["prices"] == [self.price]
                        and self.gold == before - self.price), "unexpected debit")
        else:
            require(not any((row["writes"], row["prices"], self.ops)) and self.gold == before
                    and post == bag, "unconfirmed cost")
        row.update(ops=self.ops, state=self.state(post))
        return row, post, work


def inputs():
    for n, (price, item) in PRICES.items():
        a, b = (23 if n in (2, 7) else 24), (25 if n in (2, 8) else 26)
        part = 2504 if b == 25 else 2503
        ids = (part,) if item == 2414 else (2414, part)
        for tag, gold in (("low", 99), ("short", price - 1), ("exact", price), ("extra", price + 1),
                          ("factory", price), ("insert", price), ("full", price), ("held", price),
                          ("early", price), ("zero", price)):
            bag = ((2479,) * 15 if tag == "full" else ids + (item,) if tag == "held" else ids)
            yield n, tag, gold, bag, (a,) if tag == "early" else (a, b)


def _row(trace, gold):
    row = compact(trace)
    stages = trace["phases"]
    row.update(gold=gold, reads9=[i for i, p in enumerate(stages) if 9 in p["fields"]],
               **{k: [x for p in stages for x in p[k]] for k in ("writes", "prices", "deletion_flags")})
    return row


def _measure(probe, scripts):
    trials, links = [], []
    for n, tag, gold, ids, flags in inputs():
        probe.price = PRICES[n][0]
        probe.fixture_gold = gold
        probe.sentinel_result = int(tag != "zero")
        trace, _, _ = talk(probe, scripts[PATHS[n]], *probe.start(Start(ids, (), flags, 31)),
                           fault=tag if tag in ("factory", "insert") else None,
                           decline=tag != "early" and not (tag == "held" and n in (2, 5)))
        trials.append(_row(trace, probe.gold))
    # Keep the measured bag, flags, work area and wallet between these two calls.
    probe.sentinel_result = 1
    for a, b in base.CASES:
        n, dest = (8 if b == 25 else 7), (3 if a == 23 else 6)
        probe.price = probe.fixture_gold = 3000
        bag, work = probe.start(base.states(a, b)[-1])
        buy, bag, work = talk(probe, scripts[PATHS[n]], bag, work, decline=True)
        first = _row(buy, probe.gold)
        probe.price = 0
        probe.fixture_gold = probe.gold
        swap, _, _ = talk(probe, scripts[PATHS[dest]], bag, work, decline=True)
        links.append([first, _row(swap, probe.gold)])
    return dict(trials=trials, links=links)


def private_check(root):
    root = Path(root).resolve()
    raw, scripts = sources(root, PATHS.values())
    q = _report("11")
    ref, = (r for r in q["source_files"] if r["path"] == base.CREATE)
    data = checked(root, "data/npc/" + base.CREATE, (ref["bytes"], ref["sha256"]))
    blocks = list(iter_blocks(root / "data/npc" / base.CREATE))
    for n in PATHS:
        row = q["source_creates"][n - 1]
        entries = blocks[n - 1]
        fields = dict(entries)
        require(sha256(data[row["start_byte"]:row["end_byte"]]).hexdigest() == row["block_sha256"]
                and len(fields) == len(entries) and int(fields[b"time"]) == 0 and int(fields[b"createnum"]) == 1
                and fields[b"enemy"] == b"changeevent|file:" + PATHS[n].encode(),
                "cost CREATE hash")
    return collect(_measure(CostProbe(raw, symbols(raw)), scripts))


def source_scope():
    """Pin both the quoted prices and the independent debit discrepancy."""
    q = _report("11")
    prior = handoff.load_report()
    rows = []
    for n, path in PATHS.items():
        create = q["source_creates"][n - 1]
        source, = (r for r in q["source_event_scripts"] if r["path"] == path)
        event = source["events"][0]
        require(create["file"] == base.CREATE and create["ordinal"] == n - 1
                and create["parameter_references"] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", source["sha256"]]]
                and event["ordinal"] == 0 and event["event_number"] == -1, "cost reference")
        if n in PRICES:
            price, item = PRICES[n]
            test = "&ITEM!=2414" if item == 2414 else ""
            cmd, = event["commands"]
            require(event["type"] == "REQUEST" and event["event"] == f"ENDEV=25{test},ENDEV=26{test}"
                    and event["other_numeric_controls"] == [dict(name="DelStone", value=price)]
                    and cmd["name"] == "GetItem" and cmd["operands"] == [dict(item_id=item, explicit_quantity=None)],
                    "quoted cost")
        else:
            price, item = 0, 2506
            window, = (w for w in prior["windows"] if w["path"] == path and w["ordinal"] == 0)
            baseline, = (handoff._fields(r) for r in window["original"] if r[0] == "baseline")
            debit, grant = event["commands"]
            require(event["type"] == "ACCEPT" and not event["other_numeric_controls"]
                    and event["event"] == "ITEM=2503&ITEM=2504&ITEM=2414"
                    and debit["name"] == "DelItem" and debit["operands"] ==
                    [dict(item_id=i, explicit_quantity=1) for i in (2503, 2504)]
                    and grant["name"] == "GetItem" and grant["operands"] == [dict(item_id=2506, explicit_quantity=None)]
                    and baseline["deletion_flags"] == [0] and not baseline["cleared"]
                    and baseline["post"] == [[5, 2414], [6, 2503], [7, 2504], [8, 2506]]
                    and handoff._fields(window["break_control"])["cleared"] == [6, 7], "prior debit contrast")
        rows.append([n, create["floor"], *create["borncorner_raw"][:2], create["block_sha256"],
                     event["block_sha256"], source["sha256"], price, item])
    route = base.load_report()
    for a, b in base.CASES:
        post = route["observations"]["routes"][f"{a}-{b}"][-1]["post"]
        require(route["controlled_balance"] == 99 and post == base._post(base.states(a, b)[-1])
                and post == [[[5, 2414], [6, 2504 if b == 25 else 2503]], [], [a, b], 31, 20],
                "handoff starting state")
    return dict(q11=REPORTS["11"], rows=rows, handoff_sha256=digest(prior), route_blob=base.BLOB)


def _expected(n, tag, gold, ids, flags):
    price, item = PRICES.get(n, (0, 2506))
    branch = flags[-1] - 24
    early, has = tag == "early", tag == "held" and item == 2414
    swap = not price
    shapes = [[32, 234], [12, 234]] if item == 2414 else [[12, 234]]
    phase = len(shapes)
    checks = [[0, branch]] + ([None] if item == 2414 else []) + [[0, branch]]
    if swap:
        shapes, checks, phase = [[32, 235], [12, 235], [1, 430]], [[0, 1], None, [0, 1], [0, 1]], 3
    elif early and item != 2414:
        shapes, checks = [], [[-1, -1]]
    elif early or has:
        shapes, checks = [[4, 231]], [[5, 1] if early else [1, branch], None]
    elif tag not in ("factory", "insert"):
        shapes += [[1, 231]]
        checks.append(None)
    read = bool(price) and not (early or has or len(ids) == 15)
    paid = read and gold >= price
    created = paid or swap
    inserted = created and tag not in ("factory", "insert")
    ops = [["create"]]
    if tag != "factory":
        ops.append(["insert"])
    if inserted and paid:
        ops.append(["take", -1])
    after = gold - price if paid else gold
    bag = [list(x) for x in enumerate(ids, 5)]
    if inserted:
        bag.append([5 + len(ids), item])
    return dict(headers=shapes, selected=checks, replies=[4 if m == 12 else m for m, _ in shapes],
                decline=not (early or has), stop="return" if shapes else "_rand",
                changes=[[phase, ops]] if created else [], cleared=[],
                requested=[item] if created else [], inserted=[5 + len(ids)] if inserted else [],
                reads9=[phase] if read else [], prices=[price] if paid else [], writes=[after] if paid else [],
                gold=after, deletion_flags=[0] if swap else [], post=[bag, [], list(flags), 31, 20])


def _validate(obs):
    cases = list(inputs())
    expected = [_expected(*spec) for spec in cases]
    links = []
    for a, b in base.CASES:
        n, dest = (8 if b == 25 else 7), (3 if a == 23 else 6)
        ids = (2414, 2504 if b == 25 else 2503)
        first = _expected(n, "exact", 3000, ids, (a, b))
        second = _expected(dest, "handoff", first["gold"], tuple(v for _, v in first["post"][0]), (a, b))
        links.append([first, second])
    require(digest(obs) == digest(dict(trials=expected, links=links)), "price observations")
    return dict(sites=len(PRICES), trials=len(expected), independently_funded=len(links), handoffs=len(links),
                near_threshold_rejections=sum(t == "short" and not row["writes"]
                                              for (_, t, *_), row in zip(cases, expected, strict=True)),
                charged_no_insertion=sum(bool(r["writes"]) and not r["inserted"] for r in expected),
                retained_inputs=sum(not r["cleared"] and r["inserted"] == [8] for _, r in links),
                available=99, missing_part_cost=3000, shortfall=3000 - 99, replacement_cost=1200)


def collect(obs):
    return dict(schema="stoneage.quest.request-garuna-cost.r1", carrier_sha256=CARRIER, limits=LIMITS.copy(),
                sources=source_scope(), inputs=list(inputs()), observation=obs, summary=_validate(obs))


def verify(data):
    require(digest(data) == digest(collect(data["observation"])), "cost evidence")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "cost receipt")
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
