"""Observe two NPCs sharing a cell during isolated generation and removal.

Read both entire CREATE inputs in each supplied order, then keep the two
matching rows in relative order. Each trial has its own blank character and
object arrays. Deletions are explicit test inputs, never live events.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_overlap as overlap
from tools import stoneage_quest_request_gate_listener as listener
from tools.stoneage_quest_exchange_probe import RAM, STACK, symbols, EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

A, O, STRIDE = listener.ACTORS, listener.OBJECTS, listener.STRIDE
TABLE, INDEX, HEADS, NODES = (RAM+i for i in (0x8200, 0x9000, 0x10000, 0x18000))
DEFAULT, ACTIVATE, INIT = "_CHAR_getDefaultChar", "_CHAR_initCharOneArray", "__initObjectOne"
DELETE, REMOVE, NOTIFY = "_NPC_Util_NPCDelete", "_MAP_removeObj", "_CHAR_sendCDArroundChar_Main"
LOAD = "_NPC_Util_GetArgStr"
STAGES = ("initial", "remove_first", "readd_first", "remove_second", "readd_second",
          "remove_tail", "readd_tail")
INPUTS = "3c35e9de03b7991ecbf87ad0c2f8ac21570d04050290b12927db3eea23712720"
OBS = "1b882a7788d5f7585e39182166c27e29d3ef6054ff59f4a13ef998d87d5b3249"


def _chain(probe):
    """Join the actual list to object slots, character slots and input labels."""
    floor, x, y = probe.site
    get = probe.get
    node = get(HEADS+4*(30*y+x))
    result = []
    seen = set()
    while node:
        require(node in probe.live and node not in seen and len(seen) < 2, "invalid cell link")
        seen.add(node)
        obj = get(node)
        require(0 <= obj < 5, "object index")
        ptr = O+296*obj
        actor = get(ptr+0x114)
        require(get(ptr) == 1 and actor in (1, 2) and
                [get(ptr+i) for i in (0x120, 0x118, 0x11c)] == [floor, x, y], "object placement")
        base = A+actor*STRIDE
        label = probe.token_labels.get(probe.string(base+0x27c))
        require(label in (1, 2) and get(base) == 1 and get(base+4+4*54) == 28 and
                [get(base+4+4*j) for j in (4, 5, 6, 7)] == [floor, x, y, 4 if floor == 3014 else 7],
                "actor identity or placement")
        require([get(base+0x1f74+4*j) for j in (0, 70, 86, 88, 98, 99, 100)] ==
                [0, obj, label-1, 0, 0, 0, 0], "incorrect role or back reference")
        slots = [get(base+0x2458+4*j) for j in range(19)]
        require({j: probe.names.get(pc) for j, pc in enumerate(slots) if pc} == listener.SLOTS,
                "different generated callbacks")
        result.append((obj, actor, label))
        node = get(node+4)
    require(seen == probe.live, "unlinked node")
    return result


class _Room(overlap._Create):
    argument_capacity = 12288
    native_functions = overlap._Create.native_functions | {
        DEFAULT, ACTIVATE, INIT, listener.COPY, listener.SLOTS[0], "_initFunctionTable",
        "_ITEM_equipEffect", "_CHAR_getNewImagenumberFromEquip", "_Other_DefcharWorkInt",
        "_CHAR_getCharPet", "__ITEM_CHECKINDEX", "_CHAR_sendWatchEvent", "_OBJECT_getX",
        "_OBJECT_getY", "_OBJECT_getFloor", "_CHECKOBJECTUSE", "__CHAR_CHECKINDEX",
        "__CHAR_complianceParameter", "__CHAR_getFlg", "__CHAR_getItemIndex",
        "_NPC_createDecreaseEnemynum", DELETE, "_NPC_createCheckMaxEnemynum", "_endObjectOne",
        REMOVE, "_CHAR_endCharOneArray", "_CHAR_CharaDelete", "_CHAR_ObjectDelete",
        "__ITEM_endExistItemsOne", "_CHAR_getPlayerMaxNum", "_checkStringsUnique",
        "_getFunctionPointerFromName", "__CHAR_setInt", "__CHAR_setWorkInt",
        "_NPC_Util_GetStrFromStrWithDelim", "_CHAR_getInt", "_OBJECT_getType",
        "_OBJECT_getIndex", "_MAP_IsValidCoordinate", "__CHAR_getWorkInt",
    }

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name == DEFAULT:
            self.attempts.append([self.get(overlap.CURSOR), [row[2] for row in _chain(self)]])
        if not getattr(self, "testing", False) or name not in (
                NOTIFY, LOAD, "_memcpy", "_allocateMemory", "_freeMemory"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d = struct.unpack("<5I", cpu.mem_read(sp, 20))
        require(ret in self.allowed, "unexpected caller")
        self.hooks[name] += 1
        result = 0
        if name == NOTIFY:
            # Consume only the local request. Never enter the notification routine.
            require((a, b, c) == self.site and d == self.removing, "wrong removal notification")
        elif name == "_memcpy":
            require((c == 296 and a in range(O, O+5*296, 296) or
                     c == STRIDE and a in (A+STRIDE, A+2*STRIDE)) and sp < b <= STACK-c,
                    "unknown draft copy")
            self.write(a, bytes(cpu.mem_read(b, c)))
            result = a
        elif name == "_freeMemory":
            require(a in self.live and self.get(a) == self.removing, "wrong node freed")
            self.live.remove(a)
        elif name == "_allocateMemory":
            require(a == 8 and len(self.live) < 2 and self.nodes < 5, "unexpected node")
            result = NODES+8*self.nodes
            self.live.add(result)
            self.nodes += 1
        else:
            require(a in (1, 2) and c == self.argument_capacity, "unexpected parameter request")
            token = self.string(A+STRIDE*a+0x27c)
            require(token in self.script_by_token, "unknown parameter")
            self.write(b, self.script_by_token[token]+b"\0")
            result = b
        cpu.reg_write(self.ax, result)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def prepare(self, files, order, rows, pair, site, scripts):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        records = self.load(files, order, rows)
        for page in (0x588000, 0x55e000, 0x55f000, 0x560000, 0x569000, 0x5ab000, 0x616000, 0x619000):
            require(not any(page <= pc < page+4096 for pc in self.allowed), "overlapping code")
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        require(self.call("_initFunctionTable") == 1, "function registry")
        self.site, self.script_by_token = site, scripts
        self.token_labels = {b"file:"+rows[k][15][0][0].encode(): i for i, k in enumerate(pair, 1)}
        self.nodes, self.live, self.removing = 0, set(), None
        floor = site[0]
        self.write(INDEX, b"\xff"*(4*floor))
        # One room plane. The landing descriptor supplies only a coordinate check.
        for addr, value in ((0x6c63f0, A), (0x5ab500, 3), (0x5ab510, 1), (0x5ab520, 0),
                            (0x5ab240, 0), (0x5ab250, O), (0x5ab260, 5), (0x616628, INDEX),
                            (0x616638, floor), (0x6165f8, TABLE), (INDEX+4*floor, 0),
                            (TABLE, floor), (TABLE+4, 30), (TABLE+8, 30), (TABLE+0x54, HEADS)):
            self.put(addr, value)
        self.put(INDEX+4*2000, 1)
        self.write(TABLE+96, struct.pack("<3I", 2000, *overlap.timed.local.MAPS[2000][1:3]))
        self.write(HEADS, bytes(3600))
        ordered = sorted(pair, key=lambda k: records[k][0])
        self.draw, self.passable = 0, True
        self.write(overlap.RECORDS, b"".join(records[k][1] for k in ordered))
        self.put(overlap.COUNT, len(ordered))
        self.put(overlap.CURSOR, 0)
        self.put(overlap.CLOCK, 0)
        self.put(overlap.CLOCK+4, 1)
        self.calls.clear()
        self.hooks.clear()
        self.attempts, self.testing = [], True
        return [records[k][0] for k in ordered], [1+pair.index(k) for k in ordered]

    def observe(self):
        floor, x, y = self.site
        require(self.call(overlap.HEAD, 0, 0, floor, x, y) == self.get(HEADS+4*(30*y+x)),
                "map head mismatch")
        chain = _chain(self)
        counts = [self.get(overlap.RECORDS+i*overlap.STRIDE+0x8c) for i in range(2)]
        require(counts == [self.get(A+STRIDE*i) for i in (1, 2)] and sum(counts) == len(chain)
                and self.get(A) == 0 and sorted(row[0] for row in chain) ==
                [i for i in range(5) if self.get(O+296*i)], "stale actor or object")
        return [self.get(overlap.CURSOR), counts, [list(row) for row in chain]]

    def trial(self, raw, functions, inspect):
        states = []
        for i, stage in enumerate(STAGES):
            if not i:
                self.call(overlap.LOOP, 1)
            elif i % 2:
                actor = 1 if i == 1 else 2
                self.removing, = [obj for obj, slot, _ in _chain(self) if slot == actor]
                require(self.call(DELETE, actor) == 1, "removal failed")
                self.removing = None
            else:
                self.put(overlap.CLOCK, i//2)
                self.call(overlap.LOOP, 0)
            state = self.observe()
            states.append(state)
            if inspect is not None and i < 5:
                # The optional in-memory observer uses the same generation instance.
                before = self.cpu.mem_read(RAM, A+3*STRIDE-RAM)
                inspect(self, self.site[0], [r[2] for r in state[2]], raw, functions, stage)
                require(self.cpu.mem_read(RAM, len(before)) == before, "observer mutated room")
        require(all(self.calls[n] == 5 for n in (overlap.WALK, DEFAULT, listener.COPY, ACTIVATE,
                    listener.SLOTS[0], INIT, overlap.APPEND, overlap.INC, "_CHAR_sendWatchEvent"))
                and all(self.calls[n] == 3 for n in (DELETE, REMOVE, "_CHAR_endCharOneArray",
                                                    "_NPC_createDecreaseEnemynum"))
                and self.hooks[LOAD] == self.nodes == 5 and self.hooks[NOTIFY] == self.hooks["_freeMemory"] == 3,
                "incomplete lifecycle")
        return states


def _measure(root, inspect=None):
    root = Path(root).resolve()
    rows, actors, pairs, pins, pin = overlap._sources()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    files = {n: checked(root, "data/npc/"+n, pins[n]) for n in (overlap.TEMPLATE, *overlap.FILES_IN)}
    lines = files[overlap.TEMPLATE].splitlines(True)
    block = b"".join(lines[110:118])
    require(sha256(block).hexdigest() == pin, "template block")
    files[overlap.TEMPLATE] = lines[0]+block
    timed = overlap.timed
    profile = timed.home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, timed.home.walk.MAPSET)))
    scripts = {}
    for f, pair in pairs.items():
        x, y = overlap.crossing.ROOMS[f]
        grid = timed.home.path._Grid(root, f, profile.images, actors, spec=overlap.crossing.MAPS[f])
        pos = 44+2*(y*grid.width+x)
        images = [struct.unpack_from(">H", grid.raw, i)[0] for i in (pos, pos+grid.plane_bytes)]
        require(images == [5001, 0] and grid.point((x, y)) and grid.width == 30 and grid.plane_bytes == 1800
                and all(profile.images[i].walkable == 1 for i in images), "placement tile")
        scripts[f] = {}
        for key in pair:
            name = rows[key][15][0][0]
            checked(root, "data/npc/"+name, pins[name])
            data = timed.merge_file(root/"data/npc"/name)
            require(0 < len(data) < 12288 and b"\0" not in data, "parameter extent")
            scripts[f][b"file:"+name.encode()] = data
    results = []
    for order in (overlap.FILES_IN, overlap.FILES_IN[::-1]):
        for f, pair in pairs.items():
            probe = _Room(raw, functions)
            site = (f, *overlap.crossing.ROOMS[f])
            indices, labels = probe.prepare(files, order, rows, pair, site, scripts[f])
            states = probe.trial(raw, functions, inspect)
            results.append(dict(floor=f, indices=indices, labels=labels, attempts=probe.attempts, states=states))
    return results


def _expected():
    results = []
    for row in overlap._expected()["orders"]:
        a, b = row["labels"]
        states = [
            [2, [1, 1], [[0, 1, a], [1, 2, b]]],
            [2, [0, 1], [[1, 2, b]]],
            [1, [1, 1], [[1, 2, b], [2, 1, a]]],
            [1, [1, 0], [[2, 1, a]]],
            [2, [1, 1], [[2, 1, a], [3, 2, b]]],
            [2, [1, 0], [[2, 1, a]]],
            [2, [1, 1], [[2, 1, a], [4, 2, b]]],
        ]
        attempts = [[0, []], [1, [a]], [0, [b]], [1, [a]], [1, [a]]]
        results.append(dict(floor=row["floor"], indices=row["indices"], labels=[a, b],
                            attempts=attempts, states=states))
    return results


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()),
            "different generation order, slots or remaining occupants")
    return rows


def report(root=None):
    if root is None:
        overlap._sources()
    require(digest([overlap.INPUT_HASH, overlap.OBS, listener.SLOTS, overlap.timed.local.MAPS[2000],
                    STRIDE, EXE_EXPECTED_SHA]) == INPUTS, "different room inputs")
    rows = _check(_expected() if root is None else _measure(root))
    return dict(schema="stoneage.quest.request-room-occupants.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, exe_sha256=EXE_EXPECTED_SHA, selected=None,
                labels=["target_argument", "alternate_argument"], index_base=0,
                source_rows=12, rows_per_trial=2, initial_us=1, tick_us=1000000, draw=0,
                actor_capacity=2, object_capacity=5, bound=sorted(listener.SLOTS),
                stages=STAGES, attempt_columns=["local_row", "prior_labels"],
                state_columns=["cursor", "counts", "chain"], chain_columns=["object", "actor", "label"],
                registrations=sum(len(r["attempts"]) for r in rows), removals=3*len(rows),
                limits=dict(directory_order=False, full_room=False, live_occupancy=False,
                            automatic_removal=False, notification_sent=False, speech=False,
                            connection=False, movement=False, player_write=False), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
