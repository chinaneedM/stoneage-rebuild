"""Static room walks from the two conditional landings to courier poses.

Reserve every CREATE cell, including diagonal flanks. Only the initial
landing and a separately checked terminal door may touch a marker. Reuse
the isolated facing checks with synthetic speakers. No room admission,
dispatch, selection, transfer, service or character movement is attempted.
"""
import argparse
from collections import deque
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_gate_handoff as handoff
from tools import stoneage_quest_request_gate_room_approach as approach
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize

overlap, home = handoff.overlap, handoff.timed.home
crossing, DIRECTIONS = overlap.crossing, home.walk.DIRECTIONS
INPUTS = "e86ca375fb97c464c59b29d8e6d552cfbc2c693556a93c06ffca9a1d4ac28eea"
OBS = "114b52bccbb82199611e2374d378d9778841ce5bc4a14e20c99c31502b465da9"
# Issuer poses, shared poses, then moves from each issuer pose to each shared pose.
SAMPLES = {3014: [[[[14, 17], 0, 1, [0, 0, 7, 7], 6, [4, 4]],
         [[14, 18], 0, 2, [0, 7, 7], 5, [3, 3]],
         [[15, 16], 6, 1, [0, 0, 0, 7, 0], 6, [5, 5]],
         [[15, 17], 7, 1, [0, 0, 0, 7], 5, [4, 4]]],
        [[[15, 16], 2, 1, [0, 0, 0, 7, 0], 6, [5, 5]],
         [[15, 17], 1, 1, [0, 0, 0, 7], 5, [4, 4]],
         [[16, 17], 0, 1, [0, 0, 0, 0], 4, [4, 4]],
         [[16, 18], 0, 2, [0, 0, 0], 3, [3, 3]]],
        [[[2, 0], [2], [2, 2], [2, 3]],
         [[1, 0], [1], [1, 2], [1, 3]],
         [[], [4], [4, 2], [4, 3]],
         [[0], [], [2], [3]]]],
 4014: [[[[15, 19], 2, 2, [0, 7], 3, [2, 2]],
         [[16, 18], 3, 1, [0, 0, 0], 3, [3, 3]],
         [[16, 19], 2, 1, [0, 0], 2, [2, 2]],
         [[16, 20], 1, 1, [0], 1, [1, 2]],
         [[17, 18], 4, 1, [0, 0, 0, 2], 4, [4, 4]],
         [[17, 20], 0, 1, [0, 2], 2, [2, 3]]],
        [[[18, 16], 2, 1, [0, 0, 0, 1, 1], 7, [5, 5]],
         [[18, 17], 1, 1, [0, 0, 0, 1, 2], 6, [5, 5]],
         [[19, 17], 0, 1, [0, 0, 0, 1, 2, 2], 7, [6, 6]]],
        [[[1, 1, 1], [1, 1, 2], [1, 1, 2, 2]],
         [[1, 1], [1, 2], [1, 2, 2]],
         [[0, 1, 1], [0, 1, 2], [0, 1, 2, 2]],
         [[0, 0, 1, 1], [0, 0, 1, 2], [0, 0, 1, 2, 2]],
         [[0, 1], [0, 2], [0, 2, 2]],
         [[6, 0, 0, 1, 1], [6, 0, 0, 1, 2], [6, 0, 0, 1, 2, 2]]]]}


def _sources():
    rows, pins, keys, rooms, *_ = handoff._sources()
    _, actors, edges, _ = crossing._sources()
    footprint = [(p, [(k, rows[k][4]) for k in ks]) for p, ks in sorted(actors.items()) if p[0] in keys]
    prior = overlap.report()["rooms"]
    exits = approach.report()["exits"]
    specs, table = [], []
    for birth, room, pair in zip((3, 4), rooms, prior, strict=True):
        floor = room["floor"]
        a, b, c = keys[floor]
        refs, stand, look = crossing.TRIPS["timed", birth]
        entry = edges[refs[-1]]
        doors = [r for r in exits if r["source"][0] == floor]
        require(entry.condition == "clock" and pair["site"] == room["site"]
                and actors[tuple(room["site"])] == [a, b] and actors[tuple(room["issuer"])] == [c]
                and tuple(r["ref"] for r in doors) == approach.PAIRS[floor]
                and tuple(doors[0]["source"]) == entry.destination
                and all(tuple(r["start"]) == stand and r["component"] == pair["reachable_cells"] for r in doors),
                "different room, landing or owners")
        timed_line, = [(n, code) for ref, n, code in approach.chart.prior.TIMED if ref == entry.ref]
        for n, code, edge in [(*timed_line, entry), *[(d["table_line"], "NULL", edges[d["ref"]]) for d in doors]]:
            key, = actors[edge.source]
            table.append((n, code, edge, key, rows[key][4]))
        specs.append((room, pair, entry, stand, look, doors))
    pin = digest([specs, footprint, table, approach.chart.prior.TABLE, [rows[k] for group in keys.values() for k in group],
                  {f: crossing.MAPS[f] for f in keys}, home.walk.MAPSET, DIRECTIONS, EXE_EXPECTED_SHA,
                  handoff.INPUT, overlap.OBS, approach.OBS])
    require(pin == INPUTS, "changed room stand inputs")
    return rows, pins, keys, footprint, table, specs


def _paths(grid, start, diagonal=True):
    # Unit-cost breadth first search. An occupied start cannot be revisited.
    paths, queue = {start: []}, deque([start])
    while queue:
        x, y = queue.popleft()
        for i, (dx, dy) in enumerate(DIRECTIONS):
            p = x+dx, y+dy
            if p in paths or not grid.free(p):
                continue
            if dx and dy and (not diagonal or not grid.free((x+dx, y)) or not grid.free((x, y+dy))):
                continue
            paths[p] = paths[x, y]+[i]
            queue.append(p)
    return paths


def _poses(root, probe, rows, pins, owners, room, pair, region):
    groups = []
    for i, key in enumerate(owners):
        site = tuple(room["issuer" if i == 2 else "site"])
        floor, x, y = site
        row = rows[key]
        arg, _, pin = row[15][0]
        checked(root, "data/npc/"+arg, pins[arg])
        entry = dict(list(handoff.timed.iter_blocks(root/"data/npc"/key[0]))[key[1]])
        location = entry[b"borncorner" if i == 2 else b"borncenter"]
        require(int(entry[b"floorid"]) == floor and int(entry[b"dir"]) == row[10]
                and tuple(map(int, location.split(b","))) == site[1:]*(2 if i == 2 else 1)
                and entry[b"enemy"] == b"npcgen_warpman|file:"+arg.encode() and pin == pins[arg][1],
                "changed argument, position or direction")
        arg_bytes = handoff.timed.merge_file(root/"data/npc"/arg)
        hits = probe.check(arg_bytes, site, row[10], i != 0)
        require(hits == overlap._hits(row[10]), "different facing matrix")
        poses, kept = {}, []
        for distance, side, look in hits:
            dx, dy = DIRECTIONS[side]
            p = x+distance*dx, y+distance*dy
            if p in region:
                poses[p] = [look, distance]
                kept.append([distance, side, look])
        require(poses and (i == 2 or kept == pair["passed"][i]), "changed shared poses")
        groups.append(poses)
    require(groups[0] == groups[1], "different same-cell poses")
    return groups[2], groups[0]


def _walks(grid, landing, doors, groups, region):
    arrivals = _paths(grid, landing)
    cardinal = _paths(grid, landing, False)
    require(landing in grid.blocked and grid.point(landing) and len(region) == doors[0]["component"]
            and arrivals.keys() == cardinal.keys() == region | {landing}, "disconnected landing")
    paths = {}
    for p in groups[0].keys() | groups[1].keys():
        home.path._replay(grid, landing, p, arrivals[p], True)
        home.path._replay(grid, landing, p, cardinal[p], False)
        paths[p] = _paths(grid, p)
        require(paths[p].keys() == region, "changed region")
    poses = []
    for group in groups:
        samples = []
        for p, orientation in sorted(group.items()):
            lengths = []
            for door in doors:
                goal = tuple(door["source"][1:])
                moves = home.path._find(grid, p, goal, True)
                home.path._replay(grid, p, goal, moves, True)
                step, = [s for s in door["samples"] if s[-1] and s[-2] is None]
                require(moves[-1] == step[1] and len(moves) == len(paths[p][tuple(step[0])])+1,
                        "different final approach")
                lengths.append(len(moves))
            samples.append([list(p), *orientation, arrivals[p], len(cardinal[p]), lengths])
        poses.append(samples)
    # The same open-cell graph is reversible. Keep a shortest witness for
    # every ordered issuer-to-shared pair, including empty paths.
    matrix = []
    for a in sorted(groups[0]):
        row = []
        for b in sorted(groups[1]):
            moves = paths[a][b]
            require(len(moves) == len(paths[b][a]), "asymmetric walk")
            if a != b:
                home.path._replay(grid, a, b, moves, True)
            row.append(moves)
        matrix.append(row)
    return [*poses, matrix]


def _measure(root, sources):
    rows, pins, keys, footprint, table, specs = sources
    lines = checked(root, "data/map/mapwarp.txt", approach.chart.prior.TABLE).splitlines()
    approach.chart.prior._rows([line.split(b":") for line in lines], table)
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = overlap._Reach(raw, symbols(raw))
    names = {k[0] for _, owners in footprint for k, _ in owners} | {overlap.TEMPLATE}
    data = {name: checked(root, "data/npc/"+name, pins[name]) for name in names}
    for pos, owners in footprint:
        for key, pin in owners:
            row = rows[key]
            require(row[5] == pos[0] and sha256(data[key[0]][row[2]:row[3]]).hexdigest() == pin,
                    "changed CREATE footprint")
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    out = {}
    for room, pair, entry, stand, look, doors in specs:
        f = room["floor"]
        grid = home.path._Grid(root, f, profile.images, {p for p, _ in footprint}, spec=crossing.MAPS[f])
        region = home._fill(grid, stand[1:])
        groups = _poses(root, probe, rows, pins, keys[f], room, pair, region)
        require(groups[1][stand[1:]] == [look, 1], "original timed stand")
        out[f] = _walks(grid, entry.destination[1:], doors, groups, region)
    return out


def _check(samples):
    require(digest(samples) == OBS and serialize(samples) == serialize(SAMPLES), "changed room walks")
    return samples


def _change(pairs, reverse=False):
    # Exactly one relocation. Minimize total walking, then the gap.
    choices = []
    for a, b, moves in pairs:
        if not moves:
            continue
        if reverse:
            a, b, moves = b, a, [(d+4) % 8 for d in reversed(moves)]
        choices.append((len(a[3])+len(moves), len(moves), a[0], b[0], moves))
    total, gap, start, end, moves = min(choices)
    return dict(total=total, gap=gap, first=start, second=end, moves=moves)


def _summary(spec, samples):
    room, pair, entry, stand, look, doors = spec
    issuer, shared, matrix = samples
    pairs = [(a, b, matrix[i][j]) for i, a in enumerate(issuer) for j, b in enumerate(shared)]
    common = [[a[0], a[1], b[1]] for a, b, moves in pairs if not moves]
    previous = [list(stand[1:]), look]
    overlaps = []
    for role, poses in (("issuer", issuer), ("shared", shared)):
        for xy, direction, *_ in poses:
            for door in doors:
                for pos, heading, _, _, terrain, side, passed in door["samples"]:
                    if xy == pos:
                        overlaps.append([role, xy, direction, door["ref"], heading, terrain, side,
                                         bool(passed and side is None)])
    groups = issuer, shared
    return dict(floor=room["floor"], entry=entry.ref, landing=list(entry.destination[1:]),
                region=pair["reachable_cells"], issuer=room["issuer"][1:], issue_item=room["issue_item"],
                shared=room["site"][1:], timed_pose=previous, doors=[d["ref"] for d in doors],
                issuer_poses=issuer, shared_poses=shared, issuer_to_shared_moves=matrix,
                nearest_steps=[min(len(s[3]) for s in g) for g in groups],
                adjacent_only_steps=[min(len(s[3]) for s in g if s[2] == 1) for g in groups],
                common=common, minimum_gap=min(len(m) for _, _, m in pairs),
                minimum_relocation=min(len(m) for _, _, m in pairs if m),
                from_timed_pose=min(len(m) for _, b, m in pairs if b[:2] == previous),
                issuer_first=_change(pairs), shared_first=_change(pairs, True), door_pose_matches=overlaps)


def report(root=None):
    sources = _sources()
    samples = _check(deepcopy(SAMPLES) if root is None else _measure(Path(root).resolve(), sources))
    rooms = [_summary(spec, samples[spec[0]["floor"]]) for spec in sources[-1]]
    return dict(schema="stoneage.quest.request-gate-room-stands.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, rooms=rooms,
                direction_vectors=[list(d) for d in DIRECTIONS], role_order=["issuer", "shared"],
                shared_roles=["transfer", "courier_receiver"], facing_trials=len(rooms)*3*2*8*8,
                pose_columns=["xy", "look", "distance", "landing_moves", "cardinal_steps", "door_steps"],
                common_columns=["xy", "issuer_look", "shared_look"],
                door_match_columns=["role", "xy", "look", "door", "heading", "terrain", "side_exit",
                                    "strict_last_step"],
                selected=None, limits=dict(admission=False, live_presence=False, actual_order=False,
                    dispatch=False, turning=False, movement=False, automatic_return=False,
                    event_input=False, transfer=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
