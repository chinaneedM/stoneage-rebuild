"""Bind the four clean event projections to fresh disposable profiles.

Only IDs, character numerics and the existing route witnesses are used.
No original item instance, field 30, window reply or service result is saved.
"""
from dataclasses import replace
from functools import cache

from tools import stoneage_quest_request_birth_readback as codec
from tools import stoneage_quest_request_ticket_service as ticket
from tools import stoneage_quest_request_two_lab as old
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

seq, travel = old.seq, old.travel
NAMES = {**{n: b for n, (b, k) in old.NAMES.items() if k == "six"},
         **{n: b for n, (b, _) in old.STOPS.items()}}


def _project(name, observation):
    require(type(name) is str and name in NAMES, "unknown readback profile")
    birth = NAMES[name]
    canonical, = [r for r in codec._expected() if r["birth"] == birth and r["mode"] == "original"]
    require(serialize(observation) == serialize(canonical), "missing, altered or cross-profile readback")
    ids = tuple(n for _, _, n in observation["bag"])
    coords, nums = observation["fields"][:3], observation["fields"][3:]
    require(coords == list(old.first.home.STARTS[birth-1]) and ids == codec.task.PRESENT
            and nums == [1, codec.birth.LIMIT, 60, 1 << (birth-1), birth-1], "unexpected projection")
    return Start(ids, level=nums[0], field17=nums[2])


def _route(name, evidence, contacts):
    initial = _project(name, evidence)
    if name not in old.STOPS:
        plan = old._plans()[name]
        require(plan[1] == initial and plan[2][0].target.site == evidence["openings"][0][0],
                "unproven local start")
        return plan
    # Carry the measured six-item prefix through the three event-1 windows.
    # The older 99-gold profile supplies geography only, never its save image.
    origin, _, steps = old._stops()[name]
    who, rows = next(pair for pair in contacts if pair[0] == NAMES[name])
    result, before, count = [], initial, 0
    for leg in steps:
        if isinstance(leg, travel._Move):
            result.append(leg)
            continue
        row = rows[count]
        after = replace(leg.after, ids=initial.ids + leg.after.ids, field17=initial.field17)
        require(row["decline"] is True and row["post"] == old.inputs.win.branch._post(after)
                and row["selected"][0][0] == leg.ordinal and row["changes"][0][0] == leg.commit_index+1
                and tuple(map(tuple, row["headers"])) == leg.headers and tuple(row["replies"]) == leg.replies,
                "unverified contact")
        result.append(replace(leg, before=before, after=after, slots=tuple(enumerate(before.ids, 5)),
                              post_slots=tuple(enumerate(after.ids, 5))))
        before, count = after, count+1
    require(count == 3 and before.end == (1,) and before.ids == initial.ids + (2427,)
            and origin.position == tuple(evidence["fields"][:3]) and who in (3, 4), "wrong return")
    return origin, initial, tuple(result)


@cache
def _plans():
    report = codec.report()
    contacts = codec.inv.starter.report()["contacts"]
    rows = {r["birth"]: r for r in report["rows"] if r["mode"] == "original"}
    return {name: _route(name, rows[b], contacts) for name, b in NAMES.items()}


class _Replay(old.first._Trial):
    family = "readback"
    names = tuple(NAMES)
    hometowns = NAMES
    paths = {**old.first.events.PATHS, **old.inputs.win.PATHS}
    initial_gold = codec.birth.LIMIT

    @staticmethod
    def plan(name):
        return _plans()[name]


def _exercise(name, service):
    with _Replay(name) as trial:
        for step in trial.steps:
            if isinstance(step, travel._Move):
                require(trial.travel(*step.ticket) and not trial.travel(*step.ticket), "duplicate movement")
            else:
                if step.incoming:
                    for fault in ("factory", "insert"):
                        token, reply = seq._ready(trial, step)
                        require(trial.respond(step.path, token, reply, fault=fault) == "aborted",
                                "partial exchange")
                        trial.reopen()
                        require(trial.next is step and trial.clean(), "changed cursor")
                token, reply = seq._ready(trial, step)
                result = trial.respond(step.path, token, reply)
                for button in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, button)
                require(result in ("closed", "committed") and trial.respond(step.path, token, reply) == "stale",
                        "repeat dialogue")
            trial.reopen()
        session = trial.snapshot.session
        player = session.player_state
        fields = player.character.fields
        birth = NAMES[name]
        event = 2 if birth <= 2 else 1
        reward = 2413 + birth if event == 2 else 2427
        bag = tuple(enumerate(codec.task.PRESENT + (reward,), 5))
        last = next(s.target for s in reversed(trial.steps) if isinstance(s, travel._Move))
        require(trial.next is None and trial.index == (4 if event == 2 else 8)
                and all(trial.open(path) == "held" for path in trial.paths.values())
                and session.player_position == seq.MapPosition(*last.position)
                and session.world_flags == seq.KEEP | seq.base._flags(Start(end=(event,)))
                and len(player.inventory) == len(bag)
                and all(player.inventory[seq._slot(j)].template_id.value == n for j, n in bag)
                and [fields[k] for k in ("gold", "field17", "level", "facing")] == [1000000, 60, 1, last.facing]
                and "field30" not in fields and trial.clean(), "unexpected end image")
        stop = "delivered"
        if name in old.STOPS:
            if name.endswith("shop"):
                require(last.position == old.crossing.SHOP and [1, 1, len(bag), fields["gold"], 1, 200, True]
                        in service["checks"] and all(o[-1] == "unknown_argument_grammar"
                        for o in service["ordinary_buy"]), "unverified shop condition")
                stop = "before_tax_no_purchase"
            else:
                require(last.position == old.crossing.GATE and ["six_reward", 0, 1] in service["controls"]
                        and ticket.TICKET not in dict(bag).values(), "unexpected free gate")
                stop = "gate_no_ticket"
        return dict(birth=birth, saves=trial.index, end=event, pos=last.position, bag=bag,
                    gold=fields["gold"], field17=fields["field17"], stop=stop)


def report():
    service = ticket.report()
    return dict(schema="stoneage.quest.request-birth-readback-lab.r1", input_sha256=codec.OBS,
                services_sha256=service["observations_sha256"], contacts_sha256=codec.inv.starter.CONTACTS,
                profiles={key: _exercise(key, service) for key in NAMES},
                limits=dict(real_login=False, item_identity=False, native_save=False, field30_persisted=False,
                            purchased=False, crossed=False, real_movement=False, player_write=False))


if __name__ == "__main__":
    print(serialize(report()))
