"""Three isolated event-40 locations. Two walks stop before unresolved services."""
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_ruri_lab as guard
from tools import stoneage_quest_request_sink as event
from tools import stoneage_quest_request_sink_walk as walk
from tools.stoneage_quest_exchange_audit import require

seq = travel.seq
SITES = {"pickup": 7, "guard": 1, "turnin": 2}


def _prefix(site, row):
    source, target = (7, 1) if site == 7 else (1, 2)
    require(row["complete"] is False and (row["from_site"], row["to_site"]) == (source, target)
            and (tuple(row["start"]), row["facing_start"]) == walk.STANDS[source]
            and (tuple(row["stand"]), row["facing"]) == walk.STOPS[source]
            and row["steps"] == (717 if site == 7 else 3)
            and tuple(row["placements"]) == walk.REFS[source, target], "unverified stop")
    point = travel._Place(0, *walk.STOPS[source], row["walk_sha256"])
    return travel._Move(point, tuple(row["placements"]), row["steps"])


def _plan(site, obs, routes):
    start = travel._Place(site, *walk.STANDS[site])
    if site == 1:
        # A separate geometry-only check. The service has no post-image.
        boundary = obs["boundary"]
        require("post" not in boundary and boundary["stop"] == event.ruri.SERVICE
                and boundary["requested"] == [2706] and boundary["inserted"] == [5], "service changed")
        return start, event.STATES[1], (_prefix(1, routes[1]),)
    at = 0 if site == 7 else 2
    row = obs["route"][0] if at == 0 else obs["independent"]
    before, after = event.STATES[at:at+2]
    require(row["decline"] is True and row["post"] == event._post(after)
            and row["selected"][0] == [event.SECTIONS[at], 1], "event 40 drift")
    leg = seq._Leg(event.PATHS[site], 40, event.SECTIONS[at], before, after,
                   tuple(enumerate(before.ids, 5)), tuple(map(tuple, row["post"][0])),
                   tuple(map(tuple, row["headers"])), tuple(row["replies"]), row["changes"][0][0]-1)
    return start, before, (leg, _prefix(7, routes[0])) if site == 7 else (leg,)


@cache
def _plans():
    obs = event.load_report()["observations"]
    routes = walk.source_scope()["routes"]
    return {key: _plan(site, obs, routes) for key, site in SITES.items()}


class _Trial(guard._Trial):
    family = "sink"
    names = tuple(SITES)
    paths = event.PATHS

    @staticmethod
    def plan(name):
        return _plans()[name]


def _attempt(snapshot):
    player = travel.clone_transaction_state(snapshot.session.player_state)
    key = seq._slot(5)
    require(key not in player.inventory, "unexpected occupied slot")
    player.inventory[key] = replace(seq.base._reward(2706), slot=key)
    return replace(snapshot, session=replace(snapshot.session, player_state=player))


def _exercise(name):
    with _Trial(name) as trial:
        before = trial.store.load(travel.SLOT)
        if name == "pickup":
            leg = trial.next
            page, _ = seq._ready(trial, leg)
            require(trial.respond(leg.path, page, 8) == "cancelled"
                    and trial.store.load(travel.SLOT) == before, "cancelled pickup")
            page, button = seq._ready(trial, leg)
            result = trial.respond(leg.path, page, button)
            for button in leg.replies[leg.commit_index+1:]:
                result = trial.respond(leg.path, result, button)
            require(result == "closed", "incomplete request")
            trial.reload()
        if name == "turnin":
            guard._finish_window(trial)
            post, steps, stand = event.STATES[3], 0, walk.STANDS[2][0]
        else:
            move = trial.next
            require(not trial._publish(_attempt(trial.snapshot)) and trial.clean()
                    and trial.open(event.PATHS[1]) == "held", "unmeasured item")
            require(trial.travel(*move.ticket), "lost walk")
            trial.reload()
            require(not trial._publish(_attempt(trial.snapshot))
                    and not trial.travel(*move.ticket), "unverified arrival")
            post, steps, stand = event.STATES[1], move.steps, move.target.position
        require(trial.clean() and trial.next is None
                and all(trial.open(path) == "held" for path in event.PATHS.values()), "foreign contact")
        return dict(stand=list(stand), steps=steps, post=event._post(post), writes=trial.index)


def report():
    return dict(schema="stoneage.quest.request-sink-lab.r1", event_blob=event.BLOB, walk_blob=walk.BLOB,
                profiles={name: _exercise(name) for name in SITES},
                limits=dict(earned_end4=False, paid=False, service_called=False, supplied_2706=False,
                            continuous_route=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
