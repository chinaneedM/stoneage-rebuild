"""Drive event 2 directly from a private in-memory creation draft.

Only the integer getter uses the draft. The inventory, item callbacks,
event flags and answers are fixtures. Only the local birth approaches are
candidates for the temporary progress test. Do not export draft bytes.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_two_birth as birth
from tools import stoneage_quest_request_collection_sources as stock
from tools import stoneage_quest_request_two_windows as win
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, parse_table, parse_items
from tools.stoneage_quest_exchange_probe import RAM, SIZE, PERSON, symbols, digest
from tools.stoneage_quest_request_probe import Start, sources, talk, compact
from tools.stoneage_quest_request_relay import serialize

CONFIGURED = (*range(2993, 3000), 3666, 3678, 3696, 3708, 3726, 3738, None, None)
PRESENT = CONFIGURED[7:13]
BAGS = {"empty": (), "six": PRESENT}
OBS = "f4b0cae2ed638c4989efea349531dc4324ff0ed0063adbb3a83a6c35afb0bc5e"
ITEMS = "6c9d1c5f3d90b87d0a697912f8e203a90d01889278649017ded49c47eb72ac4e"


def _stock(root):
    setup = checked(root, "setup.cf", EXPECTED["setup.cf"])
    birth.check_setup(setup)
    keys = [f"ITEM{i}".encode() for i in range(1, 16)]
    values = birth._values(setup, keys)
    require(tuple(values[k] for k in keys) == CONFIGURED, "different item settings")
    raw = checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    physical = parse_table(raw)
    defined = parse_items(raw)[0]
    require(all(n not in physical and n not in defined for n in CONFIGURED[:7])
            and all(n in defined and not physical[n]["marked"] for n in PRESENT), "different item definitions")
    return [[n, physical[n]["line"], physical[n]["sha256"]] for n in PRESENT]


class _Actor(win.branch.BranchProbe):
    # Let the original integer getter read the draft on each relevant call.
    native_functions = win.branch.BranchProbe.native_functions | {birth.GET}
    fixture_gold = birth.LIMIT
    allowed_flags = frozenset((2,))

    def __init__(self, raw, functions):
        from unicorn import UC_PROT_READ
        super().__init__(raw, functions)
        self.base_actor = RAM + SIZE
        self.cpu.mem_map(self.base_actor, 0x48000, UC_PROT_READ)
        self.cpu.mem_write(0x6c63f0, birth._words((self.base_actor,)))

    def bind(self, draft):
        require(len(draft) == 0x24a4, "draft size")
        self.cpu.mem_write(self.base_actor + PERSON * len(draft), draft)

    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) == birth.GET:
            ret, actor, field = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp), 12))
            if field in (8, 9, 17, 30):
                require(ret in self.allowed and actor == PERSON, "wrong draft owner")
                self.fields.add(field)
                return
        return super().visit(cpu, pc, size, user)


def _measure(root):
    definitions = _stock(root)
    raw, scripts = sources(root, win.PATHS.values())
    actor = _Actor(raw, symbols(raw))
    cases = []

    def inspect(i, draft):
        actor.bind(draft)
        for name, ids in BAGS.items():
            hits = []
            for origin in win.PATHS:
                bag, work = actor.start(Start(ids, field17=60))
                result, post, _ = actor.stage(scripts[win.PATHS[origin]], bag, work)
                require(result["fields"] == [8, 30] and post == bag and result["ops"] == [],
                        "opening fields or effect")
                if result["header"] is not None:
                    hits.append(origin)
                else:
                    require(result["stop"] == "_rand" and win._selected(result) == [-1, -1],
                            "unexpected alternate stop")
            origin, = hits
            target = win.OTHER[origin]
            attempts = []
            for fresh in (False, True):
                bag, work = actor.start(Start(ids, field17=60))
                pair = []
                for site in (origin, target):
                    trace, bag, work = talk(actor, scripts[win.PATHS[site]], bag, {} if fresh else work,
                                            decline=True)
                    pair.append(dict(compact(trace), fields=[p["fields"] for p in trace["phases"]]))
                attempts.append(pair)
            require(attempts[0] == attempts[1], "work reset changed delivery")
            cases.append(dict(birth=i+1, bag=name, origin=origin, target=target, pair=attempts[0]))

    drafts = birth._check(birth._measure(root, inspect))
    return definitions, drafts, cases


def _expected(drafts):
    rows = []
    for d in drafts:
        value = d["field30"]
        origin, target = win.branch.ORDERS[value]
        group = 1 if value in (1, 2) else 2
        for name, ids in BAGS.items():
            issued, returned = win.hand.ITEM[origin], win.hand.ITEM[target]
            active = Start(ids + (issued,), (2,), field17=d["field17"])
            done = Start(ids + (returned,), end=(2,), field17=d["field17"])
            slot = 5+len(ids)
            a = win.hand._request(group, issued, active, slot)
            b = win.hand._delivery(returned, done, [slot])
            rows.append(dict(birth=d["birth"], bag=name, origin=origin, target=target,
                             pair=[dict(a, fields=[[8, 30], [8, 30], []]), dict(b, fields=[[], [], []])]))
    return rows


def _check(definitions, drafts, cases):
    require(serialize(drafts) == serialize(birth.report()["drafts"])
            and digest([CONFIGURED, definitions]) == ITEMS,
            "different creation evidence")
    shard = stock._load(stock.index.SHARD, stock.index.PINS[stock.index.SHARD])
    rows = [r[:3] for r in shard["rows"] if r[0] in CONFIGURED[:13]]
    require([(n, a) for n, a, b in rows if b and a != b] == [(n, sha) for n, _, sha in definitions]
            and len(rows) == len(PRESENT), "alternate-table discrepancy")
    expected = _expected(drafts)
    require(digest(expected) == OBS and serialize(cases) == serialize(expected), "draft or contact changed")
    return cases


def report(root=None):
    if root is not None:
        definitions, drafts, cases = _measure(Path(root).resolve())
    else:
        definitions = [list(v) for v in DEFINED]
        drafts = birth.report()["drafts"]
        cases = _expected(drafts)
    return dict(schema="stoneage.quest.request-two-inputs.r1", actor_sha256=birth.OBS, cases_sha256=OBS,
                settings_sha256=ITEMS, table_sha256=EXPECTED["data/itemset.txt"][1],
                configured=CONFIGURED, present=definitions, absent=CONFIGURED[:7],
                cases=_check(definitions, drafts, cases),
                limits=dict(actual_starting_inventory=False, actual_creation=False, native_save=False,
                            walked=False, live_presence=False, player_write=False))


DEFINED = [[3666, 2744, 'c9b248f18ea0c789faf47f3629ae96ac452b246c43b18a29e8fe9fc896190d52'],
 [3678, 2756, 'f1b6df043259a4156345f7c06289babadb902c36b91ebdc2379e29cdc440354c'],
 [3696, 2774, '5a29ad9dd43f103b2a85af84224a91c2dd10ff5b4eccd4afcb404dbcf7ec42cf'],
 [3708, 2786, 'a7ea9654d6a8fced0cc98e6ebb575932d11a46e5b2904831baa6adf184065d03'],
 [3726, 2804, 'c4d27cc3c07b104d43e2fc3a7c51c41f5b3c80e0ea41f6eb978cfc026c7cdee1'],
 [3738, 2816, 'f0133b7f2c9e358ebc58fc8983183fd4a54981a0112f49f9768ad1cbf805653c']]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
