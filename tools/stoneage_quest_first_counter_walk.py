"""Isolated combined-launcher regression, with no actor or bag injection.

Use the original entrance, real counter position and ordinary purchase
handler. The Tk scene uses an actual viewport rectangle but no map pixels.
The receipt deliberately contains neither source strings nor player data.
"""
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_map_world_shop as shop
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_shop_entry_smoke import ENTRY, EXIT
from tools.stoneage_quest_courier_approach import outdoor_path, placements, require
from tools.stoneage_quest_first_counter import attach_counter
from tools.stoneage_singleplayer_domain import MapPosition


def index_shop(npc, client):
    """Reproduce a split installation even when the source archive is complete."""
    with TemporaryDirectory(prefix="quest-counter-layout-") as work:
        runtime = Path(work) / "runtime"
        for key in (shop.CREATE, shop.ARG, shop.TEMPLATE):
            src = npc / key.removeprefix("npc/")
            dst = runtime / key
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(shop._read(src, shop.MEMBERS[key], key, root=npc.resolve(strict=True)))
        result = shop.load_first_shop(runtime / "npc", client)
        require(result.source == "INDEX_ONLY" and all(row.name is None for row in result.stock),
                "expected separate item table")
        return result


def leg(facade, start, edges=None, **goal):
    target, path, _, status, _ = planned_walk(facade, start, **goal)
    require(path and status == ("REACHED" if edges else "REACHED_SOURCE_RECT")
            and (not edges or edges.get(path[-1]) == target.player_position)
            and walk(facade, start, path) == target, "unexpected counter route")
    return target


def approach(facade):
    _, out, gate, _, excluded = next(placements())
    start = facade.new_game(1)
    require(start.hometown_ordinal == 1 and start.player_position.floor_id == 1006
            and start.player_state.character.fields["gold"] == 10_000_000
            and not start.player_state.inventory, "unexpected birth profile")
    outside = leg(facade, start, {MapPosition(*out["source"]): MapPosition(*out["target"])},
                  target_floor=1000, exact_source=MapPosition(*out["source"]))
    inside = leg(facade, outside, ENTRY, target_floor=1001)
    at = leg(facade, inside, rect=(15, 13, 15, 13))
    region = facade.read_viewport(at, radius=8).request
    return at, (region.x1, region.y1, region.x2, region.y2), MapPosition(*gate["source"]), excluded


def check_bag(state, expected, amount):
    bag = state.player_state.inventory
    require(state.player_state.character.fields["gold"] == amount
            and [(i.value, v.template_id.value) for i, v in sorted(bag.items())] == list(enumerate(expected))
            and all(not v.view.get("quest_exchange_reference_only") for v in bag.values()),
            "incorrect ordinary purchase")


def readback(facade, key, state):
    require(facade.save_revision(key) is None, "counter save already exists")
    facade.save_game(key, state)
    loaded = facade.continue_game(key)
    require(encode(loaded) == encode(state), "counter disk readback drift")
    return loaded


def return_to_village(facade, bought, gate, excluded):
    loaded = readback(facade, "quest-first-counter", bought)
    outside = leg(facade, loaded, EXIT, target_floor=1000)
    end, path = outdoor_path(facade, outside.player_position, gate, excluded)
    near = walk(facade, outside, path)
    require(path and near.player_position == end and near.player_state == bought.player_state
            and near.world_flags == bought.world_flags, "purchase lost on return")
    restored = readback(facade, "quest-first-counter-exterior", near)
    check_bag(restored, [110, 620], 9_999_000)


def verify_counter(app, facade, pack, workspace, npc, client, itemset):
    store = facade.coordinator.persistence
    require(isinstance(workspace, TemporaryDirectory) and isinstance(store, LocalFilesystemPersistenceStore)
            and store.root == Path(workspace.name).resolve(strict=True)
            and app.facade is facade and app.npc_visuals is pack and app.shop is None
            and len(facade.coordinator.topology.maps) == 1067, "counter needs isolated joint desktop")
    revision = facade.save_revision(SAVE_KEY)
    original = index_shop(npc, client)
    ref = attach_counter(original, pack, itemset)
    require(ref.source == "ITEMSET" and not ref.first_weapon_inputs and original.source == "INDEX_ONLY"
            and all(r.name for r in ref.stock) and len(ref.stock) == 17, "missing counter binding")
    current, rectangle, gate, excluded = approach(facade)
    before = encode(current)
    require(not ref.rows_at(facade, current, rectangle, (-1, 0))
            and len(ref.rows_at(facade, current, rectangle, (1, 0))) == 17,
            "counter facing or occupancy drift")
    app.session = current
    app.ready, app.dirty = True, False
    app.shop, app.pose_key = ref, "e"
    app.frame_receipt = {"local_reference_rectangle": rectangle}
    app.canvas.delete("all")
    app._draw_shop()
    try:
        require(app.canvas.find_withtag("shop_counter") and app.canvas.tag_bind("shop_counter", "<Button-1>"),
                "counter not visible")
        app._open_shop()
        require(app.shop_table is not None and len(app.shop_table.get_children()) == 17
                and str(app.shop_buy_button.cget("state")) == "normal"
                and str(app.shop_sale_quote_button.cget("state")) == "disabled",
                "wrong counter actions")
        bought = []
        for number, balance in ((110, 9_999_800), (620, 9_999_000)):
            app.shop_table.selection_set(str(number))
            app.shop_buy_button.invoke()
            bought.append(number)
            check_bag(app.session, bought, balance)
            require(app.dirty and app.session.player_position == current.player_position
                    and encode(current) == before and facade.save_revision(SAVE_KEY) == revision,
                    "ordinary purchase changed source or save")
        return_to_village(facade, app.session, gate, excluded)
        require(facade.save_revision(SAVE_KEY) == revision, "primary slot changed")
    finally:
        app._hide_shop()
        app.shop = None
    return dict(birth=1, stock=17, purchases=2, spent=1000, save_reloads=2, outside=True,
                sold=False, equipped=False, quest_materials_acquired=False)
