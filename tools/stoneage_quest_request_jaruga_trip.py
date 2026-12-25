"""Reopen a full Q16 circuit and a single additional station visit in the same slot."""
import argparse
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_jaruga_follow as follow
from tools import stoneage_quest_request_jaruga_lab as lab
from tools import stoneage_quest_request_jaruga_return as visit
from tools.stoneage_quest_exchange_audit import require

seq, travel = lab.seq, lab.travel
TAGS = {"0": "direct", "11": "last_slot", "12": "full"}


def _link(row, a, b):
    require((row["from_site"], row["to_site"]) == (a, b) and row["complete"] is True
            and (tuple(row["start"]), row["facing_start"]) == visit.STANDS[a]
            and (tuple(row["stand"]), row["facing"]) == visit.STANDS[b]
            and tuple(row["placements"]) == visit.REFS[a,b] and row["steps"] == 963,
            "unverified return to station")
    return travel._Move(travel._Place(b, *visit.STANDS[b], row["walk_sha256"]),
                        tuple(row["placements"]), row["steps"])


@cache
def _plans():
    observed = follow.load_report()["observations"]
    outbound, inbound = visit.source_scope()["routes"]
    result = {}
    for name, tag in TAGS.items():
        place, state, steps = lab._plans()[name]
        last = steps[-1]
        require(last.path == lab.events.PATHS[3] and last.after == follow._loaded(int(name))
                and last.after.now == () and last.after.end == (18, 19), "different task endpoint")
        rows = observed[tag]
        if tag != "direct":
            # The alternative observation starts with a non-mutating message
            # at station 1. Do not introduce that visit on the 3 -> 5 route.
            require(not rows[0]["changes"] and rows[0]["post"] == lab.events._post(last.after),
                    "non-neutral comparison prefix")
        row = rows[0 if tag == "direct" else 1]
        require(row["selected"][0] == [16, 1] and row["decline"] is True, "unmeasured follow-up")
        actions = [*steps, _link(outbound, 3, 5)]
        if name == "12":
            require(not row["changes"] and row["post"] == lab.events._post(last.after), "unexpected full bag grant")
        else:
            after = replace(last.after, ids=(*last.after.ids, 2478))
            require(row["post"] == lab.events._post(after) and not row["cleared"]
                    and row["changes"] == [[1, [["create"], ["insert"], ["take", -1]]]], "unverified grant")
            actions.append(seq._Leg(follow.PATHS[5], -1, 16, last.after, after, last.post_slots,
                                   tuple(map(tuple, row["post"][0])), tuple(map(tuple, row["headers"])),
                                   tuple(row["replies"]), 0))
        actions.append(_link(inbound, 5, 3))
        result[name] = place, state, tuple(actions)
    return result


class _Trip(lab._Trial):
    family = "jaruga-visit"
    names = tuple(TAGS)
    paths = {**lab.events.PATHS, 5: follow.PATHS[5]}

    @staticmethod
    def plan(name):
        return _plans()[name]


def _exercise(name):
    with _Trip(name) as trial:
        distance = transitions = commits = 0
        for step in trial.steps:
            if isinstance(step, travel._Move):
                require(trial.travel(*step.ticket), "failed directed walk")
                distance += step.steps
                transitions += len(step.placements)
            else:
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for answer in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, answer)
                require(result in ("closed", "committed") and trial.respond(step.path, page, reply) == "stale",
                        "failed or replayed confirmation")
                commits += 1
            trial.reload()
            require(trial.clean(), "trip reload")
        session = trial.snapshot.session
        items = [unit.template_id.value for unit in session.player_state.inventory.values()]
        retained = sorted(n for n in items if n != 2479)
        expected = [2465, 2467, 2484] if name == "12" else [2465, 2467, 2478, 2484]
        require(items.count(2479) == int(name) and retained == expected and session.player_state.character.fields["gold"] == 99
                and session.player_position == seq.MapPosition(*visit.STANDS[3][0])
                and session.world_flags == seq.KEEP | seq.base._flags(follow.END)
                and trial.open(follow.PATHS[5]) == "held", "unverified terminal position, flags or bag")
        return dict(occupied=int(name), commits=commits, steps=distance, placements=transitions, reopens=trial.index,
                    items=retained, held_full=name == "12")


def lab_report():
    return dict(schema="stoneage.quest.request-jaruga-trip.r1", follow_blob=follow.BLOB, walk_blob=lab.walk.BLOB,
                profiles=[_exercise(name) for name in TAGS],
                limits=dict(player_write=False, live_presence=False, level_earned=False, production_admission=False,
                            native_storage=False, native_travel=False, repeat_grant=False, material_source=False,
                            currency_grant=False, altered_endpoint_used=False, active_services=False))


def private_check(root):
    """Recheck all six callbacks with no work-state reset between windows."""
    events = lab.events
    paths = _Trip.paths
    raw, scripts = events.sources(root, paths.values())
    probe = follow._FollowProbe(raw, events.symbols(raw))
    core = events.load_report()["observations"]
    more = follow.load_report()["observations"]
    for name, tag in TAGS.items():
        bag, work = probe.start(replace(events.STATES[0], ids=(2479,) * int(name)))
        first = core["route"] if name == "0" else core["loaded"][name]
        rows = [*first, more[tag][0 if tag == "direct" else 1]]
        for n, row in zip((*events.ORDER, 5), rows, strict=True):
            trace, bag, work = events.talk(probe, scripts[paths[n]], bag, work, decline=True)
            require(events.compact(trace) == row and probe.gold == 99, "changed carried callback")
    return lab_report()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else lab_report(), sort_keys=True))
