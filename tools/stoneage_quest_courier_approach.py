"""Walk only the verified outdoor part of four courier approaches.

The timed entrances are *excluded* even where the runtime map has no
active edge at those coordinates. Only the ordinary birth-house exit
may warp. There is no simulated clock, indoor start or parcel grant.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision, planned_walk
from tools.stoneage_map_world_timed_warp_inventory import GEOMETRY, geometry_rows, inventory
from tools.stoneage_quest_courier_runtime import _issuers
from tools.stoneage_runtime_dynamic_occupancy import resolve_runtime_collision_with_occupancy
from tools.stoneage_singleplayer_domain import MapPosition


ROOT = Path(__file__).resolve().parents[1]
GEOMETRY_HASH = "def48e141da3db5ba58bfad0b32fcabf320f6e258f73c076fe2423c5d1de57a6"
# Ordinary exit, M entrance, adjacent A entrance.
PLACES = ((4054, 4071, 4074), (4184, 4193, 4196),
          (4257, 4267, 4270), (4303, 4306, 4309))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def geometry():
    raw = (ROOT / GEOMETRY).read_bytes()
    require(sha256(raw).hexdigest() == GEOMETRY_HASH, "courier exterior geometry drift")
    return raw.decode("utf-8")


def placements():
    raw = geometry()
    all_rows = geometry_rows(raw)
    rooms = {r["floor"] for r in _issuers().values()}
    for i, (exit_id, gate_id, other_id) in enumerate(PLACES, 1):
        village = i * 1000
        def by_id(n):
            found = [r for r in all_rows if r["placement"] == n]
            require(len(found) == 1, "ambiguous village placement")
            return found[0]
        out, gate, other = map(by_id, (exit_id, gate_id, other_id))
        require(not out["timed"] and out["source"][0] == village+6 and out["target"][0] == village
                and gate["target"][0] == village+11 and gate["target"][0] in rooms
                and other["target"][0] == village+14
                and all(r["timed"] and r["source"][0] == village for r in (gate, other)),
                "unexpected courier exterior")
        yield i, out, gate, other, frozenset(MapPosition(*r["source"]) for r in all_rows
                                            if r["source"][0] == village)


def distance(point, other):
    require(point.floor_id == other.floor_id, "different floors")
    return max(abs(point.x-other.x), abs(point.y-other.y))


def near(point, other):
    return distance(point, other) == 1


def checked_path(graph, start, gate, forbidden, route):
    require(start.floor_id == gate.floor_id and start != gate and gate in forbidden,
            "off-route outdoor start")
    current = start
    for step in route:
        require(near(current, step) and graph.is_valid_position(step)
                and step not in forbidden and graph.active_warp_at(step) is None,
                "attempted to enter a warp or skip a cell")
        current = step
    require(near(current, gate), "wrong exterior stop")
    return current


def outdoor_path(facade, start, gate, forbidden):
    c = facade.coordinator
    topology = c.topology

    def verdict(p, q):
        # The birth exit lands on its ordinary reverse portal. The sole
        # exception is stepping OFF the landing. No step may re-enter it.
        if (p in forbidden and p != start) or q in forbidden:
            return CollisionDecision(False, "excluded entrance")
        return resolve_runtime_collision_with_occupancy(
            router=c.stack.collision_router, origin=p, destination=q,
            destination_occupants=c.occupancy_registry.query(q).occupants).decision

    goals = [MapPosition(gate.floor_id, gate.x+dx, gate.y+dy)
             for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
    candidates = [p for p in goals if p not in forbidden and topology.is_valid_position(p)
                  and topology.active_warp_at(p) is None]
    route, status, _ = plan_directed_collision(topology, start, candidates, verdict, 32768)
    require(route is not None, f"exterior approach not witnessed on {gate.floor_id}: {status}")
    return checked_path(topology, start, gate, forbidden, route), route


def point(p):
    return [p.floor_id, p.x, p.y]


def verify(facade, workspace, npc_dir):
    store = facade.coordinator.persistence
    require(isinstance(workspace, TemporaryDirectory)
            and isinstance(store, LocalFilesystemPersistenceStore)
            and store.root == Path(workspace.name).resolve(strict=True),
            "a private temporary save directory is required")
    graph = facade.coordinator.topology
    require(len(graph.maps) == 1067, "courier approach requires full desktop stack")
    evidence = inventory(npc_dir, geometry())["rows"]
    reports = []
    for ordinal, out, gate, other, forbidden in placements():
        for r, token in ((gate, "M"), (other, "A")):
            hits = [v for v in evidence if v["geometry_placement"] == r["placement"]
                    and v["source"] == r["source"] and v["target"] == r["target"]]
            require(len(hits) == 1 and hits[0]["token"] == token, "unverified timed entrance")
        door = MapPosition(*gate["source"])
        source = MapPosition(*out["source"])
        birth = facade.new_game(ordinal)
        require(birth.player_position.floor_id == source.floor_id and birth.hometown_ordinal == ordinal
                and birth.player_state.character.fields["gold"] == 10_000_000,
                "different starting profile")
        keys = [f"courier-approach-{ordinal}-{tag}" for tag in ("birth", "outside")]
        require(all(facade.save_revision(k) is None for k in keys), "existing approach slot")
        facade.save_game(keys[0], birth)
        revision = facade.save_revision(keys[0])
        require(revision is not None, "missing birth snapshot")
        outside, first, _, _, _ = planned_walk(facade, birth, target_floor=door.floor_id,
                                                exact_source=source, limit=2048)
        require(outside is not None and first and first[-1] == source
                and outside.player_position == MapPosition(*out["target"]), "birth exit drift")
        landing = graph.active_warp_at(outside.player_position)
        require(landing is not None and landing.time_token is None
                and landing.destination == source, "birth landing is not the ordinary return")
        end, path = outdoor_path(facade, outside.player_position, door, forbidden)
        actual = walk(facade, outside, path)
        require(actual.player_position == end and actual.player_state == birth.player_state
                and actual.world_flags == birth.world_flags, "changed character or arrival")
        outside_key = keys[1]
        expected_scene = facade.read_viewport(actual, radius=1)
        facade.save_game(outside_key, actual)
        target_revision = facade.save_revision(outside_key)
        reloaded = facade.continue_game(outside_key)
        require(reloaded == actual and target_revision is not None
                and facade.read_viewport(reloaded, radius=1) == expected_scene,
                "approach checkpoint drift")
        start = facade.continue_game(keys[0])
        require(start == birth and walk(facade, start, (*first, *path)) == actual
                and facade.save_revision(keys[0]) == revision
                and facade.save_revision(outside_key) == target_revision, "birth replay drift")
        reports.append(dict(hometown=ordinal, birth=point(birth.player_position),
                            radius=distance(end, door),
                            exit_steps=len(first), outdoor_steps=len(path), stop=point(end),
                            exterior=point(door), placement=gate["placement"], token="M",
                            save_reloads=2, replayed=True))
    return dict(rows=reports, timed_entries=0, issuer_interactions=0,
                position_substitutions=0, full_routes=0)


def verify_door_steps(facade, workspace, pack):
    """Step on the two exterior cells in today's disabled-door profile.

    This is a separate diagnostic, never part of the safe exterior path.
    Treat a newly active warp as a changed prerequisite, not an invitation
    to cross a time gate. No save outside the disposable workspace.
    """
    from tools.stoneage_quest_courier_doors import door_at
    from tools.stoneage_quest_courier_journal import entrance_notice
    store = facade.coordinator.persistence
    require(isinstance(workspace, TemporaryDirectory)
            and isinstance(store, LocalFilesystemPersistenceStore)
            and store.root == Path(workspace.name).resolve(strict=True),
            "a private temporary save directory is required")
    graph = facade.coordinator.topology
    require(len(graph.maps) == 1067, "door checks require full desktop stack")
    reports = []
    for ordinal, _, main, other, _ in placements():
        m, a = MapPosition(*main["source"]), MapPosition(*other["source"])
        require(near(m, a) and graph.active_warp_at(m) is None and graph.active_warp_at(a) is None,
                "changed entrance activation")
        key = f"courier-approach-{ordinal}-outside"
        revision = facade.save_revision(key)
        require(revision is not None, "missing verified exterior stop")
        start = facade.continue_game(key)
        require(start.hometown_ordinal == ordinal and near(start.player_position, m)
                and not entrance_notice(pack, start), "invalid initial stop")
        current = start
        for kind, pos in (("M", m), ("A", a)):
            current = walk(facade, current, (pos,))
            prompt = entrance_notice(pack, current)
            door, actual = door_at(tuple(point(pos)))
            require(actual == kind and door.ref == main["placement"]
                    and (str(door.target[0]) in prompt if kind == "M" else f"（{m.x}, {m.y}）" in prompt)
                    and "尚未开放" in prompt and current.player_position == pos,
                    "incorrect outdoor message")
            checkpoint = f"exterior-check-{ordinal}-{kind.lower()}"
            require(facade.save_revision(checkpoint) is None, "existing diagnostic slot")
            facade.save_game(checkpoint, current)
            saved = facade.save_revision(checkpoint)
            loaded = facade.continue_game(checkpoint)
            require(saved is not None and loaded == current and entrance_notice(pack, loaded) == prompt
                    and facade.save_revision(checkpoint) == saved, "door notice or save changed")
            current = loaded
        end = walk(facade, current, (m, start.player_position))
        require(end == start and not entrance_notice(pack, end) and facade.save_revision(key) == revision,
                "failed to resume exterior state")
        reports.append(dict(hometown=ordinal, placements=[main["placement"], other["placement"]],
                            commands=4, door_reloads=2, returned_to_start=True))
    return dict(rows=reports, entry_cells=8, timed_entries=0, position_substitutions=0,
                rewards=0, complete_deliveries=0)
