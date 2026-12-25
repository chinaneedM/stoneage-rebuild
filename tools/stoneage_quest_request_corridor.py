"""Static, bounded PC route checks for the simultaneous 41/42 exchanges.

Each service boundary splits the measurement. A vacant cell is an explicit
occupancy hypothesis. These tests never run an NPC service or battle.
"""
import argparse
import re
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_conditions as conditions
from tools import stoneage_quest_request_gate as gate
from tools import stoneage_quest_request_levels as levels
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_quest_exchange_audit import NPC, git_blob, read, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

PINS = (
    "2bd027f256ccdc96f051a92ad9dd5faf5663088cec11770191f9dfc2335953a6",
    "bc835ac399301e0d09fcfd17c14da90203cac4ddaa11325955182df85fdb448e",
    "a7e2ab45cfccc44edddd522133c21fe268d51d18ca0f4ff9794fb819a9efa09d",
    "eb2d0161fa8cbd9b1c32a87d9b6a9c7eb0e83a80ffdacd8d76aac30befcfbd54",
    "4d9f93ed80a761511393da4c41c58287db4d184d4e6a85777bb86d7d1bb3fd2f",
    "9ddd5464fcfb7726d2f932d53384910f396a2ffe7ed6e640f3be161d264f4363",
    "054faa5a1028b653a6d70513793fdbe49cf9ec0fb72164cfa3e111af1072b7c6",
    "08cc291945d907ae7e39b7555a69d74748306b44b926e89b0c41921db7545fb8",
    "b1cbe52d8bceaadb374cad2f56490acb18d71cac7b300619bd7781270dd3def1",
    "a77a47839890f8a1f9a9f13fe7b303d892a0e289764daabdb9cdbb80804a280f",
    "e3fd600f109094146966245ec4bf4249792a86907b3e4f92d1206e256e6768b8",
    "4b4db7e8d6921b0dd1abd8f19dca016f87b042fe86d796d05dc043bc3e677272",
    "9ea09b9f0477fe20c3b4ea434e1b1209d3f5364c31c68ab84c2d2c31e6e8cf2d",
    "b19416b25136b8e3e0a73b686d6b3ae951062c7075fd97d9bf599bc70f024a69",
    "0dedb22a5662cd78decb759e875dc456967d3d6fa75b8a48bb5181f8a9a1435a",
)
FLOORS = tuple(range(11201, 11216))
START = (11201, 29, 79)
WEST, EAST = (11208, 26, 40), (11208, 42, 38)
GATE = (11214, 41, 36)
ARRIVAL = (11215, 9, 16)
SITE = (11215, 10, 10)
BACK = (11214, 41, 41)
FERRY = (11206, 5, 42)
NORTH = (11206, 5, 34)
NORTH_ACTOR = (11206, 5, 36)
VACANCIES = {"occupied": (), "west_empty": (WEST,), "east_empty": (EAST,), "both_empty": (WEST, EAST)}


def _maps(root):
    folder = Path(root) / "data/map"
    profile = walk.parse_mapset_collision_profile((folder / "mapset.txt").read_bytes())
    require(profile.payload_sha256 == walk.MAPSET, "mapset")
    maps = {}
    for floor, sha in zip(FLOORS, PINS, strict=True):
        path = folder / "sainasu/dungeon/genou" / f"dan_1_12_{floor - 11200:02d}"
        source = walk.parse_ls2map(path.read_bytes())
        require(source.floor_id == floor and source.payload_sha256 == sha, "server floor")
        maps[floor] = source.collision_map(), profile.collision_profile_for(source)
    return maps


def _geometry():
    edges = [e for e in access._classic()[0] if e.source[0] in FLOORS]
    require(len(edges) == 54 and sorted(e.ref for e in edges) == list(range(2373, 2427)),
            "unexpected ordinary edges")
    warps = {e.source: (e.ref, e.destination) for e in edges}
    require(len(warps) == len(edges) and all(d[0] != 11215 for n, d in warps.values())
            and [d for n, d in warps.values() if 2420 <= n <= 2422] == [BACK] * 3, "entrance or exit")
    points = set()
    for row in read(NPC)["create_rows"]:
        if row[5] in FLOORS:
            rect = row[7] or row[8]
            require(rect and (rect[:2] == rect[2:] if row[7] else rect[2:] == [1, 1]), "placement extent")
            point = (row[5], *rect[:2])
            require(point not in points, "duplicate position")
            points.add(point)
    actors = points - set(warps)
    require(set(warps) <= points and actors == {WEST, EAST, GATE, SITE, FERRY, NORTH_ACTOR,
                                                        (11215, 7, 11), (11215, 13, 11)}, "occupancy")
    return warps, actors


def _journey(maps, warps, occupied, start, site, diagonal=True):
    require(walk._point(maps, start) and start not in occupied and site in occupied, "journey endpoint")
    try:
        stand, face, moves = walk._search(maps, warps, occupied, start, site, diagonal=diagonal)
    except walk.NoPath as blocked:
        return dict(reached=False, cells=blocked.count, digest=blocked.reachable_sha256)
    walk._replay(maps, warps, occupied, start, site, stand, face, moves, diagonal)
    return dict(reached=True, steps=len(moves), stand=list(stand), facing=face,
                crossed=[list(p) for _, _, _, _, p in moves if p in (WEST, EAST)],
                placements=[n for _, _, _, n, _ in moves if n is not None], digest=digest(moves))


def measure(root):
    maps = _maps(root)
    warps, occupied = _geometry()
    require(all(walk._point(maps, p) for p in warps), "blocked source")
    trials = {}
    for key, empty in VACANCIES.items():
        avoid = occupied - set(empty)
        trials[key] = {name: _journey(maps, warps, avoid, a, b, diagonal)
                       for name, a, b, diagonal in (
                           ("inbound", START, GATE, True), ("return", BACK, FERRY, True),
                           ("north", BACK, NORTH_ACTOR, True),
                           ("axis_in", START, GATE, False), ("axis_back", BACK, FERRY, False))}
    controls = {name: _journey(maps, warps, occupied, a, b)
                for name, a, b in (("after_gate", ARRIVAL, SITE), ("after_service", NORTH, NORTH_ACTOR),
                                   ("approach_west", START, WEST), ("approach_east", START, EAST),
                                   ("no_11215", BACK, SITE), ("north_to_south", NORTH, FERRY))}
    exits = [_exit(maps, warps, occupied, tuple(controls["after_gate"]["stand"]), i)
             for i in (2420, 2421, 2422)]
    exits.extend(_exit(maps, warps, occupied, NORTH, i) for i in (2373, 2374, 2375))
    return dict(trials=trials, controls=controls, exits=exits)


def _exit(maps, warps, occupied, start, number):
    """Witness walking up to and stepping on one exit. Do not follow outside cells."""
    trigger, = [p for p, (ref, _) in warps.items() if ref == number]
    stand, face, moves = walk._search(maps, warps, occupied | {trigger}, start, trigger)
    walk._replay(maps, warps, occupied | {trigger}, start, trigger, stand, face, moves, True)
    require(trigger not in occupied and walk.ordinary_step_allowed(
        *maps[stand[0]], origin=walk.MapPosition(*stand), destination=walk.MapPosition(*trigger)
    ).allowed, "cannot step on exit")
    _, dest = warps[trigger]
    require(dest[0] not in maps or (walk._point(maps, dest) and dest not in occupied), "blocked landing")
    return dict(steps=len(moves) + 1, last_warp=number, target=list(dest),
                destination_inside_sample=dest[0] in maps, digest=digest([moves, stand, face, trigger, dest]))


NAME = "STONEAGE-QUEST-REQUEST-CORRIDOR-20261225.json"
BLOB = "138f49b9b29b46a7579076d792ec5a2803c18b01"
LIMITS = dict(gate_effect=False, clock_units=False, service_trigger=False, inventory_debit=False,
              battle=False, native_travel=False, player_write=False, uninterrupted_route=False)


def _references():
    ev, gates = gate.source_scope(), conditions.source_scope()
    first, service, level = gates["gates"]
    require(tuple(first["target"]) == START and tuple(service["source"]) == FERRY
            and tuple(service["target"]) == NORTH and service["del_item"] == 2758
            and level["level_gt"] == 0 and first["level_gt"] == service["level_gt"] == 69
            and first["end_event"] == 4, "service binding")
    require(tuple(ev["source"]) == GATE and tuple(ev["destination"]) == ARRIVAL
            and tuple(ev["geometry"]["return_point"]) == BACK
            and tuple(tuple(r["source"]) for r in ev["guards"]["sites"]) == (WEST, EAST)
            and ev["guards"]["destination"] is None, "actor binding")
    plan = walk.routes.replay_steps("interlock")
    require(plan[0]["site"] == plan[-1]["site"] == SITE and plan[2]["site"][0] == 11107,
            "task 41/42 binding")
    require(len(gates["cases"]) == 20 and all(c["free_match"][0] is (c["level"] >= 70 and c["end4"])
            for c in gates["cases"]), "entrance cases")
    warps, actors = _geometry()
    return digest([ev, gates, plan, PINS, walk.MAPSET, sorted(warps.items()), sorted(actors)])


def _verify_journey(row, start, site, warps, count, opened):
    require(type(row["reached"]) is bool and re.fullmatch("[0-9a-f]{64}", row["digest"]), "walk evidence")
    if count < 0:
        require(not row["reached"] and row["cells"] == -count and set(row) == {"reached", "cells", "digest"},
                "unwitnessed crossing")
        return
    require(row["reached"] and type(row["steps"]) is int and row["steps"] == count
            and row["crossed"] == ([list(opened)] if opened else []), "witness steps or occupied crossing")
    pos = start
    lower = 0
    for ref in row["placements"]:
        choices = [(a, b) for a, (n, b) in warps.items() if n == ref and a[0] == pos[0]]
        require(type(ref) is int and len(choices) == 1, "missing link")
        src, dest = choices[0]
        lower += walk._distance(pos, src, True)
        pos = dest
    stand = tuple(row["stand"])
    require(stand[0] == site[0] and stand not in warps and
            walk.front_cell(dict(xy=stand[1:], direction=row["facing"]), 1) == site[1:]
            and lower + walk._distance(pos, stand, True) <= row["steps"], "endpoint")


def _inspect(data):
    trials, controls = data["trials"], data["controls"]
    warps, _ = _geometry()
    expected = {"occupied": (-11983, -5332, -5332, -11983, -5332),
                "west_empty": (1299, 780, -8782, 1573, 990),
                "east_empty": (1323, 804, -8782, 1606, 1023),
                "both_empty": (1299, 780, -8783, 1573, 990)}
    checks = {"inbound": (START, GATE), "return": (BACK, FERRY), "north": (BACK, NORTH_ACTOR),
              "axis_in": (START, GATE), "axis_back": (BACK, FERRY)}
    require(set(trials) == set(expected) and len(data["exits"]) == 6, "occupancy scenarios")
    for key, numbers in expected.items():
        require(set(trials[key]) == set(checks), "trial scope")
        for (test, (a, b)), count in zip(checks.items(), numbers, strict=True):
            opened = VACANCIES[key][0] if count > 0 else None
            _verify_journey(trials[key][test], a, b, warps, count, opened)
    fixed = {"after_gate": (ARRIVAL, SITE, 5), "after_service": (NORTH, NORTH_ACTOR, 1),
             "approach_west": (START, WEST, 800), "approach_east": (START, EAST, 837),
             "no_11215": (BACK, SITE, -5332), "north_to_south": (NORTH, FERRY, 5)}
    require(set(controls) == set(fixed) and controls["north_to_south"]["placements"] == [2426],
            "one-way control")
    for name, (a, b, count) in fixed.items():
        _verify_journey(controls[name], a, b, warps, count, None)
    for r, n in zip(data["exits"], (2420, 2421, 2422, 2373, 2374, 2375), strict=True):
        inside = n >= 2420
        require(r["last_warp"] == n and r["steps"] == (6 if inside else 511)
                and r["destination_inside_sample"] is inside
                and tuple(r["target"]) == (BACK if inside else (100, 278, 325)), "exit witness")
    return dict(floors=len(FLOORS), ordinary_edges=len(warps), guard_scenarios=len(trials),
                grid_cases=sum(map(len, trials.values())) + len(controls) + len(data["exits"]),
                service_cases=20, occupied_inbound=False, ordinary_north_return=False)


def collect(observation):
    return dict(schema="stoneage.quest.request-corridor.r1", walk_blob=walk.BLOB, scope_sha256=_references(),
                observation=observation, limits=LIMITS,
                summary=dict(terrain=_inspect(observation["terrain"]),
                             callbacks=levels.verify_private(observation["levels"])))


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    require(digest(collect(report["observation"])) == digest(report), "corridor report drift")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified corridor")
    return report["summary"]


def private_check(root):
    for module in (gate, conditions):
        require(digest(module.private_check(root)) == digest(module.source_scope()), "source drift")
    return collect(dict(terrain=measure(root), levels=levels.private_check(root)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(private_check(args.root)))
    else:
        print(serialize(verify(load_report())))
