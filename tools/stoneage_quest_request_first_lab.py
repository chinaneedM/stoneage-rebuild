"""Join the two measured hometown approaches to the three event-1 contacts.

All saves are generated in fresh temporary directories. The loaded controls
start at station 1 and are not projected onto either hometown.
"""
from collections import Counter
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_first as events
from tools import stoneage_quest_request_first_birth as births
from tools import stoneage_quest_request_first_walk as walk
from tools import stoneage_quest_request_first_home as returns
from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_exchange_audit import require


HOMETOWNS = {"birth3": 3, "birth4": 4}
FILL = {"empty": 0, "last": 14, "full": 15}


def _motion(row, site):
    target = travel._Place(site, *walk.STANDS[site], row["walk_sha256"])
    require(row["complete"] is True and target.position == tuple(row["stand"]) and row["facing"] == target.facing
            and row["steps"] > 0 and len(target.proof) == 64, "missing approach evidence")
    return travel._Move(target, tuple(row["placements"]), row["steps"])


def _plan(name, obs, between, starts, endings):
    require(type(name) is str and (name in HOMETOWNS or name in FILL), "unknown trial")
    n = FILL.get(name, 0)
    pad = (2479,) * n
    initial = replace(events.STATES[0], ids=pad)
    steps = []
    if name in HOMETOWNS:
        birth = HOMETOWNS[name]
        prefix, = [row for row in starts if row["birth"] == birth]
        start = travel._Place(0, home.STARTS[birth-1], None)
        out = (4257, 1071, 1105, 4340) if birth == 3 else (4303, 1089, 1105, 4340)
        require(start.position == tuple(prefix["start"]) and tuple(prefix["placements"]) == out,
                "unverified first station")
        steps.append(_motion(prefix, 1))
    else:
        start = travel._Place(1, *walk.STANDS[1])

    rows = obs["loaded"][str(n)] if n else obs["route"]
    require(len(rows) == (2 if n == 15 else 3), "contact coverage")
    before = initial
    for i, row in enumerate(rows):
        site = events.ORDER[i]
        if i:
            source = events.ORDER[i-1]
            leg = between[i-1]
            require((leg["from_site"], leg["to_site"]) == (source, site)
                    and (tuple(leg["start"]), leg["facing_start"]) == walk.STANDS[source]
                    and tuple(leg["placements"]) == tuple(walk.REFS[source, site]), "wrong station order")
            steps.append(_motion(leg, site))
        if i == 1 and n == 15:
            require(not row["changes"] and row["post"] == events._post(before), "full bag fallback")
            break
        following = events.STATES[i+1]
        after = replace(following, ids=pad + following.ids)
        require(row["decline"] is True and row["post"] == events._post(after)
                and row["changes"][0][0] == (1,6,2)[i], "wrong task acknowledgement")
        steps.append(seq._Leg(events.PATHS[site], events.NUMBERS[i], events.SECTIONS[i], before, after,
                             tuple(enumerate(before.ids, 5)), tuple(map(tuple, row["post"][0])),
                             tuple(map(tuple, row["headers"])), tuple(row["replies"]), row["changes"][0][0]-1))
        before = after
    if name in HOMETOWNS:
        leg, = [row for row in endings if row["birth"] == birth]
        refs = (4341,1109,1067,4256) if birth == 3 else (4341,1109,1087,4302)
        require(leg["complete"] is True and tuple(leg["placements"]) == refs
                and (tuple(leg["start"]), leg["facing_start"]) == walk.STANDS[1] and leg["facing"] is None
                and tuple(leg["stand"]) == start.position and leg["steps"] == (400 if birth == 3 else 697)
                and leg["walk_sha256"] != prefix["walk_sha256"], "unverified return")
        steps.append(travel._Move(replace(start, proof=leg["walk_sha256"]), refs, leg["steps"]))
    return start, initial, tuple(steps)


@cache
def _plans():
    obs = events.load_report()["observations"]
    between, starts = walk.source_scope()["routes"], births.source_scope()["routes"]
    endings = returns.source_scope()["routes"]
    return {name: _plan(name, obs, between, starts, endings) for name in (*HOMETOWNS, *FILL)}


class _Trial(travel._Trial):
    family = "event-one"
    names = (*HOMETOWNS, *FILL)
    paths = events.PATHS
    hometowns = HOMETOWNS

    @staticmethod
    def plan(name):
        return _plans()[name]

    def reopen(self):
        # Recreate the persistence adapter and find the cursor from the
        # serialized state, without retaining a dialog page or item handles.
        self.store = travel.LocalFilesystemPersistenceStore(self.store.root)
        self.reload()
        require(self.clean() and self.snapshot.session.hometown_ordinal == self.hometowns.get(self.name, 1),
                "wrong saved hometown")


def _interrupt_each_page(trial, step, before):
    for stop in range(step.commit_index+1):
        token = trial.open(step.path)
        for button in step.replies[:stop]:
            token = trial.respond(step.path, token, button)
        require(isinstance(token, seq._Page) and token.index == stop, "missing prompt")
        trial.reopen()
        require(trial.respond(step.path, token, step.replies[stop]) == "stale"
                and trial.store.load(travel.SLOT) == before and trial.next is step, "premature publication")


def _exercise(name):
    counts = Counter()
    with _Trial(name) as trial:
        for step in trial.steps:
            old = trial.store.load(travel.SLOT)
            if isinstance(step, travel._Move):
                require(trial.open(events.PATHS.get(step.target.site, events.PATHS[1])) == "held"
                        and not trial.travel(*step.ticket[:-1], "unverified") and trial.travel(*step.ticket)
                        and not trial.travel(*step.ticket), "unmeasured travel")
                counts["walked"] += step.steps
                counts["placements"] += len(step.placements)
            else:
                _interrupt_each_page(trial, step, old)
                counts["interrupted"] += step.commit_index + 1
                page, _ = seq._ready(trial, step, decline=True)
                require(trial.respond(step.path, page, 8) == "cancelled" and trial.clean(), "decline")
                if step.incoming:
                    for fault in ("factory", "insert"):
                        page, reply = seq._ready(trial, step)
                        require(trial.respond(step.path, page, reply, fault=fault) == "aborted", "partial reward")
                        trial.reopen()
                        require(trial.store.load(travel.SLOT) == old, "unsafe restart")
                        counts["aborted"] += 1
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for answer in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, answer)
                require(result in ("closed", "committed") and trial.respond(step.path, page, reply) == "stale",
                        "duplicate callback")
                counts["confirmed"] += 1
            trial.reopen()
            counts["saved"] += 1
        require(trial.next is None and all(trial.open(path) == "held" for path in events.PATHS.values()),
                "unexpected follow-up")
        session = trial.snapshot.session
        pos, player = session.player_position, session.player_state
        items = [i.template_id.value for i in player.inventory.values()]
        complete = name != "full"
        state = events.STATES[-1 if complete else 1]
        require(session.world_flags == seq.KEEP | seq.base._flags(state) and items.count(2479) == FILL.get(name, 0)
                and sorted(i for i in items if i != 2479) == list(state.ids)
                and [player.character.fields[k] for k in ("level", "gold", "field17")] == [1, 99, 20],
                "wrong final state")
        if name in HOMETOWNS:
            require(pos == seq.MapPosition(*home.STARTS[HOMETOWNS[name]-1]) and
                    "facing" not in player.character.fields, "not back at the selected hometown")
        return dict(counts, start_birth=HOMETOWNS.get(name), stop=[pos.floor_id, pos.x, pos.y],
                    items=list(state.ids), now=list(state.now), end=list(state.end))


def lab_report():
    return dict(schema="stoneage.quest.request-first-lab.r1", event_blob=events.BLOB,
                walk_blob=walk.BLOB, birth_blob=births.BLOB, return_blob=returns.BLOB,
                profiles={name: _exercise(name) for name in _Trial.names},
                limits=dict(native_movement=False, live_actor=False, natural_initial_balance=False,
                            native_inventory=False, native_save=False, production_write=False, combat=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True))
