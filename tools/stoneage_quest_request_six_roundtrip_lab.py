"""Disposable event 1 -> 6 saves up to the first pet-service boundary.

The lab can publish only both items together. Separate carrier observations
record a recoverable one-item state. No player file or pet service is used.
"""
from dataclasses import replace
from functools import cache
from typing import NamedTuple
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_first_followup_boundaries as evidence
from tools import stoneage_quest_request_first_followup_lab as follow
from tools import stoneage_quest_request_six_roundtrip as walk
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

seq, travel = follow.seq, follow.travel
ROUTES = "7593ef8568e8c342d9450b9d800ac76df65fc3c8486e089a1975227162cb2b97"
# Includes the independent fault/retry pairs, source pins and limits. A
# matching prompt alone is insufficient to identify the carried observation.
RECEIPT = "31c3e173cb8558be552140fb3a766c27ef3be14f0aa7bb5d7ac3c394b77e50cc"
NAMES = {f"{prefix}-{out}-{back}": (prefix, out, back)
         for prefix, (_, ref) in follow.NAMES.items() if ref in (1822, 1824)
         for out in (1823, 1825) for back in (1822, 1824)}
STOPS = {6: follow.STANDS[6], 62: ((4000, 71, 98), 0)}


def _move(row, first, last, refs):
    stand, facing = STOPS[last]
    require(serialize([row["start"], row["facing_start"]]) == serialize(STOPS[first])
            and serialize([row["stand"], row["facing"]]) == serialize(STOPS[last])
            and tuple(row["placements"]) == refs and row["complete"] is True, "wrong travel direction")
    return travel._Move(travel._Place(last, stand, facing, row["walk_sha256"]), refs, row["steps"])


def _join(rows, receipt):
    require(digest(rows) == ROUTES and digest(receipt) == RECEIPT, "changed route or service receipt")
    observed = receipt["observations"]["grant"]
    require(observed["post"] == evidence.FULL and observed["decline"]
            and observed["changes"][0][0] == 2 and observed["inserted"] == [6, 7], "unverified grant")
    routes = {tuple(r["placements"]): r for r in rows}
    plans = {}
    for name, (parent, out, back) in NAMES.items():
        start, initial, steps = follow._plans()[parent]
        previous, request = steps[-2:]
        require(previous.target.position == STOPS[6][0] and request.path == evidence.PATHS[61]
                and request.after.now == (6,) and request.after.end == (1,)
                and request.post_slots == ((5, 2427),), "wrong preceding activity")
        after = replace(request.after, ids=(2427, 2414, 2414))
        issue = seq._Leg(evidence.PATHS[62], 6, 0, request.after, after,
                         request.post_slots, tuple(map(tuple, observed["post"][0])),
                         tuple(map(tuple, observed["headers"])), tuple(observed["replies"]), 1)
        outbound = _move(routes[out, 1087], 6, 62, (out, 1087))
        inbound = _move(routes[1089, back], 62, 6, (1089, back))
        plans[name] = (start, initial, (*steps, outbound, issue, inbound))
    return plans


@cache
def _plans():
    return _join(walk.report()["routes"], evidence.report())


class _Offer(NamedTuple):
    # The caller retains this object. Its header must not change in place.
    header: tuple


class _Trial(follow._Trial):
    family = "six-return"
    names = tuple(NAMES)
    hometowns = {name: follow.NAMES[row[0]][0] for name, row in NAMES.items()}
    paths = {**follow.PATHS, 62: evidence.PATHS[62]}

    @staticmethod
    def plan(name):
        return _plans()[name]

    def reopen(self):
        # An interrupted read or adapter recreation cannot preserve a page.
        self.pending = None
        super().reopen()

    def reload(self):
        self.pending = None
        super().reload()

    def respond(self, path, token, button, *, fault=None):
        if isinstance(self.pending, _Offer):
            self.pending = None
            return "stale"
        return super().respond(path, token, button, fault=fault)

    def offer(self):
        self.pending = None
        if self.next is not None or not self.clean():
            return "held"
        self.pending = _Offer(tuple(evidence.service.OFFER))
        return self.pending

    def decide(self, page, button):
        pending, self.pending = self.pending, None
        if (pending is not page or not isinstance(page, _Offer) or self.next is not None
                or not self.clean() or type(button) is not int):
            return "stale"
        if page.header == tuple(evidence.service.OFFER):
            if button == 8:
                return "declined"
            if button == 4:
                self.pending = _Offer(tuple(evidence.service.FINAL))
                return self.pending
        if page.header == tuple(evidence.service.FINAL) and button == 1:
            return "service_stop"
        return "invalid_response"


def _failures(trial, step):
    old = trial.store.load(travel.SLOT)
    follow.first._interrupt_each_page(trial, step, old)
    page, _ = seq._ready(trial, step, decline=True)
    require(trial.respond(step.path, page, 8) == "cancelled", "decline changed")
    for fault in ("factory", "insert"):
        page, reply = seq._ready(trial, step)
        require(trial.respond(step.path, page, reply, fault=fault) == "aborted", "failed issue committed")
        trial.reopen()
    # The carrier can stop after inserting one unit. Check the temporary
    # store against that exact draft instead of assuming native rollback.
    single = replace(step, after=replace(step.after, ids=(2427, 2414)), post_slots=step.post_slots[:-1])
    require(not trial._publish(seq._stage(trial.snapshot, single, None)), "partial issue published")
    page, reply = seq._ready(trial, step)
    with patch.object(trial, "store", Mock(wraps=trial.store)) as disk:
        disk.save.side_effect = OSError("simulated write failure")
        require(trial.respond(step.path, page, reply) == "rejected", "failed disk write published")
        disk.save.assert_called_once()
    trial.reopen()
    require(trial.store.load(travel.SLOT) == old and trial.next is step, "partial state on disk")


def _stop(trial):
    prior = trial.store.load(travel.SLOT)
    require(trial.decide(trial.offer(), 8) == "declined", "decline")
    interrupted = trial.decide(trial.offer(), 4)
    trial.reopen()
    require(trial.decide(interrupted, 1) == "stale", "interrupted confirmation was reused")
    confirmation = trial.decide(trial.offer(), 4)
    require(trial.decide(confirmation, 1) == "service_stop"
            and trial.decide(confirmation, 1) == "stale", "unverified downstream activity")
    trial.reopen()
    require(trial.store.load(travel.SLOT) == prior and trial.clean(), "service wrote a save")


def _exercise(name, *, inspect_saved=None):
    with _Trial(name) as trial:
        out, issue, back = trial.steps[-3:]
        for step in trial.steps:
            require(trial.offer() == "held", "offer before both items and return")
            if isinstance(step, travel._Move):
                require(not trial.travel(*step.ticket[:-1], "invalid") and trial.travel(*step.ticket)
                        and not trial.travel(*step.ticket), "travel replay")
            else:
                if step is issue:
                    _failures(trial, step)
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for button in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, button)
                require(result in ("closed", "committed") and trial.respond(step.path, page, reply) == "stale",
                        "replayed contact")
            trial.reopen()
        if inspect_saved is not None:
            inspect_saved(trial)
        _stop(trial)
        session = trial.snapshot.session
        player = session.player_state
        require(session.world_flags == seq.KEEP | seq.base._flags(issue.after) and trial.index == 12
                and session.player_position == seq.MapPosition(*STOPS[6][0])
                and [player.character.fields[k] for k in ("level", "gold", "field17", "facing")] == [1, 99, 20, 0]
                and len(player.inventory) == 3 and all(player.inventory[seq._slot(k)].template_id.value == n
                                                     for k, n in issue.post_slots), "unverified service state")
        return dict(birth=session.hometown_ordinal, saved=trial.index, roundtrip_steps=out.steps+back.steps,
                    placements=[*out.placements, *back.placements], slots=list(issue.post_slots),
                    now=list(issue.after.now), end=list(issue.after.end), stop="service_stop")


def report():
    routes = {name: _exercise(name) for name in NAMES}
    return dict(schema="stoneage.quest.request-six-roundtrip-lab.r1", routes=routes,
                limits=dict(player_write=False, native_save=False, native_rollback=False,
                            live_actor=False, natural_balance=False, service_return=False, pet_added=False,
                            combat=False, second_completion=False))


if __name__ == "__main__":
    print(serialize(report()))
