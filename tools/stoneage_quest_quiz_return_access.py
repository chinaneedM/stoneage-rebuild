"""Return access from five real disposable exit saves, without resupply.

Keep the level-one 812 fixtures distinct from the three ordinary trials.
Check walking, gate admission, actual purchase and internal tickets separately.
"""
from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_quiz_corridor_continuous as route
from tools import stoneage_quest_quiz_ticket_budget as budget
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_map_world_desktop import SAVE_KEY

require = evidence.require
encode = route.encode_local_runtime_session
xyz = route.quiz.bindings.xyz


def restore(facade, key, position, level, gold, inventory):
    revision = facade.save_revision(key)
    state = facade.continue_game(key)
    fields = state.player_state.character.fields
    require(revision is not None and xyz(state.player_position) == position
            and fields["level"] == level and fields["gold"] == gold
            and route.numeric_bag(state) == inventory, "different return predecessor")
    return state, (revision, encode(state))


def ordinary_search(journey, target):
    """Only one source floor, no dialogue or other-floor detours."""
    start = journey.state
    path, expanded, status = route.local_transfer_path(
        journey.graph, start.player_position, target, journey.allowed)
    require(status in ("REACHED","EXHAUSTED"), "incomplete single-floor search")
    if status == "REACHED":
        trial = route.walk(journey.facade, start, path)
        require(trial.player_position.floor_id == target, "different walk replay")
    return dict(target=target, expanded=expanded, status=status, commands=len(path))


def no_offer(journey, owner, key):
    journey.approach(owner.stands(key))
    visible = journey._visible(key)
    state = journey.state
    prior = encode(state)
    require(owner._contact(key, state, visible) and owner.open(key, state, visible) is None
            and owner.pending is None and encode(state) == prior, "bad contact or unexpected admission")
    journey._idle()
    return dict(key=list(key), stand=xyz(state.player_position), refused=True)


def verify(app, facade, pack, workspace, root, free, issuer, continuous, exits):
    _disposable_only(app, facade, workspace)
    require(continuous == budget.accepted() and exits == evidence.exit_receipt()["observation"],
            "different exit records")
    before = dict(facade.coordinator.occupancy_registry.objects)
    prior = facade.save_revision(SAVE_KEY)
    rows = []

    def journey(spec, state, prefix):
        j = route.Journey(app, facade, pack, root, free, issuer)
        j.state, j.spec, j.save_prefix = state, spec, prefix
        return j

    def finish(j, key, original, **details):
        j._idle()
        require((facade.save_revision(key), encode(facade.continue_game(key))) == original
                and dict(facade.coordinator.occupancy_registry.objects) == before
                and facade.save_revision(SAVE_KEY) == prior, "return changed existing save or registry")
        rows.append(dict(**details, source_save=key, final=xyz(j.state.player_position),
                         bag=route.numeric_bag(j.state), gold=j.state.player_state.character.fields["gold"],
                         steps=j.commands, readbacks=j.saves, events=j.events))

    for result in exits["outcomes"]:
        key = f"quiz-812-exit-{result['source_readback']}"
        state, original = restore(facade, key, result["destination"], 1, 99, result["after"])
        j = journey(route.BRANCHES[0], state, f"quiz-return-{result['source_readback']}")
        searches = [ordinary_search(j, floor) for floor in (800,820)]
        gates = [no_offer(j, j.gates, (route.gates.free.CREATE, number)) for number in (12,13)]
        j.transfer_floor(2020)
        sellers = [no_offer(j, j.issuer, (route.issuer.original.CREATE, number)) for number in (7,8)]
        j._save("issuer")
        require(j.state.player_state == state.player_state and j.state.world_flags == state.world_flags,
                "level-one return changed carried state")
        finish(j, key, original, mode=result["mode"], searches=searches, gates=gates, sellers=sellers)

    for spec, result in zip(route.BRANCHES, continuous["branches"], strict=True):
        first = spec["first"]
        key = f"quiz-continuous-{first}-22-exit"
        state, original = restore(facade, key, result["final_position"], spec["level"],
                                  result["final_gold"], result["final_bag"])
        j = journey(spec, state, "quiz-return-paid")
        j.transfer_floor(result["start"][0])
        j.approach([route.MapPosition(*result["start"])])
        j.purchase()
        j.transfer_floor(spec["hall"])
        j.gate((route.gates.free.CREATE, spec["entry"]), "entrance")
        require(j.state.player_position.floor_id == first and route.numeric_bag(j.state) == [[17,2479]]
                and j.state.player_state.character.fields["gold"] == result["final_gold"] - result["events"][0]["fee"],
                "re-entry changed ticket, wallet or item")
        stop = budget.refused_twice(j, first, 2752)
        finish(j, key, original, mode="repeat", branch=first, missing=2752, refused_at=stop)

    require(len(rows) == 5 and sum(r["readbacks"] for r in rows) == 11, "return readback coverage")
    return dict(verified=True, rows=rows, walk_commands=sum(r["steps"] for r in rows),
                temporary_readbacks=sum(r["readbacks"] for r in rows), controlled_predecessors=True,
                position_replaced=False, resupply=False, event_triggered=False, battle_executed=False,
                natural_route_verified=False, player_save_modified=False, production_handler_enabled=False)
