"""Carry the 2754 actually credited by the ordinary trial to the third desk.

Never apply a detached debit to an unmatched bag. No random item service,
event, exchange confirmation or save migration is authorized by this check.
"""
from hashlib import sha256

from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_exchange_runtime as runtime
from tools import stoneage_quest_quiz_812_walk as terminal
from tools import stoneage_quest_quiz_corridor_continuous as route
from tools import stoneage_quest_quiz_ticket_budget as budget
from tools import stoneage_quest_request_random_inputs as inputs
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_quiz_return_access import restore, encode, xyz
from tools.stoneage_map_world_desktop import SAVE_KEY

require = evidence.require
SCRIPT = "quiz/equiz_03"


def desks(root, doc):
    npc = runtime.read(runtime.NPC)
    creates = runtime.indexed(npc["create_rows"])
    files = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    checked(root, "data/npc/" + SCRIPT, files[SCRIPT])
    owners = {}
    for ref in doc["legacy"]["eleven_CREATE_refs"]:
        if ref["original_script_path"] != SCRIPT:
            continue
        key = ref["create_source_path"], ref["create_brace_ordinal"]
        floor = ref["floorid"]
        row = creates[key]
        raw = checked(root, "data/npc/" + key[0], files[key[0]])
        require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                and row[5] == floor and row[7] == [27,16]*2 and row[10:12] == [4,"changeevent"]
                and row[15] == [[SCRIPT,"EXACT_SAME_NPC_SUBTREE_PATH",files[SCRIPT][1]]]
                and files[SCRIPT][1] == ref["original_script_sha"] and floor not in owners,
                "different voucher desk")
        owners[floor] = runtime.Site(key, files[key[0]][1], row[4], floor, 27,16,row[6])
    require({f:s.key[1] for f,s in owners.items()} == {810:3,850:6}, "missing voucher desk")
    return owners


def verify(app, facade, pack, workspace, root, exact):
    _disposable_only(app, facade, workspace)
    require(exact == budget.accepted_budget(), "different carried voucher source")
    data = evidence.sources()
    owners = desks(root, data)
    records = [r for r in inputs.cases().values() if r["script"] == SCRIPT]
    require(len(records) == 12, "different voucher controls")
    world = facade.coordinator
    before = dict(world.occupancy_registry.objects)
    prior = facade.save_revision(SAVE_KEY)
    rows = []
    for spec in route.BRANCHES:
        first = spec["first"]
        ref = evidence.one(exact["rows"], case="exact", branch=first)
        origin = ref["visit"]["legs"][-1]["stand"]
        site = owners[origin[0]]
        key = f"quiz-owners-{first}-1"
        initial, old = restore(facade, key, origin, spec["level"], ref["gold"], [[5,2754],[17,2479]])
        stand = route.MapPosition(site.floor,27,17)
        path, _, _ = route.same_floor_path(world.topology, initial.player_position, [stand],
                                           lambda a,b: route.collision(world,a,b).allowed)
        require(len(path) == 1, "different third desk approach")
        state = route.walk(facade, initial, path)
        for attempt in range(2):
            if attempt:
                state = readback(facade, f"quiz-voucher-contact-{first}", state)
            terminal.contact(app, facade, pack, site, state)
            require(state.player_position == stand and state.player_state == initial.player_state
                    and state.world_flags == initial.world_flags, "voucher contact changed actor")
        level = state.player_state.character.fields["level"]
        bag = route.numeric_bag(state)
        controls = [r for r in records if r["before"][3] == level]
        single = evidence.one([r for r in controls if r["before"][0] == [[5,2754]]], group=1)
        block = evidence.one(data["catalogue"]["source_event_blocks"], script_path=SCRIPT,
                             script_block_ordinal=single["ordinal"])
        require(len(controls) == 4 and all(r["section"] == single["section"] for r in controls)
                and single["section"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and single["cleared"] == [5] and single["debit_called"]
                and block["item_numeric_refs"]["DelItem"] == [2754]
                and not any(r["before"][0] == bag for r in controls), "unmatched prefix scope changed")
        require((facade.save_revision(key), encode(facade.continue_game(key))) == old
                and before == dict(world.occupancy_registry.objects)
                and prior == facade.save_revision(SAVE_KEY), "voucher precedent modified")
        rows.append(dict(branch=first, owner=list(site.key), source_save=key, stand=xyz(stand),
                         level=level, bag=bag, steps=len(path), comparable_level_trials=len(controls),
                         comparison_section=single["ordinal"], exact_bag_trials=0, readback=True))
    return dict(verified=True, rows=rows, temporary_readbacks=len(rows), voucher_debited=False,
                reward_granted=False, random_service_called=False, player_save_modified=False,
                private_text_exported=False, production_handler_enabled=False, natural_route_verified=False)
