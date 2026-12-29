"""Joint desktop acceptance for both event 2 directions, with isolated disk reads."""
from unittest.mock import patch

from tools import stoneage_quest_two_runtime as runtime
from tools import stoneage_quest_two_station_walk as route
from tools.stoneage_local_runtime_core import dump_local_runtime_session as dump
from tools.stoneage_quest_courier_approach import point, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_two_items import _sources


ORDERS = ((1, (22, 21)), (2, (21, 22)))


def _views(binding):
    """Snapshot the bound views independently of the transaction's item selection."""
    sources = _sources()
    require(type(binding) is runtime.Binding and binding.items.keys() == sources.keys()
            and all(type(n) is int for n in binding.items), "missing event 2 item pair")
    copies = {}
    for n, (_, digest, image) in sources.items():
        view = dict(binding.items[n])
        name = view.get("name")
        require(type(name) is str and name.strip() and _same(view, dict(
            name=name, image_alias=image, raw_type=16, raw_level=0, source_row_sha256=digest)),
            "different event 2 item descriptor")
        copies[n] = view
    return copies


def _check(state, binding, expected, phase):
    stop = expected["player_position"]
    require(type(state.world_flags) is frozenset and runtime.stage(binding, state) == phase
            and _same(point(state.player_position), [stop["floor_id"], stop["x"], stop["y"]])
            and _same(dump(state), expected), "different event 2 actor, item, wallet or flag")


def _visit(app, facade, pack, binding, at, site, number, action, expected, phase):
    from tools.stoneage_quest_two_joint import interact

    stand, pose = route.STANDS[number]
    require(_same(point(at.player_position), list(stand)), "different event 2 stand")
    before = route.encode(at)
    row = route._live(facade, pack, site)
    route._frame(app, pack, at, site.key)
    app.pose_key = pose
    result = interact(app, pack, at, number, action)
    require(result is not at and app.session is result and app.dirty is True and route.encode(at) == before
            and pack.quest_exchange_transactions.two is binding and route._live(facade, pack, site) is row,
            "different event 2 desktop or changed input")
    _check(result, binding, expected, phase)
    return result


def verify(app, facade, pack, workspace):
    """No fabricated session, gate, balance or item ever enters the desktop."""
    route._disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack and len(facade.coordinator.topology.maps) == 1067
            and pack.quest_runtime_enabled is True and pack.quest_exchange_transactions is not None,
            "event 2 journey requires the isolated combined desktop")
    binding = getattr(pack.quest_exchange_transactions, "two", None)
    views = _views(binding)
    sites = route.stations()
    slots = {(h, n): f"quest-two-journey-{h}-{n}" for h, order in ORDERS for n in order}
    revisions = {k: facade.save_revision(k) for k in slots.values()}
    require(all(v is None for v in revisions.values()), "occupied event 2 journey slot")
    revisions[route.SAVE_KEY] = facade.save_revision(route.SAVE_KEY)
    rows = []
    for home, order in ORDERS:
        birth = state = facade.new_game(home)
        original = route.encode(birth)
        require(runtime.stage(binding, birth) == "available" and birth.hometown_ordinal == home
                and _same(point(birth.player_position), list(route.STARTS[home]))
                and birth.player_state.character.fields["gold"] == 10_000_000,
                "different event 2 journey birth")
        for number, action, phase in zip(order, ("接取", "交付"), ("active", "completed"), strict=True):
            incoming = route.encode(state)
            previous = dump(state)
            with patch.object(facade, "save_game", side_effect=AssertionError("unexpected event 2 save")):
                at, steps = route.approach(facade, state, number)
                placements = list(route.ROUTES[home, number])
                # A plain snapshot is an assertion only. The actual click receives the walked state.
                expected = dump(at)
                require(len(steps) == len(placements)+1 and all(type(s) is int and s > 0 for s in steps)
                        and all(_same(expected[k], v) for k, v in previous.items() if k != "player_position"),
                        "missing event 2 approach or changed actor")
                item = 2415 if number == 22 else 2414
                view = dict(views[item], quest_two_station=number, quest_two_birth=home)
                expected["player_state"]["inventory"] = [dict(slot=0, template_id=item, view=view)]
                expected["world_flags"] = [f"quest:2:{home}:{phase}"]
                result = _visit(app, facade, pack, binding, at, sites[number], number, action, expected, phase)
            route._disposable_only(app, facade, workspace)
            require(route.encode(state) == incoming and route.encode(birth) == original
                    and all(facade.save_revision(k) == v for k, v in revisions.items()),
                    "event 2 input or save drift before write")
            slot = slots[home, number]
            state = route.readback(facade, slot, result)
            revisions[slot] = facade.save_revision(slot)
            require(state is not result and revisions[slot] is not None and route.encode(birth) == original
                    and all(facade.save_revision(k) == v for k, v in revisions.items()),
                    "event 2 readback or saved state drift")
            _check(state, binding, expected, phase)
            rows.append(dict(birth=home, station=number, stop=point(state.player_position),
                             placements=placements, steps=steps, item=item))
    return dict(rows=rows, requests=2, deliveries=2, save_reloads=len(rows), position_substitutions=0,
                timed_entries=0, wallet_changes=0, injected_items=0)
