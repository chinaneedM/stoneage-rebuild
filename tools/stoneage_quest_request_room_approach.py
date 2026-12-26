"""Static arrival headings and potential speech recipients in 3014 and 4014.

Every walk ends with the requested direction, without turning on the spot.
Group candidates by scanned cell. A function slot is not a successful talk
check, and entries in the same bucket do not imply a live ordering.
"""
import argparse
from collections import deque
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_listener as listener
from tools import stoneage_quest_request_gate_room_stands as stands
from tools import stoneage_quest_request_ticket_window as shop
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, digest, symbols
from tools.stoneage_quest_request_relay import serialize

home, directions = stands.home, stands.DIRECTIONS
BASE = listener.ACTORS + listener.STRIDE
CALLBACKS = {9: shop.SLOTS, 11: listener.SLOTS, 21: {0: "_NPC_WarpInit"}}
# Function-set lookup, first type write, nonempty slots. A blank set has
# no verified table here. It is not a finding of absence in a live room.
ROLES = {9: [20, 25, [0, 8, 15]], 11: [26, 28, [0, 5, 6, 8, 15]],
         21: [4, 7, [0]], 40: [-1, None, None]}
INPUT = "712ce4d14a38c91f8788763f352f6b3b692837811fe13fd57de89720e4117896"
OBS = "ad839a3946858bf8c9ea3bbe92c98046dec271b458ecc78cf605d01d9ab5037d"
# Each room lists [role, position, look, walk, axis-only walk, obstruction],
# then [origin pose, destination pose, walk]. Pose indices are zero based.
SAMPLES = {3014: [[[0, [14, 17], 0, [0, 7, 7, 0], [0, 0, 0, 6, 6, 0], None],
         [0, [14, 18], 0, [0, 6, 7, 0], [0, 0, 6, 6, 0], None],
         [0, [15, 16], 6, None, None, 'marker'],
         [0, [15, 17], 7, [0, 0, 0, 7], None, None],
         [1, [15, 16], 2, None, None, 'marker'],
         [1, [15, 17], 1, [0, 7, 7, 1], None, None],
         [1, [16, 17], 0, [0, 0, 0, 0], [0, 0, 0, 0], None],
         [1, [16, 18], 0, [0, 0, 0], [0, 0, 0], None]],
        [[0, 5, [4, 1]],
         [0, 6, [2, 3, 0]],
         [0, 7, [3, 3, 0]],
         [1, 5, [1]],
         [1, 6, [1, 3, 0]],
         [1, 7, [2, 3, 0]],
         [3, 5, [5, 1]],
         [3, 6, [3, 0]],
         [3, 7, [3, 4, 0]],
         [5, 0, [5, 0]],
         [5, 1, [4, 5, 0]],
         [5, 3, [3, 7]],
         [6, 0, [5, 6, 0]],
         [6, 1, [5, 5, 0]],
         [6, 3, [4, 7]],
         [7, 0, [5, 7, 0]],
         [7, 1, [5, 6, 0]],
         [7, 3, [7]]]],
 4014: [[[0, [15, 19], 2, [0, 6, 7, 2], [0, 0, 6, 6, 2], None],
         [0, [16, 18], 3, None, None, 'terrain'],
         [0, [16, 19], 2, [0, 7, 2], [0, 0, 6, 2], None],
         [0, [16, 20], 1, None, None, 'marker'],
         [0, [17, 18], 4, [0, 0, 0, 1, 4], [0, 0, 0, 0, 2, 4], None],
         [0, [17, 20], 0, None, None, 'terrain'],
         [1, [18, 16], 2, [0, 0, 0, 0, 1, 2], [0, 0, 0, 0, 0, 2, 2], None],
         [1, [18, 17], 1, None, None, 'flank'],
         [1, [19, 17], 0, None, None, 'terrain']],
        [[0, 6, [1, 0, 1, 2]],
         [2, 6, [0, 0, 1, 2]],
         [4, 6, [0, 0, 2]],
         [6, 0, [5, 5, 5, 6, 2]],
         [6, 2, [5, 5, 5, 2]],
         [6, 4, [5, 4]]]]}


def _sources():
    rows, pins, keys, footprint, _, specs = stands._sources()
    templates = {r[1]: r for r in read(NPC)["template_rows"] if r[0] == stands.overlap.TEMPLATE and r[1] in ROLES}
    require({n: t[4] for n, t in templates.items()} == {9: "ItemShop", 11: "WarpMan", 21: "Warp", 40: ""},
            "different room function sets")
    checked_keys, objects = set(), {f: [] for f in keys}
    for (f, x, y), owners in footprint:
        for key, _ in owners:
            r = rows[key]
            (name, n), = r[13]
            require(name == stands.overlap.TEMPLATE and n in templates and templates[n][3] == r[11] and r[9] == 1
                    and key not in checked_keys, "unbound room occupant")
            checked_keys.add(key)
            label = keys[f].index(key)+1 if n == 11 else 4 if n == 9 else None
            objects[f].append([[x, y], n, label, r[10]])
    require(len(checked_keys) == 15 and checked_keys == {k for k, r in rows.items() if r[5] in keys},
            "incomplete room census")
    stands._check(stands.SAMPLES)
    pin = digest([stands.INPUTS, stands.OBS, listener.order.OBS, templates, CALLBACKS, ROLES,
                  [rows[k] for k in sorted(checked_keys)], objects, EXE_EXPECTED_SHA])
    require(pin == INPUT, "changed room input")
    return rows, pins, footprint, specs, templates, objects


class _Register(listener._Bound):
    native_functions = listener._Bound.native_functions | {v[0] for v in CALLBACKS.values()} | {"__CHAR_setInt"}

    def visit(self, cpu, pc, size, user):
        # Stop immediately after the initial role-type write. No other
        # initialization, session, or window is supplied or inferred.
        if pc == getattr(self, "follow", None):
            require(self.get(BASE+55*4) == self.type_value, "different type readback")
            self.boundary = "after_type_write"
            cpu.emu_stop()
            return
        name = self.names.get(pc)
        if name in ("__CHAR_setInt", shop.ARG):
            sp = cpu.reg_read(self.sp)
            ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
            require(ret in self.allowed, "wrong role caller")
            if name == shop.ARG:
                require(a == 1 and c == 12288 and 0 < len(self.script) < c and
                        self.string(BASE+0x27c) == self.token, "different role argument")
                self.write(b, self.script+b"\0")
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ax, b)
                cpu.reg_write(self.ip, ret)
                return
            require((c, d) == (1, 54) and self.follow is None, "different assignment")
            self.type_value, self.follow = e, ret
        return stands.overlap._Create.visit(self, cpu, pc, size, user)

    def role_info(self, n, function, token, script):
        self.follow = None
        self.write(RAM+1024, function+b"\0")
        role = self.call("_NPC_searchFunctionSet", RAM+1024)
        if role == 0xffffffff:
            require(n == 40 and not function, "unexpected missing set")
            return [-1, None, None]
        self.put(0x6c63f0, listener.ACTORS)
        self.put(0x5ab500, 2)
        self.put(0x5ab510, 1)
        self.write(BASE, bytes(listener.STRIDE))
        self.put(BASE, 1)
        self.put(BASE+55*4, 2)
        self.token, self.script = token, script
        require(len(token) < 64 and b"\0" not in script, "wrong file token or argument")
        self.write(BASE+0x27c, token+b"\0")
        require(self.call(listener.COPY, role, BASE) == 1, "function-set copy")
        self.call(listener.BUILD, 1)
        slots = [self.call(listener.order.GET, 1, i) for i in range(19)]
        bound = {i: self.names.get(ptr) for i, ptr in enumerate(slots) if ptr}
        require(bound == CALLBACKS[n], "callback registration")
        self.call(bound[0], 1)
        require(self.boundary == "after_type_write", "no type write")
        return [role, self.type_value, list(bound)]


def _verify_roles(root, sources):
    rows, pins, footprint, _, templates, _ = sources
    npc = root/"data/npc"
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Register(raw, symbols(raw))
    probe.prepare(b"WarpMan")
    name = stands.overlap.TEMPLATE
    checked(npc, name, pins[name])
    blocks = list(stands.handoff.timed.iter_blocks(npc/name))
    for pos, owners in footprint:
        for key, pin in owners:
            r = rows[key]
            n = r[13][0][1]
            fields = dict(blocks[n])
            require(fields[b"templatename"] == templates[n][3].encode()
                    and fields[b"functionset"] == templates[n][4].encode(), "template mismatch")
            data = checked(npc, key[0], pins[key[0]])
            require(sha256(data[r[2]:r[3]]).hexdigest() == pin and r[5] == pos[0], "different footprint")
            token, script = b"", b""
            if n in (9, 11):
                (arg, match, marker), = r[15]
                require(match == "EXACT_SAME_NPC_SUBTREE_PATH" and marker == pins[arg][1], "different argument")
                checked(npc, arg, pins[arg])
                token, script = b"file:"+arg.encode(), stands.handoff.timed.merge_file(npc/arg)
            require(probe.role_info(n, fields[b"functionset"], token, script) == ROLES[n], "different role")


def _walk(grid, start, goal, look, diagonal=True):
    # Search directed arrivals rather than discarding all later entrances
    # after seeing one coordinate. A return to the start still needs a step.
    require(type(look) is int and 0 <= look < 8 and grid.free(goal), "wrong pose")
    seen, queue = {(start, None)}, deque([(start, [])])
    while queue:
        (x, y), path = queue.popleft()
        for d, (dx, dy) in enumerate(directions):
            p = x+dx, y+dy
            if (p, d) in seen or not grid.free(p):
                continue
            if dx and dy and (not diagonal or not grid.free((x+dx, y)) or not grid.free((x, y+dy))):
                continue
            if p == goal and d == look:
                moves = path+[d]
                home.path._replay(grid, start, goal, moves, diagonal)
                return moves
            seen.add((p, d))
            queue.append((p, path+[d]))


def _blocked(grid, start, point, look):
    dx, dy = directions[look]
    x, y = point
    prior = x-dx, y-dy
    if prior != start and not grid.free(prior):
        return "marker" if prior in grid.blocked else "terrain"
    if dx and dy and not (grid.free((x-dx, y)) and grid.free((x, y-dy))):
        return "flank"
    return "disconnected"


def _measure(root, sources):
    _verify_roles(root, sources)
    footprint, specs = sources[2:4]
    checked(root, "data/map/mapwarp.txt", stands.approach.chart.prior.TABLE)
    images = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET))).images
    out = {}
    for room, _, entry, *_ in specs:
        floor = room["floor"]
        grid = home.path._Grid(root, floor, images, {p for p, _ in footprint}, spec=stands.crossing.MAPS[floor])
        start = entry.destination[1:]
        require(start in grid.blocked and grid.point(start), "different initial landing")
        visits, legs = [], []
        for j, group in enumerate(stands.SAMPLES[floor][:2]):
            for xy, look, *_ in group:
                goal = tuple(xy)
                moves = _walk(grid, start, goal, look)
                axis = _walk(grid, start, goal, look, False)
                visits.append([j, xy, look, moves, axis, None if moves else _blocked(grid, start, goal, look)])
        for i, a in enumerate(visits):
            for j, b in enumerate(visits):
                if a[0] != b[0] and a[3] and b[3]:
                    moves = _walk(grid, tuple(a[1]), tuple(b[1]), b[2])
                    require(moves, "no directed change of pose")
                    legs.append([i, j, moves])
        out[floor] = [visits, legs]
    return out


def _scan(objects, xy, look, mode):
    # Existing speech checks scan the 7x7 area by x then y. Facing mode
    # inspects the speaker cell followed by only its immediate front cell.
    x, y = xy
    require(mode in ("area", "facing") and type(look) is int and 0 <= look < 8, "unknown speech scan")
    dx, dy = directions[look]
    cells = ([(a, b) for a in range(x-3, x+4) for b in range(y-3, y+4)] if mode == "area"
             else [(x, y), (x+dx, y+dy)])
    groups, unresolved = [], []
    for cell in cells:
        bucket = sorted(label for pos, n, label, _ in objects if tuple(pos) == cell
                        and 8 in (ROLES[n][2] or ()))
        if any(tuple(pos) == cell and ROLES[n][2] is None for pos, n, _, _ in objects):
            unresolved.append(list(cell))
        if bucket:
            groups.append(bucket)
    return groups, unresolved


def _end(start, moves):
    x, y = start
    for d in moves:
        require(type(d) is int and 0 <= d < 8, "unknown heading")
        dx, dy = directions[d]
        x, y = x+dx, y+dy
    return [x, y]


def _room(spec, objects, observed):
    room, _, entry, *_ = spec
    f = room["floor"]
    start = list(entry.destination[1:])
    poses, pairs = observed
    basis = [(k, *row[:4]) for k, group in enumerate(stands.SAMPLES[f][:2]) for row in group]
    results = []
    for (k, xy, look, dist, old), (role, pos, heading, moves, axis, reason) in zip(basis, poses, strict=True):
        require((k, xy, look) == (role, pos, heading) and
                _end(xy, [look]*dist) == room["issuer" if not role else "site"][1:], "wrong pose")
        for path in (moves, axis):
            if path:
                require(path[-1] == look and _end(start, path) == xy and len(path) >= len(old), "wrong arrival")
        require((reason is None) == bool(moves) and (not axis or
                (moves and all(d%2 == 0 for d in axis) and len(axis) >= len(moves))), "wrong movement scope")
        area, unresolved_area = _scan(objects, xy, look, "area")
        facing, unresolved_facing = _scan(objects, xy, look, "facing")
        results.append(dict(role="shared" if role else "issuer", xy=xy, look=look, distance=dist,
                            prior_last=old[-1], moves=moves, cardinal=axis, blocked=reason,
                            area=area, facing=facing, unresolved_area=unresolved_area,
                            unresolved_facing=unresolved_facing))
    for i, j, path in pairs:
        a, b = results[i], results[j]
        require(a["role"] != b["role"] and a["moves"] and b["moves"] and path
                and _end(a["xy"], path) == b["xy"] and path[-1] == b["look"], "wrong relocation")
    best = {}
    for role in ("issuer", "shared"):
        for adjacent in (False, True):
            options = [(len(results[i]["moves"])+len(path), i, j) for i, j, path in pairs
                       if results[i]["role"] == role and (not adjacent or
                       results[i]["distance"] == results[j]["distance"] == 1)]
            best[role+("_adjacent" if adjacent else "_any")] = list(min(options))
    return dict(floor=f, landing=start, objects=objects, poses=results, pairs=pairs, shortest=best)


def report(root=None):
    sources = _sources()
    rows = deepcopy(SAMPLES) if root is None else _measure(Path(root).resolve(), sources)
    require(digest(rows) == OBS and serialize(rows) == serialize(SAMPLES), "different directed walks")
    rooms = [_room(spec, sources[-1][spec[0]["floor"]], rows[spec[0]["floor"]]) for spec in sources[3]]
    return dict(schema="stoneage.quest.request-room-approach.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                stand_sha256=stands.OBS, speech_scan_sha256=listener.order.OBS,
                direction_vectors=[list(v) for v in directions], carrier_sha256=EXE_EXPECTED_SHA,
                roles=ROLES, role_columns=["set", "type54", "nonempty_slots"],
                object_columns=["xy", "template", "label", "npc_direction"],
                labels=["transfer", "receiver", "issuer", "shop"], labels_start=1,
                buckets="scanned_cells_with_slot8_unordered_within_each_cell", area_radius=3,
                facing_reach=1, talk_slot=8, unresolved_templates=[40],
                pair_columns=["first_pose_zero_based", "second_pose_zero_based", "moves"],
                shortest_columns=["total_steps", "first_pose_zero_based", "second_pose_zero_based"],
                rooms=rooms, selected=None, limits=dict(turn_in_place=False, live_presence=False,
                    dispatch=False, check_passed=False, first_listener=False, choice=False,
                    actual_order=False, service=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
