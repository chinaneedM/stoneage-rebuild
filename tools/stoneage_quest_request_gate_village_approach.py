"""Relate the two static route variants to a final step and a PC direction.

Keep the two neighboring village markers present. Start the isolated walk
at the last free cell. The static prefix, one original walking operation and
client proposal receipts remain independent. Never run an encounter or event.
"""
import argparse
from copy import deepcopy
import gc
from pathlib import Path

from tools import stoneage_quest_request_gate_client_queue as client
from tools import stoneage_quest_request_gate_village as village
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

t, paths, walker = village.t, village.paths, village.walker
GROUPS = {3: (4267, 4270), 4: (4306, 4309)}
INPUT = "8627cfab58406f0c8bb4c56e72324f918c0fcc5ab147671373f44e39a3dde41f"
OBS = "c4d07db3f13c9ac4dffd821b502b7135bde038d975d3fece17b364a4a701acb6"
# Allow diagonals first, then use cardinal directions only.
SAMPLES = {
    4267: [(16, 2), (21, 2)], 4270: [(18, 0), (24, 0)],
    4306: [(26, 0), (30, 0)], 4309: [(24, 7), (27, 6)],
}


def _sources():
    _, actors, edges, _ = paths._sources()
    plans = paths._plans(actors, edges)
    rows = {r["ref"]: r for r in client.report()["rows"]}
    sites = []
    for birth, refs in GROUPS.items():
        start, end, gate, destination = plans["timed", birth][1]
        exit_id = plans["timed", birth][0][2]
        require(gate == refs[1] and end == edges[gate].source and destination == edges[gate].destination
                and start == edges[exit_id].destination, "different branch")
        for index, ref in enumerate(refs):
            e = edges[ref]
            require(rows[ref]["source"] == list(e.source) and e.source[0] == birth*1000 and
                    rows[ref]["code"] == index+6 and e.condition == "clock" and len(actors[e.source]) == 1,
                    "different doorway or position")
            for diagonal, (steps, direction) in zip((True, False), SAMPLES[ref], strict=True):
                prev = walker._point(e.source, direction, -1)
                require(not actors.get(prev), "occupied final stand")
                sites.append((birth, exit_id, start, e, index, diagonal, steps, prev, direction,
                              [r[0] for r in rows[ref]["trials"] if r[2]]))
    return actors, sites


def _collect(sites, actors, root=None):
    if root is not None:
        raw, fn, drafts, lines = t._inputs(root)
        entrances = t.chart._sources()
        table = t._bind(root, lines, entrances, t.handler._return_sites(entrances))
        layers = t._surfaces(root)
        model = paths.home.path
        image = model.parse_mapset_collision_profile(
            t.checked(root, "data/map/mapset.txt", (898336, paths.home.walk.MAPSET))).images
        grids = {f: model._Grid(root, f, image, actors, spec=paths.MAPS[f]) for f in t.chart.CLIENT}
    rows, seen = [], {}
    for birth, exit_id, start, e, index, diagonal, length, prev, d, offsets in sites:
        marker = GROUPS[birth][1-index]
        target = e.source
        if root is not None:
            grid = grids[target[0]]
            path = model._find(grid, start[1:], target[1:], diagonal)
            model._replay(grid, start[1:], target[1:], path, diagonal)
            require(len(path) == length and path[-1] == d and path[0] in village.EXITS[exit_id]
                    and grid.free(prev[1:]), "different static approach")
        key = e.ref, d
        if key not in seen:
            if root is not None:
                pair = [table[r] for r in GROUPS[birth]]
                require(pair[0][0] < pair[1][0] and pair[index][2] == e, "different registration")
                probe = walker._Walk(raw, fn)
                probe.start(pair, drafts[birth], lines, "no_actor", index)
                probe.surfaces(layers)
                probe.position_control(prev)
                other = table[marker][2].source
                require(probe.chain(target) == [index] and probe.chain(other) == [1-index], "missing marker")
                step = probe.walk(prev, d)
                seen[key] = [step, probe.chain(other), probe.results[walker.contact.SAME], probe.track[t.event.CODE]]
                del probe
                gc.collect()
            else:
                step = [d, [1]*(3 if d % 2 else 1), None, list(target), [], [index, 2], "before_encounter"]
                seen[key] = [step, [1-index], [1, 0], 0]
        direction = client.VECTORS.index(walker.DIRECTIONS[d])
        rows.append(dict(birth=birth, initial_exit=exit_id, village_start=list(start), gate=e.ref,
                         diagonal_allowed=diagonal, length=length, last_free=list(prev), neighbor=marker,
                         client_direction=direction, queued_offsets=offsets, last_step=deepcopy(seen[key])))
    require(len(seen) == 5, "different distinct last steps")
    return rows


def _identity(sites):
    return digest([sites, village.INPUT, village.OBS, walker.OBS, t.OBS, client.INPUT, client.OBS,
                   paths.INPUT_HASH, paths.SAMPLE_HASH, GROUPS, SAMPLES, client.VECTORS])


def report(root=None):
    actors, sites = _sources()
    require(_identity(sites) == INPUT, "changed routes")
    expected = _collect(sites, actors)
    rows = expected if root is None else _collect(sites, actors, Path(root).resolve())
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "different approach")
    return dict(schema="stoneage.quest.request-gate-village-approach.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, rows=rows, distinct_steps=5, client_queue_sha256=client.OBS,
                step_columns=["walk", "neighbor_list", "object_counts", "class_reads"],
                walk_columns=["direction", "checks", "return_if_observed", "role_and_object",
                              "old_list", "new_list", "stop"],
                limits=dict(continuous_walk=False, actual_input=False, event=False, encounter=False,
                            admission=False, service=False, battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
