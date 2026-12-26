"""Check new-item iteration with a projected table and synthetic allocation.

The missing definitions exercise the actual absent-entry branch. Only the
first defined lookup reaches a copy boundary. Successful creation of any
defined item is a control; no live table, grant, account or save is used.
"""
import argparse
from copy import deepcopy
import struct

from tools import stoneage_quest_request_two_inputs as q
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_first_followup_boundaries as follow
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_exchange_probe import Probe, RAM, STACK, END, digest
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_two_birth import _words

ADD = "_CHAR_loginAddItemForNew"
MAKE = "_ITEM_makeItemAndRegist"
FIND = "_CHAR_findEmptyItemBox"
LOOKUP = "_getNewplayergiveitem"
TBL = RAM + 0x1000
OBJ = RAM + 0x30000
BAG = OBJ + 0x4c0


class _Grants(Probe):
    native_functions = {ADD, LOOKUP, FIND, MAKE}

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed and name is None:
            return
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(RAM <= sp <= STACK, "frame extent")
        if name == LOOKUP:
            self.lookups.append(a)
        if name == MAKE:
            self.requests.append(a)
            if a in q.PRESENT:
                if self.mask is None:
                    return
                value = a if self.mask & (1 << q.PRESENT.index(a)) else -1
            else:
                require(a in q.CONFIGURED[:7], "unexpected creation")
                return
        elif pc in self.allowed:
            return
        elif name == "__CHAR_CHECKINDEX":
            require(c == 0, "actor")
            value = 1
        elif name == "_CHAR_getCharPointer":
            require(a == 0, "actor")
            value = OBJ
        elif name == "_memset":
            require(c == 0x780 and b == 0, "initial item")
            self.write(a, bytes(c))
            value = a
        elif name == "___getreent":
            value = RAM
        elif name == "_fprintf":
            self.misses.append(c)
            value = 0
        elif name == "_memcpy":
            require(self.mask is None and c == 0x780, "unexpected template copy")
            self.stop = "template"
            cpu.emu_stop()
            return
        elif name == "__CHAR_setItemIndex":
            require(c == 0 and d == 5 + len(self.slots) and e in q.PRESENT, "grant slot")
            self.slots.append([d, e])
            self.write(BAG + d*4, _words([e]))
            value = 1
        elif name in ("_ITEM_setWorkInt", "_CHAR_sendItemDataOne"):
            value = 1
        elif name == "_fwrite":
            self.stop = "end"
            cpu.emu_stop()
            return
        else:
            raise ValueError(str(name))
        require(ret in self.allowed, "unreviewed call")
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def test(self, table, mask):
        self.mask, self.stop = mask, None
        self.requests, self.slots, self.misses, self.lookups = [], [], [], []
        high = len(table) // 8
        require(TBL + 8*high < OBJ, "table extent")
        self.write(TBL, table)
        self.cpu.mem_write(0x61b608, _words((TBL, 0, high)))
        self.cpu.mem_write(0x61cf3c, _words([x or 0 for x in q.CONFIGURED]))
        self.write(BAG, b"\xff"*80)
        self.cpu.context_restore(self.saved)
        self.cpu.mem_write(STACK, _words((END, 0)))
        self.cpu.reg_write(self.sp, STACK)
        self.cpu.emu_start(self.entry[ADD], END, count=20000)
        require(self.stop is not None, "grant loop did not reach an observed stop")
        return [mask, self.stop, self.requests, self.misses, self.slots, self.lookups]


LOOP = "b0365a43adcc94f78f31f49571dcbce645fe0d8d624a233e887f120b15f40f8e"
CONTACTS = "3562aff0e3c03836158ad5a092652dcedb68d5264f56b16b6e3b86700479a9ff"


def _capacity(actor, scripts, draft, ids, origin):
    actor.bind(draft)
    bag, work = actor.start(q.Start(ids, field17=60))
    rows = []

    def contact(path, current, carry):
        trace, post, fields = q.talk(actor, scripts[path], current, carry, decline=True)
        rows.append(q.compact(trace))
        return post, fields

    for site in first.ORDER:
        bag, work = contact(first.PATHS[site], bag, work)
    for order in ((61, 62), (174,)):
        actor.start(q.Start((*ids, 2427), end=(1,), field17=60))
        post = dict(bag)
        require(actor.state(post) == rows[2]["post"], "wrong post-1 branch")
        for site in order:
            post, _ = contact(follow.PATHS[site], post, {})
    return [origin, rows]


def _measure(root):
    q._check(q._stock(root), q.birth.report()["drafts"], q.report()["cases"])
    table = q.checked(root, "data/itemset.txt", q.EXPECTED["data/itemset.txt"])
    ids = set(q.parse_items(table)[0])
    require(len(ids) == 13252 and max(ids) == 22238, "changed table extent")
    projected = b"".join(_words((int(i in ids), 0)) for i in range(max(ids)+1))
    raw, scripts = q.sources(root, [*first.PATHS.values(), *(follow.PATHS[n] for n in (61, 62, 174))])
    fn = q.symbols(raw)
    probe = _Grants(raw, fn)
    # Keep aggregate results only. No original pointers or item text are saved.
    loops = [probe.test(projected, mask) for mask in (None, *range(64))]
    require(digest(loops) == LOOP, "unexpected allocation chronology")
    held = tuple(n for slot, n in loops[-1][4])
    actor = q._Actor(raw, fn)
    actor.allowed_flags = frozenset({1, 6, 17, 87})
    cases = []

    def inspect(i, draft):
        if i in (2, 3):
            cases.append(_capacity(actor, scripts, draft, held, i+1))

    q.birth._check(q.birth._measure(root, inspect))
    return loops, cases


def _sequence():
    lookups = [n for n in range(13) for _ in range(2)] + [13, 14]
    absent = list(q.CONFIGURED[:7])
    rows = [[None, "template", absent + [q.PRESENT[0]], absent, [], lookups[:16]]]
    for mask in range(64):
        ids = [n for i, n in enumerate(q.PRESENT) if mask & (1 << i)]
        slots = [[5+i, n] for i, n in enumerate(ids)]
        rows.append([mask, "end", list(q.CONFIGURED[:13]), absent, slots, lookups])
    return rows


def _contacts():
    prefix = [[5+i, n] for i, n in enumerate(q.PRESENT)]
    route = deepcopy(first.load_report()["observations"]["route"])
    for number in (6, 17):
        item = number == 17
        route.append(dict(selected=[[2 if not item else 1, 1]]*2 + [None], headers=[[12, 234], [1, 231]],
                          replies=[4, 1], decline=True, stop="return", cleared=[],
                          changes=[[1, ([["create"], ["insert"]] if item else []) + [["take", number]]]],
                          requested=[2505] if item else [], inserted=[6] if item else [],
                          post=[[[5, 2427]] + ([[6, 2505]] if item else []), [number], [1], 1, 20]))
        if not item:
            route.append(follow._grant(0, 2))
    for r in route:
        for field in ("cleared", "inserted"):
            r[field] = [k + len(prefix) for k in r[field]]
        r["post"][0] = prefix + [[k+len(prefix), n] for k, n in r["post"][0]]
        r["post"][-1] = 60
    return [[b, deepcopy(route)] for b in (3, 4)]


def _check(loops, cases):
    require(digest(loops) == LOOP and digest(cases) == CONTACTS, "different slot or follow-up")
    require(loops[0][1] == "template" and not loops[0][4] and len(loops) == 65
            and all(r[3] == list(q.CONFIGURED[:7]) for r in loops), "different failure boundary")
    counts = [sum(len(r[4]) == n for r in loops[1:]) for n in range(7)]
    return dict(missing=loops[0][3], first_copy=loops[0][2][-1], success_counts_by_occupied=counts,
                all_six_slots=loops[-1][4], contacts=cases)


def report(root=None):
    public = _sequence(), _contacts()
    actual = _measure(q.Path(root).resolve()) if root is not None else public
    require(serialize(actual) == serialize(public), "different original result")
    return dict(schema="stoneage.quest.request-two-starter.r1", source_sha256=q.birth.EXE_EXPECTED_SHA,
                draft_sha256=q.birth.OBS, settings_sha256=q.ITEMS, loop_sha256=LOOP,
                contacts_sha256=CONTACTS, **_check(*actual),
                limits=dict(live_table_loaded=False, grant_verified=False, native_save=False,
                            actual_inventory=False, live_walk=False, battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=q.Path)
    print(serialize(report(cli.parse_args().root)))
