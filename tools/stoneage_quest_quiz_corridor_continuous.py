"""Continuous isolated three-corridor integration, not natural ticket acquisition.

Start at a qualified physical issuer stand with explicit level/wallet and
internal-ticket fixtures. Only ONE initial placement per branch. The
purchased external voucher, every subsequent position, quiz answer,
Janken hand, reward, debit and exit uses existing accepted controllers
and ordinary movement. No native battle, production handler or user saves.
"""
from collections import Counter,deque
from dataclasses import replace
from pathlib import Path

from tools import stoneage_quest_quiz_internal_ticket_sources as tickets
from tools import stoneage_quest_quiz_corridor_world as gates
from tools import stoneage_quest_quiz_issuer_world as issuer
from tools import stoneage_quest_janken_world as janken
from tools import stoneage_quest_quiz_world_transaction as quiz
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_local_model as model
from tools import stoneage_quest_quiz_full_round as full
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_map_world_preserved_corridors import adjacent,commands,local_transfer_path,walk
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_singleplayer_domain import MapPosition,InventorySlot,InventoryItem,ItemTemplateId
from tools.stoneage_local_runtime_core import encode_local_runtime_session

# Choose one exact source seller/entrance/exit per corridor. The second
# branch shares floor 810 and exit 17 with the first (both use lobby 811).
BRANCHES=(
    dict(level=30,seller=7,hall=811,entry=12,first=800,exit=17,external=2755),
    dict(level=50,seller=7,hall=811,entry=13,first=820,exit=17,external=2756),
    dict(level=70,seller=9,hall=851,entry=134,first=840,exit=138,external=2757),
)
FIXTURE_GOLD=10000
FIXTURE_BAG={**{k:2752 for k in range(5,13)},
             **{k:2751 for k in range(13,17)},17:2479}
QUIZ_WORLD="STONEAGE-QUEST-QUIZ-WORLD-TRANSACTIONS-20261231.json"
QUIZ_WORLD_BLOB="14a7fa644001a073a59e48f24871d5e0980761eb"
JANKEN_WORLD="STONEAGE-QUEST-JANKEN-WORLD-20261231.json"
JANKEN_WORLD_BLOB="8b7cee32d341ef9c84e78a9852001df487633806"
ISSUER_WORLD="STONEAGE-QUEST-QUIZ-ISSUER-WORLD-20261231.json"
ISSUER_WORLD_BLOB="4f17a3415e94e64311ba9471b5c0cbf0e6c372ad"


def _accepted(name,blob):
    r=_load(name,blob)
    require(r["workflow_conclusion"]=="success" and r["observation"]["verified"],
            "different accepted source-world receipt")
    if name==QUIZ_WORLD:
        require(r["candidate_head"]=="3898de08609c50a624f1fcf45c667c7a16b7863b"
                and r["accepted_main"]=="05dcf44ff50f81bc111f751d161ef04f74839258"
                and r["run_id"]==52925925834 and r["job_id"]==163856897458,
                "different accepted older quiz receipt")
    else:
        require(r["checks_passed"]==7,"different predecessor check count")
    return r["observation"]


INTERNAL_ARCHIVE="STONEAGE-QUEST-QUIZ-INTERNAL-TICKET-SOURCES-20270101.json"
INTERNAL_BLOB="7722ca824e23f2f68577e33872c73ac14c472f81"


def accepted_internal_sources():
    r=_load(INTERNAL_ARCHIVE,INTERNAL_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7
            and o["verified"] and o["positive_control_2752_exact"]
            and len(o["definitions"])==4 and o["scope"]["npc_files"]==2205
            and o["scope"]["shop_occurrences"]==2385
            and not o["scope"]["shop_hits"] and not o["scope"]["numeric_grant_hits"]
            and o["scope"]["random_literals"]["physical_declarations"]==55
            and o["scope"]["random_literals"]["literal_positions"]==1041
            and not o["scope"]["random_literals"]["ticket_literal_hits"]
            and not any(o[k] for k in ("actual_battle","actual_drop","actual_ticket_obtained",
                "natural_route_verified","production_handler_enabled","player_save_modified",
                "private_text_exported")),"different accepted internal source evidence")
    floors=[f for first in (800,820,840) for f in range(first,first+10)]
    require(set(o["chains"])=={"2751","2752"},"different ticket population")
    for tables in o["chains"].values():
        require(set(tables)=={"enemy.txt","enemy2.txt"},"different original table scope")
        for name,literal in (("enemy.txt",600),("enemy2.txt",60)):
            row=tables[name]
            require(len(row["variants"])==9 and len(row["groups"])==3
                    and len(row["encounters"])==30 and len(row["paths"])==90
                    and len(row["positive_weight_paths"])==90
                    and row["source_floors"]==floors and not row["template_ids_missing"]
                    and all(x["companion_value"]==literal for x in row["variants"]),
                    "different accepted encounter chains")
    return o


def numeric_bag(state):
    return sorted([k,v] for k,v in gates.native_bag(state).items())


def counts(state):
    return Counter(n for _,n in numeric_bag(state))


def same_floor_path(graph,start,goals,allowed,limit=65536):
    """Ordinary positive walk to an exact qualified stand, never a warp shortcut."""
    goals=frozenset(goals)
    require(goals and all(p.floor_id==start.floor_id and graph.is_valid_position(p)
                          and graph.active_warp_at(p) is None for p in goals),
            "different exact contact goals")
    if start in goals:return (),start,1
    queue=deque([start]);parents={start:None}
    while queue and len(parents)<limit:
        p=queue.popleft()
        for q in adjacent(graph,p):
            if q in parents or graph.active_warp_at(q) is not None or not allowed(p,q):continue
            if q in goals:return commands(parents,p,q),q,len(parents)
            parents[q]=(p,q);queue.append(q)
    raise ValueError("no bounded ordinary route to qualified stand")


def corridor_floors(spec,configs):
    """Read the verified entrance Floor list including its non-arithmetic terminal."""
    by={tuple(c["key"]):c for c in configs}
    entry=by[(gates.free.CREATE,spec["entry"])]
    exit_gate=by[(gates.free.CREATE,spec["exit"])]
    first=spec["first"]
    floors=entry["floor_list"]
    require(entry["kind"]=="entrance" and entry["position"][0]==spec["hall"]
            and entry["target"][0]==first and entry["delitem"]==f'{spec["external"]}*1'
            and exit_gate["kind"]=="exit" and exit_gate["target"][0]==spec["hall"]
            and floors==[*range(first,first+10),exit_gate["position"][0]],
            "different corridor entrance, itinerary or exit")
    return tuple(floors)


class Journey:
    def __init__(self,app,facade,pack,root,free_receipt,issuer_receipt):
        self.app,self.facade,self.pack=app,facade,pack
        self.graph=facade.coordinator.topology
        self.registry=facade.coordinator.occupancy_registry
        self.registry_before=dict(self.registry.objects)
        self.all_views=gates.views(root)
        self.gates=gates.Controller(facade,pack,gates.bindings(root,free_receipt["configurations"]),
                                    {k:self.all_views[k] for k in gates.ALL_IDS})
        self.issuer=issuer.Controller(facade,pack,issuer.source_bindings(root,issuer_receipt["scope"]),
                                      {k:self.all_views[k] for k in issuer.TICKETS})
        self.janken=janken.Controller(facade,pack,janken.sources(root),self.all_views[2751])
        self.base=tx.private_controller(root)
        self.quiz=quiz.WorldController(facade,pack,self.base._book,self.base._sites,self.base._views,
                                        quiz.bindings.source_sites(root),quiz.accepted_live())
        q_old=_accepted(QUIZ_WORLD,QUIZ_WORLD_BLOB)
        j_old=_accepted(JANKEN_WORLD,JANKEN_WORLD_BLOB)
        i_old=_accepted(ISSUER_WORLD,ISSUER_WORLD_BLOB)
        require(q_old["rounds_settled"]==44 and q_old["answers"]==398
                and j_old["modern_admissions"]==81 and j_old["controlled_hands"]==162
                and i_old["controls"]==102 and i_old["temporary_save_readbacks"]==30,
                "different isolated predecessor coverage")
        self.qold={r["floor"]:r for r in q_old["rows"] if r["mode"]=="threshold_met"}
        self.jold={r["floor"]:r for r in j_old["rows"] if r["selection"]==3 and r["draw"]==1}
        self.jstands={r["floor"]:[MapPosition(*p) for p in r["qualified_stands"]]
                      for r in j_old["live"]["contacts"]}
        self.qrows={r["floor"]:r for r in model.accepted_full()["rows"] if r["mode"]=="threshold_met"}
        self.qfirst={(r["floor"],r["answer_type"]):r for r in full.accepted_first()["rows"]}
        require(len(self.qold)==len(self.qrows)==22 and len(self.jold)==len(self.jstands)==9,
                "different old floor population")
        self.configs=free_receipt["configurations"]
        self.phase="initial"
        self.events=[]
        self.saves=0
        self.save_prefix="quiz-continuous"
        self.commands=0
        self.answers=0
        self.hands=0
        self.state=None

    def allowed(self,p,q):
        return collision(self.facade.coordinator,p,q).allowed

    def _idle(self):
        require(self.issuer.pending is None and self.gates.pending is None
                and self.quiz.save_allowed() and self.quiz._pending_key is None
                and self.janken.save_allowed() and self.janken.pending is None,
                "overlapping or incomplete interaction")

    def _save(self,label):
        from tools.stoneage_quest_first_counter_walk import readback
        self._idle()
        key=f"{self.save_prefix}-{self.spec['first']}-{self.saves}-{label}"
        previous=self.state
        self.state=readback(self.facade,key,previous)
        require(self.state==previous and dict(self.registry.objects)==self.registry_before,
                "different continuous readback or world")
        self.saves+=1

    def _visible(self,key):
        visible=quiz._visible(self.facade,self.pack,self.state,self.app.size)
        require(key in visible,"qualified owner not actually visible")
        return visible

    def _walk(self,path,goal,kind,expanded):
        self._idle()
        start=self.state
        self.state=walk(self.facade,start,path)
        require(self.state.player_position==goal
                and self.state.player_state==start.player_state and self.state.world_flags==start.world_flags
                and dict(self.registry.objects)==self.registry_before,"ordinary walk changed carried state")
        self.commands+=len(path)
        self.events.append(dict(kind=kind,source=quiz.bindings.xyz(start.player_position),
            destination=quiz.bindings.xyz(goal),commands=len(path),
            command_sha256=digest([quiz.bindings.xyz(p) for p in path]),expanded=expanded))

    def approach(self,stands):
        p=self.state.player_position
        path,q,expanded=same_floor_path(self.graph,p,stands,self.allowed)
        self._walk(path,q,"ordinary_approach",expanded)

    def transfer_floor(self,floor):
        p=self.state.player_position
        path,expanded,status=local_transfer_path(self.graph,p,floor,self.allowed)
        require(status=="REACHED" and path,"no bounded existing classic transfer")
        edge=self.graph.active_warp_at(path[-1])
        require(edge is not None and edge.time_token is None and edge.destination.floor_id==floor,
                "different final classic edge")
        self._walk(path,edge.destination,"classic_transfer",expanded)

    def purchase(self):
        self._idle()
        key=(issuer.original.CREATE,self.spec["seller"]);visible=self._visible(key)
        before=self.state;gold=before.player_state.character.fields["gold"]
        quote=self.issuer.open(key,before,visible)
        require(type(quote) is issuer.Prompt and quote.item==self.spec["external"],
                "different source purchase")
        same,second=self.issuer.confirm(key,before,visible,quote,True)
        require(same is before and type(second) is issuer.Prompt,"different purchase confirm")
        result,status=self.issuer.commit(key,before,visible,second)
        require(status=="purchased" and counts(result)==counts(before)+Counter({quote.item:1})
                and result.player_state.character.fields["gold"]==gold-quote.fee,
                "continuous purchase mismatch")
        self.state=result;self._save("purchase")
        self.events.append(dict(kind="purchase",key=list(key),item=quote.item,fee=quote.fee,
                                wallet_after=gold-quote.fee,after=numeric_bag(self.state)))

    def gate(self,key,kind,*,cleanup=(2751,2752,2754)):
        self._idle();self.approach(self.gates.stands(key));visible=self._visible(key)
        before=self.state;q=self.gates.open(key,before,visible)
        require(type(q) is gates.Quote,"different continuous gate quote")
        updated,status=self.gates.confirm(key,before,visible,q,True)
        want=counts(before)-Counter(item for _,item in q.debits)
        require(status=="transferred" and counts(updated)==want
                and updated.player_position==MapPosition(*q.target)
                and updated.player_state.character==before.player_state.character,
                "continuous atomic gate mismatch")
        if kind=="entrance":
            require([item for _,item in q.debits]==[self.spec["external"]],
                    "different purchased ticket debit")
        else:
            require(Counter(item for _,item in q.debits)==Counter(cleanup),
                    "different final cleanup")
        self.state=updated;self._save(kind)
        self.events.append(dict(kind=kind,key=list(key),destination=quiz.bindings.xyz(updated.player_position),
                                removed=[[slot+5,item] for slot,item in q.debits],after=numeric_bag(updated)))

    def quiz_contact(self,floor):
        self._idle();a=self.quiz
        key=a._sources[floor]["key"]
        self.approach([MapPosition(*p) for p in a._contacts[floor]["qualified_stands"]])
        return a,key,self._visible(key)

    def do_quiz(self,floor):
        a,key,visible=self.quiz_contact(floor)
        before=self.state;row=self.qrows[floor];expected=self.qold[floor]
        require(row["answer_count"]==expected["answers"],"different original success control")
        quote=a.open(key,before,visible)
        require(type(quote) is tx.Admission and quote.item==2752,"different continuous quiz ticket")
        draws=iter(model._inputs(row,self.qfirst[floor,row["first_kind"]]))
        source=lambda:next(draws)
        admitted,token=a.confirm(key,before,visible,quote,True,source)
        require(type(token) is tx.Turn and not a.save_allowed()
                and counts(admitted)==counts(before)-Counter({2752:1}),"different quiz admission")
        for step in row["steps"]:
            state=a._base._round
            require(type(token) is tx.Turn and state.shown.index==step["index"]
                    and state.shown.kind==step["kind"] and state.score==step["score_before"]
                    and digest(list(state.history))==step["history_sha256"],
                    "different continuous question control")
            if step["kind"]==4:
                right=self.base._book._questions[step["index"]][1][1]
                wrong=b"!" if right!=b"!" else b"?"
                require(right not in wrong,"unqualified text response fixture")
                response=(right if step["correct"] else wrong).decode("cp950","strict")
            else:
                response=state.shown.displayed if step["correct"] else (1 if state.shown.displayed!=1 else 2)
            same,token=a.answer(key,admitted,visible,token,response,source)
            require(same is admitted and a._base._round.score==step["score_after"],
                    "different continuous score")
            self.answers+=1
        require(type(token) is tx.Completion and token.passed and token.score==row["score"]
                and next(draws,None) is None and bool(token.reward)==expected["credited"]
                and token.reward==(2754 if floor==self.spec["first"] else None)
                and token.warp==tuple(expected["destination"]),
                "different accepted quiz settlement intent")
        updated,status=a.settle(key,admitted,visible,token)
        want=counts(admitted)+Counter({2754:1}) if token.reward else counts(admitted)
        require(status=="settled" and a.save_allowed() and counts(updated)==want
                and updated.player_position==MapPosition(*expected["destination"]),
                "different continuous quiz settlement")
        self.state=updated;self._save(f"quiz-{floor}")
        self.events.append(dict(kind="quiz",floor=floor,answers=row["answer_count"],
                score=token.score,history_sha256=row["history_sha256"],reward=token.reward,
                destination=expected["destination"],after=numeric_bag(updated)))

    def janken_contact(self,floor):
        self._idle();a=self.janken
        key=a.sources[floor]["key"];self.approach(self.jstands[floor])
        return a,key,self._visible(key)

    def do_janken(self,floor):
        a,key,visible=self.janken_contact(floor)
        before=self.state;expected=self.jold[floor]
        quote=a.open(key,before,visible)
        require(type(quote) is janken.Quote,"different continuous Janken quote")
        admitted,token=a.confirm(key,before,visible,quote,True)
        require(type(token) is janken.Hand and counts(admitted)==counts(before)-Counter({2751:1})
                and not a.save_allowed(),"different Janken admission")
        draws=iter((0,1));source=lambda:next(draws)
        same,tie=a.play(key,admitted,visible,token,3,source)
        require(same is admitted and type(tie) is janken.Hand and tie.ties==1,"different tie")
        same,finish=a.play(key,admitted,visible,tie,3,source)
        require(same is admitted and type(finish) is janken.Finish and finish.verdict=="win"
                and list(finish.target)==expected["destination"] and finish.action==expected["action"]
                and next(draws,None) is None,"different original winning intent")
        self.hands+=2
        updated,status=a.settle(key,admitted,visible,finish)
        require(status=="settled" and a.save_allowed() and updated.player_state==admitted.player_state
                and updated.player_position==MapPosition(*expected["destination"]),
                "different continuous Janken settlement")
        self.state=updated;self._save(f"janken-{floor}")
        self.events.append(dict(kind="janken",floor=floor,selection=3,draws=[0,1],ties=1,
                verdict=finish.verdict,destination=expected["destination"],after=numeric_bag(updated)))

    def enter(self,spec,bag):
        self.spec=spec
        floors=corridor_floors(spec,self.configs)
        key=(issuer.original.CREATE,spec["seller"])
        stands=self.issuer.stands(key)
        require(stands,"no qualified source issuer stand")
        self.state=issuer._wallet(gates.fixture(stands[0],spec["level"],bag,self.all_views),
                                  FIXTURE_GOLD)
        initial=self.state;first=spec["first"]
        initial_position=quiz.bindings.xyz(initial.player_position)
        initial_bytes=encode_local_runtime_session(initial)
        self.phase="purchase"
        self.purchase()
        self.phase="walk_to_entry_lobby"
        # The source geometry has a direct classic edge from 2020 to
        # 811 and from 4020 to 851. Do not invent a 2020->831 edge.
        require((self.state.player_position.floor_id,spec["hall"]) in ((2020,811),(4020,851)),
                "different exact seller lobby pair")
        self.transfer_floor(spec["hall"])
        self.phase="entrance"
        self.gate((gates.free.CREATE,spec["entry"]),"entrance")
        require(self.state.player_position.floor_id==first,"different branch entry")
        return floors,initial,initial_position,initial_bytes

    def advance(self,floor,next_floor):
        self.phase=f"round_{floor}"
        require(self.state.player_position.floor_id==floor,"different continuous floor")
        if floor in self.jold:self.do_janken(floor)
        else:self.do_quiz(floor)
        self.phase=f"classic_transfer_{floor}"
        self.transfer_floor(next_floor);self._save(f"floor-{next_floor}")

    def run(self,spec):
        floors,initial,initial_position,initial_bytes=self.enter(spec,FIXTURE_BAG)
        first=spec["first"]
        visited=[first]
        for floor,next_floor in zip(floors,floors[1:]):
            self.advance(floor,next_floor)
            visited.append(self.state.player_position.floor_id)
        self.phase="exit"
        self.gate((gates.free.CREATE,spec["exit"]),"exit")
        end=self.state
        fee=spec["level"]*(20 if spec["external"]==2755 else 40)
        require(tuple(visited)==floors and self.answers==33 and self.hands==6
                and self.saves==23 and counts(end)==Counter({2479:1})
                and end.player_state.character.fields["gold"]==FIXTURE_GOLD-fee
                and encode_local_runtime_session(initial)==initial_bytes,
                "different complete corridor accounting")
        self._idle();self.phase="complete"
        return dict(verified=True,branch=first,level=spec["level"],
                    start=initial_position,initial_bag=numeric_bag(initial),initial_gold=FIXTURE_GOLD,
                    visited_floors=visited,events=self.events,walk_commands=self.commands,
                    answers=self.answers,controlled_hands=self.hands,temporary_save_readbacks=self.saves,
                    final_position=quiz.bindings.xyz(end.player_position),final_bag=numeric_bag(end),
                    final_gold=end.player_state.character.fields["gold"])


def verify(app,facade,pack,workspace,root,free_receipt,issuer_receipt,corridor_world,internal_tickets):
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
    from tools.stoneage_map_world_desktop import SAVE_KEY
    _disposable_only(app,facade,workspace)
    require(free_receipt==issuer.accepted_free() and issuer_receipt==issuer.corridor.accepted_issuer(),
            "different original corridor/issuer receipts")
    require(corridor_world==tickets.accepted_corridor_world()
            and internal_tickets==accepted_internal_sources(),
            "different exact continuous predecessors")
    before=dict(facade.coordinator.occupancy_registry.objects);saved=facade.save_revision(SAVE_KEY)
    rows=[]
    for spec in BRANCHES:
        j=Journey(app,facade,pack,Path(root).resolve(),free_receipt,issuer_receipt)
        try:
            result=j.run(spec)
        except ValueError:
            # A directed path or admitted controller can still fail. Retain
            # numeric prefix instead of moving to a guessed replacement point.
            result=dict(verified=False,branch=spec["first"],phase=j.phase,events=j.events,
                        walk_commands=j.commands,answers=j.answers,controlled_hands=j.hands,
                        temporary_save_readbacks=j.saves,
                        position=None if j.state is None else quiz.bindings.xyz(j.state.player_position))
        require(dict(facade.coordinator.occupancy_registry.objects)==before
                and facade.save_revision(SAVE_KEY)==saved,"continuous trial changed existing world or save")
        rows.append(result)
    ok=all(r["verified"] for r in rows)
    require(len(rows)==3,"different branch population")
    if ok:
        require(sum(r["answers"] for r in rows)==99 and sum(r["controlled_hands"] for r in rows)==18
                and sum(r["temporary_save_readbacks"] for r in rows)==69
                and all(r["walk_commands"]>0 for r in rows),"different continuous total")
    kinds=Counter(e["kind"] for r in rows for e in r["events"])
    if ok:require(kinds["purchase"]==kinds["entrance"]==kinds["exit"]==3
                  and kinds["quiz"]==21 and kinds["janken"]==9,
                  "different actual continuous controller coverage")
    return dict(verified=ok,branches=rows,initial_position_fixtures=3,
                initial_wallet_level_fixtures=True,initial_internal_ticket_fixtures=True,
                successful_purchases=kinds["purchase"],successful_ingress=kinds["entrance"],
                successful_exits=kinds["exit"],quiz_rounds=kinds["quiz"],janken_rounds=kinds["janken"],
                answers=sum(r["answers"] for r in rows),controlled_hands=sum(r["controlled_hands"] for r in rows),
                temporary_save_readbacks=sum(r["temporary_save_readbacks"] for r in rows),
                walk_commands=sum(r["walk_commands"] for r in rows),
                position_replacement_between_rounds=False,
                controlled_answers=True,controlled_janken=True,actual_random_draw=False,
                actual_battle=False,actual_drop=False,natural_ticket_obtained=False,
                natural_route_verified=False,event_gate_executed=False,production_handler_enabled=False,
                player_save_modified=False,registry_modified=False,private_text_exported=False)
