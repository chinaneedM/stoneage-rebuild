"""Disposable continuations on the two separate 10202 approaches.

A copy of the returned shop stop can walk away without ever ordering. Only
the unrelated 1100 numeric control has a paid bag and a landing exercise.
Use fresh stores, explicit final headings and one verified object marker.
Nothing here is a live service, actual character, admission or player save.
"""
from dataclasses import replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from tools import stoneage_quest_request_birth_readback_lab as lab
from tools import stoneage_quest_request_gate_guard as guard
from tools import stoneage_quest_request_ticket_charge as charge
from tools import stoneage_quest_request_ticket_readthrough as paid
from tools import stoneage_quest_request_ticket_routes as routes
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

seq, travel = lab.seq, lab.travel
SLOT = "ticket-approach"
BIRTHS = (3, 4)
ORDINARY, ISOLATED = "4000_to_32", "1100_to_28"
PENDING = "b400c1fb17196906375776e546cc561b2602ea59c3a38d23873829003bc6dd92"
WALKS = {
    ORDINARY: "589a1a78cadae50a9cab6c2fc8c319b536cb90c46f5e08f7a0e6d56f65da4501",
    ISOLATED: "a3c692e5adbdc1aee030ac0d5190ff4aae84a3c05a41b6a20776d38b999dae97",
}


def _profile(route, birth):
    require(type(birth) is int and birth in BIRTHS and route in WALKS, "unmeasured profile")
    if route == ORDINARY:
        return f"{lab._Replay.family}-birth{birth}-shop"
    return f"isolated-1100-readback-{birth}"


def _moves(route, plan, samples):
    name = route["name"]
    require(name in (ORDINARY, ISOLATED) and route["facing"] == 2, "wrong approach")
    source, expected, refs, steps = {
        ORDINARY: (routes.crossing.SHOP, routes.SOUTH, [1089, 1648, 1645], 309),
        ISOLATED: (routes.SHOP, routes.NORTH, [1640, 1642], 117),
    }[name]
    require(route["start"] == list(source) and route["stand"] == list(expected)
            and route["refs"] == refs and route["aligned_steps"] == steps
            and len(plan) == len(refs)+1, "unbound corridor")
    moves = []
    for i, ((start, end, ref, target), sample) in enumerate(zip(plan, samples, strict=True)):
        require(start == source and start[0] == end[0], "discontinuous route")
        if i < len(refs):
            require(ref == refs[i] and target and sample[3] is None, "wrong transfer")
            n, facing, source = sample[0][0], None, target
        else:
            require(ref is target is None and end == expected and sample[3][0][2] == 2, "missing last step")
            n, facing, source = sample[3][0][0], 2, end
        proof = digest([routes.OBS, name, i, start, end, ref, target, sample])
        stop = travel._Place(0, source, facing, proof)
        moves.append(travel._Move(stop, () if ref is None else (ref,), n))
    require(sum(t.steps for t in moves) == steps, "wrong aligned distance")
    return tuple(moves)


def _corridors():
    evidence = routes.report()
    require(digest(routes.SAMPLES) == routes.OBS and not any(evidence["limits"].values()), "unverified walks")
    selected = {}
    for name in (ORDINARY, ISOLATED):
        row, = [r for r in evidence["routes"] if r["name"] == name]
        segments = [evidence["segments"][j] for j in row["segments"]]
        plan = [(tuple(s["start"]), tuple(s["end"]), s["ref"],
                 tuple(s["landing"]) if s["landing"] else None) for s in segments]
        selected[name] = _moves(row, plan, [routes.SAMPLES["samples"][j] for j in row["segments"]])
    return selected


def _checkpoint(name):
    with lab._Replay(name) as trial:
        for step in trial.steps:
            if isinstance(step, travel._Move):
                require(trial.travel(*step.ticket), "missing approach")
            else:
                page, button = seq._ready(trial, step)
                result = trial.respond(step.path, page, button)
                for choice in step.replies[step.commit_index+1:]:
                    result = trial.respond(step.path, result, choice)
                require(result in ("closed", "committed"), "unfinished contact")
            trial.reopen()
        require(trial.next is None and trial.index == 8 and trial.clean(), "wrong returnee")
        return trial.store.load(travel.SLOT), trial.steps[-1].target


def _select(rows, birth):
    require(type(birth) is int and birth in BIRTHS and digest(rows) == paid.OBS, "unverified readthrough")
    observation, = [r for r in rows if r["case"] == [birth, 0, 1, 24] and r["mode"] == "original"]
    require(observation["status"] == "single_control" and observation["gold"] == paid.PAID
            and tuple(observation["ids"]) == guard.IDS and observation["field30"] == 1 << (birth-1),
            "different paid bag")
    # Only gate zero lies on the static walk from the 1100 counter.
    row, readback = observation["gates"][0]
    require(row["birth"] == birth and row["gate"] == 0 and row["mode"] == "single"
            and row["start"] == list(routes.NORTH) and readback == [[10202, 21, 33], 1, 8],
            "wrong direction")
    return row


def _expected(profile, birth, place, isolated):
    ids = guard.IDS if isolated else paid.prefix
    state = seq.Start(ids, end=() if isolated else (1,), field17=60)
    draft = seq._fixture(profile, state, tuple(enumerate(ids, 5)),
                         gold=paid.PAID if isolated else guard.GOLD)
    return travel._at(replace(draft, session=replace(draft.session, hometown_ordinal=birth)), place)


def _mark(draft, position, profile):
    require(draft.occupancy == seq.EMPTY, "not an empty diagnostic grid")
    registry = seq.RuntimeDynamicOccupancyRegistry()
    registry.register_character(object_id=guard.ACTOR, position=seq.MapPosition(*position),
                                overable=False, provenance=profile)
    return replace(draft, occupancy=guard._delta(registry))


def _publish(store, profile, before, draft, expected):
    if store.load(SLOT) != before:
        return "stale"
    payload = travel.encode(draft)
    if payload == before or payload != travel.encode(expected) or seq._decode(profile, payload) != expected:
        return "mismatch"
    if store.load(SLOT) != before:
        return "stale"
    try:
        save_verified(store, SLOT, payload)
    except OSError:
        return "write_failed"
    return "saved"


def _advance(store, profile, before, draft, expected):
    # Only our new temporary directory is in scope. No native atomicity claim.
    failing = Mock(wraps=store)
    failing.save.side_effect = OSError("test only")
    require(_publish(failing, profile, before, draft, expected) == "write_failed"
            and store.load(SLOT) == before, "failed save changed input")
    require(_publish(store, profile, before, draft, expected) == "saved", "rejected control")
    fresh = seq.LocalFilesystemPersistenceStore(store.root)
    require(_publish(fresh, profile, before, draft, expected) == "stale"
            and fresh.load(SLOT) == travel.encode(expected), "repeated or altered transition")
    return fresh


def _origin(route, birth):
    if route == ORDINARY:
        return lab._plans()[f"birth{birth}-shop"][2][-1].target
    return travel._Place(0, routes.SHOP, 2, digest([paid.OBS, birth, 1100]))


def _matches(place, expected):
    # Value equality alone conflates 0, False and 0.0 in dataclass fields.
    return (type(place) is travel._Place and type(place.site) is int and type(place.position) is tuple
            and all(type(n) is int for n in place.position) and type(place.facing) is int
            and type(place.proof) is str and place == expected)


def _check_walk(route, moves):
    require(type(moves) is tuple and
            digest([[m.target.position, m.target.facing, m.ticket] for m in moves]) == WALKS[route],
            "unverified corridor")


@cache
def _north_stop():
    # Bind the immutable endpoint independently of the caller and the saved image.
    moves = _corridors()[ISOLATED]
    _check_walk(ISOLATED, moves)
    return moves[-1].target


def _readback(profile, payload, expected):
    require(payload == travel.encode(expected), "changed checkpoint")
    snapshot = seq._decode(profile, payload)
    require(snapshot == expected and travel.encode(snapshot) == payload, "different decoded checkpoint")
    return snapshot


def _walk(store, profile, birth, initial, route, moves):
    isolated = route == ISOLATED
    require(profile == _profile(route, birth)
            and _matches(initial, _origin(route, birth))
            and initial.position == (routes.SHOP if isolated else routes.crossing.SHOP)
            and initial.facing == 2, "wrong start")
    _check_walk(route, moves)
    previous = travel.encode(_expected(profile, birth, initial, isolated))
    require(store.load(SLOT) == previous, "foreign starting image")
    for move in moves:
        before = seq._decode(profile, previous)
        draft = travel._at(before, move.target)
        expected = _expected(profile, birth, move.target, isolated)
        require(travel.encode(before) == previous, "source drift")
        store = _advance(store, profile, previous, draft, expected)
        # Never promote a later read to the next leg's trusted starting image.
        previous = travel.encode(expected)
        require(store.load(SLOT) == previous, "walk checkpoint changed on reopen")
    return store


def _landing(store, profile, birth, place, row):
    require(profile == _profile(ISOLATED, birth) and _matches(place, _north_stop()) and
            guard._same(row, _select(paid._expected(), birth)), "unverified control")
    current = store.load(SLOT)
    before = _readback(profile, current, _expected(profile, birth, place, True))
    source = _mark(before, place.position, profile)
    draft = guard._stage(source, row)
    goal = tuple(row["target"])
    expected = _mark(replace(before, session=replace(before.session, player_position=seq.MapPosition(*goal))),
                     goal, profile)
    require(travel.encode(before) == current, "proposed movement changed approach")
    fresh = _advance(store, profile, current, draft, expected)
    restored = _readback(profile, fresh.load(SLOT), expected)
    grid = guard._registry(restored)
    require(not grid.query(before.session.player_position).object_ids
            and grid.query(restored.session.player_position).object_ids == (guard.ACTOR,), "missing marker")
    return restored


def _exercise(birth, corridors, rows):
    name = f"birth{birth}-shop"
    returned, place = _checkpoint(name)
    direct, gate = _checkpoint(f"birth{birth}-gate")
    home_id = _profile(ORDINARY, birth)
    test_id = _profile(ISOLATED, birth)
    control = _select(rows, birth)
    stand = _origin(ISOLATED, birth)
    control_bytes = travel.encode(_expected(test_id, birth, stand, True))
    with TemporaryDirectory(prefix="ticket-walk-") as folder:
        home = seq.LocalFilesystemPersistenceStore(Path(folder)/"copy")
        test = seq.LocalFilesystemPersistenceStore(Path(folder)/"control")
        home.save(SLOT, returned)
        test.save(SLOT, control_bytes)
        moves = corridors[ORDINARY]
        home = _walk(home, home_id, birth, place, ORDINARY, moves)
        held = home.load(SLOT)
        snapshot = _readback(home_id, held, _expected(home_id, birth, moves[-1].target, False))
        other_id = lab._Replay.family + f"-birth{birth}-gate"
        # Different journey and profile, same terminal position and quest state.
        require(_matches(gate, lab._plans()[f"birth{birth}-gate"][2][-1].target), "wrong gate stop")
        other = _readback(other_id, direct, _expected(other_id, birth, gate, False))
        require(held != direct and gate.position == moves[-1].target.position == routes.SOUTH
                and gate.proof != moves[-1].target.proof
                and snapshot.session.world_flags == other.session.world_flags, "different original stop")
        try:
            _landing(home, home_id, birth, moves[-1].target, control)
        except ValueError:
            require(home.load(SLOT) == held, "cross-side overwrite")
        else:
            raise ValueError("an unrelated order crossed the gate")
        steps = corridors[ISOLATED]
        test = _walk(test, test_id, birth, stand, ISOLATED, steps)
        landed = _landing(test, test_id, birth, steps[-1].target, control)
        require(home.load(SLOT) == held and "field30" not in landed.session.player_state.character.fields,
                "role contamination")
    return dict(birth=birth, return_copy=dict(legs=len(moves), steps=sum(m.steps for m in moves),
                end=[1], gold=guard.GOLD, slots=list(enumerate(paid.prefix, 5)), stand=routes.SOUTH,
                status="no_order_no_ticket"), separate_control=dict(legs=len(steps), steps=sum(m.steps for m in steps),
                end=[], gold=paid.PAID, slots=list(enumerate(guard.IDS, 5)), stand=routes.NORTH,
                landing=control["target"], status="isolated_landing"))


def report():
    evidence, service = charge.report(), lab.ticket.report()
    require(digest(paid._stops()) == PENDING and digest(evidence["rows"]) == charge.OBS and
            [r[9:] for r in evidence["rows"] if r[:5] == [4000, "projected", 1, 7, guard.GOLD]]
            == [[None, "before_connection_lookup", None]] and ["six_reward", 0, 1] in service["controls"]
            and ["six_reward_ticket", 1, 12] in service["controls"], "changed service dependency")
    corridors, rows = _corridors(), paid._expected()
    results = [_exercise(i, corridors, rows) for i in BIRTHS]
    return dict(schema="stoneage.quest.request-ticket-handoff.r1", routes_sha256=routes.OBS,
                readthrough_sha256=paid.OBS, pending_sha256=PENDING, charge_sha256=charge.OBS, rows=results,
                limits=dict(purchase=False, handoff_to_returnee=False, real_service=False, production=False,
                            traveled_in_game=False, real_character=False, native_write=False,
                            field30_persisted=False, player_write=False, event_two_opened=False))


if __name__ == "__main__":
    print(serialize(report()))
