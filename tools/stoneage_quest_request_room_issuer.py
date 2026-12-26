"""Generate the other room NPC independently from its checked CREATE block.

Each run has its own array and cell plane. An optional observer receives one
immutable character record in memory. No combined room or dialogue runs here.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_overlap as overlap
from tools import stoneage_quest_request_room_occupants as room
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import RAM, symbols, EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_request_relay import serialize

SITES = ((3014, 14, 16), (4014, 17, 19))
INPUTS = "49ca38ebb9f6396344fee2c94c99d8bae2bf79be5570ca83878ae295a029a9e0"
OBS = "bc79d0813a88fc769c610a45d54b0be730ce93078b30aca5f778c5c10e7822eb"


def _sources():
    rows, actors, _, pins, pin = overlap._sources()
    keys = []
    for site in SITES:
        key, = actors[site]
        record = rows[key]
        require(record[5] == site[0] and record[7] == list(site[1:])*2 and record[9] == 1 and
                record[11] == "npcgen_warpman" and record[13] == [[overlap.TEMPLATE, 11]],
                "issuer binding")
        keys.append(key)
    basis = [room.INPUTS, room.OBS, room.listener.SLOTS, SITES, [rows[k] for k in keys],
             [pins[k[0]] for k in keys], [pins[rows[k][15][0][0]] for k in keys],
             [rows[k[0], 0][2] for k in keys]]
    require(digest(basis) == INPUTS, "different issuer evidence")
    return rows, actors, keys, pins, pin


class _Issuer(room._Room):
    template_lines = slice(110, 118)
    function_set = 26
    actor_type = 28
    role_slots = room.listener.SLOTS
    work86 = 1

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name not in ("_rgetFileName", "_MAP_getTileAndObjData", "_MAP_getImageInt"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected single character caller")
        self.hooks[name] += 1
        if name == "_rgetFileName":
            require((a, b, c) == (RAM+512, RAM+1024, 3) and len(self.order) == 1, "single character file count")
            self.write(b, self.order[0].encode()+b"\0")
        elif name == "_MAP_getTileAndObjData":
            require((a, b, c) == self.site, "different single character site")
            self.write(d, overlap._word(self.images[0]))
            self.write(e, overlap._word(self.images[1]))
        else:
            require(a in self.images and b == 0, "different single character collision query")
            self.queries.append(a)
        # One file, one tile lookup, and both verified planes are walkable.
        cpu.reg_write(self.ax, 1)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def load(self, files, order, rows):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.reset(b"", {})
        for addr in (overlap.COUNT, overlap.CURSOR):
            page = addr & ~4095
            require(not any(page <= pc < page+4096 for pc in self.allowed), "code page")
            self.cpu.mem_protect(page, 4096, UC_PROT_READ | UC_PROT_WRITE)
        self.order, self.files, self.stream = order, files, None
        self.put(0x1ff68c0, overlap.TABLE)
        self.put(0x1ff68d0, 2)
        self.write(RAM+256, overlap.TEMPLATE.encode()+b"\0")
        require(self.call(overlap.TEMP, RAM+256) == 1 and self.get(0x1ff68e0) == 1
                and [self.get(overlap.TABLE+j) for j in (0x540, 0x544, 0x560, 0x56c)] == [1, 1, 0, self.function_set],
                "single character template")
        self.put(0x1ff68d0, 1)
        require(self.call(overlap.READ, RAM+512, 16) == 1 and self.get(overlap.COUNT) == 1
                and self.hooks["_fopen"] == self.hooks["_fclose"] == 3, "single character reader")
        row = rows[self.key]
        ptr = overlap.RECORDS
        fields = struct.unpack("<19i", self.cpu.mem_read(ptr, 76))
        require(fields[:9] == (row[5], *row[7], *row[7]) and fields[9:14] == (row[10], row[6], 0, 1, 1)
                and fields[16] == 1 and not any(self.cpu.mem_read(ptr+0x8c, 16))
                and self.get(ptr+0x9c) == 0 and self.string(ptr+0xbc) == b"file:"+row[15][0][0].encode(),
                "single character CREATE fields")
        return {self.key: (0, bytes(self.cpu.mem_read(ptr, overlap.STRIDE)))}

    def generate(self, files, rows, site, key, scripts, images):
        self.key, self.images, self.queries = key, images, []
        self.prepare(files, [key[0]], rows, [key], site, scripts)
        self.call(overlap.LOOP, 1)
        require(self.attempts == [[0, []]] and self.get(overlap.CURSOR) == self.get(overlap.COUNT) == 1
                and self.get(overlap.RECORDS+0x8c) == 1 and self.queries == images[::-1]
                and self.hooks[room.LOAD] == 1 and all(self.calls[n] == 1 for n in (
                    overlap.WALK, room.DEFAULT, room.ACTIVATE, room.INIT, self.role_slots[0],
                    overlap.APPEND, overlap.INC, "_CHAR_sendWatchEvent")), "incomplete single character generation")
        head = self.call(overlap.HEAD, 0, 0, *site)
        require(self.live == {head} and head == room.NODES and self.get(head+4) == 0,
                "single character cell chain")
        obj = self.get(head)
        ptr = room.O+296*obj
        require(obj == 0 and self.get(ptr) == 1 and
                [self.get(ptr+k) for k in (0x120, 0x118, 0x11c)] == list(site), "single character object")
        actor = self.get(ptr+0x114)
        base = room.A+actor*room.STRIDE
        require(actor == 1 and self.get(base) == 1 and self.get(base+4+4*54) == self.actor_type
                and self.string(base+0x27c) in scripts, "single character character")
        pose = [self.get(base+4+4*j) for j in (4, 5, 6, 7)]
        work = [self.get(base+0x1f74+4*j) for j in (0, 70, 86, 88, 98, 99, 100)]
        slots = [self.get(base+0x2458+4*j) for j in range(19)]
        bound = {j: self.names.get(pc) for j, pc in enumerate(slots) if pc}
        require(pose == [*site, rows[key][10]] and work == [0, obj, self.work86, 0, 0, 0, 0]
                and bound == self.role_slots, "single character role or orientation")
        row = dict(index=key[1], pose=pose, planes=images, object=obj, actor=actor, work=work, bound=sorted(bound))
        return row, bytes(self.cpu.mem_read(base, room.STRIDE))


def _generate(root, observe, sources, sites, probe_type):
    root = Path(root).resolve()
    rows, actors, keys, pins, pin = sources
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    template = checked(root, "data/npc/"+overlap.TEMPLATE, pins[overlap.TEMPLATE]).splitlines(True)
    block = b"".join(template[probe_type.template_lines])
    require(sha256(block).hexdigest() == pin, "template block")
    timed = overlap.timed
    profile = timed.home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, timed.home.walk.MAPSET)))
    result = []
    for site, key in zip(sites, keys, strict=True):
        f, x, y = site
        grid = timed.home.path._Grid(root, f, profile.images, actors, spec=overlap.crossing.MAPS[f])
        pos = 44+2*(y*grid.width+x)
        images = [struct.unpack_from(">H", grid.raw, i)[0] for i in (pos, pos+grid.plane_bytes)]
        require(grid.point((x, y)) and grid.width == 30 and grid.plane_bytes == 1800 and
                all(profile.images[i].walkable == 1 for i in images), "single character placement tile")
        text = checked(root, "data/npc/"+key[0], pins[key[0]])
        row = rows[key]
        part = text[row[2]:row[3]]
        require(sha256(part).hexdigest() == row[4], "single character block")
        files = {overlap.TEMPLATE: template[0]+block, key[0]: text[:rows[key[0], 0][2]]+part}
        name = row[15][0][0]
        checked(root, "data/npc/"+name, pins[name])
        data = timed.merge_file(root/"data/npc"/name)
        require(0 < len(data) < probe_type.argument_capacity and b"\0" not in data, "single character argument extent")
        scripts = {b"file:"+name.encode(): data}
        row, actor = probe_type(raw, functions).generate(files, rows, site, key, scripts, images)
        result.append(row)
        if observe is not None:
            observe(f, actor)
    return result


def _measure(root, observe=None):
    return _generate(root, observe, _sources(), SITES, _Issuer)


def _expected():
    return [dict(index=i, pose=pose, planes=[tile, 0], object=0, actor=1,
                 work=[0, 0, 1, 0, 0, 0, 0], bound=[0, 5, 6, 8, 15])
            for i, pose, tile in ((19, [3014, 14, 16, 4], 5005), (25, [4014, 17, 19, 6], 5015))]


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed issuer result")
    return rows


def report(root=None):
    if root is None:
        _sources()
    rows = _check(_expected() if root is None else _measure(root))
    return dict(schema="stoneage.quest.request-room-issuer.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, exe_sha256=EXE_EXPECTED_SHA, index_base=0, rows=rows,
                pose_columns=["floor", "x", "y", "face"], work_indices=[0, 70, 86, 88, 98, 99, 100],
                source_rows_per_trial=1, initial_us=1, draw=0, registrations=len(rows),
                limits=dict(full_room=False, merged_arrays=False, speech=False, connection=False,
                            window_sent=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
