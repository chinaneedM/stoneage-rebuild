"""Owner-local exact exchange acceptance through the existing desktop stack.

Private source bytes are mandatory. This command uses one disposable save
directory, actual Tk NPC tags and desktop click handlers, and the real
LocalApplicationFacade. Modal responses and adjacent actor/material inputs
are explicit fixtures, not proof of natural acquisition, walkability or
native game execution. Never report original keywords or item names.
"""
import argparse
from collections import Counter
from dataclasses import replace
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_courier_reference import bind as bind_courier, INDEX
from tools.stoneage_quest_courier_runtime import bind_runtime
from tools.stoneage_quest_courier_grant import bind as bind_grants
from tools.stoneage_character_npc_live_visual import bind as bind_live
from tools.stoneage_character_npc_fixed_live import attach
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_unified_reference import load_functions
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_character_npc_exchange_reference import exchange_tag
from tools.stoneage_map_world_start import facade_from_stack,apply_expansion_admissions
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_desktop import MapWorldDesktop,SAVE_KEY,session_details,session_summary
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,InventorySlot,InventoryItem,ItemTemplateId
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_runtime_occupancy_registry import CHARACTER

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"


def require(ok,why):
    if not ok:
        raise ValueError(why)


def plans():
    rows=sorted(exchange.catalogue().values(),key=lambda p:(p.site.key,p.ids,p.keyword))
    require(len(rows)==55 and len({(p.site.key,p.ids,p.keyword) for p in rows})==55
            and len({(p.script,p.ordinal) for p in rows})==14
            and sum(bool(p.keyword) for p in rows)==6,"different source acceptance population")
    return rows


def _bound(runtime,p):
    return p.site.key in runtime._sites and (not p.keyword or p.keyword in runtime._words.get(p.site.key,{}))


def _stand(facade,site):
    # Coordinate qualification only. This is not a movement or collision test.
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)):
        pos=MapPosition(site.floor,site.x+dx,site.y+dy)
        if min(pos.x,pos.y)>=0 and facade.coordinator.topology.is_valid_position(pos):
            if not facade.coordinator.occupancy_registry.query(pos).objects:
                return pos
    return None


def _fixture(base,p,runtime,position):
    original=base.player_state
    fields={**original.character.fields,"level":1,"gold":99,"transmigrations":0,"dead":False,"battle_mode":0}
    inventory={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(n),
                    dict(runtime._views[n],quest_exchange_reference_only=True)) for i,n in enumerate(p.ids)}
    state=replace(original,character=PlayerState(fields),inventory=inventory,pets={},equipment={},
                  default_pet_slot=None,dead_pet_count=0)
    return replace(base,player_position=position,player_state=state,world_flags=frozenset())


def _click(app,key,word,replies):
    # Do not place private words or names in exception text or reports.
    with patch("tools.stoneage_map_world_desktop.simpledialog.askstring",return_value=word) as ask_word, \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=replies) as ask, \
            patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as readonly:
        app._open_original_exchange(key)
        return ask_word.call_count,ask.call_count,readonly.call_count


def _handoff_pairs(rows):
    # A match requires the entire ordered post-exchange bag. No subset,
    # inferred acquisition, keyword substitution or route is admitted.
    pairs=[(i,j) for i,p in enumerate(rows) for j,q in enumerate(rows) if p.requested==q.ids]
    require(len(pairs)==28 and len({i for i,_ in pairs})==17 and len({j for _,j in pairs})==7
            and len({(rows[i].site.key,rows[j].site.key) for i,j in pairs})==8
            and sum(rows[i].ids==rows[j].requested for i,j in pairs)==6
            and all(rows[i].site.floor!=rows[j].site.floor and not rows[i].keyword
                    and not rows[j].keyword for i,j in pairs),"different cross-site receipt population")
    return pairs


def _disposable_only(app,facade,workspace):
    store=facade.coordinator.persistence
    require(app.facade is facade and isinstance(workspace,TemporaryDirectory)
            and isinstance(store,LocalFilesystemPersistenceStore)
            and store.root==Path(workspace.name).resolve(strict=True),
            "joint acceptance requires its own disposable filesystem store")


def _show_site(app,pack,key,point):
    app.canvas.delete("all")
    app.npc_visible_keys=set(pack.draw(app.canvas,point,(point.x,point.y,point.x,point.y),app.size))
    tag=exchange_tag(key)
    require(key in app.npc_visible_keys and app.canvas.find_withtag(tag)
            and app.canvas.tag_bind(tag,"<Button-1>"),"source NPC tag not wired")


def _handoffs(app,facade,pack,workspace,rows,results,readbacks):
    """Use the first real disk readbacks, branching independently per target.

    Only the stand coordinate is a fresh fixture. Neither programmatic travel
    nor a game rule follows from a match. A reverse ID match is not proof of
    restoring the original item views. Each second save has a fresh test key.
    """
    _disposable_only(app,facade,workspace)
    pairs=_handoff_pairs(rows)
    settled={i for i,r in enumerate(results) if r["result"]=="settled_and_reloaded"}
    require(set(readbacks)==settled,"missing primary disk readback")
    runtime=pack.quest_exchange_transactions
    revision=facade.save_revision(SAVE_KEY)
    finished=held=returned_ids=0
    for i,j in pairs:
        if i not in settled or j not in settled:
            held+=1
            continue
        source,target=rows[i],rows[j]
        loaded=readbacks[i]
        before=encode_local_runtime_session(loaded)
        key=target.site.key
        require(loaded.player_position.floor_id==source.site.floor
                and tuple((k.value,x.template_id.value) for k,x in sorted(loaded.player_state.inventory.items()))
                ==tuple(enumerate(target.ids))
                and all(x.view.get("quest_exchange_reference_only") is True
                        for x in loaded.player_state.inventory.values()),"different first disk output")
        # Give even an artificially visible remote target no authority.
        require(runtime.open(pack,key,loaded,{key}) is None,"remote exchange accepted")
        pos=_stand(facade,target.site)
        require(pos is not None,"qualified target lost its adjacent fixture")
        state=replace(loaded,player_position=pos)
        app.session=state;app.ready=True;app.dirty=False
        registry=facade.coordinator.occupancy_registry
        occupancy=dict(registry.objects)
        _show_site(app,pack,key,runtime._objects[key].position)
        require(_click(app,key,None,[True,True])==(0,2,0),"second exchange was not confirmed")
        done=app.session
        require(done is not state and app.dirty
                and replace(done,player_state=replace(done.player_state,inventory=state.player_state.inventory))==state
                and tuple((k.value,x.template_id.value) for k,x in sorted(done.player_state.inventory.items()))
                ==tuple(zip(target.inserted,target.requested,strict=True))
                and encode_local_runtime_session(loaded)==before and dict(registry.objects)==occupancy,
                "second exchange changed unrelated state")
        slot=f"exchange-handoff-fixture-{i}-{j}"
        require(facade.save_revision(slot) is None,"handoff test slot already occupied")
        facade.save_game(slot,done)
        restored=facade.continue_game(slot)
        require(encode_local_runtime_session(restored)==encode_local_runtime_session(done)
                and dict(facade.coordinator.occupancy_registry.objects)==occupancy
                and facade.save_revision(SAVE_KEY)==revision,"second disk readback or primary slot drift")
        returned_ids+=tuple(v.template_id.value for _,v in sorted(restored.player_state.inventory.items()))==source.ids
        finished+=1
    require(finished+held==len(pairs) and (held or returned_ids==6),"handoff accounting drift")
    return dict(candidate_pairs=len(pairs),held_pairs=held,second_save_reloads=finished,
                remote_refusals=finished,adjacent_fixtures=finished,same_item_ids=returned_ids,
                walked_routes=0)


def verify(app,facade,pack,receipt,*,workspace):
    _disposable_only(app,facade,workspace)
    readbacks={}
    runtime=pack.quest_exchange_transactions
    rows=plans()
    bound=sum(_bound(runtime,p) for p in rows)
    require(bound==receipt["bound_cases"] and sum(_bound(runtime,p) and bool(p.keyword) for p in rows)
            ==receipt["keyword_cases_bound"],"different actual private binding scope")
    results=[]
    for i,p in enumerate(rows):
        key=p.site.key
        row=dict(case=i,script=p.script,ordinal=p.ordinal,section=p.section,site=list(key),
                 keyword_required=bool(p.keyword),input_ids=list(p.ids))
        if not _bound(runtime,p):
            results.append(dict(row,result="held_private_binding"))
            continue
        birth=facade.new_game(1+i%4)
        birth_raw=encode_local_runtime_session(birth)
        registry=facade.coordinator.occupancy_registry
        expected=runtime._objects[key]
        if tuple(o for o in registry.query(expected.position).objects if o.kind==CHARACTER)!=(expected,):
            results.append(dict(row,result="held_live_identity"))
            continue
        pos=_stand(facade,p.site)
        if pos is None:
            results.append(dict(row,result="held_adjacent_fixture"))
            continue
        state=_fixture(birth,p,runtime,pos)
        raw=encode_local_runtime_session(state)
        word=runtime._words[key][p.keyword] if p.keyword else None
        app.session=state;app.ready=True;app.dirty=False;app.revision=facade.save_revision(SAVE_KEY)
        revision=app.revision
        _show_site(app,pack,key,expected.position)
        require(runtime.needs_keyword(pack,key,state,app.npc_visible_keys)==bool(p.keyword),
                "different keyword availability")
        # An ineligible test balance must not open a keyword dialog,
        # generate a prompt or silently fall back to the script viewer.
        blocked_fields={**state.player_state.character.fields, "gold":10000000}
        blocked=replace(state,player_state=replace(state.player_state,character=PlayerState(blocked_fields)))
        blocked_raw=encode_local_runtime_session(blocked)
        app.session=blocked
        app.status.set("")
        require(_click(app,key,None,[])==(0,0,0) and "测试余额" in app.status.get()
                and app.session is blocked and not app.dirty and facade.save_revision(SAVE_KEY)==revision
                and encode_local_runtime_session(blocked)==blocked_raw,"unsupported balance or state drift")
        app.session=state
        app.details.set(session_details(state))
        def unchanged():
            require(app.session is state and not app.dirty and facade.save_revision(SAVE_KEY)==revision
                    and encode_local_runtime_session(state)==raw,"refused exchange changed state")
        if p.keyword:
            require(_click(app,key,"",[])==(1,0,0),"unknown keyword accepted")
            unchanged()
            require(_click(app,key,None,[])==(1,0,0),"cancelled keyword accepted")
            unchanged()
        require(_click(app,key,word,[False])==(int(bool(p.keyword)),1,0),"first cancellation")
        unchanged()
        require(_click(app,key,word,[True,False])==(int(bool(p.keyword)),2,0),"final cancellation")
        unchanged()
        def removed():
            registry.remove(expected.object_id)
            return True
        calls=0
        def replies(*args,**kwargs):
            nonlocal calls
            calls+=1
            return removed() if calls==2 else True
        try:
            require(_click(app,key,word,replies)==(int(bool(p.keyword)),2,0),"removal confirmation path")
            unchanged()
        finally:
            registry.upsert(expected)
        occupancy=dict(registry.objects)
        require(_click(app,key,word,[True,True])==(int(bool(p.keyword)),2,0),"exchange confirmation path")
        done=app.session
        require(app.summary.get()==session_summary(done) and app.details.get()==session_details(done),
                "stale character panel after exchange")
        require(done is not state and app.dirty and facade.save_revision(SAVE_KEY)==revision
                and done.player_state.character==state.player_state.character
                and done.world_flags==state.world_flags and done.player_position==state.player_position
                and done.player_state.pets==state.player_state.pets
                and done.player_state.equipment==state.player_state.equipment
                and tuple((k.value,v.template_id.value) for k,v in sorted(done.player_state.inventory.items()))
                    ==tuple(zip(p.inserted,p.requested,strict=True))
                and encode_local_runtime_session(state)==raw
                and dict(registry.objects)==occupancy,"different committed exchange")
        app.save()
        # Different inputs may legitimately settle to the same saved payload.
        # The actual reloaded state, rather than a changed digest, is decisive.
        require(not app.dirty and app.revision is not None
                and app.revision==facade.save_revision(SAVE_KEY),"actual temporary save failed")
        loaded=facade.continue_game(SAVE_KEY)
        require(loaded==done and dict(facade.coordinator.occupancy_registry.objects)==occupancy
                and encode_local_runtime_session(birth)==birth_raw,"actual save or fixture drift")
        app.session=loaded
        readbacks[i]=loaded
        results.append(dict(row,result="settled_and_reloaded",cancelled=2,
                            keyword_refusals=2 if p.keyword else 0,removed_npc_refused=True))
    tally=Counter(r["result"] for r in results)
    require(len(results)==55 and tally["held_private_binding"]==55-bound
            and tally["settled_and_reloaded"]>0,"no eligible private exchange accepted")
    # Keep the exact signed-off 55-case JSON and its canonical digest intact.
    # Only the independent, numeric handoff counts go to the runner log.
    counts=_handoffs(app,facade,pack,workspace,rows,results,readbacks)
    print(json.dumps({"exchange_handoff_fixtures":counts},sort_keys=True))
    return dict(schema="stoneage.quest.exchange.private-joint.r1",binding=receipt,
                cases=results,results=dict(tally),actual_tk_tags=True,actual_desktop_handler=True,
                actual_temporary_save=True,private_original_binding=True,
                modal_inputs_fixture=True,adjacent_and_inventory_fixture=True,
                natural_acquisition=False,full_walk=False,native_callback=False,
                official_version=False,user_save_modified=False,raw_assets_published=False)


LIMITS=dict(actual_tk_tags=True,actual_desktop_handler=True,actual_temporary_save=True,
            private_original_binding=True,modal_inputs_fixture=True,adjacent_and_inventory_fixture=True,
            natural_acquisition=False,full_walk=False,native_callback=False,official_version=False,
            user_save_modified=False,raw_assets_published=False)


def _same(a,b):
    return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))


def validate_receipt(result):
    """Strict allowlist for the only public artifact; no private strings."""
    require(set(result)=={"schema","binding","cases","results",*LIMITS}
            and result["schema"]=="stoneage.quest.exchange.private-joint.r1"
            and all(result[k] is v for k,v in LIMITS.items()),"private joint receipt boundary")
    rows=plans()
    require(type(result["cases"]) is list and len(result["cases"])==len(rows)==55,"missing case results")
    bound_sites,held_sites=set(),set()
    count=Counter()
    by_section=set()
    settled_sites=set()
    keyword_bound=0
    keyword_settled=0
    for i,(p,r) in enumerate(zip(rows,result["cases"],strict=True)):
        status=r.get("result")
        expected=dict(case=i,script=p.script,ordinal=p.ordinal,section=p.section,site=list(p.site.key),
                      keyword_required=bool(p.keyword),input_ids=list(p.ids),result=status)
        require(status in ("held_private_binding","held_live_identity","held_adjacent_fixture","settled_and_reloaded"),
                "unknown joint outcome")
        if status=="held_private_binding":
            held_sites.add(p.site.key)
        else:
            bound_sites.add(p.site.key)
            keyword_bound+=bool(p.keyword)
        if status=="settled_and_reloaded":
            expected.update(cancelled=2,keyword_refusals=2 if p.keyword else 0,removed_npc_refused=True)
            by_section.add((p.script,p.ordinal))
            settled_sites.add(p.site.key)
            keyword_settled+=bool(p.keyword)
        require(_same(r,expected),"foreign or unapproved case field")
        count[status]+=1
    require(not bound_sites&held_sites and count["settled_and_reloaded"]>0
            and _same(result["results"],dict(count)),"inconsistent joint case results")
    binding=dict(bound_sites=len(bound_sites),held_sites=len(held_sites),
                 bound_cases=55-count["held_private_binding"],keyword_cases_bound=keyword_bound,
                 keyword_cases_held=6-keyword_bound)
    require(_same(binding,result["binding"]),"different binding denominator")
    return dict(cases=55,sections=14,keyword_cases=6,settled_sections=len(by_section),settled_sites=len(settled_sites),
                settled_keyword_cases=keyword_settled,binding=binding,results=dict(count),receipt_sha256=sha256(
                    json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest())


def verify_journal(app, facade, pack):
    """Exercise a Tk view of an already loaded temporary character."""
    from tools.stoneage_quest_courier_journal import entries
    from tools.stoneage_quest_journal_desktop import JournalDialog, location
    from tools.stoneage_quest_courier_doors import door_for
    session = app.session
    raw = encode_local_runtime_session(session)
    before = facade.save_revision(SAVE_KEY)
    rows = entries(pack, session)
    require(len(rows) == 12 and app.journal_button is not None and app.root.bind("<F6>"),
            "incomplete quest journal binding")
    # The joint root stays hidden. Exercise the real widgets without a
    # blocking modal or an export of the character, NPCs or canvas.
    from tools.stoneage_quest_exchange_guide import entries as guide_entries
    guide = guide_entries(pack, session)
    require(len(guide)==12 and sum(len(r.offers) for r in guide)==55
            and sum(bool(r.issue) for r in guide)==4
            and sum(o.keyword for r in guide for o in r.offers)==6, "incomplete exchange guide")
    view = JournalDialog(app.root, rows, dirty=app.dirty, exchanges=guide)
    try:
        require(len(view.table.get_children()) == 12, "missing task rows")
        checked_doors = set()
        for i, row in enumerate(rows):
            view.table.selection_set(str(i))
            view._show_selected()
            text = view.detail.get("1.0", "end")
            require(row.requirement in text and row.guidance in text and location(row.recipient) in text
                    and str(view.detail.cget("state")) == "disabled", "incorrect task details")
            view.room_button.invoke()
            detail = view.detail.get("1.0", "end")
            require("尚未开放时段入室" in detail and "701–930" in detail
                    and location(row.position) in detail, "missing entry boundary")
            for site in (row.recipient, row.sender):
                if site is None:
                    continue
                door = door_for(site)
                require(door and location(door.source) in detail, "wrong exterior for courier site")
                checked_doors.add(door.ref)
            view.room_button.invoke()
            require(view.detail.get("1.0", "end") == text, "changed task details")
        require(checked_doors == {4071, 4193, 4267, 4306}, "different courier door coverage")
        for label in ("已接取", "已完成", "当前相关", "全部"):
            view._buttons[label].invoke()
            require(len(view.table.get_children()) == len(view.visible), "journal filter mismatch")
        prior = view.table.selection()
        view.guide_button.invoke()
        require(view.in_guide and len(view.visible)==12, "exchange guide missing")
        for i, row in enumerate(guide):
            view.table.selection_set(str(i))
            view._show_selected()
            detail = view.detail.get("1.0", "end")
            require(location(row.site) in detail and row.reason in detail
                    and all(item.name in detail for plan in row.offers for item in (*plan.inputs, *plan.outputs))
                    and str(view.detail.cget("state"))=="disabled", "incomplete guide details")
            if row.ticket:
                view.route_button.invoke()
                itinerary = view.detail.get("1.0", "end")
                require(view.route_view and view.title_text.get()=="票台路线"
                        and len(row.route)==(2 if row.site[0] in (1012,2012) else 1)
                        and all(location(p) in itinerary for leg in row.route
                                for pair in leg.gates for p in pair)
                        and all(location(leg.counter) in itinerary for leg in row.route),
                        "incorrect directed ticket itinerary")
                view.route_button.invoke()
                require(not view.route_view and view.detail.get("1.0", "end")==detail,
                        "lost exchange choices after directions")
            elif row.station is not None:
                path = row.station
                view.route_button.invoke()
                itinerary = view.detail.get("1.0", "end")
                wanted = "交换点路线" if path.approach else "站位参考"
                require(view.route_view and view.title_text.get()==wanted
                        and location(row.site) in itinerary and location(path.stand) in itinerary
                        and all(location(p) in itinerary for pair in (*path.approach,*path.interior) for p in pair)
                        and (not path.level or all(location(p) in itinerary for p in path.level)),
                        "incorrect non-ticket directions")
                view.route_button.invoke()
                require(not view.route_view and view.detail.get("1.0","end")==detail,
                        "changed choices after station directions")
        require(sum(r.station is not None for r in guide)==4, "missing station directions")
        view.query.set("2708")
        require(len(view.visible)==1 and view.visible[0].site[0]==300, "ingredient lookup failed")
        view.query.set("10605")
        require(len(view.visible)==2, "map lookup failed")
        for i, y in enumerate((32, 34)):
            view.table.selection_set(str(i))
            view._show_selected()
            row = view.visible[i]
            require(row.site==(10605,42,y) and row.counter==(10605,40,y) and row.issue is None
                    and f"（40, {y}）" in view.detail.get("1.0", "end"), "incorrect mine desk directions")
        view.query.set("")
        view.match_button.invoke()
        require(view.visible==tuple(r for r in guide if r.matches), "guide input mismatch")
        view.guide_button.invoke()
        require(not view.in_guide and prior==view.table.selection(), "lost previous courier selection")
    finally:
        view.destroy()
    require(app.session is session and encode_local_runtime_session(session) == raw
            and facade.save_revision(SAVE_KEY) == before, "journal changed character or save")
    print(json.dumps({"courier_journal": {"entries":12, "filters":4, "read_only":True, "exterior_doors":4,
                        "guide_sites":12, "guide_inputs":55, "guide_issues":4}}, sort_keys=True))


def ticket_counts(result):
    """Validate all six paths before reporting only the measured counts."""
    report = dict(result)
    rows, crossings = report.pop("rows"), report.pop("crossings")
    require(_same(report, dict(birth_refusals=4, wallet_fixtures=4, issued=4, exchanged=2,
                              duplicate_refusals=6, save_reloads=6, position_substitutions=0,
                              injected_items=0, timed_entries=0, natural_issuances=0))
            and type(rows) is list and type(crossings) is list and len(rows)==4 and len(crossings)==2,
            "ticket evidence scope drift")
    for cohort, size in ((rows, 3), (crossings, 5)):
        for i, row in enumerate(cohort, 1):
            steps = row["steps"]
            expected = (dict(hometown=i, floor=1000*i+12, item=2520+i, steps=steps) if size==3
                        else dict(hometown=i, target=3-i, via=100, item=2523-i, steps=steps))
            require(type(steps) is list and len(steps)==size
                    and all(type(n) is int and 0<n<=98304 for n in steps)
                    and _same(row, expected), "unverified counter route")
    return report


def verify_mine_desks(app, facade, pack, workspace):
    """Counter-position fixtures on both desktops. Actual travel is checked separately."""
    from tools.stoneage_quest_first_counter_walk import readback
    _disposable_only(app, facade, workspace)
    runtime = pack.quest_exchange_transactions
    primary = facade.save_revision(SAVE_KEY)
    checked = 0
    for index, plan in enumerate(plans()):
        if plan.site.floor != 10605:
            continue
        key = plan.site.key
        spot, site = exchange.mine_counters()[key]
        require(site == plan.site and spot == MapPosition(10605,40,site.y), "mine desk fixture changed")
        state = _fixture(facade.new_game(1), plan, runtime, spot)
        raw = encode_local_runtime_session(state)
        app.session, app.ready, app.dirty, app.pose_key = state, True, False, "e"
        _show_site(app,pack,key,runtime._objects[key].position)
        require(runtime.open(pack,key,state,app.npc_visible_keys,counter_facing=(-1,0)) is None
                and _click(app,key,None,[True,True]) == (0,2,0) and app.dirty and app.session is not state,
                "mine counter dialogue failed")
        received = readback(facade, f"mine-counter-position-{index}", app.session)
        require(tuple((k.value,v.template_id.value) for k,v in sorted(received.player_state.inventory.items()))
                == tuple(zip(plan.inserted,plan.requested,strict=True)) and encode_local_runtime_session(state)==raw
                and replace(received,player_state=replace(received.player_state,
                            inventory=state.player_state.inventory))==state, "different desk outcome")
        checked += 1
    require(checked==12 and facade.save_revision(SAVE_KEY)==primary, "mine desk coverage")
    print(json.dumps({"mine_counter_fixtures":dict(desks=2, confirmed=checked,
                      save_reloads=checked, walked_routes=0)}, sort_keys=True))


def inspect_mine_note(app, pack, state, key):
    _inspect_note(app,pack,state,key,pack.quest_exchange_transactions.mine_notes)


def inspect_village_note(app, pack, state, key):
    _inspect_note(app,pack,state,key,pack.quest_exchange_transactions.village_notes)


def _inspect_note(app, pack, state, key, table):
    from tools.stoneage_quest_mine_message_desktop import show_note
    from tools import stoneage_quest_mine_messages as notes
    original = encode_local_runtime_session(state)
    visits = []
    def inspect(root, note, *, reference=None):
        require(root is app.root and note is table[key].note
                and (reference is not None)==(key!=notes.DESK), "different message window")
        window, text = show_note(root,note,reference=reference)
        try:
            require(str(text.cget("state"))=="disabled" and text.get("1.0","end-1c")==note.text,
                    "wrong or editable message")
            if reference is not None:
                with patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as previous:
                    reference()
                    require(previous.call_count==1 and previous.call_args.args[0] is root
                            and previous.call_args.args[1] is pack.exchanges[key],
                            "missing original adjacent reference")
            visits.append(key)
        finally:
            window.destroy()
    with patch("tools.stoneage_quest_mine_message_desktop.show_note",side_effect=inspect), \
            patch.object(pack.quest_exchange_transactions,"open",side_effect=AssertionError("unexpected trade")), \
            patch.object(app.facade,"save_game",side_effect=AssertionError("unexpected write")):
        require(_click(app,key,None,[])==(0,0,0) and visits==[key]
                and app.session is state and not app.dirty and encode_local_runtime_session(state)==original,
                "message visit missing or modified character")


def verify_mine_notes(app, facade, pack, workspace):
    """Two stationary click fixtures in the frozen and source applications."""
    from tools import stoneage_quest_mine_messages as notes
    _disposable_only(app,facade,workspace)
    primary = facade.save_revision(SAVE_KEY)
    bound = pack.quest_exchange_transactions.mine_notes
    require(set(bound)=={notes.DESK,notes.WORKER}, "missing source notes")
    for key,x,y in ((notes.DESK,15,15),(notes.WORKER,11,5)):
        state = replace(facade.new_game(1),player_position=MapPosition(1212,x,y))
        app.session, app.ready, app.dirty, app.pose_key = state, True, False, "e"
        _show_site(app,pack,key,bound[key].actor.position)
        inspect_mine_note(app,pack,state,key)
    require(facade.save_revision(SAVE_KEY)==primary, "primary save changed by viewer")
    print(json.dumps({"mine_note_fixtures":dict(views=2, replies=0, writes=0, walked_routes=0)},
                     sort_keys=True))


def verify_village_notes(app, facade, pack, workspace):
    """Check all five source bindings and real widgets independently of travel."""
    from tools.stoneage_quest_mine_messages import VILLAGES
    _disposable_only(app,facade,workspace)
    primary = facade.save_revision(SAVE_KEY)
    bound = pack.quest_exchange_transactions.village_notes
    require(set(bound)=={v.key for v in VILLAGES}, "missing village sources")
    for v,home,dy in zip(VILLAGES,(1,1,2,3,4),(1,1,1,1,-1),strict=True):
        floor,x,y=v.site
        state=replace(facade.new_game(home),player_position=MapPosition(floor,x,y+dy))
        app.session, app.ready, app.dirty, app.pose_key = state, True, False, "n"
        _show_site(app,pack,v.key,bound[v.key].actor.position)
        inspect_village_note(app,pack,state,v.key)
    require(facade.save_revision(SAVE_KEY)==primary, "primary save changed by village notes")
    print(json.dumps({"village_note_fixtures":dict(views=5, openings=2, replies=0, writes=0, walked_routes=0)},
                     sort_keys=True))


def run_joint(stack,pack,a,*,extra_check=None):
    import tkinter as tk
    workspace=TemporaryDirectory(prefix="stoneage-private-exchange-joint-")
    with workspace as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind_live(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        courier=bind_courier(pack,a.npc,ROOT/INDEX)
        require(courier["reference_count"]==4 and bind_runtime(pack,ROOT/INDEX)==4,"courier prerequisite")
        bind_grants(pack,a.npc,a.itemset,ROOT)
        receipt=exchange.bind(pack,a.npc,a.setup,a.itemset)
        root=tk.Tk();root.withdraw()
        try:
            app=MapWorldDesktop(root,facade,None,npc_visuals=pack,allow_legacy=False)
            accepted = verify(app,facade,pack,receipt,workspace=workspace)
            from tools import stoneage_quest_three_five_items
            print(json.dumps({"three_five_items":stoneage_quest_three_five_items.private_check(a.setup,a.itemset)},
                             sort_keys=True), flush=True)
            from tools import stoneage_quest_three_five_trial
            trial = stoneage_quest_three_five_trial.verify(app,facade,pack,workspace,a.npc,a.setup,a.itemset)
            print(json.dumps({"three_five_trial":trial}, sort_keys=True), flush=True)
            north_chain = stoneage_quest_three_five_trial.verify(
                app,facade,pack,workspace,a.npc,a.setup,a.itemset,north_side=True)
            print(json.dumps({"three_five_north_chain":north_chain}, sort_keys=True), flush=True)
            from tools import stoneage_quest_three_five_encounter
            guard = stoneage_quest_three_five_encounter.private_check(a.npc.resolve().parent.parent)
            print(json.dumps({"three_five_guard_encounter":guard}, sort_keys=True), flush=True)
            from tools import stoneage_quest_six_reward
            six_reward = stoneage_quest_six_reward.private_check(a.npc.resolve().parent.parent)
            print(json.dumps({"six_reward":six_reward}, sort_keys=True), flush=True)
            comparison=six_reward["comparison"]
            require(comparison["all_cases_returned"] and comparison["synthetic_empty_success"]
                    and comparison["synthetic_occupied_success"] and comparison["mode_zero_field67_control"]
                    and comparison["no_insert_occupied_false_success_observed"]
                    and all(comparison["negative_returns"].values())
                    and six_reward["caller_comparison"]["all_returns_and_effects_measured"]
                    and not six_reward["actual_pet_created"] and not six_reward["production_handler_enabled"],
                    "event6 original reward or caller acceptance incomplete")
            verify_journal(app,facade,pack)
            from tools.stoneage_quest_first_counter_walk import verify_counter
            counter = verify_counter(app,facade,pack,workspace,a.npc,a.client,a.itemset)
            print(json.dumps({"first_counter":counter}, sort_keys=True))
            from tools.stoneage_quest_ticket_walk import verify as verify_ticket_walk
            tickets = verify_ticket_walk(app,facade,pack,workspace)
            # Only public counts and measured movement lengths leave the test.
            counts = ticket_counts(tickets)
            print(json.dumps({"ticket_walk": counts}, sort_keys=True))
            print(json.dumps({"ticket_steps": [r["steps"] for r in tickets["rows"] + tickets["crossings"]]},
                             sort_keys=True))
            verify_mine_desks(app,facade,pack,workspace)
            verify_mine_notes(app,facade,pack,workspace)
            verify_village_notes(app,facade,pack,workspace)
            from tools import stoneage_quest_two_joint
            two = stoneage_quest_two_joint.verify(app,facade,pack,workspace)
            print(json.dumps({"two_station_fixtures":two}, sort_keys=True))
            from tools import stoneage_quest_one_joint
            one = stoneage_quest_one_joint.verify(app,facade,pack,workspace)
            print(json.dumps({"one_station_fixtures":one}, sort_keys=True))
            if extra_check is not None:
                extra_check(app, facade, pack, workspace, a.npc)
            return accepted
        finally:
            root.destroy()


def main(*,extra_check=None):
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--receipt",type=Path,help="write only the validated numeric/derived receipt")
    a=p.parse_args()
    pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:run_joint(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a,extra_check=extra_check))
        receipt=result["runtime_viewport"]
        summary=validate_receipt(receipt)
        if a.receipt is not None:
            with a.receipt.open("x",encoding="utf-8") as stream:
                json.dump(receipt,stream,sort_keys=True,separators=(",",":"))
                stream.write("\n")
        print(json.dumps(summary,sort_keys=True))
    finally:
        pack.close()


if __name__=="__main__":
    main()
