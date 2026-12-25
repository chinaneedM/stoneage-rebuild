"""Carry two disposable hometown slots to the south neighbor on floor 100.

Public checks use retained prefix digests. With --root, search directly to
the free neighbor, then re-read all steps and diagonal sides from the map.
The guard is never an eligible search target or a saved player position.
"""
import argparse
from collections import deque
from dataclasses import replace
from functools import cache
import json
from pathlib import Path

from tools import stoneage_quest_request_crossing as crossing
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_postfare as path
from tools import stoneage_quest_request_presence as presence
from tools import stoneage_quest_request_villages_lab as lab
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_routes_lab import _identical
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState

STOP = (100, 472, 298)
GUARD = (100, *home.GUARD)
PREFIX_SHA = "d1c3dc98d6dbd394969c5d12b30b74820a5961810944a2a996d73fdcedacb803"


def _bind(doc, scope):
    require(doc["crossing_sha256"] == scope["crossing_sha256"] and scope["hometown_blob"] == home.BLOB
            and scope["source"] == list(GUARD) and scope["summary"]["live_presence"] == "UNVERIFIED"
            and scope["summary"]["passage"] == "UNVERIFIED" and not any(scope["limits"].values())
            and scope["summary"]["approach_end"] == doc["summary"]["neighbor"] == list(STOP),
            "unverified crossing boundary")
    rows = doc["approaches"]
    lab._bind_approaches(rows)
    prefixes = [(row["birth"], tuple(row["landing"]), sample[1], sample[2])
                for row, sample in zip(rows, doc["measurements"]["approaches"], strict=True)]
    require(digest(prefixes) == PREFIX_SHA and [p[2] for p in prefixes] == doc["summary"]["to_neighbor_only"],
            "hometown prefix identity")
    return tuple(prefixes)


@cache
def _prefixes():
    return _bind(home.source_scope(), presence.source_scope())


def _search(grid, start, end):
    # Unlike a warp search, there is no permitted final step onto a blocked cell.
    require(grid.free(start) and grid.free(end), "blocked endpoint")
    queue, parent = deque([start]), {start: None}
    while queue:
        point = queue.popleft()
        if point == end:
            moves = []
            while point != start:
                point, direction = parent[point]
                moves.append(direction)
            return moves[::-1]
        x, y = point
        for direction, (dx, dy) in enumerate(walk.DIRECTIONS):
            step = x + dx, y + dy
            if step in parent or not grid.free(step):
                continue
            if dx and dy and not (grid.free((x + dx, y)) and grid.free((x, y + dy))):
                continue
            parent[step] = point, direction
            queue.append(step)
    raise ValueError("unreachable neighbor")


def _verify(grid, prefix):
    _, landing, steps, proof = prefix
    start, end = landing[1:], STOP[1:]
    require(home.GUARD in grid.blocked and end not in grid.blocked, "guard occupancy model")
    moves = _search(grid, start, end)
    path._replay(grid, start, end, moves, True)
    require(len(moves) == steps and digest([landing, moves]) == proof, "different field prefix")
    return sum(d % 2 for d in moves)


def _moved(image, proof):
    player = lab.clone_transaction_state(image.session.player_state)
    player.character = PlayerState({**player.character.fields, "field_walk_sha256": proof})
    session = replace(image.session, player_position=MapPosition(*STOP), player_state=player)
    return replace(image, session=session)


class _Trial(lab._Trial):
    """One extra canonical image in the same private birth slot."""

    def __init__(self, birth):
        require(type(birth) is int and birth in (1, 2), "unsupported hometown")
        super().__init__(birth=birth)

    @property
    def prefix(self):
        return _prefixes()[self._route.birth - 1]

    def _terminal(self):
        image = lab._birth_image(self._route, landed=True)
        fields = dict(level=1, gold=99, field17=20, walk_sha256=self._route.proof,
                      field_walk_sha256=self.prefix[3])
        image.session.player_state.character = PlayerState(fields)
        return replace(image, session=replace(image.session, player_position=MapPosition(*STOP)))

    def _restore(self, payload):
        if payload == lab.encode(self._terminal()):
            return lab.decode_local_runtime_save(payload, expected_contract_id=lab.base.CONTRACT,
                                                 expected_world_profile=self._route.profile)
        return super()._restore(payload)

    def reload(self):
        self._pending = None
        payload = self.store.load(lab.SLOT)
        require(payload == self._last, "foreign or stale hometown save")
        self.snapshot = self._restore(payload)

    def advance(self, birth, landing, steps, proof, end):
        if (not _identical((birth, landing, steps, proof, end), (*self.prefix, STOP))
                or not self.clean() or self.snapshot != lab._birth_image(self._route, landed=True)):
            return False
        return self._publish(_moved(self.snapshot, proof), self._terminal())


def source_scope():
    cases = []
    for prefix in _prefixes():
        birth, landing, steps, proof = prefix
        route = lab._approaches()[birth]
        with _Trial(birth) as trial:
            require(not trial.advance(*prefix, STOP) and trial.arrive(birth, route.placements, route.proof),
                    "missing hometown leg")
            trial.reload()
            prior = trial.store.load(lab.SLOT)
            require(not trial.advance(*prefix, GUARD) and trial.store.load(lab.SLOT) == prior
                    and trial.advance(*prefix, STOP), "unsafe frontier advance")
            trial.reload()
            require(trial.clean() and trial.snapshot == trial._terminal()
                    and not trial.advance(*prefix, STOP) and not trial.arrive(birth, route.placements, route.proof),
                    "replayed frontier or landing")
            cases.append(dict(birth=birth, landing=list(landing), to_field=route.steps, field_steps=steps,
                              total_steps=route.steps + steps, field_walk_sha256=proof))
    return dict(schema="stoneage.quest.request-frontier.r1", hometown_blob=home.BLOB, cases=cases,
                stop=list(STOP), landings_reopened=len(cases), stops_reopened=len(cases),
                limits=dict(aggregate_moves=True, temporary_only=True, facing_verified=False,
                            actual_presence=False, crossing_executed=False, interaction=False,
                            battle_run=False, reached_station=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    require(digest(crossing.private_check(root)) == home.source_scope()["crossing_sha256"], "guard source")
    profile = path.parse_mapset_collision_profile(checked(root, "data/map/mapset.txt", (898336, walk.MAPSET)))
    name, w, h, _, pin = home.villages.MAPS[100]
    spec = name, w, h, (0, 0, w-1, h-1), pin
    grid = path._Grid(root, 100, profile.images, home._inputs()[-1], spec=spec)
    diagonals = [_verify(grid, prefix) for prefix in _prefixes()]
    return dict(source_scope(), static_recheck=dict(map_sha256=pin, mapset_sha256=profile.payload_sha256,
                blocked_cells=len(grid.blocked), diagonal_steps=diagonals))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
