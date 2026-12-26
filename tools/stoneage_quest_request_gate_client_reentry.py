"""Separate no proposed direction, leaving an exit and returning to it.

Compare the local PC event scan with independent room walk prefixes. In
particular a supplied heading may point at a known event even when ordinary
terrain prevents that heading. No movement or session is inferred.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_gate_client_queue as queue
from tools import stoneage_quest_request_gate_retrigger as contact
from tools import stoneage_quest_request_gate_room_approach as approach
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

client, rooms = queue.client, queue.rooms
INPUT = "c45c5232ed6929d4dcf4caf9e5307e652820b245f7c0aa05dd8e7903b1fce515"
OBS = "a932468fc2231536dd77c1e0e9acd841fc6b66f7025af6d3d45e28b96c19447a"


def _inputs():
    room, previous = approach.report(), contact.report()
    require(not any(room["limits"].values()) and not any(previous["limits"].values()), "different walk boundary")
    markers = {r["ref"]: tuple(r["source"]) for r in room["exits"]}
    routes = []
    for r in room["exits"]:
        target = markers[r["ref"]]
        for xy, direction, _, _, flags, side, ok in r["samples"]:
            start = (target[0], *xy)
            delta = (target[1]-xy[0], target[2]-xy[1])
            require(delta == approach.home.walk.DIRECTIONS[direction] and all(flags) == bool(ok)
                    and start not in markers.values(), "wrong start or terrain")
            routes.append((r["ref"], start, target, queue.VECTORS.index(delta), side, ok))
    changes = []
    for a, b, left, right, _, _, _, reads, calls, matches in previous["rows"]:
        require(not reads and not calls and (not left or markers[left] == tuple(a))
                and (not right or markers[right] == tuple(b)) and matches == ([3] if right else []),
                "different explicit server comparison")
        d = queue.VECTORS.index((b[1]-a[1], b[2]-a[2]))
        changes.append((tuple(a), tuple(b), left, right, d))
    require(len(markers) == 8 and len(routes) == 23 and len(changes) == 12, "different room screen")
    return markers, routes, changes


def _maps(root):
    maps = {}
    for f, (path, pin) in rooms.ROOMS.items():
        w, h = rooms.MAPS[f][1:3]
        checked(root, path, (8+6*w*h, pin))
        width, height, _, _, events = queue.parse_dat(root/path)
        require((width, height) == (w, h), "room extent")
        maps[f] = w, h, events
    return maps


class _Reentry(queue._Queue):
    def idle(self, point, maps):
        self.prepare(point, 3, maps)
        self.put(queue.POINT, *point[1:])
        self.put(queue.HEADINGS, 0)
        self.put(queue.COUNT, 0)
        self.put(queue.ADVANCE, 0, 0, 0)
        self.put(queue.window.LAST, 0xffff)
        self.lookups.clear()
        self.checks.clear()
        require(self.run(queue.PROPOSE) == client.END and self.get(queue.QUEUE, 2) == (0, 0)
                and self.get(queue.window.LAST) == (0xffff,), "idle proposed an event")
        return [len(self.checks), len(self.lookups), *self.get(queue.QUEUE, 2)]

    def direction(self, start, target, d, code, maps):
        self.prepare(target, code, maps)
        trial = self.observe(target, code, d, 0)
        require(self.get(queue.POINT, 2) == start[1:], "proposal changed starting position")
        return trial


def _collect(sources, probe=None, maps=None):
    markers, routes, changes = sources
    idle = [[ref, probe.idle(point, maps) if probe else [0]*4] for ref, point in markers.items()]
    steps = []
    for ref, start, target, d, side, ok in routes:
        proposed = probe.direction(start, target, d, 3, maps) if probe else [1, 1, 1, 0]
        steps.append([ref, list(start), d, side, ok, proposed])
    transitions = []
    for start, target, left, right, d in changes:
        proposed = (probe.direction(start, target, d, 3 if right else 0, maps) if probe else
                    [int(bool(right))]*3+[0])
        transitions.append([left, right, list(start), list(target), d, proposed])
    return dict(idle=idle, steps=steps, transitions=transitions)


def _identity(sources):
    return digest([sources, queue.INPUT, queue.OBS, rooms.ROOMS, contact.OBS, approach.OBS])


def report(client_root=None):
    sources = _inputs()
    require(_identity(sources) == INPUT, "different client walk controls")
    reference = _collect(sources)
    require(digest(reference) == OBS, "changed reentry results")
    if client_root is not None:
        root = Path(client_root).resolve()
        maps = _maps(root)
        for name in client.CLIENTS:
            actual = _collect(sources, _Reentry(client._image(root, name)), maps)
            require(serialize(actual) == serialize(reference), "different room proposals")
    return dict(schema="stoneage.quest.request-gate-client-reentry.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                **reference, idle_columns=["ref", ["predicate_calls", "map_or_phase_reads", "pending", "delay_kind"]],
                step_columns=["target", "from", "client_direction", "side_marker", "server_walk_prefix", "proposal"],
                transition_columns=["from_marker", "to_marker", "from", "to", "client_direction", "proposal"],
                proposal_columns=["queued", "held", "before_handler", "late_checks"],
                limits=dict(automatic_return=False, direction_availability=False, real_movement=False,
                            handler_executed=False, session=False, service=False, battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--client-root", type=Path)
    print(serialize(report(cli.parse_args().client_root)))
