"""Reopen the two disposable 812 settlements and visit the receiver and exit.

No inventory, placement or flag injection. Do not run either service.
"""
from hashlib import sha256

from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_exchange_runtime as runtime
from tools import stoneage_quest_quiz_corridor_continuous as travel
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_map_world_desktop import SAVE_KEY

require = evidence.require
Point = travel.MapPosition


def sites(root, archives):
    npc = runtime.read(runtime.NPC)
    creates = runtime.indexed(npc["create_rows"])
    files = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    receiver = evidence.one(archives["legacy"]["eleven_CREATE_refs"], original_script_path="quiz/equiz_04")
    exit_ref = evidence.one(archives["warp"]["source_create_references"], floor_id=812)
    for key, role, coords, direction, path, pin in (
        ((receiver["create_source_path"], receiver["create_brace_ordinal"]), "changeevent",
         (32,24), 6, receiver["original_script_path"], receiver["original_script_sha"]),
        ((exit_ref["source_create_path"], exit_ref["source_create_brace_ordinal"]), "npcgen_warpman",
         (29,28), 0, exit_ref["original_source_script_path"], exit_ref["original_source_script_sha256"]),
    ):
        row = creates[key]
        raw = checked(root, "data/npc/" + key[0], files[key[0]])
        checked(root, "data/npc/" + path, files[path])
        require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and row[5] == 812
                and row[7] == list(coords)*2 and row[9:12] == [1,direction,role]
                and row[15] == [[path,"EXACT_SAME_NPC_SUBTREE_PATH",pin]] and files[path][1] == pin,
                "different 812 owner or parameter")
        yield runtime.Site(key, files[key[0]][1], row[4], 812, *coords, row[6]), direction


def contact(app, facade, pack, site, state):
    obj = runtime._live_object(pack.live_gate, site)
    registry = facade.coordinator.occupancy_registry
    require(obj is not None and site.key in travel.quiz._visible(facade, pack, state, app.size)
            and pack.source_present(site.key)
            and [o for o in registry.query(obj.position).objects if o.kind == runtime.CHARACTER] == [obj],
            "missing, hidden or ambiguous 812 owner")


def verify(app, facade, pack, workspace, root, observed):
    _disposable_only(app, facade, workspace)
    archives = evidence.sources()
    report = evidence.inspect(archives)
    require(observed == archives["world"], "different world settlement replay")
    owners = tuple(sites(root, archives))
    world = facade.coordinator
    graph = world.topology
    registry = dict(world.occupancy_registry.objects)
    saved = facade.save_revision(SAVE_KEY)
    rows = []

    def allowed(a, b):
        return travel.collision(world, a, b).allowed

    for i, row in enumerate(observed["rows"]):
        if row["floor"] != 812:
            continue
        key = f"quiz-world-fixture-{i}"
        revision = facade.save_revision(key)
        start = state = facade.continue_game(key)
        prior = travel.encode_local_runtime_session(start)
        expected = {12: 2752}
        if row["credited"]:
            expected[5] = report["quiz_success_item"]
        require(revision is not None and state.player_position == Point(*row["destination"])
                and travel.gates.native_bag(state) == expected, "different 812 post-quiz save")
        legs = []
        for ordinal, (site, direction) in enumerate(owners):
            # A single adjacent stand along the original facing, no radius shortcut.
            xy = travel.gates.front_cell(dict(direction=direction, xy=(site.x, site.y)), 1)
            stand = Point(site.floor, *xy)
            path, end, _ = travel.same_floor_path(graph, state.player_position, [stand], allowed)
            require(path and end == stand, "different 812 approach")
            state = travel.walk(facade, state, path)
            contact(app, facade, pack, site, state)
            state = readback(facade, f"quiz-812-owner-{i}-{ordinal}", state)
            contact(app, facade, pack, site, state)
            require(state.player_position == stand and state.player_state == start.player_state
                    and state.world_flags == start.world_flags, "812 walk changed settlement")
            legs.append(dict(owner=list(site.key), stand=travel.quiz.bindings.xyz(stand),
                             commands=len(path), path_sha256=travel.digest([travel.quiz.bindings.xyz(p) for p in path])))
        require(facade.save_revision(key) == revision and facade.save_revision(SAVE_KEY) == saved
                and travel.encode_local_runtime_session(facade.continue_game(key)) == prior
                and dict(world.occupancy_registry.objects) == registry, "812 source save or world drift")
        rows.append(dict(mode=row["mode"], source_readback=i, source=row["destination"],
                         inventory=travel.numeric_bag(state), legs=legs))
    require({r["mode"] for r in rows} == {"threshold_met", "threshold_missed"} and len(rows) == 2
            and rows[0]["legs"] == rows[1]["legs"], "812 outcome-dependent path drift")
    return dict(verified=True, rows=rows, approach_readbacks=sum(len(r["legs"]) for r in rows),
                controlled_predecessors=True, event_triggered=False, gate_executed=False,
                player_save_modified=False, private_text_exported=False, pet_granted=False)
