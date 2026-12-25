"""Measure the approaches to task 32/33/34 without granting timed or service transitions."""
import argparse
from pathlib import Path
import re

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_clock as clock
from tools import stoneage_quest_request_mugen as mugen
from tools import stoneage_quest_request_timed as timed
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, git_blob, read, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-PASSAGE-20261225.json"
BLOB = "5c89509f0e52b502c2794f2a384f27cb80d1ca5a"
FLOORS = (400, 41, 42, 6000)
START, ASK = (6000, 32, 68), (6000, 73, 54)
LIMITS = dict(timed_dispatch=False, service_execution=False, combat=False, dynamic_npc=False,
              direct_delivery=False, live_route=False, player_write=False)
MAPS = (
    ("data/map/seimu/400", 400, "320ac7dbeea649eff7d8c48fc1bd43a71cb4b6dbf74a59efffd2b1fcf2f4c9eb"),
    ("data/map/seimu/dungeon/dun_4_01_01", 41, "fa8f85588833e9767ccfb6529b6b22f4a0591d67d3ded20e2bed156a2124bdf6"),
    ("data/map/seimu/dungeon/dun_4_01_02", 42, "a02563b841139d7c225913974343e278b897c261c3526a65691dc270fe715239"),
    ("data/map/seimu/kinui/6000", 6000, "95ccd928eff9dec04d511869272ec0efac0567d9edcca4c27f1eb6db14b984bd"),
)


def _geometry():
    ordinary, conditional = access._classic()
    edges = [e for e in ordinary + conditional + access._extension() if e.source[0] in FLOORS]
    warps = {e.source: (e.ref, e.destination) for e in edges}
    require(len(warps) == len(edges) == 125 and warps[START] == (2187, (40, 6, 3)), "four-floor geometry")
    occupied = set()
    for r in read(NPC)["create_rows"]:
        if r[5] not in FLOORS:
            continue
        rect = r[7] or r[8]
        require(rect and (rect[:2] == rect[2:] if r[7] else rect[2:] == [1, 1]), "actor shape")
        occupied.add((r[5], *rect[:2]))
    require(set(warps) <= occupied, "missing warp evidence")
    occupied -= set(warps)
    require(len(occupied) == 22 and ASK in occupied, "placement count")
    sources = timed.source_scope()["timed"]
    stops = {tuple(r["source"]) for r in sources}
    require(stops == {e.source for e in conditional if e.source[0] in FLOORS}
            and all(warps[tuple(r["source"])] == (r["placement"], tuple(r["target"])) for r in sources),
            "conditional cells")
    return warps, occupied, stops


def _maps(root):
    root = Path(root)
    profile = walk.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == walk.MAPSET, "mapset")
    result = {}
    for name, floor, sha in MAPS:
        raw = walk.parse_ls2map((root / name).read_bytes())
        require(raw.floor_id == floor and sha == raw.payload_sha256, "floor identity")
        result[floor] = raw.collision_map(), profile.collision_profile_for(raw)
    return result


def _segment(maps, warps, reserved, stops, start, goal):
    require(walk._point(maps, start) and start not in reserved and goal in reserved, "endpoint")
    try:
        stand, face, moves = walk._search(maps, warps, reserved, start, goal, no_entry=stops)
    except walk.NoPath as exc:
        return dict(reached=False, cells=exc.count, digest=exc.reachable_sha256)
    walk._replay(maps, warps, reserved, start, goal, stand, face, moves, True, no_entry=stops)
    return dict(reached=True, stand=list(stand), facing=face, steps=len(moves), digest=digest(moves),
                crossings=[n for _, _, _, n, _ in moves if n is not None])


def private_check(root):
    maps = _maps(root)
    warps, occupied, stops = _geometry()
    require(all(walk._point(maps, point) for point in set(warps) | occupied), "non-walkable source cell")
    service = mugen.private_check(root)
    source = timed.private_check(root)
    require(digest(service) == digest(mugen.source_scope()) and digest(source) == digest(timed.source_scope()),
            "observed source drift")

    def segment(start, goal, avoid=occupied):
        return _segment(maps, warps, avoid, stops, start, goal)

    first = segment(START, ASK)
    def to_markers(current):
        approach = {}
        for row in source["timed"]:
            point = tuple(row["source"])
            witness = segment(current, point, occupied | {point})
            # Only the static approach. End before entering the conditional source.
            require(walk.ordinary_step_allowed(*maps[400], origin=walk.MapPosition(*witness["stand"]),
                    destination=walk.MapPosition(*point)).allowed, "last step before gate")
            approach[str(row["placement"])] = witness
        return approach

    blocked, gates, final, back = {}, [], [], []
    for f in (41, 42):
        arrival = (f, 11, 8)
        target = (f, 34, 25)
        guards = {(f, x, 41) for x in (33, 34)}
        blocked[str(f)] = [segment(arrival, target, mask) for mask in (occupied, occupied - guards)]
    for row in service["sites"]:
        point, landing = tuple(row["source"]), tuple(row["destination"])
        gates.append(segment((point[0], 11, 8), point))
        # New, disconnected fixture at the literal destination. Never change
        # its floor to the source floor or emulate a battle or service.
        target = (landing[0], 34, 25)
        final.append(segment(landing, target))
        back.append(segment(tuple(final[-1]["stand"]), ASK))
    landing, = {tuple(row["stand"]) for row in back}
    return dict(entry=first, approaches=to_markers(tuple(first["stand"])), repeat=to_markers(landing),
                blocked=blocked, gates=gates, deliveries=final, returns=back)


def _verify_segment(warps, reserved, stops, trace, start, site, distance):
    require(type(trace["reached"]) is bool and re.fullmatch("[0-9a-f]{64}", trace["digest"]),
            "invalid segment")
    if distance < 0:
        require(not trace["reached"] and set(trace) == {"reached", "cells", "digest"}
                and trace["cells"] == -distance, "unsubstantiated entrance")
        return
    require(trace["reached"] and type(trace["steps"]) is int and trace["steps"] == distance, "step count")
    pos = start
    lower = 0
    for ref in trace["crossings"]:
        pairs = [(p, dest) for p, (n, dest) in warps.items() if n == ref and p[0] == pos[0]]
        require(type(ref) is int and len(pairs) == 1, "wrong direction")
        point, dest = pairs[0]
        require(point not in stops and dest[0] in FLOORS, "conditional trigger or external detour")
        lower += walk._distance(pos, point, True)
        pos = dest
    stand = tuple(trace["stand"])
    require(stand[0] == site[0] and stand not in reserved and stand not in warps
            and walk.front_cell(dict(xy=stand[1:], direction=trace["facing"]), 1) == site[1:]
            and distance >= lower + walk._distance(pos, stand, True), "approach or facing")
    return stand


def _verify(data, services, sources):
    warps, occupied, stops = _geometry()

    def check(trace, start, site, distance):
        return _verify_segment(warps, occupied, stops, trace, start, site, distance)

    require(set(data) == {"entry", "approaches", "repeat", "blocked", "gates", "deliveries", "returns"},
            "passage scope")
    first = check(data["entry"], START, ASK, 42)
    require(set(data["blocked"]) == {"41", "42"}, "unmeasured floors")
    for f, size in ((41, 6077), (42, 6202)):
        for row, count in zip(data["blocked"][str(f)], (size, size + 2), strict=True):
            check(row, (f, 11, 8), (f, 34, 25), -count)
    arrivals = set()
    for gate, delivery, back, site in zip(data["gates"], data["deliveries"], data["returns"],
                                          services["sites"], strict=True):
        point, landing = tuple(site["source"]), tuple(site["destination"])
        f = point[0]
        require(point in occupied and landing == (41, point[1], 39) and landing not in warps,
                "unmeasured service destination")
        check(gate, (f, 11, 8), point, 33 if f == 41 else 34)
        stand = check(delivery, landing, (41, 34, 25), 16)
        arrivals.add(check(back, stand, ASK, 119))
        require(back["crossings"].count(2787) == 1 and 2790 not in back["crossings"],
                "duplicate return")
    require(arrivals == {(6000, 74, 55)}, "return seam")
    for tag, start, distances in (("approaches", first, (85, 82, 83, 85, 96)),
                                  ("repeat", next(iter(arrivals)), (84, 81, 82, 84, 98))):
        legs = data[tag]
        require(set(legs) == {str(r["placement"]) for r in sources["timed"]}, "portal choices")
        for r, count in zip(sources["timed"], distances, strict=True):
            check(legs[str(r["placement"])], start, tuple(r["source"]), count)
    return dict(floors=4, actors=len(occupied), conditional_approaches=10, blocked_controls=4,
                service_sites=4, configured_delivery_floors=[41], first_steps=42,
                steps_after_reference_landing=16, return_steps=119, segments=27)


def collect(data):
    services, sources = mugen.source_scope(), timed.source_scope()
    warps, occupied, stops = _geometry()
    clock.verify(clock.load_report())
    placements = [s for s in frozen_catalogue()["source_creation_references"]
                  if s["original_script_path"] == "seimu/event/event01_2"]
    require(len(placements) == 2 and {(41, 34, 25), (42, 34, 25), ASK} <= occupied,
            "two references for the same receiving script")
    scope = digest([services, sources, MAPS, walk.MAPSET, sorted(warps.items()), sorted(occupied),
                    sorted(stops), placements])
    return dict(schema="stoneage.quest.request-passage.r1", clock_blob=clock.BLOB,
                scope_sha256=scope, observation=data, summary=_verify(data, services, sources), limits=LIMITS)


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    require(digest(collect(report["observation"])) == digest(report), "invalid passage claims")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified passage evidence")
    return report["summary"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(collect(private_check(args.root))))
    else:
        print(serialize(verify(load_report())))
