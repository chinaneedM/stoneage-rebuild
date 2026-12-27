"""Six disposable PC profiles. No transition between the two sides of 31204."""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_garuna as events
from tools import stoneage_quest_request_garuna_walk as route
from tools import stoneage_quest_request_garuna_shops as shops
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_request_checkpoint import CheckpointGuard
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import encode_local_runtime_save as encode
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_routes_lab import _identical
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState

SLOT = "garuna"
NAMES = ("23", "24") + tuple(f"{a}-{b}" for a, b in events.CASES)


@dataclass(frozen=True)
class _Place:
    site: int
    position: tuple
    facing: int | None
    proof: str = ""


@dataclass(frozen=True)
class _Move:
    target: _Place
    placements: tuple
    steps: int

    @property
    def ticket(self):
        return self.target.site, self.placements, self.steps, self.target.proof


def _move(row, first, last):
    target = 0 if first in (2, 5) else last
    require(row["complete"] is bool(target) and (row["from_site"], row["to_site"]) == (first, last)
            and (tuple(row["start"]), row["facing_start"]) == shops.STANDS[first]
            and (tuple(row["stand"]), row["facing"]) == shops.STANDS[target]
            and not {2057, 2065, 2070}.intersection(row["placements"]), "unverified approach")
    return _Move(_Place(target, *shops.STANDS[target], row["walk_sha256"]), tuple(row["placements"]), row["steps"])


def _plans(checked, walks, counters):
    routes = checked["observations"]["routes"]
    moves = {(r["from_site"], r["to_site"]): r for r in walks["routes"]}
    require(len(moves) == len(walks["routes"]) == 8 and not any(walks["limits"].values()), "route scope")
    visits = {(r["from_site"], r["to_site"]): r for r in counters["routes"]}
    require(counters["walk_blob"] == route.BLOB and not any(counters["limits"].values()), "shop boundary")
    for a in (23, 24):
        require(routes[f"{a}-25"][:2] == routes[f"{a}-26"][:2], "origin varies by later choice")
    for name in NAMES:
        # A prefix has one acceptance and one walk. A separate far-side
        # profile starts with item 2414 and its active task at the receiver.
        prefix = len(name) == 2
        a, b = map(int, (name + "-25" if prefix else name).split("-"))
        order, states = events.sequence(a, b), events.states(a, b)
        rows = routes[f"{a}-{b}"]
        first = 0 if prefix else 1
        place = _Place(order[first], *shops.STANDS[order[first]])
        steps = []
        for i in ([0] if prefix else range(1, 5)):
            row = rows[i]
            before, after = states[i:i+2]
            leg = seq._Leg(events.PATHS[order[i]], (a, a, b, -1, b)[i], row["selected"][0][0],
                           before, after, tuple(enumerate(before.ids, 5)), tuple(map(tuple, row["post"][0])),
                           tuple(map(tuple, row["headers"])), tuple(row["replies"]), row["changes"][0][0]-1)
            require(tuple(enumerate(after.ids, 5)) == leg.post_slots and row["decline"] is True,
                    "unverified slot or cancellation")
            steps.append(leg)
            if i < 4:
                key = order[i], order[i+1]
                steps.append(_move(moves[key], *key))
        if not prefix:
            home, counter = order[-1], 8 if b == 25 else 7
            for key, distance in (((home, counter), 2), ((counter, home), 1)):
                row = visits[key]
                require(row["target_distance"] == distance and row["dialogue_verified"] is False,
                        "unverified counter interaction")
                steps.append(_move(row, *key))
        yield name, (place, states[first], tuple(steps))


@cache
def _all():
    return dict(_plans(events.load_report(), route.source_scope(), shops.source_scope()))


def _plan(name):
    return _all()[name]


def _at(snapshot, place):
    session = snapshot.session
    player = clone_transaction_state(session.player_state)
    fields = {**player.character.fields, "walk_sha256": place.proof}
    if place.facing is None:
        fields.pop("facing", None)
    else:
        fields["facing"] = place.facing
    player.character = PlayerState(fields)
    return replace(snapshot, session=replace(session, player_position=MapPosition(*place.position), player_state=player))


def _images(profile, plan, paths, hometown, *, gold=99):
    place, state, steps = plan
    images = []

    def record():
        snap = seq._fixture(profile, state, tuple(enumerate(state.ids, 5)), gold=gold)
        session = replace(snap.session, hometown_ordinal=hometown)
        images.append(encode(_at(replace(snap, session=session), place)))

    record()
    for step in steps:
        if isinstance(step, _Move):
            place = step.target
        else:
            require(step.before == state and step.path == paths[place.site], "wrong actor or state")
            state = step.after
        record()
    require(len(set(images)) == len(images), "ambiguous restart")
    return tuple(images)


class _Trial:
    """Only reviewed named plans may construct temporary trials."""
    names = NAMES
    paths = events.PATHS
    family = "garuna"
    plan = staticmethod(_plan)
    hometowns = {}
    initial_gold = 99

    def __init__(self, name):
        require(type(name) is str and name in self.names, "unmeasured profile")
        self.name = name
        self.profile = self.family + "-" + name
        plan = self.plan(name)
        self.steps = plan[2]
        self.images = _images(self.profile, plan, self.paths, self.hometowns.get(name, 1),
                              gold=self.initial_gold)
        self._last = self.images[0]
        self._guard = CheckpointGuard(self._last)
        self._dir = TemporaryDirectory(prefix="quest-" + self.family + "-")
        try:
            self.store = LocalFilesystemPersistenceStore(Path(self._dir.name))
            require(self.store.load(SLOT) is None, "occupied trial")
            self.store.save(SLOT, self._last)
            self.reload()
        except Exception:
            self._dir.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.pending = None
        self._dir.cleanup()

    def reload(self):
        payload = self._guard.read(self.store, SLOT)
        self.pending = None
        require(payload in self.images, "stale or foreign save")
        snapshot = seq._decode(self.profile, payload)
        self._guard.confirm(payload)
        self._last, self.snapshot = payload, snapshot
        self._index = self.images.index(payload)

    @property
    def index(self):
        return self._index

    @property
    def next(self):
        return self.steps[self.index] if self.index < len(self.steps) else None

    def clean(self):
        return (self._guard.matches(self._last) and
                self.images[self.index] == encode(self.snapshot) == self._last == self._guard.read(self.store, SLOT))

    def _publish(self, draft):
        payload = encode(draft)
        if self.next is None or not self.clean() or payload != self.images[self.index+1]:
            return False
        restored = seq._decode(self.profile, payload)
        try:
            self._guard.publish(self.store, SLOT, self._last, payload)
        except OSError:
            self.reload()
            return self._last == payload
        self._last, self.snapshot = payload, restored
        self._index += 1
        return True

    def travel(self, *ticket):
        self.pending = None
        step = self.next
        if not isinstance(step, _Move) or not _identical(ticket, step.ticket) or not self.clean():
            return False
        return self._publish(_at(self.snapshot, step.target))

    def open(self, path):
        self.pending = None
        step = self.next
        if type(path) is not str or not self.clean():
            return "stale"
        if not isinstance(step, seq._Leg) or path != step.path:
            return "held"
        self.pending = seq._Page(step, 0)
        return self.pending

    def _draft(self, step, fault):
        require(fault is None or (type(fault) is str and step.incoming
                and fault in ("factory", "insert")), "wrong grant fault")
        return seq._stage(self.snapshot, step, fault)

    def respond(self, path, token, button, *, fault=None):
        page, self.pending = self.pending, None
        if (page is None or page is not token or type(path) is not str or path != page.leg.path
                or type(button) is not int or not self.clean()):
            return "stale"
        step, i = page.leg, page.index
        if button == 8 and step.headers[i][0] == 12:
            return "cancelled"
        if button != step.replies[i]:
            return "invalid_response"
        if i == step.commit_index:
            require(self.next is step, "wrong commit point")
            draft = self._draft(step, fault)
            if fault:
                # The recorded callback can debit or finish despite a lost
                # grant. Only the complete expected post-image is publishable.
                require(encode(draft) != self.images[self.index+1] and self.clean(), "fault went unnoticed")
                return "aborted"
            if not self._publish(draft):
                return "rejected"
        if i + 1 == len(step.replies):
            return "committed" if i == step.commit_index else "closed"
        self.pending = seq._Page(step, i+1)
        return self.pending


def _exercise(name):
    tally = Counter()
    with _Trial(name) as trial:
        for step in trial.steps:
            saved = trial.store.load(SLOT)
            if isinstance(step, _Move):
                require(trial.open(events.PATHS[3]) == "held" and not trial.travel(*step.ticket[:-1], "bad")
                        and trial.store.load(SLOT) == saved, "invalid move or remote access")
                require(trial.travel(*step.ticket) and not trial.travel(*step.ticket), "movement replay")
                trial.reload()
                require(trial.snapshot.session.player_state.character.fields["gold"] == 99,
                        "wallet changed while walking")
                tally["moves"] += 1
                tally["walk_steps"] += step.steps
                if step.target.site in (7, 8):
                    require(trial.open(f"giiru/event/garunaev{step.target.site}") == "held", "shop contact")
                    tally["counter_stops"] += 1
            else:
                page, _ = seq._ready(trial, step, decline=True)
                require(trial.respond(step.path, page, 8) == "cancelled" and trial.clean(), "decline")
                page, reply = seq._ready(trial, step)
                trial.reload()
                require(trial.respond(step.path, page, reply) == "stale", "stale after reload")
                if step.incoming:
                    for fault in ("factory", "insert"):
                        page, reply = seq._ready(trial, step)
                        require(trial.respond(step.path, page, reply, fault=fault) == "aborted", "partial grant")
                        trial.reload()
                        require(trial.store.load(SLOT) == saved, "partial grant persisted")
                        tally["aborts"] += 1
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for answer in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, answer)
                require(result in ("closed", "committed") and trial.respond(step.path, page, reply) == "stale",
                        "repeated task")
                trial.reload()
                tally["commits"] += 1
            require(trial.clean(), "invalid restart")
            tally["reopened"] += 1
        require(trial.next is None and all(trial.open(p) == "held" for p in events.PATHS.values()),
                "unexpected continuation")
        last = trial.snapshot.session
        state = [s for s in trial.steps if isinstance(s, seq._Leg)][-1].after
        pos = last.player_position
        return dict(tally, end=[pos.floor_id, pos.x, pos.y], post=events._post(state),
                    balance=last.player_state.character.fields["gold"])


def lab_report():
    return dict(schema="stoneage.quest.request-garuna-lab.r1", event_blob=events.BLOB, movement_blob=route.BLOB,
                profiles={name: _exercise(name) for name in NAMES},
                limits=dict(joined_across_gap=False, actual_presence=False, native_rollback=False, dialogue_at_counter=False,
                            purchase=False, native_save=False, player_write=False, combat_enabled=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True))
