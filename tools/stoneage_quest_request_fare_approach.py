"""Client DAT approach witnesses for two paid sites, with a 31001 control.

Starts are controlled landings. The 31001 client result is a comparison only
and does not adjudicate conflicting server maps or change the active route.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_postfare as post
from tools import stoneage_quest_request_timed as timed
from tools import stoneage_quest_request_walk as walk
from tools import stoneage_recovered25_client_collision_provider as client
from tools.stoneage_dat_probe import EVENT_MASK, parse_dat
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load

MAPS = {
    40: (20, 20, "3c62e11cba026ab27b212d7450ebdc9b73859bb7f3037657b2a6b70a8d3ec874"),
    31001: (50, 50, "eed2e63e26deac3bcf0a36ea2975311f43f5ff13c132f7d4a2f6cbdbafc193f7"),
}
SAMPLES = {
    2183: (False, 16, "2a52de7cff15be520af073140bb08f324dd00a19aa602a11393fd3f656eca59c",
           22, "27be9178ac5fe39d6559d5315c9bd29d330cfb9027cd62a43764bf61c247ac98"),
    2187: (True, 6, "b2176487a9f534871b9c8a2e658a84626d4b434b0e0bb9204783f61553478291",
           9, "a8a9b57536af6c259fbaec4361d7cc5216bcaf2b9c42edeb22e1d9c1738b7274"),
    2036: (None, 50, "19b69b275b1986170dc9da415f48570891166adb4b21996532c75566639f309c",
           64, "fd4ce2202a48d6b8269b8722bbbfbcbc4bc733df655154ef80bc38c128a1cedf"),
    2038: (None, 50, "48304afd644bf289fcfbe19616ec0050f86a9eb549ef0b872b2d610f4b053502",
           65, "a2c4003f353b000506e525b26524a1527637738c55d9bd667b5152cb37963c0b"),
}


def _sources():
    ordinary, _ = access._classic()
    edges = {e.ref: e for e in ordinary + access._extension()}
    warps = {e.source for e in edges.values() if e.source[0] in MAPS}
    npcs, classic = set(), set()
    for row in read(NPC)["create_rows"]:
        if row[5] in MAPS:
            require(row[7] and row[7][:2] == row[7][2:] and row[9] == 1, "fixed client placement")
            (classic if row[11] == "npcgen_warp" else npcs).add((row[5], *row[7][:2]))
    require(classic == warps and len(warps) == 4 and len(npcs) == 8 and not npcs & warps,
            "client occupancy")
    sample = _load(walk.FACING, "59249b01090f45d8de661a33378c5ff5d1734002")
    adjacent = sample["result"]["grid"]["_NPC_WarpManTalked"][0]
    require(adjacent["distance"] == 1 and adjacent["cases"] == 512 and not adjacent["disagreement_count"]
            and adjacent["counts"] == {"mutual": 8, "single": 56, "refused": 448}, "WarpMan facing")
    approaches = []
    for gate, ingress, stand, facing in zip(timed.source_scope()["paid"], (2183, 2187),
                                          ((40, 12, 17), (40, 2, 8)), (4, 6), strict=True):
        site = tuple(gate["source"])
        start = edges[ingress].destination
        require(start[0] == site[0] == stand[0] == 40 and start not in npcs and site in npcs
                and stand not in npcs | warps and facing % 2 == 0
                and walk.front_cell(dict(xy=stand[1:], direction=facing), 1) == site[1:], "paid approach")
        approaches.append(dict(path=gate["path"], key=gate["key"], ingress=ingress, start=list(start),
                               site=list(site), stand=list(stand), facing=facing, offset=list(walk.DIRECTIONS[facing]),
                               east=[40, site[1] + 1, site[2]]))
    controls = []
    for exit_id in (2036, 2038):
        start, edge = edges[2040].destination, edges[exit_id]
        require(start == (31001, 7, 4) and start in warps and edge.source[0] == 31001
                and edge.destination == (300, 383, 432), "31001 control direction")
        controls.append(dict(ingress=2040, start=list(start), placement=exit_id,
                             trigger=list(edge.source), destination_reference=list(edge.destination)))
    return approaches, controls, npcs, warps


class _Grid:
    """Treat the chosen endpoint as terminal for the shared strict walk check."""

    def __init__(self, hitmap, occupied, goal):
        self.hit = hitmap
        self.blocked = occupied | {goal}
        self.cache = hitmap.cells

    def point(self, p):
        x, y = p
        return 0 <= x < self.hit.width and 0 <= y < self.hit.height and not self.hit.blocked_at(x, y)

    def free(self, p):
        return p not in self.blocked and self.point(p)

    def index(self, p):
        return p[1] * self.hit.width + p[0]


def _client_maps(root, warps):
    adrn = (root / "client/adrn_15.bin").resolve()
    require(adrn.is_relative_to(root), "external ADRN")
    profile = client._profile_from_recovered25_adrn(adrn)
    maps = {}
    for f, (w, h, pin) in MAPS.items():
        name = f"client/{f}.DAT"
        checked(root, name, (8 + 6 * w * h, pin))
        width, height, tile, parts, event = parse_dat(root / name)
        require((w, h) == (width, height), "DAT dimensions")
        events = {(i % w, i // w): v & EVENT_MASK for i, v in enumerate(event) if v & EVENT_MASK}
        require(events == {p[1:]: 3 for p in warps if p[0] == f}, "client event plane")
        maps[f] = client.build_client_hit_map(width=w, height=h, tile=tile, parts=parts, event=event,
                                             profile=profile)
    return maps


def _measure(row, hit, occupied):
    start = tuple(row["start"][1:])
    approach = "stand" in row
    goal = tuple(row["stand" if approach else "trigger"][1:])
    require((goal not in occupied) == approach, "station or trigger")
    grid = _Grid(hit, occupied, goal)
    east = None
    if approach:
        p = tuple(row["east"][1:])
        east = p not in occupied and grid.point(p)
        require(not east or p == goal, "untested east approach")
    values = [east]
    for diagonal in (True, False):
        moves = post._find(grid, start, goal, diagonal)
        post._replay(grid, start, goal, moves, diagonal)
        values.extend([len(moves), digest([row, diagonal, moves])])
    return tuple(values)


def _observed(root, sources):
    approaches, controls, npcs, warps = sources
    maps = _client_maps(root, warps)
    result = {}
    for row in approaches + controls:
        f = row["start"][0]
        result[row.get("placement", row["ingress"])] = _measure(
            row, maps[f], {p[1:] for p in npcs | warps if p[0] == f})
    return result


def _report(sources, samples):
    require(digest(samples) == digest(SAMPLES), "approach observations")
    approaches, controls, npcs, warps = sources
    for row in approaches + controls:
        east, steps, path_hash, cardinal, axis_hash = samples[row.get("placement", row["ingress"])]
        if "stand" in row:
            require(east is (row["stand"] == row["east"]) and tuple(row["east"]) not in npcs | warps,
                    "east control")
            row.update(east_usable=east)
        row.update(steps=steps, walk_sha256=path_hash, cardinal_steps=cardinal, cardinal_sha256=axis_hash)
    return dict(schema="stoneage.quest.request-fare-approach.r1", approaches=approaches,
                client_controls_31001=controls, controlled_starts=True,
                evidence=dict(profile=client.SEMANTIC_PROFILE, role=client.EVIDENCE_ROLE,
                              exact_binary=client.EXACT_RECOVERED25_BINARY_PROOF,
                              adrn_sha256=client.RECOVERED25_ADRN_SHA256,
                              dat_sha256={str(f): spec[-1] for f, spec in MAPS.items()},
                              occupancy_sha256=digest([sorted(npcs), sorted(warps)])),
                limits=dict(server_collision_verified=False, server_conflict_resolved=False, ingress_proved=False,
                            arrival_on_300_verified=False, native_dialogue=False, payment_executed=False,
                            live_travel=False, topology_changed=False))


def source_scope():
    return _report(_sources(), SAMPLES)


def private_check(root):
    sources = _sources()
    return _report(sources, _observed(Path(root).resolve(), sources))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="optional mixed25 root with client/ DAT and ADRN files")
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
