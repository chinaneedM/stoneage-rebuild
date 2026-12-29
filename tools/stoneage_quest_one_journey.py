"""Linux joint acceptance for event 1, including the loaded reward's walk home."""
from itertools import pairwise
from unittest.mock import patch

from tools import stoneage_quest_one_station_walk as route
from tools.stoneage_local_runtime_core import dump_local_runtime_session as dump
from tools.stoneage_quest_courier_approach import point, require
from tools.stoneage_quest_request_delivery_evidence import _same


PHASES = (("request", "active", None), ("receive", "carrying", 2401), ("deliver", "completed", 2427))


def _check(state, binding, stage, expected):
    from tools.stoneage_quest_one_runtime import stage as current_stage

    stop = expected["player_position"]
    require(current_stage(binding, state) == stage and type(state.world_flags) is frozenset
            and _same(point(state.player_position), [stop["floor_id"], stop["x"], stop["y"]])
            and _same(dump(state), expected), "different event 1 actor, position, flag or item")


def _act(app, facade, pack, workspace, at, home, phase, site, number, slot):
    """Observe the real action's single write/read pair. Never supply a replacement session."""
    from tools.stoneage_quest_one_joint import act

    original = route.encode(at)
    sections = route.SECTIONS[number]
    row = route.shared._live(facade, pack, site, sections=sections)
    route.shared._frame(app, pack, at, site.key)
    app.pose_key = route.STANDS[number][1]
    save, read = facade.save_game, facade.continue_game
    saved = written = revision = loaded = None

    def write_once(save_key, session):
        nonlocal saved, written, revision
        route._disposable_only(app, facade, workspace)
        require(save_key == slot and written is None and facade.save_revision(slot) is None,
                "unexpected event 1 save")
        saved, written = session, route.encode(session)
        save(save_key, session)
        revision = facade.save_revision(slot)
        require(revision is not None, "missing event 1 save")

    def read_once(save_key):
        nonlocal loaded
        route._disposable_only(app, facade, workspace)
        require(save_key == slot and loaded is None and written is not None, "unexpected event 1 read")
        loaded = read(save_key)
        require(loaded is not saved and route.encode(loaded) == written, "event 1 readback drift")
        return loaded

    with patch.object(facade, "save_game", write_once), patch.object(facade, "continue_game", read_once):
        result = act(app, home, phase)
    require(loaded is not None and result is loaded and app.session is loaded and not app.dirty
            and route.encode(loaded) == written and route.encode(at) == original
            and facade.save_revision(slot) == revision
            and route.shared._live(facade, pack, site, sections=sections) is row,
            "event 1 action lost the original or loaded session")
    return result


def verify(app, facade, pack, workspace):
    route._disposable_only(app, facade, workspace)
    binding = getattr(pack.quest_exchange_transactions, "one", None)
    require(app.npc_visuals is pack and len(facade.coordinator.topology.maps) == 1067
            and pack.quest_runtime_enabled is True and binding is not None,
            "event 1 journey requires the isolated combined desktop")
    sites = route.stations()
    views = {n: dict(binding.items[n]) for n in (2401, 2427)}
    slots = {home: [f"quest-one-{home}-{phase}" for phase, _, _ in PHASES]
             + [f"quest-one-journey-return-{home}"] for home in (3, 4)}
    revisions = {k: facade.save_revision(k) for group in slots.values() for k in group}
    require(all(v is None for v in revisions.values()), "occupied event 1 journey slot")
    revisions[route.SAVE_KEY] = facade.save_revision(route.SAVE_KEY)
    rows, returns = [], []
    for home in (3, 4):
        birth = state = facade.new_game(home)
        original = route.encode(birth)
        fields = birth.player_state.character.fields
        require(birth.hometown_ordinal == home and birth.contract_id == route.CONTRACT
                and birth.world_profile == "recovered25" and not birth.world_flags
                and not birth.player_state.inventory and _same(fields["gold"], 10_000_000)
                and _same(fields["level"], 1) and _same(point(birth.player_position), list(route.STARTS[home])),
                "different event 1 journey birth")
        _check(birth, binding, "ready", dump(birth))
        legs = pairwise((home, 1, 2, 1, home))
        for index, ((origin, number), slot) in enumerate(zip(legs, slots[home], strict=True)):
            incoming = route.encode(state)
            previous = dump(state)
            reject = AssertionError("unexpected event 1 save during walk")
            with patch.object(facade, "save_game", side_effect=reject):
                at, steps = route.approach(facade, state, number)
            placements = list(route.ROUTES[origin, number])
            stop = route.STARTS[home] if number == home else route.STANDS[number][0]
            expected = dump(at)
            require(_same(point(at.player_position), list(stop)) and route.encode(state) == incoming
                    and len(steps) == len(placements)+1 and all(type(s) is int and s > 0 for s in steps)
                    and all(_same(expected[k], v) for k, v in previous.items() if k != "player_position"),
                    "different event 1 route or changed actor")
            row = dict(birth=home, stop=point(at.player_position), placements=placements, steps=steps)
            route._disposable_only(app, facade, workspace)
            if number != home:
                phase, stage, item = PHASES[index]
                flag = "completed" if phase == "deliver" else "active"
                # Only the independently checked snapshot receives expected fields.
                expected["world_flags"] = [f"quest:1:{home}:{flag}"]
                if item is not None:
                    view = dict(views[item], quest_one_birth=home, quest_one_station=number)
                    expected["player_state"]["inventory"] = [dict(slot=0, template_id=item, view=view)]
                state = _act(app, facade, pack, workspace, at, home, phase, sites[number], number, slot)
                rows.append(dict(row, station=number, items=[] if item is None else [item]))
            else:
                stage = "completed"
                state = route.readback(facade, slot, at)
                require(state is not at, "event 1 home readback reused input")
                returns.append(dict(row, items=[2427]))
            _check(state, binding, stage, expected)
            revisions[slot] = facade.save_revision(slot)
            require(revisions[slot] is not None and route.encode(birth) == original
                    and pack.quest_exchange_transactions.one is binding
                    and all(facade.save_revision(k) == v for k, v in revisions.items()),
                    "event 1 birth, binding or save drift")
    return dict(rows=rows, returns=returns, requests=2, receipts=2, deliveries=2,
                save_reloads=len(rows)+len(returns), position_substitutions=0, timed_entries=0,
                wallet_changes=0, injected_items=0)
