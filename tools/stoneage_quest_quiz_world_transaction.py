"""Source-bound modern quiz settlement over the existing world.

This joint acceptance adapter does not register a production NPC handler.
Admission requires a known unique live owner, visible key, clear standing
cell and all possible landing cells locally verified. Recheck them against
the current world; never turn a source coordinate into unconditional travel.
All private integration tests use disposable local saves and position fixtures.
"""
from dataclasses import replace
from pathlib import Path

from tools import stoneage_quest_quiz_live_bindings as bindings
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_local_model as model
from tools import stoneage_quest_quiz_full_round as full
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_singleplayer_domain import MapPosition, InventorySlot, InventoryItem, ItemTemplateId
from tools.stoneage_local_runtime_core import encode_local_runtime_session, decode_local_runtime_session


def qualified(source,contact,landings):
    return (contact["contact_verified"] is True and contact["owner_status"]=="exact_live_owner"
            and bool(contact["qualified_stands"])
            and tuple(contact["key"])==source["key"]
            and contact["position"]==bindings.xyz(source["position"])
            and contact["source_sha256"]==source["source_sha256"]
            and contact["create_sha256"]==source["create_sha256"]
            and tuple(tuple(r["position"]) for r in landings)==source["warps"]
            and all(r["status"]=="local_cell_verified" and bool(r["bidirectional"]) for r in landings))


class WorldController:
    """Explicitly scoped adapter; only exposes identity-bound commands."""
    def __init__(self,facade,pack,book,sites,views,sources,receipt):
        self.facade,self.pack=facade,pack
        self._base=tx.Controller(book,sites,views)
        self._sources=dict(sources)
        require(set(self._sources)==set(book.rules),"different source owner population")
        self._contacts={r["floor"]:r for r in receipt["contacts"]}
        require(len(self._contacts)==len(receipt["contacts"])==len(sources)
                and set(self._contacts)==set(sources),"different contact population")
        self._landings={floor:[r for r in receipt["landings"] if r["floor"]==floor] for floor in sources}
        require(sum(map(len,self._landings.values()))==len(receipt["landings"]),"unqualified target population")
        for f,source in sources.items():
            r=book.rules[f]
            c=self._contacts[f]
            require(source["position"]==MapPosition(f,sites[f].x,sites[f].y)
                    and source["source_sha256"]==r.source_sha256
                    and c["floor"]==f and tuple(c["key"])==source["key"]
                    and tuple(tuple(g[1:]) for g in r.warps)==source["warps"]
                    and tuple(tuple(x["position"]) for x in self._landings[f])==source["warps"],
                    "different bound owner or target")
        self._eligible=frozenset(f for f,source in sources.items()
                                 if qualified(source,self._contacts[f],self._landings[f]))
        self._pending_key,self._active_key=None,None

    @property
    def admitted_floors(self):
        return self._eligible

    def _world(self):
        coord=self.facade.coordinator
        require(self.pack.live_gate.registry_provider() is coord.occupancy_registry,
                "different live registry provider")
        return coord.topology,coord.occupancy_registry

    def _cell(self,position):
        top,registry=self._world()
        coord=self.facade.coordinator
        return bindings.cell(top,registry,position,
                             lambda a,b:bindings.collision(coord,a,b).allowed)

    def _current(self,key,session,visible,*,all_targets=False):
        if not tx._actor_ok(session):
            return False
        floor=session.player_position.floor_id
        if type(floor) is not int or floor not in self._eligible:
            return False
        source=self._sources[floor]
        if key!=source["key"] or key not in visible:
            return False
        pos=session.player_position
        if bindings.xyz(pos) not in self._contacts[floor]["qualified_stands"]:
            return False
        _,registry=self._world()
        obj,status=bindings.live_owner(self.pack,registry,source)
        if obj is None or status!="exact_live_owner" or self._cell(pos)["status"]!="local_cell_verified":
            return False
        if all_targets and any(self._cell(MapPosition(*target))["status"]!="local_cell_verified"
                               for target in source["warps"]):
            return False
        return True

    def open(self,key,session,visible):
        if not self.save_allowed():
            return None
        self._pending_key=None
        self._base._pending,self._base._pending_session=None,None
        if not self._current(key,session,visible,all_targets=True):
            return None
        quote=self._base.open(session)
        if quote is not None:
            self._pending_key=key
        return quote

    def confirm(self,key,session,visible,quote,approved,source):
        expected=self._pending_key
        self._pending_key=None
        if expected is None or key!=expected or not self._current(key,session,visible,all_targets=True):
            self._base._pending,self._base._pending_session=None,None
            return session,"contact_held"
        updated,reply=self._base.confirm(session,quote,approved,source)
        if type(reply) is tx.Turn:
            self._active_key=key
        return updated,reply

    def answer(self,key,session,visible,token,response,source):
        if key!=self._active_key or not self._current(key,session,visible):
            return session,"contact_held"
        return self._base.answer(session,token,response,source)

    def cancel(self,key,session,token):
        # Modern escape from an interrupted active question: exact session
        # and token only, even if the live contact disappeared. No refund.
        if key!=self._active_key:
            return session,"stale"
        updated,status=self._base.cancel(session,token)
        if status=="cancelled":
            self._active_key=None
        return updated,status

    def settle(self,key,session,visible,token):
        a=self._base
        if (key!=self._active_key or not a._live(session,token)
                or type(token) is not tx.Completion or not a._round.done):
            return session,"stale"
        if not self._current(key,session,visible):
            return session,"contact_held"
        wanted=a._finish_token(session,a._round)
        require(vars(wanted)==vars(token),"different completion intent")
        if token.reward is not None and token.credit_slot is None:
            return session,"reward_held"
        before=encode_local_runtime_session(session)
        _,registry=self._world()
        occupancy=dict(registry.objects)
        target=None
        if token.warp is not None:
            source=self._sources[a._round.rule.floor]
            require(token.warp in source["warps"],"unqualified settlement target")
            target=MapPosition(*token.warp)
            if self._cell(target)["status"]!="local_cell_verified":
                return session,"warp_held"
        # Build a detached candidate. Never publish half a reward/warp or
        # clear the active round until both the viewport and codec pass.
        credited=session
        if token.reward is not None:
            credited=tx._changed_bag(session,credit=(token.credit_slot,token.reward),
                                    view=a._views[token.reward])
        updated=credited if target is None else replace(credited,player_position=target)
        try:
            region=self.facade.read_viewport(updated,radius=1)
            restored=decode_local_runtime_session(encode_local_runtime_session(updated),
                expected_contract_id=session.contract_id,expected_world_profile=session.world_profile)
            require(region.request.floor_id==updated.player_position.floor_id and restored==updated
                    and replace(updated,player_position=session.player_position)==credited
                    and encode_local_runtime_session(session)==before
                    and occupancy==dict(self._world()[1].objects),
                    "unqualified result viewport or transaction")
        except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError):
            require(encode_local_runtime_session(session)==before and occupancy==dict(self._world()[1].objects),
                    "failed settlement altered prior world")
            return session,"viewport_held"
        a._clear()
        self._active_key=None
        return updated,"settled"

    def save_allowed(self):
        return self._base.save_allowed()


def _visible(facade,pack,session,size):
    p=session.player_position
    request=facade.read_viewport(session,radius=8).request
    rect=request.x1,request.y1,request.x2,request.y2
    return {tuple(row["key"]) for row,*_ in pack.visible(p,rect,size)}


LIVE_ARCHIVE="STONEAGE-QUEST-QUIZ-LIVE-BINDINGS-20261231.json"
LIVE_BLOB="3dfc1ae02d3cf003e74432aa914db3074e595770"


def accepted_live():
    r=bindings.n._load(LIVE_ARCHIVE,LIVE_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and o["verified"]
            and o["configurations"]==o["qualified_contacts"]==len(o["contacts"])==22
            and len({c["floor"] for c in o["contacts"]})==22
            and all(c["owner_status"]=="exact_live_owner" and c["contact_verified"]
                    and c["qualified_stands"] for c in o["contacts"])
            and sum(len(c["qualified_stands"]) for c in o["contacts"])==25
            and o["target_requests"]==o["locally_verified_targets"]==
                o["jointly_qualified_targets"]==len(o["landings"])==36
            and all(r["status"]=="local_cell_verified" and r["bidirectional"] for r in o["landings"])
            and not any(o[k] for k in ("production_handler_enabled","registry_modified","map_modified",
                       "actual_warp","natural_route_verified","player_save_modified")),
            "different accepted live binding receipt")
    return o


def verify(app,facade,pack,workspace,root,live):
    from tools import stoneage_quest_exchange_joint_smoke as joint
    from tools.stoneage_quest_first_counter_walk import readback
    from tools.stoneage_map_world_desktop import SAVE_KEY
    joint._disposable_only(app,facade,workspace)
    require(live==accepted_live(),"different accepted live binding replay")
    require(app.npc_visuals is pack and live["verified"] and not live["production_handler_enabled"]
            and not live["actual_warp"],"unqualified world evidence")
    sources=bindings.source_sites(root)
    base=tx.private_controller(root)
    receipt=tx.accepted_model()
    original=model.accepted_full()
    first=full.accepted_first()
    by_first={(r["floor"],r["answer_type"]):r for r in first["rows"]}
    contacts={r["floor"]:r for r in live["contacts"]}
    registry_before=dict(facade.coordinator.occupancy_registry.objects)
    saved_before=facade.save_revision(SAVE_KEY)
    rows=[]
    for i,(row,comparison) in enumerate(zip(original["rows"],receipt["rounds"],strict=True)):
        a=WorldController(facade,pack,base._book,base._sites,base._views,sources,live)
        floor=row["floor"]
        key=sources[floor]["key"]
        ticket_slot=0 if row["mode"]=="threshold_met" else 14
        start=tx._fixture(base,floor,ticket_slot)
        if floor not in a.admitted_floors:
            # No mutation or teleport to a held contact. The synthetic
            # stand may not itself be a legal world cell.
            prior=encode_local_runtime_session(start)
            require(a.open(key,start,{key}) is None and a.save_allowed()
                    and encode_local_runtime_session(start)==prior,"held site admitted")
            rows.append(dict(floor=floor,mode=row["mode"],status="site_held",
                             answers=0,credited=False,moved=False,readback=False))
            continue
        stand=MapPosition(*contacts[floor]["qualified_stands"][0])
        start=replace(start,player_position=stand)
        before=encode_local_runtime_session(start)
        visible=_visible(facade,pack,start,app.size)
        require(key in visible and a.open(key,start,set()) is None,"source not visible")
        quote=a.open(key,start,visible)
        require(quote is not None and quote.slot==ticket_slot,"different admitted contact")
        baseline=by_first[floor,row["first_kind"]]
        draws=iter(model._inputs(row,baseline))
        source=lambda:next(draws)
        admitted,token=a.confirm(key,start,visible,quote,True,source)
        require(type(token) is tx.Turn and not a.save_allowed()
                and InventorySlot(ticket_slot) not in admitted.player_state.inventory
                and a.confirm(key,start,visible,quote,True,source)==(start,"contact_held")
                and encode_local_runtime_session(start)==before,"different world admission")
        for step in row["steps"]:
            state=a._base._round
            require(type(token) is tx.Turn and state.shown.index==step["index"]
                    and state.shown.kind==step["kind"] and state.score==step["score_before"]
                    and digest(list(state.history))==step["history_sha256"],"different world question")
            if step["kind"]==4:
                right=base._book._questions[step["index"]][1][1]
                wrong=b"!" if right!=b"!" else b"?"
                require(right not in wrong,"unqualified wrong response")
                response=(right if step["correct"] else wrong).decode("cp950","strict")
            else:
                response=state.shown.displayed if step["correct"] else (1 if state.shown.displayed!=1 else 2)
            same,new=a.answer(key,admitted,visible,token,response,source)
            require(same is admitted and a._base._round.score==step["score_after"]
                    and a.answer(key,admitted,visible,token,response,source)==(admitted,"stale"),
                    "different world answer or replay")
            token=new
        require(type(token) is tx.Completion and token.score==comparison["score"]
                and next(draws,None) is None and not a.save_allowed(),"different world intent")
        intent=["before_reward",token.reward] if token.reward is not None else (
            ["before_warp",*token.warp] if token.warp is not None else ["return"])
        require(intent==comparison["boundary"],"different original terminal intent")
        admitted_before=encode_local_runtime_session(admitted)
        updated,status=a.settle(key,admitted,visible,token)
        require(status=="settled" and a.save_allowed()
                and a.settle(key,admitted,visible,token)==(admitted,"stale")
                and encode_local_runtime_session(admitted)==admitted_before,
                "qualified settlement failed")
        want={InventorySlot(7):start.player_state.inventory[InventorySlot(7)]}
        if token.reward is not None:
            want[InventorySlot(token.credit_slot)]=InventoryItem(InventorySlot(token.credit_slot),
                ItemTemplateId(token.reward),dict(base._views[token.reward],**{tx.TAG:True}))
        destination=stand if token.warp is None else MapPosition(*token.warp)
        require(updated.player_state.inventory==want and updated.player_position==destination
                and updated.world_flags==start.world_flags
                and replace(updated.player_state,inventory=start.player_state.inventory)==start.player_state
                and encode_local_runtime_session(start)==before,"unexpected world settlement")
        restored=readback(facade,f"quiz-world-fixture-{i}",updated)
        require(restored==updated and dict(facade.coordinator.occupancy_registry.objects)==registry_before
                and facade.save_revision(SAVE_KEY)==saved_before,"quiz readback changed existing world or save")
        rows.append(dict(floor=floor,mode=row["mode"],status=status,answers=row["answer_count"],
                         credited=token.reward is not None,moved=token.warp is not None,readback=True,
                         source=bindings.xyz(stand),destination=bindings.xyz(destination)))
    admitted={r["floor"] for r in rows if r["status"]=="settled"}
    require(len(rows)==44 and len(admitted)==22
            and sum(r["answers"] for r in rows)==398
            and sum(r["credited"] for r in rows)==4
            and sum(r["moved"] for r in rows)==36 and
            admitted==set(WorldController(facade,pack,base._book,base._sites,base._views,sources,live).admitted_floors)
            and sum(r["readback"] for r in rows)==2*len(admitted)
            and all(r["status"] in ("settled","site_held") for r in rows)
            and dict(facade.coordinator.occupancy_registry.objects)==registry_before
            and facade.save_revision(SAVE_KEY)==saved_before,"different qualified world coverage")
    return dict(verified=True,rows=rows,qualified_sites=len(admitted),held_sites=22-len(admitted),
                rounds_settled=sum(r["readback"] for r in rows),answers=sum(r["answers"] for r in rows),
                reward_credits=sum(r["credited"] for r in rows),position_changes=sum(r["moved"] for r in rows),
                temporary_save_readbacks=sum(r["readback"] for r in rows),
                position_fixture=True,production_handler_enabled=False,natural_route_verified=False,
                natural_ticket_obtained=False,player_save_modified=False,registry_modified=False,
                map_modified=False,question_text_exported=False)
