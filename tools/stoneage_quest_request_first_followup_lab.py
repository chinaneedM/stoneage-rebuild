"""Six isolated saves retaining event 1 through a measured stop at 6 or 17.

No live movement, native item handles or user files. Each itinerary starts
again at birth. No branch is the canonical next event.
"""
from dataclasses import replace
from functools import cache
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_first_alternatives as alternatives
from tools import stoneage_quest_request_first_approaches as approaches
from tools import stoneage_quest_request_first_lab as first
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

seq, travel = first.seq, first.travel
NAMES = {f"birth{birth}-{ref}": (birth, ref) for birth in (3, 4) for ref in (1822, 1824, 1179)}
STANDS = {6: ((20401, 12, 14), 0), 17: ((20801, 12, 63), 2)}
PATHS = {**first.events.PATHS, **{n: alternatives.OFFERS[n] for n in STANDS}}


def _route(name, row, confirmations):
    birth, ref = NAMES[name]
    number = 17 if ref == 1179 else 6
    start, initial, steps = first._plans()[f"birth{birth}"]
    before = first.events.STATES[-1]
    require(steps[-1].target.position == start.position == tuple(row["start"])
            and steps[-2].after == before and steps[-2].post_slots == ((5, 2427),), "different return")
    stand, facing = STANDS[number]
    refs = ((4257, 1071) if birth == 3 else (4303, 1089)) + ((1784, 1789) if number == 17 else ()) + (ref,)
    require(row["birth"] == birth and row["number"] == number and row["complete"] is True
            and serialize([row["stand"], row["facing"], row["placements"]]) == serialize([stand, facing, refs])
            and len(row["walk_sha256"]) == 64 and row["steps"] > 0, "different approach")
    move = travel._Move(travel._Place(number, stand, facing, row["walk_sha256"]), refs, row["steps"])
    require(digest(confirmations) == alternatives.CONFIRMED, "wrong isolated confirmation")
    entry = confirmations[str(number)]
    state = replace(before, now=(number,), ids=before.ids + ((2505,) if number == 17 else ()))
    require(entry["post"] == first.events._post(state) and entry["decline"] and entry["changes"][0][0] == 1,
            "different grant or activity")
    contact = seq._Leg(PATHS[number], number, alternatives.ORDINAL[number], before, state,
                       steps[-2].post_slots, tuple(map(tuple, entry["post"][0])),
                       tuple(map(tuple, entry["headers"])), tuple(entry["replies"]), 0)
    return start, initial, (*steps, move, contact)


@cache
def _plans():
    confirmations = alternatives.report()["confirmations"]
    rows = approaches.report()["routes"]
    require(digest(rows) == "a727f5177a9cbad452e0b5b52d8fba1d4821712ca96225e8749ede9c01a39a84",
            "changed approach evidence")
    indexed = {f'birth{r["birth"]}-{r["placements"][-1]}': r for r in rows}
    require(len(rows) == len(indexed) == 6 and indexed.keys() == NAMES.keys()
            and len({r["walk_sha256"] for r in rows}) == 6, "incomplete approach set")
    return {name: _route(name, indexed[name], confirmations) for name in NAMES}


class _Trial(first._Trial):
    family = "first-followup"
    names = tuple(NAMES)
    paths = PATHS
    hometowns = {name: birth for name, (birth, _) in NAMES.items()}

    @staticmethod
    def plan(name):
        return _plans()[name]


def _exercise(name):
    with _Trial(name) as trial:
        prefix, move, contact = trial.steps[:-2], trial.steps[-2], trial.steps[-1]
        for step in prefix:
            require(trial.open(contact.path) == "held", "early offer")
            if isinstance(step, travel._Move):
                require(trial.travel(*step.ticket), "failed earlier approach")
            else:
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for button in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, button)
                require(result in ("committed", "closed"), "first task contact")
            trial.reopen()
        saved = trial.store.load(travel.SLOT)
        require(trial.next is move and trial.open(contact.path) == "held"
                and not trial.travel(*move.ticket[:-1], "unmeasured") and trial.store.load(travel.SLOT) == saved
                and trial.travel(*move.ticket) and not trial.travel(*move.ticket), "unverified arrival")
        trial.reopen()
        old = trial.store.load(travel.SLOT)
        first._interrupt_each_page(trial, contact, old)
        page, _ = seq._ready(trial, contact, decline=True)
        require(trial.respond(contact.path, page, 8) == "cancelled" and trial.clean(), "cancel")
        if contact.incoming:
            for fault in ("factory", "insert"):
                page, reply = seq._ready(trial, contact)
                require(trial.respond(contact.path, page, reply, fault=fault) == "aborted", "partial issue")
                trial.reopen()
                require(trial.store.load(travel.SLOT) == old, "partial state on disk")
        page, reply = seq._ready(trial, contact)
        with patch.object(trial, "store", Mock(wraps=trial.store)):
            trial.store.save.side_effect = OSError("simulated write failure")
            require(trial.respond(contact.path, page, reply) == "rejected", "save failure published")
        trial.reopen()
        require(trial.store.load(travel.SLOT) == old and trial.next is contact, "lost precommit state")
        page, reply = seq._ready(trial, contact)
        ack = trial.respond(contact.path, page, reply)
        require(isinstance(ack, seq._Page) and ack.index == 1, "commit did not precede receipt")
        # Simulate interruption after durable commit but before closing the notice.
        trial.reopen()
        require(trial.respond(contact.path, ack, 1) == "stale" and trial.respond(contact.path, page, reply) == "stale"
                and trial.next is None and trial.open(contact.path) == "held" and trial.clean(), "repeat commit")
        session = trial.snapshot.session
        player = session.player_state
        require(session.world_flags == seq.KEEP | seq.base._flags(contact.after)
                and session.player_position == seq.MapPosition(*move.target.position)
                and [player.character.fields[k] for k in ("level", "gold", "field17", "facing")]
                == [1, 99, 20, move.target.facing]
                and len(player.inventory) == len(contact.post_slots)
                and all(player.inventory[seq._slot(k)].template_id.value == n for k, n in contact.post_slots),
                "incorrect restored state")
        return dict(birth=session.hometown_ordinal, steps_after_home=move.steps,
                    placements=list(move.placements), stand=list(move.target.position),
                    saved=trial.index, active=list(contact.after.now), completed=list(contact.after.end),
                    slots=list(contact.post_slots))


def report():
    return dict(schema="stoneage.quest.request-first-followup-lab.r1",
                routes={name: _exercise(name) for name in NAMES},
                limits=dict(production_write=False, natural_initial_balance=False, live_actor=False,
                            native_inventory=False, native_save=False, combat=False, second_delivery=False))


if __name__ == "__main__":
    print(serialize(report()))
