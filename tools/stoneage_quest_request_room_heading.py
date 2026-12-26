"""Check room path and sightline vectors against isolated client proposals.

Each direction has a fresh starting point, one supplied heading and a local
map window. No walk is executed. Sightlines are geometry checks, separate
from path steps. Reverse controls stop before the pending event handler.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_gate_client_reentry as reentry
from tools import stoneage_quest_request_room_approach as approach
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

client, queue = reentry.client, reentry.queue
INPUT = "a8cc589ceca6ced15998674876ceb52441a12820f8547a0e4d9d5650a5593492"
OBS = "58f292dc4cf88cb0fc79986f0ef16e34e759c16dead4dc87090438fca903684a"


def _inputs():
    prior = approach.report()
    require(not any(prior["limits"].values()) and prior["facing_reach"] == 1 and
            prior["direction_vectors"] == [list(v) for v in approach.directions] and
            len(set(approach.directions)) == 8 and set(approach.directions) == set(queue.VECTORS)
            and len(client.CLIENTS) == 2, "different room headings or clients")
    return prior["rooms"]


def _identity(rooms):
    return digest([approach.INPUT, approach.OBS, rooms, approach.directions, reentry.INPUT, reentry.OBS,
                   reentry.rooms.ROOMS, queue.INPUT, queue.OBS, queue.VECTORS, queue.window.FLAGS,
                   client.CLIENTS])


def _step(start, heading, code, probe, maps):
    require(type(heading) is int and 0 <= heading < 8 and code in (0, 3), "invalid step")
    dx, dy = approach.directions[heading]
    d = queue.VECTORS.index((dx, dy))
    floor, x, y = start
    target = floor, x+dx, y+dy
    expected = [1, 1, 1, 0] if code == 3 else [0, 0, 0, 0]
    if probe is None:
        outcome = expected
    else:
        w, h, events = maps[floor]
        require(0 <= target[1] < w and 0 <= target[2] < h and
                events[target[2]*w+target[1]] == queue.window.FLAGS | code, "different event plane")
        outcome = probe.direction(start, target, d, code, maps)
        require(outcome == expected, "different proposal state")
    return target, [heading, d, target[1], target[2], code, outcome]


def _collect(rooms, probe=None, maps=None):
    result = []
    for room in rooms:
        f, poses, landing = room["floor"], room["poses"], room["landing"]
        markers = [xy for xy, template, *_ in room["objects"] if template == 21]
        require(landing in markers, "unknown landing")
        first = [(None, i, p["moves"]) for i, p in enumerate(poses) if p["moves"]]
        paths, rays, returns = [], [], []
        for i, j, moves in [*first, *room["pairs"]]:
            goal = poses[j]
            start = landing if i is None else poses[i]["xy"]
            current = (f, *start)
            steps = []
            for move in moves:
                current, row = _step(current, move, 0, probe, maps)
                require(row[2:4] not in markers, "path includes an exit")
                steps.append(row)
            require(current == (f, *goal["xy"]) and steps and steps[-1][0] == goal["look"],
                    "wrong position or final direction")
            paths.append([i, j, steps])
            if i is not None:
                continue

            # Reverse only the very first proposal, separately for each path.
            out = steps[0]
            end, back = _step((f, *out[2:4]), (out[0]+4) % 8, 3, probe, maps)
            require(end == (f, *landing), "reverse step missed exit")
            returns.append([j, out[2:4], back])

            # Extend the final heading by one or two tile vectors. This is
            # independent of speech reach and says nothing about walking into an NPC.
            labels = [3] if goal["role"] == "issuer" else [1, 2]
            cells = {tuple(xy) for xy, _, label, _ in room["objects"] if label in labels}
            require(len(cells) == 1 and goal["distance"] in (1, 2), "ambiguous destination")
            ray = []
            for _ in range(goal["distance"]):
                current, row = _step(current, goal["look"], 0, probe, maps)
                require(row[1] == steps[-1][1], "changed heading along sightline")
                ray.append(row)
            require(current[1:] in cells and goal["facing"] == ([labels] if len(ray) == 1 else []),
                    "wrong target or immediate front cell")
            rays.append([j, goal["xy"], labels, goal["facing"], ray])
        result.append(dict(floor=f, landing=landing, paths=paths, rays=rays, returns=returns))
    return result


def _check(rows):
    require(digest(rows) == OBS, "different paths, directions or events")
    return rows


def report(client_root=None):
    rooms = _inputs()
    require(_identity(rooms) == INPUT, "different approach or client inputs")
    reference = _check(_collect(rooms))
    if client_root is not None:
        root = Path(client_root).resolve()
        maps = reentry._maps(root)
        for name in client.CLIENTS:
            probe = reentry._Reentry(client._image(root, name))
            actual = _check(_collect(rooms, probe, maps))
            require(serialize(actual) == serialize(reference), "client proposal drift")
    paths = [p for r in reference for p in r["paths"]]
    first = [p for p in paths if p[0] is None]
    following = [p for p in paths if p[0] is not None]
    rays = [p[-1] for r in reference for p in r["rays"]]
    controls = [p for r in reference for p in r["returns"]]
    counts = dict(initial_paths=len(first), initial_steps=sum(len(p[-1]) for p in first),
                  following_paths=len(following), following_steps=sum(len(p[-1]) for p in following),
                  path_events=sum(s[5][0] for p in paths for s in p[-1]),
                  adjacent=sum(len(r) == 1 for r in rays), two_tiles=sum(len(r) == 2 for r in rays),
                  ray_steps=sum(map(len, rays)), reverse_steps=len(controls),
                  reverse_events=sum(p[-1][5][0] for p in controls))
    return dict(schema="stoneage.quest.request-room-heading.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                clients=len(client.CLIENTS), counts_per_client=counts, rooms=reference,
                pose_index_base=0, approach_sha256=approach.OBS,
                client_heading_by_room_heading=[queue.VECTORS.index(v) for v in approach.directions],
                path_columns=["from_pose_or_null_for_landing", "to_pose", "steps"],
                ray_columns=["pose", "xy", "target_labels", "front_buckets", "steps"],
                return_columns=["outbound_pose", "xy_after_first_step", "step"],
                step_columns=["room_heading", "client_heading", "to_x", "to_y", "event_code", "proposal"],
                proposal_columns=["queued", "held", "before_handler", "late_checks"],
                limits=dict(continuous_walk=False, movement=False, direction_persisted=False,
                            ui_input=False, speech=False, handler_executed=False, session=False,
                            service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--client-root", type=Path)
    print(serialize(report(cli.parse_args().client_root)))
