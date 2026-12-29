"""Actual source-bound Tk task dialog and canonical filesystem save roundtrip.

No original dialogue/callback execution, full map traversal, legitimate
quest-item acquisition, combat, user saves or public raw assets. Fixture
actor positions and carried items/pets are explicit, source-qualified inputs.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tools.stoneage_character_npc_unified_reference import load_functions
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_character_npc_live_visual import bind as bind_live
from tools.stoneage_character_npc_fixed_live import attach
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_map_world_start import facade_from_stack,apply_expansion_admissions
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_desktop import MapWorldDesktop,SAVE_KEY,session_details,session_summary
from tools.stoneage_quest_courier_reference import bind,INDEX,tag
from tools.stoneage_quest_courier_runtime import bind_runtime,quote
from tools.stoneage_preserved_item_shop_r44 import parse_items,EXPECTED
from tools.stoneage_character_npc_enemy_reference import tables,catalogue
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,InventorySlot,InventoryItem,ItemTemplateId,PetSlot,PetActor,PetTemplateId,EnemyVariantId

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"

def require(ok,why):
    if not ok:raise ValueError(why)

def journal_check(pack,session,row,stage,status):
    from tools.stoneage_quest_courier_journal import entries
    before=session.world_flags
    rows=entries(pack,session)
    location=(row["floor"],row["x"],row["y"])
    matches=[v for v in rows if v.recipient==location and v.stage==stage["talkevent"]]
    require(len(rows)==12 and len(matches)==1 and session.world_flags==before,"journal record binding")
    entry=matches[0]
    require(entry.status==status and entry.reward==stage["AddGold_literal"]
            and entry.accepted==(status in ("待交付","已完成"))
            and entry.completed==(status=="已完成"),"journal progress differs from persisted state")

def source_catalogue(itemset,setup,data):
    raw=Path(itemset).read_bytes()
    require((len(raw),sha256(raw).hexdigest())==EXPECTED["data/itemset.txt"],"original item table")
    items,_=parse_items(raw)
    active,pairs=tables(data,setup,catalogue())
    require(tuple(active)==("./data/enemy.txt","./data/enemybase.txt"),"original active pet table")
    _,_,variants,bases=pairs[0]
    pets={}
    for pid in (13,292):
        require(len(bases.get(pid,()))==1,"original pet template missing or ambiguous")
        base,_=bases[pid][0]
        require(base["PETFLG"]==1,"source template not a pet")
        matches=[i for i,rs in variants.items() if len(rs)==1 and rs[0]["TEMPNO"]==pid]
        require(matches,"original pet variant missing")
        pets[pid]=min(matches)
    return items,pets

def run_joint(stack,pack,a):
    import tkinter as tk
    items,pets=source_catalogue(a.itemset,a.setup,a.data)
    workspace=TemporaryDirectory(prefix="stoneage-quest-joint-")
    with workspace as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind_live(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        bound=bind(pack,a.npc,ROOT/INDEX);require(bound["reference_count"]==4 and bound["held_overlap_count"]==4,"courier source bind")
        require(bind_runtime(pack,ROOT/INDEX)==4,"runtime bind")
        from tools.stoneage_quest_courier_grant import bind as bind_grants
        grant_receipt=bind_grants(pack,a.npc,a.itemset,ROOT)
        require(grant_receipt==dict(bound=4,qualified=4,held=4),"grant source qualification")
        root=tk.Tk();root.withdraw()
        app=MapWorldDesktop(root,facade,None,npc_visuals=pack,allow_legacy=False)
        app.ready=True
        totals=dict(npc_tags=0,accepted=0,completed=0,save_roundtrips=0,cancelled=0,repeat_denied=0,missing_denied=0,stale_denied=0,held_overlap=4)
        try:
            for ordinal,(key,row) in enumerate(sorted(pack.quest_references.items()),1):
                base=facade.new_game(ordinal)
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"valid courier neighbor fixture")
                app.canvas.delete("all")
                app.npc_visible_keys=set(pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size))
                require(app.npc_visible_keys=={key} and app.canvas.find_withtag(tag(key)) and app.canvas.tag_bind(tag(key),"<Button-1>"),"actual live courier tag")
                totals["npc_tags"]+=1
                for stage in row["stages"]:
                    f={**base.player_state.character.fields,"level":stage["source_level_literal_range"][0],"gold":100,"transmigrations":0,"exp":0}
                    state=replace(base.player_state,character=PlayerState(f),inventory={},pets={},default_pet_slot=None,equipment={})
                    if "source_required_ITEM" in stage:
                        iid=stage["source_required_ITEM"];require(iid in items,"original item missing")
                        digest=sha256(items[iid][2]).hexdigest()
                        if stage["talkevent"]==4:
                            issuer,=[v for v in pack.quest_grants.values() if v["item"]==iid]
                            view=dict(issuer["item_view"])
                            require(view["source_row_sha256"]==digest,"different source grant view")
                        else:
                            require(stage["talkevent"]==5,"different courier item stage")
                            view=dict(source_row_sha256=digest)
                        slot=InventorySlot(2);state.inventory[slot]=InventoryItem(slot,ItemTemplateId(iid),view)
                    else:
                        pid=int(stage["source_required_PET_literal"].split("-")[1]);slot=PetSlot(4)
                        state.pets[slot]=PetActor(slot,EnemyVariantId(pets[pid]),PetTemplateId(pid),None,{"level":1},())
                        state.default_pet_slot=slot
                    initial=replace(base,player_position=q,player_state=state,world_flags=frozenset())
                    app.session=initial;app.dirty=False;app.revision=facade.save_revision(SAVE_KEY)
                    app.details.set(session_details(initial))
                    require(quote(pack,key,initial,{key}).status=="available","available fixture")
                    def click(yes=True):
                        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes),patch("tools.stoneage_map_world_desktop.messagebox.showinfo"):
                            app._open_quest_courier_reference(key)
                    click(False);require(app.session is initial and not app.dirty,"cancelled receive");totals["cancelled"]+=1
                    click();accepted=app.session
                    require(accepted is not initial and app.dirty and quote(pack,key,accepted,{key}).status=="ready","actual receive")
                    totals["accepted"]+=1
                    app.save();require(not app.dirty,"accepted save failed")
                    restored=facade.continue_game(SAVE_KEY);require(restored==accepted,"accepted file roundtrip")
                    app.session=restored;totals["save_roundtrips"]+=1
                    journal_check(pack,restored,row,stage,"待交付")
                    empty=replace(restored,player_state=replace(restored.player_state,inventory={},pets={},default_pet_slot=None))
                    app.session=empty;app.dirty=False
                    click();require(app.session is empty and not app.dirty,"missing condition refusal");totals["missing_denied"]+=1
                    app.session=restored;app.npc_visible_keys=set()
                    click();require(app.session is restored and not app.dirty,"invisible refusal");totals["stale_denied"]+=1
                    app.npc_visible_keys={key}
                    if "source_required_ITEM" in stage:
                        # The same template number with extra state must not
                        # erase a stack or fall through to a later valid copy.
                        held=restored.player_state.inventory[slot]
                        later=InventorySlot(3)
                        inventory={slot:replace(held,view=dict(held.view,quantity=5)),
                                   later:replace(held,slot=later)}
                        invalid=replace(restored,player_state=replace(restored.player_state,inventory=inventory))
                        app.session=invalid
                        require(quote(pack,key,invalid,{key}).status=="invalid_item","invalid slot was eligible")
                        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True) as ask, \
                                patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as info:
                            app._open_quest_courier_reference(key)
                        require(not ask.called and info.call_count==1 and app.session is invalid and not app.dirty
                                and invalid.player_state.inventory[slot].view["quantity"]==5
                                and facade.save_revision(SAVE_KEY)==app.revision,"invalid slot changed progress")
                        app.session=restored
                    click(False);require(app.session is restored and not app.dirty,"cancelled submit");totals["cancelled"]+=1
                    click();done=app.session
                    require(app.summary.get()==session_summary(done) and app.details.get()==session_details(done),"stale courier status")
                    require(done is not restored and app.dirty and done.player_state.character.fields["gold"]==100+stage["AddGold_literal"]
                        and done.player_state.character.fields["exp"]==0 and done.player_state.pets==restored.player_state.pets
                        and len(done.player_state.inventory)==len(restored.player_state.inventory)-(1 if "source_required_ITEM" in stage else 0),"actual local reward commit")
                    totals["completed"]+=1
                    app.save();require(not app.dirty,"completed save failed")
                    final=facade.continue_game(SAVE_KEY);require(final==done,"completed file roundtrip")
                    journal_check(pack,final,row,stage,"已完成")
                    app.session=final;totals["save_roundtrips"]+=1
                    click();require(app.session is final and not app.dirty and quote(pack,key,final,{key}).status=="completed","repeat refusal after reload")
                    totals["repeat_denied"]+=1
            from tools.stoneage_quest_courier_approach import verify as verify_exterior,verify_door_steps
            from tools.stoneage_quest_courier_cross_walk import cross
            from tools.stoneage_quest_courier_room_walk import verify_rooms
            from tools.stoneage_quest_courier_parcel_walk import verify_parcels
            exterior=verify_exterior(facade,workspace,a.npc)
            door_steps=verify_door_steps(facade,workspace,pack)
            crossings=cross(facade,workspace,exterior)
            rooms=verify_rooms(facade,workspace)
            def issue(key,site,reached):
                from tools.stoneage_character_npc_warp_reference import warp_tag
                app.session=reached
                app.ready=True
                app.dirty=False
                app.revision=facade.save_revision(SAVE_KEY)
                app.canvas.delete("all")
                app.npc_visible_keys=set(pack.draw(app.canvas,site,(site.x,site.y,site.x,site.y),app.size))
                require(key in app.npc_visible_keys and app.canvas.find_withtag(warp_tag(key)),
                        "issuer not on live canvas")
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True) as ask, \
                        patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as info:
                    app._open_original_warp(key)
                require(ask.call_count==1 and not info.called and app.dirty
                        and facade.save_revision(SAVE_KEY)==app.revision, "unexpected grant dialog")
                return app.session
            carried=verify_parcels(facade,workspace,pack,issue)
            grants=verify_grant_delivery(app,facade,pack)
            fixture=verify_grant_delivery_fixture(app,facade,pack)
        finally:
            root.destroy()
        require(totals==dict(npc_tags=4,accepted=12,completed=12,save_roundtrips=24,cancelled=24,repeat_denied=12,missing_denied=12,stale_denied=12,held_overlap=4),"joint acceptance extent")
        return dict(schema="stoneage.quest.courier.joint-runtime.r2",**totals,actual_tk=True,actual_file_saves=True,
                    source_bound_items_and_pet_templates=True,fixture_positions_and_inventory=True,legitimate_acquisition_verified=False,
                    courier_exterior_walk=exterior,courier_outdoor_crossings=crossings,
                    courier_door_steps=door_steps,
                    courier_room_walks=rooms,courier_carried_walks=carried,
                    first_stage_grant_delivery=grants,source_bound_grant_delivery_fixture=fixture,
                    native_callback=False,experience_awarded=False,combat_enabled=False,user_save_modified=False,raw_assets_published=False)

def verify_grant_delivery(app,facade,pack):
    from tools.stoneage_quest_courier_grant import quote as grant_quote
    from tools.stoneage_character_npc_warp_reference import warp_tag
    from tools.stoneage_map_world_priority_ingress_walk import floor_route,planned_walk
    topology=facade.coordinator.topology
    reports=[]
    def visible(key,row):
        p=MapPosition(row["floor"],row["x"],row["y"])
        app.canvas.delete("all")
        app.npc_visible_keys=set(pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size))
        require(key in app.npc_visible_keys,"exact grant/delivery visible")
    def click(key,grant=False,yes=True):
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes),patch("tools.stoneage_map_world_desktop.messagebox.showinfo"):
            (app._open_original_warp if grant else app._open_quest_courier_reference)(key)
    def adjacent(session,row):
        p=MapPosition(row["floor"],row["x"],row["y"])
        # Try actual canonical movement into an adjacent cell, never onto NPC.
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)):
            x,y=p.x+dx,p.y+dy
            if min(x,y)<0 or not topology.is_valid_position(MapPosition(p.floor_id,x,y)):continue
            result,commands,_,status,_=planned_walk(facade,session,rect=(x,y,x,y),limit=2048)
            if result is not None:return result,len(commands)
        return None,0
    def travel(session,row):
        route=floor_route(topology,session.player_position.floor_id,row["floor"])
        if route is None:return None,0,"NO_ACTIVE_FLOOR_ROUTE"
        if len(route)>12:return None,0,"HELD_LONG_ROUTE"
        count=0
        for floor in route:
            result,commands,_,status,_=planned_walk(facade,session,target_floor=floor,limit=4096)
            if result is None:return None,count,status
            session=result;count+=len(commands)
        result,n=adjacent(session,row)
        return result,count+n,"REACHED" if result is not None else "HELD_ADJACENCY"
    for ordinal,(key,row) in enumerate(sorted(pack.quest_grants.items(),key=lambda p:p[1]["floor"]),1):
        base=facade.new_game(ordinal)
        recipient_key,recipient=next((k,v) for k,v in pack.quest_references.items() if v["stages"][0]["source_required_ITEM"]==row["item"])
        # First attempt from an actual new character; if topology stops us,
        # preserve failure and use explicit adjacent fixture ONLY to test
        # grant + delivery, not as a movement witness.
        reached,steps,reason=travel(base,row)
        if reached is None:
            p=MapPosition(row["floor"],row["x"],row["y"])
            reached=replace(base,player_position=MapPosition(p.floor_id,p.x+1,p.y))
        app.session=reached;app.dirty=False;app.revision=facade.save_revision(SAVE_KEY)
        visible(key,row);require(app.canvas.find_withtag(warp_tag(key)),"actual grant warp tag")
        require(grant_quote(pack,key,reached,app.npc_visible_keys).status=="available","new character grant available")
        click(key,True,False);require(app.session is reached and not app.dirty,"grant cancel")
        click(key,True);issued=app.session
        expected_destination=f"地图 {recipient['floor']}（{recipient['x']}, {recipient['y']}）"
        require(expected_destination in app.status.get(),"missing actual recipient location")

        require(issued is not reached and app.dirty and len(issued.player_state.inventory)==len(reached.player_state.inventory)+1 and issued.player_state.character==reached.player_state.character,"actual grant transaction")
        require(grant_quote(pack,key,issued,app.npc_visible_keys).status=="already_holds_item","repeat issue refusal")
        app.save();require(not app.dirty and facade.continue_game(SAVE_KEY)==issued,"grant file roundtrip")
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as info:
            app._open_original_warp(key)
            require(info.call_count==1 and expected_destination in info.call_args.args[1]
                    and app.session is issued and not app.dirty,"missing saved parcel location")
        arrived,moves,delivery_reason=travel(issued,recipient)
        if arrived is None:
            arrived=replace(issued,player_position=MapPosition(recipient["floor"],recipient["x"]+1,recipient["y"]))
        app.session=arrived;app.dirty=False
        visible(recipient_key,recipient)
        before=quote(pack,recipient_key,arrived,app.npc_visible_keys)
        fields=arrived.player_state.character.fields
        diagnostic=dict(item=row["item"],recipient=recipient["floor"],birth_route=reason,delivery_route=delivery_reason,
                        initial_level=base.player_state.character.fields.get("level"),current_level=fields.get("level"),
                        current_trans=fields.get("transmigrations"),gold_within_cap=type(fields.get("gold")) is int and 0<=fields["gold"]<=1000000,
                        gold_reward_fits=type(fields.get("gold")) is int and fields["gold"]+recipient["stages"][0]["AddGold_literal"]<=1000000,
                        item_present=any(v.template_id.value==row["item"] for v in arrived.player_state.inventory.values()),
                        visible=recipient_key in app.npc_visible_keys,live=pack.source_present(recipient_key),
                        position=[arrived.player_position.floor_id,arrived.player_position.x,arrived.player_position.y],
                        pre_status=None if before is None else before.status)
        # A genuine source wallet-cap boundary must not be "fixed" by
        # silently changing the new character. Record it and leave the
        # granted item/accepted flag intact; the prior 12 stage fixture
        # acceptance still covers settlement with a valid wallet.
        if before is None and not diagnostic["gold_within_cap"]:
            journal_check(pack,arrived,recipient,recipient["stages"][0],"石币超限")
            old_revision=facade.save_revision(SAVE_KEY)
            with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as info, \
                    patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as ask:
                app._open_quest_courier_reference(recipient_key)
            require(info.call_count==1 and not ask.called and "石币" in info.call_args.args[1]
                    and "级" not in info.call_args.args[1] and app.session is arrived and not app.dirty
                    and facade.save_revision(SAVE_KEY)==old_revision,"wallet refusal notice or state drift")
            reports.append(dict(**diagnostic,grant_completed=True,delivery_completed=False,actual_full_walk=False,
                                birth_steps=steps,delivery_steps=moves,settlement_boundary="SOURCE_WALLET_OUTSIDE_LOCAL_CAP",save_roundtrips=1))
            continue
        require(before is not None and before.status=="available","grant precondition: "+json.dumps(diagnostic,sort_keys=True))
        click(recipient_key);accepted=app.session
        after=quote(pack,recipient_key,accepted,app.npc_visible_keys)
        diagnostic.update(post_status=None if after is None else after.status,accepted_changed=accepted is not arrived)
        if after is not None and after.status=="wallet_cap" and accepted is not arrived:
            app.save();require(not app.dirty and facade.continue_game(SAVE_KEY)==accepted,"wallet-cap accepted save")
            reports.append(dict(**diagnostic,grant_completed=True,delivery_completed=False,actual_full_walk=False,
                                birth_steps=steps,delivery_steps=moves,settlement_boundary="WALLET_CAP_REFUSAL",save_roundtrips=2))
            continue
        require(accepted is not arrived and after is not None and after.status=="ready","grant item accepted: "+json.dumps(diagnostic,sort_keys=True))
        click(recipient_key);done=app.session
        require(done is not accepted and len(done.player_state.inventory)==len(base.player_state.inventory) and
                done.player_state.character.fields["gold"]==base.player_state.character.fields["gold"]+recipient["stages"][0]["AddGold_literal"],"actual first stage delivery")
        app.save();require(not app.dirty and facade.continue_game(SAVE_KEY)==done,"delivery file roundtrip")
        reports.append(dict(item=row["item"],source_floor=row["floor"],recipient_floor=recipient["floor"],birth_route=reason,birth_steps=steps,
                            delivery_route=delivery_reason,delivery_steps=moves,grant_completed=True,delivery_completed=True,
                            actual_full_walk=reason==delivery_reason=="REACHED",save_roundtrips=2))
    return reports

def verify_grant_delivery_fixture(app,facade,pack):
    """Separate nonhistorical wallet/position fixtures, no preloaded task items.

    Actual source NPC grant creates the carried item. Actual canonical save
    and reload retain it. Recipient consumes that same item. The fresh-start
    10M source wallet and unresolved timed map routes remain unchanged/held.
    """
    from tools.stoneage_quest_courier_grant import quote as grant_quote,IDS
    from tools.stoneage_character_npc_warp_reference import warp_tag
    result=[]
    def focus(key,row,session):
        p=MapPosition(row["floor"],row["x"],row["y"])
        app.session=replace(session,player_position=MapPosition(p.floor_id,p.x+1,p.y))
        app.canvas.delete("all")
        app.npc_visible_keys=set(pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size))
        require(key in app.npc_visible_keys,"fixture exact live NPC visibility")
        app.dirty=False;app.revision=facade.save_revision(SAVE_KEY)
    def click(key,grant=False,yes=True):
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes),patch("tools.stoneage_map_world_desktop.messagebox.showinfo"):
            (app._open_original_warp if grant else app._open_quest_courier_reference)(key)
    def check_issue_dialog(key,row,session,expected,fragment):
        # Use the desktop handler with a real source tag. Reject even a
        # transient confirmation prompt for an already delivered parcel.
        focus(key,row,session)
        previous=app.session
        require(app.canvas.find_withtag(warp_tag(key)) and
                grant_quote(pack,key,previous,app.npc_visible_keys).status==expected,"issuer eligibility")
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False) as ask, \
                patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as info:
            app._open_original_warp(key)
        shown,hidden=(ask,info) if expected=="available" else (info,ask)
        shown.assert_called_once()
        hidden.assert_not_called()
        require(fragment in shown.call_args.args[1] and app.session is previous and not app.dirty,
                "issuer dialog or state changed")
    for ordinal,(key,row) in enumerate(sorted(pack.quest_grants.items(),key=lambda p:p[1]["floor"]),1):
        birth=facade.new_game(ordinal)
        # Explicit synthetic wallet, no modifications to the actual fresh-start
        # snapshot or item inventory; never count this as a birth route.
        state=replace(birth.player_state,character=PlayerState({**birth.player_state.character.fields,"gold":100}))
        fixture=replace(birth,player_state=state)
        require(not any(v.template_id.value in IDS for v in fixture.player_state.inventory.values()),"fixture starts without courier items")
        check_issue_dialog(key,row,birth,"available","石币余额已超过委托上限")
        full=replace(state,character=PlayerState({**state.character.fields,"gold":1000000}))
        check_issue_dialog(key,row,replace(fixture,player_state=full),"available","腾出 1000 石币")
        focus(key,row,fixture);before=app.session
        require(app.canvas.find_withtag(warp_tag(key)) and grant_quote(pack,key,before,app.npc_visible_keys).status=="available","fixture source grant")
        recipient_key,recipient=next((k,v) for k,v in pack.quest_references.items() if v["stages"][0]["source_required_ITEM"]==row["item"])
        click(key,True);issued=app.session
        expected_destination=f"地图 {recipient['floor']}（{recipient['x']}, {recipient['y']}）"
        require(expected_destination in app.status.get(),"missing actual recipient location")

        require(issued is not before and app.dirty,"fixture grant completed")
        item_slots=[k for k,v in issued.player_state.inventory.items() if v.template_id.value==row["item"]]
        require(len(item_slots)==1,"actual issued item identity")
        app.save();require(not app.dirty,"fixture grant save")
        reloaded=facade.continue_game(SAVE_KEY);require(reloaded==issued,"fixture grant reload")
        focus(recipient_key,recipient,reloaded);arrived=app.session
        require(quote(pack,recipient_key,arrived,app.npc_visible_keys).status=="available","fixture delivery available")
        click(recipient_key);accepted=app.session
        require(accepted is not arrived and quote(pack,recipient_key,accepted,app.npc_visible_keys).status=="ready","fixture accept with actual grant")
        click(recipient_key);done=app.session
        reward=recipient["stages"][0]["AddGold_literal"]
        require(done is not accepted and done.player_state.inventory==before.player_state.inventory and
                done.player_state.character.fields["gold"]==100+reward and
                done.player_state.character.fields["exp"]==before.player_state.character.fields["exp"],"fixture exact item debit and reward")
        app.save();require(not app.dirty,"fixture delivery save")
        final=facade.continue_game(SAVE_KEY);require(final==done,"fixture delivery reload")
        app.session=final;click(recipient_key)
        require(app.session is final and not app.dirty,"fixture repeat after reload rejected")
        check_issue_dialog(key,row,final,"completed","本线路已交付")
        for other,source in pack.quest_grants.items():
            if other!=key:
                check_issue_dialog(other,source,final,"available","不扣石币")
        require(facade.continue_game(SAVE_KEY)==done,"revisit changed the delivery save")
        require(birth.player_state.character.fields["gold"]!=100 and not any(v.template_id.value in IDS for v in birth.player_state.inventory.values()),"actual source birth unchanged")
        result.append(dict(item=row["item"],source_floor=row["floor"],recipient_floor=recipient["floor"],
                           item_preloaded=False,source_grant_completed=True,delivery_completed=True,actual_gold_credited=reward,
                           fixture_wallet=True,fixture_positions=True,actual_full_walk=False,save_roundtrips=2,repeat_denied=True,
                           fresh_reissue_denied=True,other_issuer_prompts=len(pack.quest_grants)-1,wallet_warnings=2))
    require(len(result)==4,"fixture extent")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:run_joint(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
