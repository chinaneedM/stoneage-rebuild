"""Reopen the two event 17 profiles at the last verified pre-service stand."""
from functools import cache

from tools import stoneage_quest_request_first_followup_lab as follow
from tools import stoneage_quest_request_seventeen_approach as walk
from tools import stoneage_quest_request_seventeen_sources as sources
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

seq, travel = follow.seq, follow.travel
NAMES = ("birth3-1179", "birth4-1179")
REFS = (1182, 1184, 1186, 1188, 1190, 1192)


def _join(profile, route, materials):
    start, initial, steps = follow._plans()[profile]
    prev, request = steps[-2:]
    gate = materials["gate"]
    require(request.after.now == (17,) and request.after.end == (1,)
            and request.post_slots == ((5, 2427), (6, 2505)) and prev.target.site == 17
            and serialize([route["start"], route["facing_start"]]) ==
            serialize([prev.target.position, prev.target.facing]), "different request checkpoint")
    require(route["complete"] is True and serialize(route["placements"]) == serialize(REFS)
            and serialize([route["stand"], route["facing"], route["steps"]]) ==
            serialize([[20807, 10, 37], 2, 583]) and len(route["walk_sha256"]) == 64,
            "different approach")
    require(gate["source"] == [20807, 11, 37] and gate["target"] == [20807, 13, 35]
            and gate["free_operands"] == [2457, 2458, 2459] and not any(materials["limits"].values()),
            "unverified gate")
    arrivals = route["landings"]
    require(len(arrivals) == len(REFS) and [p[0] for p in arrivals] == list(range(20802, 20808))
            and arrivals[2:5] == [[20804, 33, 4], [20805, 36, 3], [20806, 46, 32]], "missing approach floor")
    for entry, point, item in zip(materials["links"], arrivals[2:5], gate["free_operands"], strict=True):
        require((point[0], item, 2505) == (entry["floor"], entry["item"], entry["appearing_item"])
                and item not in request.after.ids, "material assignment")
    stop = travel._Place(0, tuple(route["stand"]), route["facing"], route["walk_sha256"])
    return start, initial, (*steps, travel._Move(stop, REFS, route["steps"]))


@cache
def _plans():
    approach, materials = walk.report(), sources.report()
    require(not any(approach["limits"].values()), "different travel scope")
    return {name: _join(name, approach["route"], materials) for name in NAMES}


class _Trial(follow._Trial):
    family = "seventeen-stop"
    names = NAMES

    @staticmethod
    def plan(name):
        return _plans()[name]


def _exercise(name):
    with _Trial(name) as trial:
        for step in trial.steps:
            if isinstance(step, travel._Move):
                if step is trial.steps[-1]:
                    require(not trial.travel(0, REFS[:-1], step.steps, step.target.proof), "missing last leg")
                require(trial.travel(*step.ticket), "unverified travel")
            else:
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for button in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, button)
                require(result in ("closed", "committed"), "request incomplete")
            trial.reopen()
        saved = trial.store.load(travel.SLOT)
        require(trial.next is None and trial.index == 10 and not trial.travel(*trial.steps[-1].ticket)
                and all(trial.open(sources.events.PATHS[n]) == "held" for n in (171, 172, 173, 174)),
                "opened beyond measured stand")
        trial.reopen()
        session = trial.snapshot.session
        player = session.player_state
        require(trial.store.load(travel.SLOT) == saved and session.player_position == seq.MapPosition(20807, 10, 37)
                and session.world_flags == seq.KEEP | seq.base._flags(trial.steps[-2].after)
                and [player.character.fields[k] for k in ("level", "gold", "field17", "facing")] == [1, 99, 20, 2]
                and len(player.inventory) == 2 and all(player.inventory[seq._slot(k)].template_id.value == n
                                                     for k, n in trial.steps[-2].post_slots), "post-restart drift")
        return dict(birth=session.hometown_ordinal, saved=trial.index, stand=list(trial.steps[-1].target.position),
                    slots=list(trial.steps[-2].post_slots), now=[17], end=[1])


def report():
    return dict(schema="stoneage.quest.request-seventeen-gate-lab.r1",
                profiles={k: _exercise(k) for k in NAMES}, missing=[2457, 2458, 2459],
                limits=dict(live_travel=False, native_save=False, player_write=False, battle=False,
                            actual_drop=False, service_executed=False, gate_passed=False, second_delivery=False))


if __name__ == "__main__":
    print(serialize(report()))
