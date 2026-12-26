"""Numeric 10202 reply, movement and occupancy observations in isolated PC memory.

The two probes share only checked numbers. One owns the parameter and window
work fields. The other owns an independent item fixture, a single active draft
and a miniature object list. No user save, world, client or service is used.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_recheck as check
from tools import stoneage_quest_request_gate_walks as walks
from tools import stoneage_quest_request_ticket_inventory as inv
from tools import stoneage_quest_request_ticket_service as prior
from tools import stoneage_quest_request_two_birth as birth
from tools.stoneage_quest_exchange_audit import NPC as CATALOGUE, read, require
from tools.stoneage_quest_exchange_probe import NPC, PERSON, Probe, RAM, SIZE, digest
from tools.stoneage_quest_request_relay import serialize

WARP, MOVE, VALID = "__CHAR_warpToSpecificPoint", "__MAP_objmove", "_MAP_IsValidCoordinate"
WORK, FLAG = "__CHAR_getWorkInt", "__CHAR_getFlg"
FLOOR, WIDTH, HEIGHT = 10202, 40, 60
A, DRAFT = inv.ACTOR, inv.starter.OBJ
# Separate non-executable arena for one floor, object indices and linked cells.
INDEX = RAM + SIZE
DESC, OBJECT, GRID, NODE = [INDEX+k for k in (0xa000, 0xa200, 0xb000, 0xe000)]
GATES = (((10202, 22, 28), (10202, 21, 33)), ((10202, 22, 32), (10202, 21, 27)))
# Object 1 belongs to the draft. The other identifiers are list sentinels.
LISTS = {"single": ([1], []), "head": ([1, 2], []), "tail": ([2, 1], []),
         "middle": ([2, 1, 3], []), "shared_target": ([1], [2, 3]),
         "empty_source": ([], []), "foreign_source": ([2, 3], [])}
OBS = "91d57e9927d01e59d74bb296b39bc5fe712f6f1c9b537c1baf849a0e64bfc2c6"


def _cell(p):
    require(p[0] == FLOOR and 0 <= p[1] < WIDTH and 0 <= p[2] < HEIGHT, "outside diagnostic floor")
    return p[2]*WIDTH + p[1]


def _pointer(n):
    return NODE + (n-1)*8 if n else 0


def _layout(start, target, left, right):
    heads, nodes = [0]*(WIDTH*HEIGHT), [[n, 0] for n in (1, 2, 3)]
    require(start != target and len(set(left+right)) == len(left+right)
            and all(type(n) is int and 1 <= n <= 3 for n in left+right), "invalid test objects")
    for p, chain in ((start, left), (target, right)):
        if chain:
            heads[_cell(p)] = _pointer(chain[0])
            for a, b in zip(chain, chain[1:]):
                nodes[a-1][1] = _pointer(b)
    return birth._words(heads), birth._words([v for node in nodes for v in node])


class _Movement(inv._Sender):
    item_changes = ((59, 1, 0),)
    native_functions = inv._Sender.native_functions | {
        WARP, MOVE, VALID, WORK, FLAG, "__CHAR_setWorkInt", "__CHAR_setWorkChar",
        "__CHAR_setInt", "__CHAR_setFlg", "_OBJECT_getType",
    } | {"_OBJECT_"+op+field for op in ("get", "set") for field in ("Floor", "X", "Y")}

    def visit(self, cpu, pc, size, user):
        if not getattr(self, "moving", False):
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        sp = cpu.reg_read(self.sp)
        if pc == self.follow:
            self.moved = cpu.reg_read(self.ax)
            self.follow = None
        if name:
            self.tally[name] += 1
        if pc in self.allowed:
            if name == MOVE:
                ret, _, _, obj, *coords = struct.unpack("<10I", cpu.mem_read(sp, 40))
                require(ret in self.allowed and obj == 1 and coords == list(self.start_cell+self.goal),
                        "different object move")
                self.follow = ret
            return
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected movement caller")
        value = 0
        if name in ("_strlen", "_strcpy", "___getreent", "_fprintf"):
            return Probe.visit(self, cpu, pc, size, user)
        if name in ("_ENCOUNT_getEncountPercentMin", "_ENCOUNT_getEncountPercentMax"):
            require(a == A and (b, c, d) == self.goal, "unexpected encounter query")
            value = 0xffffffff  # no supplied encounter data
        elif name == "_CHAR_makeStatusString":
            require(a == A and not self.string(0x594df1), "status fixture")
            value = 0x594df1
        elif name == "_CHAR_sendCDArroundChar_Main":
            require((a, b, c) == self.start_cell and (d, e) == (1, 1), "wrong departure")
        else:
            require(name in ("_CHAR_sendCToArroundCharacter", "_CAflush", "_CHAR_sendArroundCharaData",
                             "_MAP_sendArroundChar", "_CHAR_checkEffect") and a == 1,
                    "unexpected movement dependency")
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def initialize(self, draft):
        receipt = self.grants(draft, "normal")
        require(receipt["extra"] == [[2427, 8, 11], [2422, 9, 12]], "different fixture")
        self.attach_floor()

    def attach_floor(self):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        cpu = self.cpu
        cpu.mem_map(INDEX, 65536, UC_PROT_READ | UC_PROT_WRITE)
        for p, v in ((0x616638, FLOOR), (0x616628, INDEX), (0x6165f8, DESC), (0x5ab250, OBJECT)):
            cpu.mem_write(p, birth._words([v]))
        cpu.mem_write(INDEX, b"\xff"*(FLOOR*4) + birth._words([0]))
        cpu.mem_write(DESC, birth._words([FLOOR, WIDTH, HEIGHT]))
        cpu.mem_write(DESC+0x54, birth._words([GRID]))
        cpu.mem_write(OBJECT+296, birth._words([1]))
        self.write(DRAFT+0x1f74+70*4, birth._words([1]))
        self.initial = bytes(cpu.mem_read(DRAFT, 0x24a4))
        require(self.invoke(birth.GET, A, 54) == 1 and self.invoke(WORK, 0, 0, A, 70) == 1
                and self.invoke(FLAG, 0, 0, A, 12) == 0, "different draft kind")

    def bag(self):
        result = {}
        for slot in range(20):
            h = self.invoke(inv.GET, 0, 0, A, slot)
            if h != inv.EMPTY:
                require(0 < h < self.capacity, "item handle")
                result[slot] = self.invoke(inv.factory.READBACK, 0, 0, h, 0)
        require(result == dict(enumerate(inv.IDS, 5)), "inventory changed")
        return result

    def setup(self, start, target, mode):
        self.start_cell, self.goal, self.mode = start, target, mode
        self.write(DRAFT, self.initial)
        self.write(DRAFT+20, birth._words([*start, 2]))
        self.cpu.mem_write(OBJECT+296+0x118, birth._words([start[1], start[2], start[0]]))
        heads, nodes = _layout(start, target, *LISTS[mode])
        self.cpu.mem_write(GRID, heads)
        self.cpu.mem_write(NODE, nodes)
        self.before = bytes(self.cpu.mem_read(DRAFT, len(self.initial)))
        require(self.coords() == (start, start), "actor and object disagree at start")

    def coords(self):
        actor = tuple(self.invoke(birth.GET, A, k) for k in (4, 5, 6))
        obj = tuple(self.invoke("_OBJECT_get"+f, 1) for f in ("Floor", "X", "Y"))
        return actor, obj

    def execute(self, destination):
        self.tally, self.follow, self.moved = Counter(), None, None
        self.moving = True
        try:
            rc = self.invoke(WARP, 0, 0, A, *destination)
        finally:
            self.moving = False
        counts = self.tally
        require(counts[WARP] == counts[VALID] == 1 and self.follow is None, "unbalanced calls")
        left, right = LISTS[self.mode]
        flag = self.invoke(FLAG, 0, 0, A, 12)
        actor, obj = self.coords()
        now = bytes(self.cpu.mem_read(DRAFT, len(self.initial)))
        if destination != self.goal:
            require(rc == 0 and self.moved is None and counts[MOVE] == 0 and flag == 0
                    and actor == obj == self.start_cell and now == self.before, "invalid target changed actor")
        else:
            require(counts[MOVE] == counts["_CHAR_sendCDArroundChar_Main"] == 1
                    and counts["__CHAR_setInt"] == 3 and self.moved in (0, 1)
                    and counts["_fprintf"] == 2*(1-self.moved), "unverified list update")
            require(now[:20] == self.before[:20] and now[32:0x4bd] == self.before[32:0x4bd]
                    and now[0x4bd] == self.before[0x4bd] | 16 and now[0x4be:] == self.before[0x4be:],
                    "other draft changes")
            if self.moved == 1:
                left = [n for n in left if n != 1]
                right = [*right, 1]
        heads, nodes = _layout(self.start_cell, self.goal, left, right)
        require(bytes(self.cpu.mem_read(GRID, len(heads))) == heads
                and bytes(self.cpu.mem_read(NODE, len(nodes))) == nodes, "unexpected occupancy")
        return dict(warp=rc, moved=self.moved, actor=list(actor), obj=list(obj), flag12=flag,
                    source_chain=left, target_chain=right)

    def readback(self, raw, functions, table):
        """Round trip the actor alone. The object grid is external to the actor."""
        draft = bytes(self.cpu.mem_read(DRAFT, len(self.initial)))
        self.prepare(DRAFT)
        try:
            require(self.invoke(inv.codec.ENC, DRAFT) == inv.codec.OUT and self.counts[inv.codec.PACK] == 8
                    and self.counts["_fopen"] == 1, "writer calls")
            lines = self.string(inv.codec.OUT).splitlines(keepends=True)
            require(len(lines) == 148 and [v.partition(b"=")[0] for v in lines[-8:]] ==
                    [b"item%d" % i for i in range(5, 13)], "item slots")
            original = self.items_at_slots()
        finally:
            self.ready = False
        reader = inv.codec._Codec(raw, functions, table)
        data, held = reader.decode(lines, "original")
        require(data[:508] == draft[:508] and data[0x4bc:0x4bf] == draft[0x4bc:0x4bf]
                and len(held) == reader.counts[inv.codec.UNPACK] == reader.counts[inv.factory.REGISTER] == 8,
                "different actor readback")
        require({k: v[0] for k, (_, v) in held.items()} == self.bag(), "different slot or item")
        for k, (_, values) in held.items():
            changes = [(n, a, b) for n, (a, b) in enumerate(zip(original[k][1], values, strict=True)) if a != b]
            require(tuple(changes) == self.item_changes, "different item readback")
        return [list(struct.unpack_from("<3I", data, 20)), (data[0x4bd] >> 4) & 1, len(held)], b"".join(lines)


ITEM_CHECK = "__ITEM_CHECKINDEX"


class _Callback(check._Recheck):
    expected_gold = birth.LIMIT

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name not in (VALID, WARP, "__CHAR_CHECKINDEX", inv.GET,
                                             ITEM_CHECK, inv.factory.READBACK):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        require(ret in self.allowed and not self.changed, "unreviewed callback")
        # Forward reads to the very inventory whose movement is under test.
        # PERSON and A denote the same draft at distinct local array indices.
        if name == inv.GET:
            require(c == PERSON and d == 5+len(self.visited) and d <= 12, "wrong slot request")
            self.visited.append(d)
            value = self.motion.invoke(inv.GET, 0, 0, A, d)
            require(value == d-3, "different item handle")
        elif name == ITEM_CHECK:
            require(self.visited and c == self.visited[-1]-3, "wrong checked handle")
            value = self.motion.invoke(ITEM_CHECK, 0, 0, c)
            require(value == 1, "inactive control item")
        elif name == inv.factory.READBACK:
            require(self.visited and c == self.visited[-1]-3 and d == 0, "wrong item read")
            value = self.motion.invoke(inv.factory.READBACK, 0, 0, c, d)
            require(value == inv.IDS[c-2], "unexpected gate item")
            self.slot_ids.append(value)
        elif name == VALID:
            require((a, b, c) == self.motion.goal and self.coordinate is None, "wrong gate destination")
            self.coordinate = [a, b, c]
            value = self.motion.invoke(VALID, a, b, c)
            require(value == 1, "target outside observed floor")
        elif name == WARP:
            require(c == PERSON and [d, e, f] == self.coordinate == self.expected and self.result is None
                    and self.trace == [(check.DISTANCE, 1), (check.PREDICATE, 1), (check.ACTION, 1)]
                    and self.visited == list(range(5, 13)) and tuple(self.slot_ids) == inv.IDS, "unverified reply")
            self.result = self.motion.execute((d, e, f))
            value = self.result["warp"]
        else:
            require(c == NPC and self.result is not None, "different post-move actor")
            self.post += 1
            value = 1  # the fixed NPC remains in this synthetic dialogue
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def trial(self, k, gate, script, motion, mode):
        self.motion, self.result, self.post = motion, None, 0
        stand = check._stands(gate["source"])[0]
        motion.setup(stand[:3], tuple(gate["target"]), mode)
        held = tuple(motion.bag().items())
        self.slot_ids = []
        require(held == check.HELD and self.talk(gate, script, stand, held) == 12
                and self.opened == (stand, held, 12, tuple(gate["source"]))
                and tuple(self.slot_ids) == inv.IDS and self.visited == list(range(5, 13)), "fresh opening")
        self.slot_ids = []
        self.opened = None
        self._start(script, stand, held, self.work)
        self.invoke("_NPC_WarpManWindowTalked", NPC, PERSON, 271, 4, 0)
        require(self.boundary == "return" and self.post == 1 and not self.removed and not self.ended
                and not self.added and self.amount is None and self.work ==
                {(PERSON, 87): 2, (PERSON, 96): 0, (PERSON, 89): 0xffffffff}, "unexpected reply effects")
        require(tuple(motion.bag().items()) == held and
                [motion.invoke(birth.GET, A, field) for field in (9, 30, 59)] ==
                [self.expected_gold, 1 << (self.origin-1), self.origin-1], "different inventory or origin")
        return dict(birth=self.origin, gate=k, mode=mode, start=list(stand[:3]),
                    target=gate["target"], **self.result)


BAD = ((FLOOR, WIDTH, 27), (FLOOR, 21, HEIGHT), (10201, 21, 27))


def _scripts(root):
    rows, actors, edges, facts = prior.crossing._sources()
    files = {r[0]: tuple(r[1:3]) for r in read(CATALOGUE)["source_files"]}
    profile = walks.home.path.parse_mapset_collision_profile(
        prior.checked(root, "data/map/mapset.txt", (898336, walks.home.walk.MAPSET)))
    spec = walks.MAPS[FLOOR]
    grid = walks.home.path._Grid(root, FLOOR, profile.images, actors, spec=spec)
    require(spec[1:3] == (WIDTH, HEIGHT) and
            prior.crossing._regions(grid, edges) == prior.crossing.SAMPLES["regions"], "gate regions")
    scripts = []
    for k, (gate, (source, dest)) in enumerate(zip(facts["gates"], GATES, strict=True)):
        row = rows["genout/10200npc.create", k]
        (name, _, pin), = row[15]
        require(tuple(gate["source"]) == source and tuple(gate["target"]) == dest and row[10] == 6
                and gate["sha256"] == files[name][1] == pin
                and grid.free((source[1]-1, source[2])) and grid.free(dest[1:]), "gate binding")
        prior.checked(root, "data/npc/"+name, files[name])
        script = prior.merge_file(root / "data/npc" / name)
        require(len(script) < 4096 and b"\0" not in script, "script extent")
        scripts.append((gate, script))
    return scripts


def _measure(root):
    scripts = _scripts(root)
    raw, functions, table, drafts = inv._sources(root)
    rows, pairs, rejected = [], [], []
    for i in (3, 4):
        m = _Movement(raw, functions, table)
        m.initialize(drafts[i])
        dialogue = _Callback(raw, functions, drafts[i], i)
        for k, (gate, script) in enumerate(scripts):
            images = []
            for mode in LISTS:
                rows.append(dialogue.trial(k, gate, script, m, mode))
                if mode in ("single", "empty_source"):
                    images.append(m.readback(raw, functions, table))
            require(images[0] == images[1], "list status visible in serialized actor")
            pairs.append([i, k, *images[0][0]])
        # No dialogue for these coordinate-only controls. The last floor is
        # deliberately absent from the miniature map, not missing in the PC data.
        for pos in BAD:
            m.setup((FLOOR, 21, 32), GATES[1][1], "single")
            rejected.append(dict(birth=i, requested=list(pos), **m.execute(pos)))
    return dict(rows=rows, pairs=pairs, rejected=rejected)


def _expected():
    rows, pairs, rejected = [], [], []
    for i in (3, 4):
        for k, (source, dest) in enumerate(GATES):
            for mode, (left, right) in LISTS.items():
                found = int(1 in left)
                rows.append(dict(birth=i, gate=k, mode=mode, start=[FLOOR, 21, source[2]],
                                 target=list(dest), warp=1, moved=found, actor=list(dest), obj=list(dest),
                                 flag12=1, source_chain=[v for v in left if v != 1],
                                 target_chain=right + ([1] if found else [])))
            pairs.append([i, k, list(dest), 1, 8])
        for pos in BAD:
            rejected.append(dict(birth=i, requested=list(pos), warp=0, moved=None, actor=[FLOOR, 21, 32],
                                 obj=[FLOOR, 21, 32], flag12=0, source_chain=[1], target_chain=[]))
    return dict(rows=rows, pairs=pairs, rejected=rejected)


def _inputs():
    evidence, stock, routes, service = check.report(), inv.report(), walks.report(), prior.report()
    require(not any(any(v["limits"].values()) for v in (evidence, stock, routes, service)),
            "different service scope")
    for k, (src, dest) in enumerate(GATES):
        gate = evidence["gates"][k]
        require(gate["source"] == list(src) and gate["target"] == list(dest)
                and service["replies"][k][-1] == ["six_reward_ticket", 4, 1, 0, 8, list(dest)]
                and [r["birth"] for r in gate["rows"]] == [3, 4]
                and all(r["position"] == [FLOOR, 21, src[2]] and r["status"] == "consistent_control"
                        and r["requested_target"] == list(dest) for r in gate["rows"]), "different reply")
    a, b, c = routes["routes"]
    require(a["stand"] == [FLOOR, 21, 32] and b["start"] == c["start"] == list(GATES[1][1]),
            "different walking endpoints")
    return digest([evidence["observations_sha256"], stock["observations_sha256"], service["observations_sha256"],
                   routes["samples_sha256"], evidence["carrier_sha256"], GATES, LISTS, BAD])


INPUT = "8f1598e91a5dd1567965413c1b50a4b276bd2a7d5273c96ed887e5112f09076a"


def report(root=None):
    require(_inputs() == INPUT, "different landing inputs")
    reference = _expected()
    actual = reference if root is None else _measure(Path(root).resolve())
    require(digest(actual) == OBS and serialize(actual) == serialize(reference), "different landing observations")
    return dict(schema="stoneage.quest.request-gate-landing.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                **actual, same_actor_bytes_for=["single", "empty_source"],
                pair_columns=["birth", "gate", "actor", "flag12", "items"], item_change=[59, 1, 0],
                limits=dict(real_client=False, admission=False, actual_service=False, actual_purchase=False,
                            ticket_consumption_proven=False, occupancy_policy=False, exact_item_identity=False,
                            world_loaded=False, live_identity=False, native_save=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
