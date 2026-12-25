"""Preserve event 9–12 slot order across six independent walking trials."""
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_parallel as prior
from tools import stoneage_quest_request_quartet as events
from tools import stoneage_quest_request_quartet_walk as walks
from tools import stoneage_quest_request_ruri_lab as guard
from tools.stoneage_quest_exchange_audit import require

seq = travel.seq
# a, first contact index, exclusive end, separate approach (if present)
PROFILES = {
    "ask": (10, 0, 1, None),
    "north10": (10, 1, 3, 1), "north11": (11, 1, 3, 2),
    "landing": (10, 3, 3, 3), "inside": (10, 3, 6, 4),
    "final": (10, 6, 7, 0),
}
TARGETS = ((527, 1), (862, 2), (1008, 2), (5, 0), (934, 3), (527, 1))


def _leg(task, before, after, row, section):
    require(row["selected"][0] == [section, 1] and row["post"] == events._post(after)
            and row["decline"] and row["stop"] == "return" and len(row["changes"]) == 1, "window order")
    return seq._Leg(events.PATHS[task], task, section, before, after, tuple(enumerate(before.ids, 5)),
                    tuple(map(tuple, row["post"][0])), tuple(map(tuple, row["headers"])),
                    tuple(row["replies"]), row["changes"][0][0]-1)


def _move(row, origin, target, refs, site):
    require((tuple(row["start"]), row["facing_start"]) == origin and (tuple(row["stand"]), row["facing"]) == target
            and row["complete"] is bool(site) and tuple(row["placements"]) == refs
            and row["steps"] > 0 and len(row["walk_sha256"]) == 64, "unmeasured stop")
    return travel._Move(travel._Place(site, *target, row["walk_sha256"]), refs, row["steps"])


def _plan(profile, obs, graph):
    a, first, end, entry = PROFILES[profile]
    order, states, rows = events.sequence(a), events.states(a), obs["routes"][str(a)]
    links = {(r["from_site"], r["to_site"]): r for r in graph["routes"]}
    steps = []
    start = travel._Place(9, *walks.STANDS[9])
    if entry is not None:
        src, dest, refs, target = walks.EXTRA[entry]
        start = travel._Place(0, *src)
        row = graph["extra_approaches"][entry]
        require(row["from_site"] is None and row["to_site"] == dest == order[first], "wrong extra approach")
        steps.append(_move(row, src, target, refs, dest if entry != 3 else 0))
    for i in range(first, end):
        n = order[i]
        steps.append(_leg(n, states[i], states[i+1], rows[i], events.SECTIONS[i]))
        if i+1 < len(order):
            key = n, order[i+1]
            stop = key in walks.STOPS
            require(stop == (i+1 == end), "contact after unknown transition")
            target = walks.STOPS[key] if stop else walks.STANDS[key[1]]
            steps.append(_move(links[key], walks.STANDS[n], target, walks.REFS[key], 0 if stop else key[1]))
    return start, states[first], tuple(steps)


@cache
def _plans():
    obs = events.load_report()["observations"]
    graph = walks.source_scope()
    shared = prior.load_report()
    require(obs["routes"]["10"][0] == shared["runs"][0]["rows"][1]
            and obs["controls"]["retained_4"] == shared["retained_four"][0], "event 9 prerequisite drift")
    return {key: _plan(key, obs, graph) for key in PROFILES}


class _Trial(guard._Trial):
    family = "quartet"
    names = tuple(PROFILES)
    paths = events.PATHS

    @staticmethod
    def plan(name):
        return _plans()[name]


def _partial(trial, step):
    require(step.event == 12 and step.incoming == ((5,2419), (6,2420)), "wrong dual grant")
    draft = seq._stage(trial.snapshot, step, None)
    draft.session.player_state.inventory.pop(seq._slot(6))
    return draft


def _respond(trial, step):
    page, _ = seq._ready(trial, step, decline=True)
    require(trial.respond(step.path, page, 8) == "cancelled" and trial.clean(), "decline changed save")
    rejected = 0
    if step.event == 12:
        require(not trial._publish(_partial(trial, step)) and trial.clean(), "accepted a single token")
        rejected += 1
    if step.incoming:
        for fault in ("factory", "insert"):
            page, answer = seq._ready(trial, step)
            require(trial.respond(step.path, page, answer, fault=fault) == "aborted"
                    and trial.next is step and trial.clean(), "accepted missing item")
            trial.reload()
            rejected += 1
    page, answer = seq._ready(trial, step)
    result = trial.respond(step.path, page, answer)
    for button in step.replies[step.commit_index+1:]:
        result = trial.respond(step.path, result, button)
    require(result in ("committed", "closed"), "incomplete dialogue")
    return rejected


def _run(name):
    a, _, end, _ = PROFILES[name]
    steps = contacts = rejected = 0
    with _Trial(name) as trial:
        for step in trial.steps:
            if isinstance(step, travel._Move):
                require(trial.travel(*step.ticket), "walk failed")
                steps += step.steps
            else:
                rejected += _respond(trial, step)
                contacts += 1
            trial.reload()
            require(trial.clean(), "unstable reload")
        require(trial.next is None and all(trial.open(path) == "held" for path in events.PATHS.values()),
                "crossed a stop")
        point = trial.snapshot.session.player_position
        state = events.states(a)[end]
        saved = trial.snapshot.session
        expected = seq._fixture(trial.profile, state, tuple(enumerate(state.ids, 5))).session
        fields = saved.player_state.character.fields
        require(saved.player_state.inventory == expected.player_state.inventory
                and saved.world_flags == expected.world_flags
                and {k: fields[k] for k in ("level", "gold", "field17")} == expected.player_state.character.fields,
                "unexpected retained state")
        return dict(steps=steps, contacts=contacts, rejected=rejected, writes=trial.index,
                    stop=[point.floor_id, point.x, point.y], post=events._post(state))


def report():
    profiles = {name: _run(name) for name in PROFILES}
    require(tuple((r["steps"], r["contacts"]) for r in profiles.values()) == TARGETS, "profile scope")
    return dict(schema="stoneage.quest.request-quartet-lab.r1", profiles=profiles,
                events_blob=events.BLOB, walk_blob=walks.BLOB, precondition_blob=prior.BLOB,
                limits=dict(service_called=False, player_write=False, across_guard=False, continuous_route=False,
                            native_rollback=False, combat=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
