"""Birth 1/2 disposable event-2 exchanges and birth 3/4 pre-service stops.

The numeric draft was observed before character insertion. Its SP value is
never written into a save. A follow-up cannot borrow a different birth's SP,
move to an unmeasured station or consume a missing service result.
"""
from functools import cache
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_first_lab as first
from tools import stoneage_quest_request_two_approaches as walks
from tools import stoneage_quest_request_two_crossing as crossing
from tools import stoneage_quest_request_two_inputs as inputs
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

seq, travel = first.seq, first.travel
NAMES = {f"birth{b}-{bag}": (b, bag) for b in (1, 2) for bag in inputs.BAGS}
STOPS = {f"birth{b}-{kind}": (b, kind) for b in (3, 4) for kind in ("gate", "shop")}
WALKS = "968011151446f08d5ac08f4f30af547f867d3f3bd94d7b206c8d433498035d76"
CROSS = "014b3aca50d8120472e3a1ffc19c71daf31996ecc68af10f1617e3f41e8d81cb"


def _motion(site, row, refs):
    stop = travel._Place(site, tuple(row["stand"]), row["facing"], row["walk_sha256"])
    return travel._Move(stop, tuple(refs), row["steps"])


def _local(birth, bag, draft, case, routes):
    origin, target = (22, 21) if birth == 1 else (21, 22)
    require(type(birth) is int and birth in (1, 2) and draft["birth"] == birth
            and draft["gold"] == inputs.birth.LIMIT and draft["field30"] == 1 << (birth-1)
            and list(first.home.STARTS[birth-1]) == draft["start"]
            and (case["birth"], case["bag"], case["origin"], case["target"]) == (birth, bag, origin, target),
            "wrong birth or direction")
    here = start = travel._Place(0, tuple(draft["start"]), None)
    before = initial = Start(inputs.BAGS[bag], level=draft["level"], field17=draft["field17"])
    steps = []
    for i, (src, site) in enumerate(((birth, origin), (origin, target))):
        route, = [r for r in routes if (r["origin"], r["to_site"]) == (src, site)]
        require((tuple(route["start"]), route["facing_start"]) == (here.position, here.facing)
                and tuple(route["refs"]) == walks.REFS[src, site]
                and (tuple(route["stand"]), route["facing"]) == walks.STANDS[site], "walk discontinuity")
        move = _motion(site, route, route["refs"])
        row = case["pair"][i]
        after = Start(initial.ids + (inputs.win.hand.ITEM[site],), now=() if i else (2,),
                      end=(2,) if i else (), field17=initial.field17)
        require(row["post"] == inputs.win.branch._post(after) and row["decline"] is True
                and row["selected"][0] == [2-i, 1] and row["changes"][0][0] == i+1
                and row["fields"] == ([[], [], []] if i else [[8, 30], [8, 30], []]),
                "unwitnessed contact")
        leg = seq._Leg(inputs.win.PATHS[site], 2, 2-i, before, after, tuple(enumerate(before.ids, 5)),
                       tuple(enumerate(after.ids, 5)), tuple(map(tuple, row["headers"])), tuple(row["replies"]), i)
        steps.extend((move, leg))
        here, before = move.target, after
    return start, initial, tuple(steps)


@cache
def _plans():
    drafts = inputs.birth.report()["drafts"]
    cases = inputs.report()["cases"]
    routes = walks.report()["routes"]
    require(digest(routes) == WALKS and digest(cases) == inputs.OBS, "unverified arrival or callback")
    selected = {}
    for name, (b, bag) in NAMES.items():
        case, = [c for c in cases if c["birth"] == b and c["bag"] == bag]
        selected[name] = _local(b, bag, drafts[b-1], case, routes)
    return selected


@cache
def _stops():
    routes = crossing.report()["routes"]
    require(digest(routes) == CROSS, "different gate evidence")
    plans = {}
    for name, (b, kind) in STOPS.items():
        start, initial, prior = first._plans()[f"birth{b}"]
        route, = [r for r in routes if r["kind"] == kind and r["birth"] == b]
        require(not route["requires_clock"] and tuple(route["start"]) == start.position == prior[-1].target.position
                and prior[-2].post_slots == ((5, 2427),) and prior[-2].after.end == (1,)
                and prior[-2].after.now == (), "gate needs an unchanged event 1 return")
        plans[name] = start, initial, (*prior, _motion(0, route, route["placements"]))
    return plans


class _Local(first._Trial):
    family = "two-local"
    names = tuple(NAMES)
    paths = inputs.win.PATHS
    hometowns = {k: v[0] for k, v in NAMES.items()}
    initial_gold = inputs.birth.LIMIT

    @staticmethod
    def plan(name):
        return _plans()[name]


class _Stop(first._Trial):
    family = "two-stop"
    names = tuple(STOPS)
    hometowns = {k: v[0] for k, v in STOPS.items()}

    @staticmethod
    def plan(name):
        return _stops()[name]


def _commit(trial, step):
    old = trial.store.load(travel.SLOT)
    first._interrupt_each_page(trial, step, old)
    page, _ = seq._ready(trial, step, decline=True)
    require(trial.respond(step.path, page, 8) == "cancelled" and trial.clean(), "decline published")
    for fault in ("factory", "insert"):
        page, button = seq._ready(trial, step)
        require(trial.respond(step.path, page, button, fault=fault) == "aborted", "lost grant")
        trial.reopen()
        require(trial.next is step and trial.store.load(travel.SLOT) == old, "partial transaction")
    page, button = seq._ready(trial, step)
    with patch.object(trial, "store", Mock(wraps=trial.store)):
        trial.store.save.side_effect = OSError("test failure")
        require(trial.respond(step.path, page, button) == "rejected", "failed write published")
    trial.reopen()
    require(trial.store.load(travel.SLOT) == old, "write failure changed disk")
    page, button = seq._ready(trial, step)
    result = trial.respond(step.path, page, button)
    require((step.ordinal == 2 and isinstance(result, seq._Page) and result.index == 1)
            or (step.ordinal == 1 and result == "committed"), "wrong decision")
    trial.reopen()
    require(trial.respond(step.path, page, button) == "stale" and trial.clean(), "duplicate commit")
    if isinstance(result, seq._Page):
        require(trial.respond(step.path, result, 1) == "stale", "replayed notice")


def _exercise(name):
    local = name in NAMES
    with (_Local if local else _Stop)(name) as trial:
        for step in trial.steps:
            require("field30" not in trial.snapshot.session.player_state.character.fields, "copied SP")
            if isinstance(step, travel._Move):
                require(all(trial.open(path) == "held" for path in inputs.win.PATHS.values())
                        and not trial.travel(*step.ticket[:-1], "unknown") and trial.travel(*step.ticket)
                        and not trial.travel(*step.ticket), "unmeasured arrival")
            elif local:
                _commit(trial, step)
            else:
                page, reply = seq._ready(trial, step)
                result = trial.respond(step.path, page, reply)
                for button in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, button)
                require(result in ("closed", "committed"), "incomplete first event")
            trial.reopen()
        session = trial.snapshot.session
        player = session.player_state
        move, last = trial.steps[-2:] if local else (trial.steps[-1], trial.steps[-3])
        fields = player.character.fields
        require(trial.next is None and trial.clean() and trial.index == (4 if local else 8)
                and all(trial.open(path) == "held" for path in inputs.win.PATHS.values())
                and session.player_position == seq.MapPosition(*move.target.position)
                and (fields["gold"], fields["field17"], fields["level"], fields["facing"]) ==
                (trial.initial_gold, last.after.field17, 1, move.target.facing) and "field30" not in fields
                and session.world_flags == seq.KEEP | seq.base._flags(last.after)
                and len(player.inventory) == len(last.post_slots)
                and all(player.inventory[seq._slot(k)].template_id.value == n for k, n in last.post_slots),
                "wrong stop, balance, inventory or flags")
        return dict(birth=session.hometown_ordinal, stop=move.target.position, saved=trial.index,
                    slots=last.post_slots, end=last.after.end, now=last.after.now, gold=fields["gold"],
                    field17=fields["field17"], steps=sum(m.steps for m in trial.steps if isinstance(m, travel._Move)))


def report():
    return dict(schema="stoneage.quest.request-two-lab.r1", walk_sha256=WALKS, crossing_sha256=CROSS,
                local={n: _exercise(n) for n in NAMES}, service_stops={n: _exercise(n) for n in STOPS},
                limits=dict(native_save=False, production_write=False, actual_initial_inventory=False,
                            dynamic_actor=False, field30_persisted=False, ticket_acquired=False,
                            service_executed=False, island_crossed=False, battle=False))


if __name__ == "__main__":
    print(serialize(report()))
