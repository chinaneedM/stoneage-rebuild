"""One controlled save per measured entry capacity; no player files or live map."""
from collections import Counter
from dataclasses import replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_jaruga as events
from tools import stoneage_quest_request_jaruga_walk as walk
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_routes_lab import _identical


OCCUPIED = (0, 11, 12, 13, 14, 15)
NAMES = tuple(str(n) for n in OCCUPIED)


def _plan(occupied, observed, route):
    require(type(occupied) is int and occupied in OCCUPIED, "unmeasured capacity")
    rows = observed["route"] if occupied == 0 else observed["loaded"][str(occupied)]
    events._check_success(rows, occupied)
    start = travel._Place(3, *walk.STANDS[3])
    initial = replace(events.STATES[0], ids=(2479,) * occupied)
    state, steps = initial, []
    require(len(route["routes"]) == 4 and not any(route["limits"].values()), "travel scope")
    for i, row in enumerate(rows):
        site = events.ORDER[i]
        if i > 0:
            r = route["routes"][i-1]
            previous = events.ORDER[i-1]
            require((r["from_site"], r["to_site"]) == (previous, site) and r["complete"] is True
                    and (tuple(r["start"]), r["facing_start"]) == walk.STANDS[previous]
                    and (tuple(r["stand"]), r["facing"]) == walk.STANDS[site]
                    and tuple(r["placements"]) == tuple(walk.REFS[previous,site]), "wrong directed leg")
            place = travel._Place(site, *walk.STANDS[site], r["walk_sha256"])
            steps.append(travel._Move(place, tuple(r["placements"]), r["steps"]))
        if not row["inserted"]:
            require(i == len(rows)-1 and row["post"] == events._post(state)
                    and len(state.ids) == 15 and occupied >= 13, "unexpected incomplete grant")
            break
        after = events.STATES[i+1]
        after = replace(after, ids=initial.ids + after.ids)
        require(row["post"] == events._post(after), "wrong loaded state")
        steps.append(seq._Leg(events.PATHS[site], events.NUMBERS[i], events.SECTIONS[i], state, after,
                             tuple(enumerate(state.ids, 5)), tuple(map(tuple, row["post"][0])),
                             tuple(map(tuple, row["headers"])), tuple(row["replies"]), row["changes"][0][0] - 1))
        state = after
    return start, initial, tuple(steps)


@cache
def _plans():
    observed = events.load_report()["observations"]
    route = walk.source_scope()
    walk.walk._facing()
    return {str(n): _plan(n, observed, route) for n in OCCUPIED}


class _Trial(travel._Trial):
    family = "jaruga"
    paths = events.PATHS
    names = NAMES

    @staticmethod
    def plan(name):
        return _plans()[name]

    def _draft(self, step, fault):
        if fault is None:
            return super()._draft(step, fault)
        incoming = step.incoming
        require(type(fault) is tuple and any(_identical(fault, (kind, i))
                for kind in ("factory", "insert") for i in range(len(incoming))), "invalid fault index")
        kind, index = fault
        # Keep any earlier rewards in the failed clone. In the second-failure
        # case the first reward and both completed flags are already present.
        prefix = replace(step, post_slots=step.post_slots[:len(step.post_slots)-len(incoming)+index])
        draft = seq._stage(self.snapshot, prefix, None) if index else seq._stage(self.snapshot, step, kind)
        require(len(draft.session.player_state.inventory) == len(step.post_slots)-len(incoming)+index,
                "wrong partial draft")
        return draft


def _exercise(name):
    counts = Counter()
    with _Trial(name) as trial:
        for step in trial.steps:
            old = trial.store.load(travel.SLOT)
            if isinstance(step, travel._Move):
                require(trial.open(events.PATHS[step.target.site]) == "held"
                        and not trial.travel(*step.ticket[:-1], "wrong")
                        and trial.travel(*step.ticket) and not trial.travel(*step.ticket), "unverified displacement")
                counts["steps"] += step.steps
                counts["placements"] += len(step.placements)
            else:
                page, _ = seq._ready(trial, step, decline=True)
                require(trial.respond(step.path, page, 8) == "cancelled" and trial.clean(), "unsafe decline")
                for i in range(len(step.incoming)):
                    for kind in ("factory", "insert"):
                        page, reply = seq._ready(trial, step)
                        require(trial.respond(step.path, page, reply, fault=(kind, i)) == "aborted",
                                "failed grant persisted")
                        trial.reload()
                        require(trial.store.load(travel.SLOT) == old and trial.respond(step.path, page, reply) == "stale",
                                "failed draft or old page reused")
                        counts["aborts"] += 1
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for answer in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, answer)
                require(result in ("closed", "committed") and trial.respond(step.path, page, reply) == "stale",
                        "invalid receipt")
                counts["commits"] += 1
            trial.reload()
            require(trial.clean(), "inconsistent save")
            counts["reopened"] += 1
        require(trial.next is None and all(trial.open(p) == "held" for p in events.PATHS.values()),
                "repeated terminal request")
        session = trial.snapshot.session
        pos, player = session.player_position, session.player_state
        complete = counts["commits"] == 5
        if complete:
            require(pos == seq.MapPosition(*walk.STANDS[3][0]) and counts["steps"] == 4558
                    and counts["placements"] == 31, "journey length or station")
        bag = [item.template_id.value for item in player.inventory.values()]
        require(bag.count(2479) == int(name) and player.character.fields["gold"] == 99,
                "unrelated property changed")
        return dict(occupied=int(name), completed=complete, commits=counts["commits"], moves=counts["steps"],
                    placements=counts["placements"], reopens=counts["reopened"], aborts=counts["aborts"],
                    remaining_items=sorted(x for x in bag if x != 2479), stop=[pos.floor_id, pos.x, pos.y])


def _capacity():
    """Separate final-window fixtures, never injected into a walking trial."""
    cases = events.load_report()["observations"]["controls"]
    outcomes = []
    for free in (0, 1, 2):
        row = cases[f"4_space_{free}"]
        name = f"jaruga-final-{free}"
        stand = travel._Place(3, *walk.STANDS[3])
        state = replace(events.STATES[4], ids=(2465,) + (2479,) * (14-free))
        start = seq._fixture(name, state, tuple(enumerate(state.ids, 5)))
        initial = travel.encode(travel._at(start, stand))
        slots, now, end, level, field = row["post"]
        observed = events.Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
        candidate = travel._at(seq._fixture(name, observed, tuple(map(tuple, slots))), stand)
        # Compare the whole result against two actual incoming items and both
        # end flags. An observed end flag alone must never authorize a save.
        expected = replace(events.STATES[5], ids=state.ids + (2467, 2484))
        accepted = len(expected.ids) <= 15 and events._post(expected) == row["post"]
        with TemporaryDirectory(prefix="quest-final-grant-") as directory:
            store = travel.LocalFilesystemPersistenceStore(Path(directory))
            store.save(travel.SLOT, initial)
            if accepted:
                store.save(travel.SLOT, travel.encode(candidate))
            payload = travel.LocalFilesystemPersistenceStore(Path(directory)).load(travel.SLOT)
            restored = seq._decode(name, payload)
            require(accepted == (free == 2) and payload == (travel.encode(candidate) if accepted else initial)
                    and restored.session.world_flags == seq.KEEP | seq.base._flags(expected if accepted else state),
                    "partial final grant persisted")
        outcomes.append(dict(free=free, observed_slots=row["inserted"], observed_done=18 in end,
                             saved=accepted, retained_before=payload == initial))
    return outcomes


def lab_report():
    return dict(schema="stoneage.quest.request-jaruga-lab.r1", observations=events.BLOB, walk=walk.BLOB,
                trials=[_exercise(name) for name in NAMES], final_controls=_capacity(),
                limits=dict(live_movement=False, natural_level=False, actual_presence=False, native_storage=False,
                            production_write=False, native_atomicity=False, battle=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True))
