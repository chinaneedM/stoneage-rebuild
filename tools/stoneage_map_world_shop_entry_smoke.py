"""Actual recovered25 first-shop route and read-only original stock projection.

The source files stay owner-local. Report only numeric route and acceptance
witnesses, never names, original text, map planes, or save contents.
"""
from heapq import heappop, heappush
from itertools import count
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import (
    DIRECTION, SHOP, SHOP_DIR, distance, load_first_shop, shop_talk_position,
)
from tools.stoneage_scene14_room_shop import IDS
from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE, SERVER_LS2MAP_TWO_PLANE

STEPS=((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
ENTRY={MapPosition(1000,63,98):MapPosition(1001,10,15),
       MapPosition(1000,63,99):MapPosition(1001,10,15),
       MapPosition(1000,63,100):MapPosition(1001,10,16)}
EXIT={MapPosition(1001,10,15):MapPosition(1000,63,99),
      MapPosition(1001,10,16):MapPosition(1000,63,100)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load_first_shop_stock(npc_dir, client_dat_dir):
    """Retain the strict five-member reader contract for previous callers."""
    shop = load_first_shop(npc_dir, client_dat_dir)
    require(shop.source == "ITEMSET", "original shop table required")
    return shop.stock


def route(facade, start, *, near=None, warps=None, limit=12000):
    """Bounded A* over canonical one-cell commands, no guessed passability.

    Only accepted ordinary steps stay in the frontier. Unrelated Warp edges
    are never followed. The selected path is independently replayed below.
    """
    require((near is None)!=(warps is None),"choose one route target")
    origin=start.player_position
    goals=(near,) if near is not None else tuple(warps)
    require(bool(goals) and all(q.floor_id==origin.floor_id for q in goals),
            "route goal floor")
    topo=facade.coordinator.topology
    if warps is not None:
        for q,target in warps.items():
            edge=topo.active_warp_at(q)
            require(edge is not None and edge.destination==target and edge.time_token is None,
                    "shop Warp source contract drift")
    def h(p):
        d=min(distance(p,q) for q in goals)
        return max(0,d-2) if near is not None else d
    serial=count()
    heap=[(h(origin),h(origin),next(serial),0,start,())]
    best={origin:0}
    expanded=0
    while heap and expanded<limit:
        _,_,_,cost,session,path=heappop(heap)
        p=session.player_position
        if cost!=best.get(p):
            continue
        expanded+=1
        if near is not None and shop_talk_position(p,near) is not None:
            return session,path,expanded
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if not topo.is_valid_position(q):
                continue
            goal_warp=warps is not None and q in warps
            if not goal_warp and best.get(q,limit+1)<=cost+1:
                continue
            walk=facade.move_one_cell(session,destination=q)
            res=walk.resolution
            if not res.moved:
                require(walk.session.player_position==p,"blocked shop route position drift")
                continue
            if res.warp_triggered:
                if goal_warp:
                    require(res.entered_position==q and walk.session.player_position==warps[q]
                            and res.encounter_suppressed,"shop canonical Warp mismatch")
                    return walk.session,path+(q,),expanded
                continue
            require(walk.session.player_position==q,"shop ordinary route position drift")
            if best.get(q,limit+1)<=cost+1:
                continue
            best[q]=cost+1
            heappush(heap,(cost+1+h(q),h(q),next(serial),cost+1,walk.session,path+(q,)))
    closest=min(distance(q,near) for q in best) if near is not None else None
    raise ValueError("shop route not found within bounded search: "+str(expanded)+
                     "; closest="+str(closest))


def replay(facade,start,path,expected,*,warps=None):
    """Replay only the chosen route, not the speculative search branches."""
    session=start
    for i,q in enumerate(path):
        walk=facade.move_one_cell(session,destination=q)
        res=walk.resolution
        require(res.moved,"chosen shop path blocked on replay")
        last=i==len(path)-1
        if warps is not None and last:
            require(q in warps and res.warp_triggered and res.entered_position==q
                    and walk.session.player_position==warps[q],"shop replay Warp mismatch")
        else:
            require(not res.warp_triggered and walk.session.player_position==q,
                    "unexpected Warp on chosen shop route")
        session=walk.session
    require(session==expected and session.player_state==start.player_state,
            "shop route replay or player state mismatch")
    return session


def verify_counter_click(facade, session, shop, viewport):
    """Exercise the real desktop binding. CI has no private viewport pixels."""
    import tkinter as tk
    from PIL import Image
    from tools.stoneage_map_world_desktop import DIRECTIONS, MapWorldDesktop

    class NeutralSurface:
        def frame(self, region, position, *, size):
            return Image.new("RGB", size), {"synthetic_background": True}

    root = tk.Tk()
    try:
        root.withdraw()
        app = MapWorldDesktop(root, facade, viewport or NeutralSurface(), shop=shop)
        app._display(session, app._prepare_frame(session), "商店检查")
        root.deiconify()
        root.update()
        box = app.canvas.bbox("shop_label")
        require(box is not None, "missing live counter label")
        x, y = (box[0]+box[2])//2, (box[1]+box[3])//2
        require(0 <= x < app.size[0] and 0 <= y < app.size[1], "counter outside canvas")
        app.canvas.event_generate("<Motion>", x=x, y=y)
        root.update()
        app.canvas.event_generate("<Button-1>", x=x, y=y)
        root.update()
        require(app.ready and app.shop_table is not None and app.shop_table.winfo_ismapped(),
                "actual Tk counter click failed")
        require(app.session is session and not app.dirty, "shop click changed session")
        if shop_talk_position(session.player_position) != "ADJACENT":
            require(DIRECTIONS[app.pose_key] == (1, 0), "shop player facing")
        table = app.shop_table
        values = [tuple(str(table.set(key, c)) for c in ("id", "name", "price"))
                  for key in table.get_children()]
        # Independently compare at the exact 1.0 normal rate and no special item.
        require(values == [(str(r.item_id), r.name or "名称未载入", str(r.raw_cost))
                           for r in shop.stock], "counter rows, names or prices changed")
        require(bool(app.canvas.find_withtag("shop_source_art")) == (shop.image is not None),
                "counter image admission mismatch")
        # Actual source balance and stock; no injected money or capacity.
        gold=session.player_state.character.fields.get("gold")
        row=next((r for r in shop.stock if type(gold) is int and r.raw_cost<=gold),None)
        purchased=False
        sold=cap_rejected=fixture_sold=weapon_reference=False
        if shop.source!="INDEX_ONLY" and row is not None:
            from tools.stoneage_singleplayer_domain import InventorySlot
            require(not session.player_state.inventory,"fresh shop purchase fixture is not empty")
            table.selection_set(str(row.item_id))
            app.shop_buy_button.invoke()
            require(app.dirty and app.session.player_state.character.fields["gold"]==gold-row.raw_cost
                    and app.session.player_state.inventory[InventorySlot(0)].template_id.value==row.item_id
                    and app.session.player_position==session.player_position,
                    "actual source single purchase mismatch")
            facade.save_game("shop-purchase-smoke",app.session)
            require(facade.continue_game("shop-purchase-smoke")==app.session,
                    "actual source purchase save reopen mismatch")
            require(not session.player_state.inventory and session.player_state.character.fields["gold"]==gold,
                    "source purchase mutated input")
            purchased=True
            # The actual row, real Tk input and R2 save; explicitly provisional
            # movement with unchanged character attributes, not native equip.
            from unittest.mock import patch
            from tools.stoneage_map_world_shop import WEAPON_REFERENCE_FLAG
            from tools.stoneage_singleplayer_domain import EquipmentSlot
            owned=app.session
            if row.item_id==0:
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesnocancel",return_value=True), \
                     patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1):
                    app.inventory_button.invoke()
                require(WEAPON_REFERENCE_FLAG in app.session.world_flags and
                        app.session.player_state.equipment[EquipmentSlot(2)].template_id.value==0 and
                        not app.session.player_state.inventory and
                        app.session.player_state.character==owned.player_state.character,
                        "actual weapon reference equip mismatch")
                facade.save_game("shop-weapon-reference-smoke",app.session)
                require(facade.continue_game("shop-weapon-reference-smoke")==app.session,
                        "actual weapon reference save reopen")
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesnocancel",return_value=False), \
                     patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1):
                    app.inventory_button.invoke()
                require(app.session==owned,"actual weapon reference unload mismatch")
                require(facade.continue_game("shop-purchase-smoke")==owned,
                        "weapon reference changed purchase save")
                weapon_reference=True
                # Inventory closes the counter. Reopen it through the same
                # map action before exercising sale.
                app._open_shop()
                table=app.shop_table
                require(table is not None,"counter reopen after weapon reference")
            # Exercise the same live sell callback; no synthetic gold or trans count.
            from unittest.mock import patch
            quotes=shop.sale_quotes_at(facade,app.session,
                app.frame_receipt["local_reference_rectangle"],DIRECTIONS[app.pose_key])
            if quotes:
                from tools.stoneage_map_world_shop import wallet_cap
                slot,_,_,proceeds=quotes[0]
                owned=app.session
                # Diagnose the model and the Tk path separately; do not print
                # the original balance, item names, or character save fields.
                cap=wallet_cap(owned)
                require(cap is not None,"actual source sale: wallet count unavailable")
                balance=owned.player_state.character.fields.get("gold")
                require(type(balance) is int and balance>=0,
                        "actual source sale: invalid balance")
                rect=app.frame_receipt["local_reference_rectangle"]
                facing=DIRECTIONS[app.pose_key]
                def click_sale():
                    require("disabled" not in app.shop_sale_quote_button.state(),
                            "sale: Tk button disabled")
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",
                               return_value=slot+1) as prompt:
                        app.shop_sale_quote_button.invoke()
                    require(prompt.call_count==1,"sale: Tk prompt not invoked")
                expected,reason=shop.sell_at(facade,owned,rect,facing,slot)
                click_sale()
                if balance+proceeds>=cap:
                    require(reason=="gold_cap" and expected is owned and app.session is owned,
                            "actual source sale: cap rejection must preserve session")
                    require("达到石币上限" in app.status.get(),
                            "actual source sale: cap rejection not displayed")
                    require(facade.continue_game("shop-purchase-smoke")==owned,
                            "actual source sale: rejected sale changed saved purchase")
                    cap_rejected=True
                    # Exercise the same source row and Tk callback on a separately
                    # labeled artificial wallet. Never replace the source save.
                    from dataclasses import replace
                    from tools.stoneage_singleplayer_domain import PlayerState
                    fixture=replace(owned,player_state=replace(owned.player_state,
                        character=PlayerState({**owned.player_state.character.fields,
                                               "gold":cap-proceeds-1})))
                    require(cap-proceeds-1>=0,"synthetic sale balance invalid")
                    app.session=fixture
                    expected,reason=shop.sell_at(facade,fixture,rect,facing,slot)
                    click_sale()
                    require(reason=="sold" and app.session==expected and not app.session.player_state.inventory
                            and app.session.player_state.character.fields["gold"]==cap-1,
                            "synthetic wallet/source-row sale mismatch")
                    facade.save_game("shop-sale-synthetic-wallet-smoke",app.session)
                    require(facade.continue_game("shop-sale-synthetic-wallet-smoke")==app.session,
                            "synthetic wallet sale save reopen")
                    require(facade.continue_game("shop-purchase-smoke")==owned,
                            "synthetic sale altered actual purchase save")
                    fixture_sold=True
                else:
                    require(reason=="sold" and app.session==expected and app.session is not owned
                            and not app.session.player_state.inventory
                            and app.session.player_state.character.fields["gold"]==balance+proceeds,
                            "actual source sale: Tk callback differs from direct model")
                    facade.save_game("shop-sale-smoke",app.session)
                    require(facade.continue_game("shop-sale-smoke")==app.session,"actual sale save reopen")
                    sold=True
                require(len(owned.player_state.inventory)==1 and
                        owned.player_state.character.fields["gold"]==balance,
                        "actual source sale: input mutated")
            require(not quotes or sold or (cap_rejected and fixture_sold),
                    "sale acceptance witness missing")
        app._close_classic_menu()
        require(app.shop_table is None and not table.winfo_exists(), "counter close failed")
        return purchased,sold,cap_rejected,fixture_sold,weapon_reference
    finally:
        root.destroy()


def verify_shop_entry(facade, reopened, arrival, npc_dir, client_dat_dir,
                      maps, server_visual, *, viewport=None, private_pack=None,
                      allow_index=False, check_tk=False):
    require(arrival.player_position.floor_id==1000,"shop route wrong origin")
    shop = load_first_shop(npc_dir, client_dat_dir, private_pack=private_pack)
    require(allow_index or shop.source != "INDEX_ONLY", "original shop table required")
    stock = shop.stock
    from tools.stoneage_map_world_shop import first_weapon_input_receipt
    weapon_receipt=first_weapon_input_receipt(shop)
    require(shop.source=="INDEX_ONLY" or weapon_receipt["first_weapon_input_row_verified"],
            "first weapon input provenance missing")
    require(tuple(row.item_id for row in stock)==tuple(IDS),"read-only stock identity")
    def inspect(session):
        region=facade.read_viewport(session)
        p=region.payload
        pos=session.player_position
        definition=facade.coordinator.topology.maps[pos.floor_id]
        require(p.floor_id==pos.floor_id and definition.provenance is not None
                and p.payload_sha256==definition.provenance.payload_sha256,
                "shop route canonical map provenance")
        if p.source_kind==SERVER_LS2MAP_TWO_PLANE:
            require(server_visual.verify_region(p),"shop server rectangle source")
        else:
            row=maps.get(str(p.floor_id))
            require(p.source_kind==CLIENT_DAT_THREE_PLANE and row is not None
                    and row["source_sha256"]==p.payload_sha256
                    and row["geometry"]==[p.map_width,p.map_height],
                    "shop runtime DAT lacks exact MAP09 crosswalk")
        if viewport is not None:
            image,receipt=viewport.frame(region,pos)
            require(image.size==(960,640) and
                    (receipt.get("exact_runtime_DAT_planes_verified") or
                     receipt.get("exact_runtime_LS2MAP_planes_verified")),
                    "shop private viewport not admitted")
        return p.source_kind
    entered,a,n1=route(facade,arrival,warps=ENTRY)
    entered=replay(facade,arrival,a,entered,warps=ENTRY)
    entered_kind=inspect(entered)
    near,b,n2=route(facade,entered,near=SHOP)
    near=replay(facade,entered,b,near)
    interaction=shop_talk_position(near.player_position)
    require(interaction is not None,"shop approach position contract")
    inspect(near)
    key="shop-entry-smoke"
    facade.save_game(key,near)
    revision=facade.save_revision(key)
    def inspect_counter(active, session):
        region = active.read_viewport(session).request
        rect = region.x1, region.y1, region.x2, region.y2
        if interaction == "TWO_CELL_FACE_TO_FACE_POSITION":
            require(not shop.rows_at(active, session, rect, (-1, 0)), "wrong facing admitted")
        rows = shop.rows_at(active, session, rect, (1, 0))
        require(rows == tuple((r.item_id, r.name, r.raw_cost) for r in stock),
                "shop occupancy, names or reference prices")
        return rows
    before = inspect_counter(facade, near)
    purchased = sold = cap_rejected = fixture_sold = weapon_reference = False
    if check_tk:
        purchased,sold,cap_rejected,fixture_sold,weapon_reference = verify_counter_click(facade, near, shop, viewport)
    restored=reopened.continue_game(key)
    require(restored==near and reopened.save_revision(key)==revision,
            "shop room disk reopen mismatch")
    require(inspect_counter(reopened, restored) == before, "shop view changed after restart")
    returned,c,n3=route(facade,near,warps=EXIT)
    returned=replay(facade,near,c,returned,warps=EXIT)
    returned_kind=inspect(returned)
    require(returned.player_position.floor_id==1000 and
            facade.save_revision(key)==revision,"shop return changed saved state")
    def cell(p):return [p.floor_id,p.x,p.y]
    return dict(entry_path=[cell(q) for q in a],approach_path=[cell(q) for q in b],
                return_path=[cell(q) for q in c],expanded=[n1,n2,n3],
                shop_approach=cell(near.player_position),returned=cell(returned.player_position),
                approach_distance=distance(near.player_position,SHOP),
                approach_position_rule=interaction,shop_npc_direction=SHOP_DIR,
                required_player_direction=2 if interaction=="TWO_CELL_FACE_TO_FACE_POSITION" else None,
                player_facing_applied=check_tk and interaction=="TWO_CELL_FACE_TO_FACE_POSITION",
                original_talk_executed=False,
                room_payload_kind=entered_kind,return_payload_kind=returned_kind,
                stock_ids=[row.item_id for row in stock],stock_count=len(stock),
                actual_original_stock_read=shop.source!="INDEX_ONLY",independent_disk_reopen=True,
                stock_source=shop.source, names_verified=sum(bool(r.name) for r in stock),
                numeric_index_verified=len(before), live_counter_reload=True,
                private_counter_image_verified=shop.image is not None,
                synthetic_background=check_tk and viewport is None,
                private_viewports_verified=viewport is not None,
                shop_window_verified=check_tk,transaction_verified=purchased,sale_verified=sold,
                actual_wallet_cap_rejection_verified=cap_rejected,
                synthetic_wallet_source_row_sale_verified=fixture_sold,
                weapon_reference_position_save_verified=weapon_reference,
                weapon_native_equip_verified=False,**weapon_receipt)
