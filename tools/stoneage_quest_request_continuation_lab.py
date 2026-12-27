"""One disposable level-31 slot from the first request through event 8.

All positions are static reference endpoints. Only whole movement receipts
can advance the slot. The controlled balance and explicit local confirmation
do not establish live transport, actor presence or a source of funds.
"""
from dataclasses import dataclass, replace
from functools import cache, lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_balance as balances
from tools import stoneage_quest_request_fare_approach as approach
from tools import stoneage_quest_request_fare_lab as fare
from tools import stoneage_quest_request_ingress as ingress
from tools import stoneage_quest_request_postfare as postfare
from tools import stoneage_quest_request_sequence_lab as sequence
from tools import stoneage_quest_request_walk as evidence
from tools import stoneage_quest_request_walk_lab as walk
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import decode_local_runtime_save, encode_local_runtime_save as encode
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import Site, require
from tools.stoneage_quest_exchange_lab import _population
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_lab import CONTRACT
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_routes_lab import _identical
from tools.stoneage_quest_request_sites import paired_sites
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState

NAMES = ("from23", "from24")
SLOT = "continuation"


@dataclass(frozen=True, slots=True)
class _Crossing:
    placement: int
    start: MapPosition
    landing: MapPosition
    steps: int
    proof: str


def _entry(placement):
    require(type(placement) is int and placement in (1822, 1824), "unknown 20401 entrance")
    return evidence.ENTRY if placement == 1822 else evidence.OTHER


@cache
def _secondary():
    """Share the callback identities. Read every movement from the pinned secondary path."""
    report = evidence.load_report()
    evidence.verify(report)
    paths = report["observation"]["paths"]
    visits = []
    previous = MapPosition(*_entry(1824))
    for i, (row, primary, shared) in enumerate(zip(paths["secondary"], paths["primary"],
                                                   walk._visits(), strict=True)):
        visit = walk._Visit(i, shared.site, shared.effect, MapPosition(*row["start"]), MapPosition(*row["stand"]),
                            row["facing"], row["steps"], tuple(row["warps"]), row["walk_sha256"])
        require(visit.start == previous and walk._faces(visit.stand, visit.facing, visit.site)
                and visit.stand == shared.stand, "secondary walk discontinuity")
        if i == 0:
            require(visit.start != shared.start and visit.digest != shared.digest, "reused primary arrival")
        else:
            require(digest(row) == digest(primary), "unexpected divergence after first visit")
        visits.append(visit)
        previous = visit.stand
    require(len(visits) == 5 and sum(v.steps for v in visits) == 536, "secondary walk extent")
    return tuple(visits)


def _geometry(entry):
    _entry(entry)
    return walk._visits() if entry == 1822 else _secondary()


def _bind_crossings(rows, entry=1822):
    landing = _entry(entry)
    selected = [r for r in rows if r["placement"] in (2142, entry)]
    x, steps = (98, 577) if entry == 1822 else (99, 575)
    expected = ((2142, [31501, 32, 2], [31501, 6, 112], [200, 470, 127], 118),
                (entry, [200, 470, 127], [200, x, 425], list(landing), steps))
    legs = []
    for row, values in zip(selected, expected, strict=True):
        require(digest([row[k] for k in ("placement", "start", "trigger", "landing", "steps")]) == digest(values)
                and row["walk_sha256"] == postfare.SAMPLES[values[0]][1],
                "unexpected post-fare segment")
        legs.append(_Crossing(row["placement"], MapPosition(*row["start"]), MapPosition(*row["landing"]),
                              row["steps"], row["walk_sha256"]))
    require(legs[0].proof != legs[1].proof and legs[1].landing == _geometry(entry)[0].start,
            "unmatched entrance")
    return tuple(legs)


@lru_cache(maxsize=None, typed=True)
def _crossings(entry=1822):
    return _bind_crossings(postfare.source_scope()["segments"], entry)


@lru_cache(maxsize=None, typed=True)
def _visits(name, entry=1822):
    require(name in NAMES, "unknown origin")
    first, *legs = sequence._legs(name)
    origin = first.event
    require(first.before == Start(level=31) and first.after == Start((2414,), (origin,), level=31)
            and origin == int(name[-2:]), "unverified origin")

    def carried(state):
        return replace(state, level=31, now=(*state.now, origin))

    # Keep the verified geometry. Replace only the dialogue context with
    # the independently witnessed level-31 sequence for this origin.
    visits = []
    for leg, visit in zip(legs, _geometry(entry), strict=True):
        original = visit.effect
        require(leg == replace(original, before=carried(original.before), after=carried(original.after)),
                "different context or window")
        visits.append(replace(visit, effect=leg))
    return tuple(visits)


@dataclass(frozen=True, slots=True)
class _Place:
    stand: MapPosition
    site: Site | None = None
    facing: int | None = None
    digest: str | None = None


@dataclass(frozen=True, slots=True)
class _Action:
    kind: str
    key: object
    place: _Place
    expected: str | None
    steps: int = 0
    leg: sequence._Leg | None = None


@cache
def _sources():
    return ingress.source_scope()["origins"], approach.source_scope()["approaches"]


def _upstream(case, row, desk, entry=1822):
    n = int(case.name[-2:])
    floor, steps = (31103, 423) if n == 23 else (31003, 366)
    owner, _ = paired_sites(n)
    origin = Site(tuple(owner["key"]), owner["create_sha256"], owner["block_sha256"],
                  owner["floor"], owner["x"], owner["y"], owner["graphic"])
    require(owner["path"] == sequence._legs(case.name)[0].path
            and (origin.floor, origin.x, origin.y) == (floor, 16, 8), "wrong origin owner")
    expected = dict(start=[floor, 17, 8], site=[floor, 16, 8], facing=6, landing=[40, 12, 1],
                    steps=steps, placements=list(ingress.REFS[n]))
    require(digest({k: row.get(k) for k in expected}) == digest(expected)
            and row["walk_sha256"] == ingress.SAMPLES[str(n)]["walk_sha256"], "origin movement")
    paid = dict(path="genout/wpm_40_12_18", key=list(case.site.key), ingress=2183, start=row["landing"],
                site=[40, 12, 18], stand=[40, 12, 17], facing=4, offset=[0, 1], east_usable=False,
                steps=16, walk_sha256=approach.SAMPLES[2183][2])
    require(digest({k: desk.get(k) for k in paid}) == digest(paid)
            and case.target == _crossings(entry)[0].start, "unverified payment approach")
    start = _Place(MapPosition(*row["start"]), origin, row["facing"])
    arrival = _Place(MapPosition(*row["landing"]), digest=row["walk_sha256"])
    counter = _Place(MapPosition(*desk["stand"]), case.site, desk["facing"], desk["walk_sha256"])
    require(all(walk._faces(p.stand, p.facing, p.site) for p in (start, counter)), "wrong facing")
    return start, arrival, counter


def _profile(case, entry=1822):
    _entry(entry)
    return "isolated-continuation-" + case.name + ("" if entry == 1822 else "-1824")


def _plan(case, balance, entry=1822):
    """Derive immutable expected images independently of the trial's writes."""
    first = sequence._legs(case.name)[0]
    origins, desks = _sources()
    row = origins[str(first.event)]
    desk, = [r for r in desks if r["ingress"] == 2183]
    start, arrival40, counter = _upstream(case, row, desk, entry)
    visits = _visits(case.name, entry)
    actors = _population({start.site, case.site, *(v.site for v in visits)})

    def expected(place, state, slots, gold):
        snapshot = sequence._fixture(case.name, state, slots)
        player = snapshot.session.player_state
        fields = dict(level=state.level, gold=gold, field17=state.field17)
        if place.facing is not None:
            fields["facing"] = place.facing
        if place.digest is not None:
            fields["walk_sha256"] = place.digest
        player.character = PlayerState(fields)
        session = replace(snapshot.session, world_profile=_profile(case, entry), player_position=place.stand)
        return encode(replace(snapshot, session=session, occupancy=actors))

    def carried(point, gold):
        return expected(point, first.after, first.post_slots, gold)

    yield _Action("start", None, start, expected(start, first.before, first.slots, balance))
    yield _Action("talk", first.path, start, carried(start, balance), leg=first)
    yield _Action("move", tuple(row["placements"]), arrival40, carried(arrival40, balance), row["steps"])
    yield _Action("move", case.site.key, counter, carried(counter, balance), desk["steps"])
    # The local debit changes only gold and position. Keep the last input
    # facing until the next measured segment, without inferring a landing direction.
    arrival = replace(counter, stand=case.target, site=None)
    left = balance - fare.FEE
    yield _Action("pay", case.site.key, arrival, carried(arrival, left) if left >= 0 else None)
    if left < 0:
        return
    for link in _crossings(entry):
        landing = _Place(link.landing, digest=link.proof)
        yield _Action("move", link.placement, landing, carried(landing, left), link.steps)
    for visit in visits:
        leg = visit.effect
        here = _Place(visit.stand, visit.site, visit.facing, visit.digest)
        yield _Action("move", visit.site.key, here, expected(here, leg.before, leg.slots, left), visit.steps)
        yield _Action("talk", leg.path, here, expected(here, leg.after, leg.post_slots, left), leg=leg)


class _Trial:
    """A single temporary slot. Reopen drops any pending page or fare offer."""
    def __init__(self, name, balance, *, entry=1822):
        require(type(name) is str and name in NAMES and type(balance) is int and balance in fare.BALANCES,
                "unsupported continuation")
        _entry(entry)
        self.entry = entry
        self.case = fare._cases()[NAMES.index(name)]
        require(self.case.name == name, "origin switch")
        self.balance = balance
        self.plan = tuple(_plan(self.case, balance, entry))
        self.index = 0
        self.__dir = TemporaryDirectory(prefix="quest-continuation-")
        try:
            self.store = LocalFilesystemPersistenceStore(Path(self.__dir.name))
            require(self.store.load(SLOT) is None, "occupied continuation slot")
            self.store.save(SLOT, self.plan[0].expected)
            self.reload()
        except Exception:
            self.__dir.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.__pending = None
        self.__dir.cleanup()

    def _decode(self, payload):
        return decode_local_runtime_save(payload, expected_contract_id=CONTRACT,
                                         expected_world_profile=_profile(self.case, self.entry))

    def reload(self):
        self.__pending = None
        self.snapshot = self._decode(self.store.load(SLOT))

    def clean(self):
        return encode(self.snapshot) == self.plan[self.index].expected == self.store.load(SLOT)

    def _next(self, kind, key):
        if self.index + 1 < len(self.plan) and self.clean():
            step = self.plan[self.index + 1]
            if step.kind == kind and _identical(key, step.key):
                return step

    def _publish(self, action, draft):
        payload = encode(draft)
        if payload != action.expected or not self.clean() or action is not self.plan[self.index + 1]:
            return False
        restored = self._decode(payload)
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial continuation write")
            return False
        self.snapshot = restored
        self.index += 1
        return True

    def travel(self, key, proof):
        self.__pending = None
        step = self._next("move", key)
        if step is None or type(proof) is not str or proof != step.place.digest:
            return False
        point = step.place
        session = self.snapshot.session
        player = clone_transaction_state(session.player_state)
        fields = {**player.character.fields, "walk_sha256": proof}
        fields.pop("facing", None)
        if point.facing is not None:
            fields["facing"] = point.facing
        player.character = PlayerState(fields)
        draft = replace(self.snapshot, session=replace(session, player_position=point.stand, player_state=player))
        return (point.site is None or walk._local(draft, point)) and self._publish(step, draft)

    def quote(self, key, facing):
        self.__pending = None
        step = self._next("pay", key)
        if (step is None or type(facing) is not int or facing != 4
                or self.snapshot.session.player_state.character.fields["gold"] != self.balance
                or not walk._local(self.snapshot, self.plan[self.index].place)):
            return "held"
        self.__pending = fare._Quote(key, fare.FEE, self.balance, self.case.target)
        return self.__pending

    def pay(self, key, offer, confirmed):
        pending, self.__pending = self.__pending, None
        step = self._next("pay", key)
        if (step is None or type(confirmed) is not bool or offer is not pending or type(offer) is not fare._Quote
                or (offer.key, offer.price, offer.balance, offer.target) !=
                (self.case.site.key, fare.FEE, self.balance, self.case.target)
                or not walk._local(self.snapshot, self.plan[self.index].place)):
            return "stale"
        if not confirmed:
            return "cancelled"
        if self.balance < fare.FEE:
            return "insufficient"
        draft = fare._draft(self.snapshot, self.case, fail_landing=False)
        return "committed" if self._publish(step, draft) else "rejected"

    def open(self, path):
        self.__pending = None
        step = self._next("talk", path)
        if step is None or not walk._local(self.snapshot, step.place):
            return "held"
        self.__pending = sequence._Page(step.leg, 0)
        return self.__pending

    def respond(self, path, token, button):
        page, self.__pending = self.__pending, None
        if (type(page) is not sequence._Page or token is not page or type(button) is not int
                or type(path) is not str or path != page.leg.path or not self.clean()):
            return "stale"
        leg, i = page.leg, page.index
        step = self.plan[self.index] if i > leg.commit_index else self._next("talk", path)
        if step is None or step.leg is not leg or not walk._local(self.snapshot, step.place):
            return "stale"
        if i == 0 and button == 8:
            return "cancelled"
        if button != leg.replies[i]:
            return "invalid_response"
        if i == leg.commit_index and not self._publish(step, sequence._stage(self.snapshot, leg, None)):
            return "rejected"
        if i + 1 == len(leg.replies):
            return "committed" if i == leg.commit_index else "closed"
        self.__pending = sequence._Page(leg, i + 1)
        return self.__pending


@cache
def _observations():
    data = balances._projection()
    require(balances.verify_private(data)["trials"] == 4, "callback balance coverage")
    return {(row["origin"], row["before"]): row for row in data["trials"]}


def _state(session):
    player = session.player_state
    fields = player.character.fields

    def numbers(label):
        prefix = f"{CONTRACT}:{label}:"
        return sorted(int(flag[len(prefix):]) for flag in session.world_flags if flag.startswith(prefix))

    return [[[s.value + 5, unit.template_id.value] for s, unit in sorted(player.inventory.items())],
            numbers("NOWEV"), numbers("ENDEV"), fields["level"], fields["field17"]]


def _exercise(name, balance, entry=1822):
    with _Trial(name, balance, entry=entry) as trial:
        steps = 0
        observed, boundary = [], None
        for action in trial.plan[1:]:
            key = action.key
            if action.kind == "move":
                proof = action.place.digest
                require(trial.travel(key, proof), "movement rejected")
                steps += action.steps
                trial.reload()
                require(trial.clean() and not trial.travel(key, proof), "repeated movement")
            elif action.kind == "pay":
                require(trial.quote(key, 6) == "held", "blocked east approach")
                require(trial.pay(key, trial.quote(key, 4), False) == "cancelled", "payment cancellation")
                offer = trial.quote(key, 4)
                trial.reload()
                require(trial.pay(key, offer, True) == "stale", "old offer")
                offer = trial.quote(key, 4)
                status = trial.pay(key, offer, True)
                trial.reload()
                require(trial.clean() and trial.pay(key, offer, True) == "stale", "repeat payment")
                if balance < fare.FEE:
                    require(status == "insufficient", "short balance advanced")
                    break
                require(status == "committed", "payment failed")
            else:
                require(trial.respond(key, trial.open(key), 8) == "cancelled", "cancel")
                page, reply = sequence._ready(trial, action.leg)
                trial.reload()
                require(trial.respond(key, page, reply) == "stale", "old prompt")
                page, reply = sequence._ready(trial, action.leg)
                result = trial.respond(key, page, reply)
                if action.leg.commit_index == 0:
                    result = trial.respond(key, result, 1)
                require(result == ("committed" if action.leg.commit_index else "closed")
                        and trial.respond(key, page, reply) == "stale", "repeat callback")
                trial.reload()
                require(trial.clean(), "continuation reload")
                observed.append(trial.snapshot.session.player_state.character.fields["gold"])
                if boundary is None:
                    boundary = _state(trial.snapshot.session)
        player = trial.snapshot.session.player_state
        fields = player.character.fields
        n = int(name[-2:])
        short = balance < fare.FEE
        length = {23: 439, 24: 382}[n]
        if not short:
            length += 1231 if entry == 1822 else 1229
        require(steps == length, "unexpected journey length")
        terminal = _state(trial.snapshot.session)
        if short:
            require(terminal == boundary and observed == [balance], "unexpected progress without funds")
        else:
            reference = _observations()[n, balance]
            require(digest([boundary, terminal, observed]) ==
                    digest([reference[k] for k in ("boundary", "terminal", "balances")]),
                    "state or callback balance changed")
        slots, now, end, level, field = terminal
        return dict(origin=n, balance=balance, steps=steps, insufficient=short, remaining=fields["gold"],
                    level=level, field17=field, slots=slots, now=now, end=end)


def _report(entry):
    rows = [_exercise(name, balance, entry) for name in NAMES for balance in fare.BALANCES]
    paid = sum(not row["insufficient"] for row in rows)
    dialogues = len(rows) + paid * 5
    return dict(schema="stoneage.quest.request.continuation-lab.r1", cases=rows, paid=paid,
                insufficient=len(rows) - paid, postfare_steps=sum(r.steps for r in _crossings(entry)),
                transfer_steps=sum(r.steps for r in _geometry(entry)), arrivals_reopened=len(rows) * 2 + paid * 7,
                dialogues_reopened=dialogues, cancelled=dialogues, stale_after_reload=dialogues,
                fare_cancelled=len(rows), stale_fare_after_reload=len(rows), balance_windows_checked=paid * 6,
                limits=dict(supplied_balance=True, aggregate_moves=True, native_payment=False,
                            actual_presence=False, live_route=False, topology_changed=False, player_write=False))


def lab_report():
    return _report(1822)


def alternate_report():
    return dict(_report(1824), schema="stoneage.quest.request.alternate-lab.r1", placement=1824,
                entry=list(_entry(1824)), distinct_first_receipt=True, shared_following_segments=4)


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
