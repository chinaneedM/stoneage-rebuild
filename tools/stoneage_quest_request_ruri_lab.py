"""Two disposable profiles for event 39 with no service transition between them."""
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_ruri as event
from tools import stoneage_quest_request_ruri_walk as walk
from tools.stoneage_quest_exchange_audit import require

seq = travel.seq
NAMES = ("accepted", "independent")


def _plan(name, obs, row):
    require(type(name) is str and name in NAMES, "unknown event-39 trial")
    site, offset, record = (2, 0, obs["route"][0]) if name == "accepted" else (1, 2, obs["independent"])
    before, after = event.STATES[offset:offset+2]
    ordinal = event.SECTIONS[offset]
    require(record["post"] == event._post(after) and record["selected"][0] == [ordinal, 1]
            and record["changes"][0][0] == (1 if site == 2 else 4), "unexpected window")
    leg = seq._Leg(event.PATHS[site], 39, ordinal, before, after, tuple(enumerate(before.ids, 5)),
                   tuple(map(tuple, record["post"][0])), tuple(map(tuple, record["headers"])),
                   tuple(record["replies"]), record["changes"][0][0]-1)
    if site == 1:
        # This is a callback fixture. Preserve the unlocated session sentinel.
        return travel._Place(1, (0, 0, 0), None), before, (leg,)

    stop = obs["boundary"]
    require(stop["stop"] == event.SERVICE and "post" not in stop
            and stop["requested"] == [2698] and stop["inserted"] == [6], "unexpected service result")
    require(row["complete"] is True and (row["from_site"], row["to_site"]) == (2, 3)
            and (tuple(row["start"]), row["facing_start"]) == walk.STANDS[2]
            and (tuple(row["stand"]), row["facing"]) == walk.STANDS[3]
            and row["placements"] == [3345] and row["steps"] == 78, "unexpected approach")
    move = travel._Move(travel._Place(3, *walk.STANDS[3], row["walk_sha256"]),
                        tuple(row["placements"]), row["steps"])
    return travel._Place(2, *walk.STANDS[2]), before, (leg, move)


@cache
def _plans():
    obs = event.load_report()["observations"]
    row, = walk.source_scope()["routes"]
    return {name: _plan(name, obs, row) for name in NAMES}


class _Trial(travel._Trial):
    names = NAMES
    family = "ruri"
    paths = event.PATHS

    @staticmethod
    def plan(name):
        return _plans()[name]

    def _publish(self, draft):
        # Even a complete-looking result cannot be published after the stop.
        return self.next is not None and super()._publish(draft)


def _finish_window(trial):
    leg = trial.next
    page, _ = seq._ready(trial, leg, decline=True)
    require(trial.respond(leg.path, page, 8) == "cancelled" and trial.clean(), "decline")
    for fault in ("factory", "insert"):
        page, reply = seq._ready(trial, leg)
        require(trial.respond(leg.path, page, reply, fault=fault) == "aborted"
                and trial.next is leg and trial.clean(), "partial reward")
        trial.reload()
        require(trial.respond(leg.path, page, reply) == "stale", "replayed reply")
    page, reply = seq._ready(trial, leg)
    response = trial.respond(leg.path, page, reply)
    for reply in leg.replies[leg.commit_index+1:]:
        response = trial.respond(leg.path, response, reply)
    require(response in ("closed", "committed"), "wrong ending")
    trial.reload()
    require(trial.clean() and trial.index == 1, "window not durable")


def _partial(snapshot):
    player = travel.clone_transaction_state(snapshot.session.player_state)
    key = seq._slot(6)
    require(key not in player.inventory, "occupied draft slot")
    player.inventory[key] = replace(seq.base._reward(2698), slot=key)
    return replace(snapshot, session=replace(snapshot.session, player_state=player))


def report():
    with _Trial("accepted") as prefix, _Trial("independent") as final:
        _finish_window(prefix)
        move = prefix.next
        require(not prefix._publish(_partial(prefix.snapshot)) and prefix.clean(), "bypassed walk")
        require(prefix.travel(*move.ticket), "lost approach")
        prefix.reload()
        kept = prefix.store.load(travel.SLOT)
        require(prefix.next is None and prefix.clean() and not prefix.travel(*move.ticket)
                and prefix.open(event.PATHS[3]) == prefix.open(event.PATHS[1]) == "held"
                and not prefix._publish(_partial(prefix.snapshot))
                and not prefix._publish(final.snapshot), "service crossed")
        _finish_window(final)
        require(final.next is None and final.open(event.PATHS[1]) == "held"
                and not prefix._publish(final.snapshot), "independent reward leaked")
        prefix.reload()
        require(prefix.clean() and prefix.store.load(travel.SLOT) == kept, "changed prefix")
        return dict(schema="stoneage.quest.request-ruri-lab.r1", event_blob=event.BLOB, walk_blob=walk.BLOB,
                    prefix=dict(writes=prefix.index, stand=list(move.target.position), steps=move.steps,
                                post=event._post(prefix.steps[0].after)),
                    independent=dict(writes=final.index, stand=None, post=event._post(final.steps[0].after)),
                    aborted=4, limits=dict(end4_earned=False, service_called=False, transfer=False,
                                           arrival=False, continuous_delivery=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
