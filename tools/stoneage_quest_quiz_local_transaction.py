"""Isolated modern quiz inventory transaction and save guard.

Use the already accepted immutable local quiz model. This is not a live NPC
binding: source coordinates are checked, but the actual occupancy and
destination admission must still be wired to the unified desktop runtime.
Do not save, teleport, invoke native services, or grant a ticket here.
"""
from dataclasses import dataclass, field, replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_quiz_local_model as model
from tools import stoneage_quest_quiz_full_round as full
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked, EXPECTED
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_in_progress import restriction
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, encode_local_runtime_session, decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot, InventoryItem, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState
from tools.stoneage_local_runtime_save import LocalRuntimeSaveSnapshot, build_local_runtime_occupancy_delta, encode_local_runtime_save, decode_local_runtime_save
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry

ARCHIVE="STONEAGE-QUEST-QUIZ-LOCAL-MODEL-20261231.json"
ARCHIVE_BLOB="e4359e6ba83daaecf85e760b2675a78570591bde"
ITEM_SOURCE="STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-25-QUIZ-ITEM-ROLE-R1.json"
ITEM_BLOB="781f9de204d11c2181e28b0c9dbd3a44ca2e837e"
ITEM_IDS=(2752,2753,2754,2759)
VIEW_KEYS=("name","image_alias","raw_type","raw_level","source_row_sha256")
TAG="quest_quiz_reference_only"
INPUT_TAGS=(*exchange.VIEW_KEYS,TAG)


def accepted_model():
    r=n._load(ARCHIVE,ARCHIVE_BLOB)
    o=r["observation"]
    old=model.accepted_full()
    require(r["workflow_conclusion"]=="success" and o["verified"] and o["answers"]==398
            and len(o["rounds"])==44 and len(old["rows"])==44
            and all((a["floor"],a["mode"],a["answers"],a["score"],a["history_sha256"],a["boundary"][0])
                ==(b["floor"],b["mode"],b["answer_count"],b["score"],b["history_sha256"],b["status"])
                for a,b in zip(o["rounds"],old["rows"],strict=True))
            and not any(o[k] for k in ("production_handler_enabled","question_text_exported",
                      "save_modified","actual_ticket_consumed","actual_reward","actual_warp")),
            "different accepted local model")
    return o


def private_views(root):
    """Read exact configured item rows; retain names only in private memory."""
    root=Path(root).resolve()
    exchange.check_setup(checked(root,"setup.cf",EXPECTED["setup.cf"]))
    raw=checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"])
    items,count=exchange.parse_items(raw)
    require(len(items)==count==13252,"different configured item count")
    source=n._load(ITEM_SOURCE,ITEM_BLOB)
    pairs={item:record for item,record in source["item01_source_joins"] if item in ITEM_IDS}
    require(set(pairs)==set(ITEM_IDS),"missing quiz item identity")
    result={}
    for item in ITEM_IDS:
        row=pairs[item]
        _,_,body,cells=items[item]
        ix=exchange.INDEX
        require(row[0]==item and row[1]==row[2]==sha256(body).hexdigest()
                and row[3]==row[4] and not row[-1]
                and not any(cells[ix[k]] for k in ("initfunc","upinums","campile")),
                "unqualified quiz item unit")
        nums={k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level")
              if cells[ix[k]].isdigit()}
        require(nums==dict(id=item,imagenumber=row[3],type=16,level=0),
                "different quiz item descriptors")
        name=cells[ix["name"]].decode("cp950","strict").strip()
        require(bool(name),"missing quiz item name")
        result[item]=dict(name=name,image_alias=nums["imagenumber"],raw_type=16,
                          raw_level=0,source_row_sha256=row[1])
    return result


@dataclass(frozen=True)
class Site:
    floor:int
    x:int
    y:int
    source_sha256:str


@dataclass(frozen=True,eq=False)
class Admission:
    site:Site
    slot:int
    item:int
    revision:str


@dataclass(frozen=True,eq=False)
class Turn:
    view:model.QuestionView=field(repr=False)


@dataclass(frozen=True,eq=False)
class Completion:
    score:int
    passed:bool
    reward:int|None
    credit_slot:int|None
    warp:tuple|None
    requires_reward_success:bool
    message:str|None=field(repr=False)


def numeric_intent(token):
    """Keep the receipt JSON-native before exact comparison, not only after print."""
    require(type(token) is Completion,"unqualified completion receipt")
    return dict(reward_intent=token.reward,prospective_reward_slot=token.credit_slot,
                warp_intent=None if token.warp is None else list(token.warp))


def _view_ok(actual,expected):
    return (all(type(actual.get(k)) is type(v) for k,v in expected.items())
            and any(actual==dict(expected,**{tag:True}) and actual.get(tag) is True for tag in INPUT_TAGS))


def _actor_ok(session):
    if (type(session) is not LocalRuntimeSessionState
            or session.contract_id!=exchange.CONTRACT or session.world_profile!="recovered25"
            or session.world_flags or restriction(session)):
        return False
    p=session.player_state
    if (p.character is None or p.equipment or p.pets or p.default_pet_slot is not None
            or type(p.dead_pet_count) is not int or p.dead_pet_count!=0):
        return False
    f=p.character.fields
    if (f.get("dead",False) is not False or type(f.get("battle_mode",0)) is not int
            or f.get("battle_mode",0)!=0):
        return False
    return all(type(slot) is InventorySlot and 0<=slot.value<15
               and type(item) is InventoryItem and item.slot==slot
               and type(item.template_id) is ItemTemplateId and type(item.template_id.value) is int
               for slot,item in p.inventory.items())


def _changed_bag(session,*,debit=None,credit=None,view=None):
    """Exactly one requested unit mutation in a detached canonical session."""
    require((debit is None)!=(credit is None),"ambiguous bag change")
    old=encode_local_runtime_session(session)
    original=session.player_state
    clone=exchange.clone_transaction_state(original)
    if debit is not None:
        slot,item=debit
        key=InventorySlot(slot)
        require(clone.inventory[key].template_id.value==item,"different debit item")
        del clone.inventory[key]
    else:
        slot,item=credit
        key=InventorySlot(slot)
        require(key not in clone.inventory and view is not None,"occupied reward slot")
        clone.inventory[key]=InventoryItem(key,ItemTemplateId(item),dict(view,**{TAG:True}))
    updated=replace(session,player_state=clone)
    restored=decode_local_runtime_session(encode_local_runtime_session(updated),
        expected_contract_id=session.contract_id,expected_world_profile=session.world_profile)
    require(restored==updated and old==encode_local_runtime_session(session)
            and replace(clone,inventory=original.inventory)==original
            and replace(updated,player_state=original)==session,
            "unexpected quiz transaction or codec effect")
    return updated


class Controller:
    """Single active isolated round. Prompts are identity-bound, never reusable."""

    def __init__(self,book,sites,views):
        require(type(book) is model.Book and set(sites)==set(book.rules)
                and set(views)==set(ITEM_IDS),"unqualified isolated quiz binding")
        for floor,site in sites.items():
            require(type(site) is Site and site.floor==floor
                    and site.source_sha256==book.rules[floor].source_sha256
                    and type(site.x) is int and type(site.y) is int,
                    "different source site")
        for view in views.values():
            require(set(view)==set(VIEW_KEYS) and type(view["name"]) is str
                    and bool(view["name"]) and type(view["image_alias"]) is int
                    and type(view["raw_type"]) is int and view["raw_type"]==16
                    and type(view["raw_level"]) is int and view["raw_level"]==0
                    and type(view["source_row_sha256"]) is str,
                    "unqualified private item view")
        self._book=book
        self._sites=MappingProxyType(dict(sites))
        self._views=MappingProxyType({i:MappingProxyType(dict(v)) for i,v in views.items()})
        self._pending,self._pending_session=None,None
        self._round,self._session,self._revision,self._token=None,None,None,None

    def _ticket(self,session):
        if not _actor_ok(session):
            return None
        pos=session.player_position
        site=self._sites.get(pos.floor_id)
        if (site is None or type(pos.x) is not int or type(pos.y) is not int
                or abs(pos.x-site.x)+abs(pos.y-site.y)!=1):
            return None
        ticket=self._book.rules[site.floor].entry_item
        for slot,item in sorted(session.player_state.inventory.items()):
            if item.template_id.value!=ticket:
                continue
            # Original consumes the first matching ID. Refuse an unknown unit
            # at that first slot instead of silently consuming a later one.
            return (site,slot.value,ticket) if _view_ok(dict(item.view),self._views[ticket]) else None
        return None

    def open(self,session):
        if self._round is not None:
            return None
        self._pending,self._pending_session=None,None
        candidate=self._ticket(session)
        if candidate is None:
            return None
        self._pending=Admission(*candidate,exchange.revision(session))
        self._pending_session=session
        return self._pending

    def _live(self,session,token):
        return (self._round is not None and session is self._session and token is self._token
                and exchange.revision(session)==self._revision and _actor_ok(session))

    def _clear(self):
        self._round,self._session,self._revision,self._token=None,None,None,None

    def _finish_token(self,session,round_state):
        settled=self._book.settlement(round_state)
        slot=None
        if settled.reward is not None:
            slot=next((i for i in range(15) if InventorySlot(i) not in session.player_state.inventory),None)
        return Completion(settled.score,settled.passed,settled.reward,slot,settled.warp,
                          settled.requires_reward_success,settled.message)

    def confirm(self,session,quote,approved,source):
        pending,original=self._pending,self._pending_session
        self._pending,self._pending_session=None,None
        if (pending is None or quote is not pending or session is not original
                or self._round is not None or exchange.revision(session)!=pending.revision
                or self._ticket(session)!=(pending.site,pending.slot,pending.item)):
            return session,"stale"
        if approved is not True:
            return session,"cancelled"
        # No debit is constructed until the first question has succeeded.
        round_state=self._book.begin(pending.site.floor,source)
        token=Turn(self._book.present(round_state))
        updated=_changed_bag(session,debit=(pending.slot,pending.item))
        rev=exchange.revision(updated)
        self._round,self._session,self._revision,self._token=round_state,updated,rev,token
        return updated,token

    def answer(self,session,token,response,source):
        if not self._live(session,token) or type(token) is not Turn or self._round.done:
            return session,"stale"
        updated=self._book.advance(self._round,response,source)
        new=self._finish_token(session,updated) if updated.done else Turn(self._book.present(updated))
        self._round,self._token=updated,new
        return session,new

    def settle(self,session,token):
        if not self._live(session,token) or type(token) is not Completion or not self._round.done:
            return session,"stale"
        want=self._finish_token(session,self._round)
        require(vars(want)==vars(token),"different completion intent")
        if token.reward is not None and token.credit_slot is None:
            return session,"reward_held"
        if token.warp is not None:
            # A numeric original warp request is NOT a verified landing.
            # Hold the complete transaction (including any prospective
            # reward) until a later unified live topology/occupancy gate.
            return session,"warp_held"
        updated=session
        if token.reward is not None:
            updated=_changed_bag(session,credit=(token.credit_slot,token.reward),
                                 view=self._views[token.reward])
        self._clear()
        return updated,"settled"

    def cancel(self,session,token):
        # Source callback cancels an active question, not a completed result.
        # Retain the admitted ticket debit; no refund is invented.
        if not self._live(session,token) or type(token) is not Turn or self._round.done:
            return session,"stale"
        self._clear()
        return session,"cancelled"

    def save_allowed(self):
        # Modern policy: transient sessions and held settlements are not
        # serialised into the existing save schema. The future desktop
        # adapter must call this guard before save/load or movement.
        return self._round is None


def private_controller(root):
    book=model.load(root)
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    sites={c["floor"]:Site(c["floor"],*c["site"],c["source_sha256"]) for c in evidence["configurations"]}
    return Controller(book,sites,private_views(root))


def _fixture(controller,floor,ticket_slot):
    site=controller._sites[floor]
    item=controller._book.rules[floor].entry_item
    other=2753 if item==2752 else 2752
    inventory={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(v),
                    dict(controller._views[v],ordinary_reference_only=True))
                    for i,v in ((ticket_slot,item),(7,other))}
    player=PersistentPlayerState(character=PlayerState(dict(level=1,gold=99,transmigrations=0)),
                                 inventory=inventory)
    return LocalRuntimeSessionState(exchange.CONTRACT,"recovered25",1,
                                    MapPosition(floor,site.x,site.y+1),player)


def private_check(root,modern):
    """Execute every accepted round using actual modern session values.

    Only synthetic participants enter the transaction. Test actual R2 codec
    and filesystem I/O in a new temporary directory; never user save keys.
    """
    require(modern==accepted_model(),"different accepted modern model replay")
    original=model.accepted_full()
    first=full.accepted_first()
    by_first={(r["floor"],r["answer_type"]):r for r in first["rows"]}
    controller=private_controller(root)
    rows=[]
    registry=RuntimeDynamicOccupancyRegistry()
    occupancy=build_local_runtime_occupancy_delta(registry=registry,initial_occupancy=None)
    with TemporaryDirectory(prefix="stoneage-quiz-isolated-") as tmp:
        store=LocalFilesystemPersistenceStore(Path(tmp))
        def payload(session):
            return encode_local_runtime_save(LocalRuntimeSaveSnapshot(session,occupancy))
        for i,(row,comparison) in enumerate(zip(original["rows"],modern["rounds"],strict=True)):
            # A held round is never disposed from a live adapter. Each
            # independent test receives a new controller over the same book.
            a=Controller(controller._book,controller._sites,controller._views)
            ticket_slot=0 if row["mode"]=="threshold_met" else 14
            start=_fixture(a,row["floor"],ticket_slot)
            original_payload=payload(start)
            key=f"before-{i}"
            store.save(key,original_payload)
            baseline=by_first[row["floor"],row["first_kind"]]
            draws=iter(model._inputs(row,baseline))
            source=lambda:next(draws)
            quote=a.open(start)
            require(quote is not None and quote.slot==ticket_slot,"different admission quote")
            admitted,token=a.confirm(start,quote,True,source)
            require(type(token) is Turn and not a.save_allowed()
                    and a.confirm(start,quote,True,source)==(start,"stale")
                    and InventorySlot(ticket_slot) not in admitted.player_state.inventory
                    and len(admitted.player_state.inventory)==1
                    and admitted.player_state.inventory[InventorySlot(7)]==start.player_state.inventory[InventorySlot(7)]
                    and payload(start)==original_payload,"different ticket debit")
            for step in row["steps"]:
                state=a._round
                require(type(token) is Turn and state.shown.index==step["index"]
                        and state.shown.kind==step["kind"] and state.score==step["score_before"]
                        and digest(list(state.history))==step["history_sha256"],"different transaction question")
                if step["kind"]==4:
                    right=a._book._questions[step["index"]][1][1]
                    wrong=b"!" if right!=b"!" else b"?"
                    require(right not in wrong,"unqualified incorrect control")
                    response=(right if step["correct"] else wrong).decode("cp950","strict")
                else:
                    response=state.shown.displayed if step["correct"] else (1 if state.shown.displayed!=1 else 2)
                same,new=a.answer(admitted,token,response,source)
                require(same is admitted and a._round.score==step["score_after"]
                        and a.answer(admitted,token,response,source)==(admitted,"stale"),
                        "different score or replayed question")
                token=new
            require(type(token) is Completion and next(draws,None) is None
                    and token.score==comparison["score"] and not a.save_allowed(),
                    "different settlement intent")
            boundary=["before_reward",token.reward] if token.reward is not None else (
                ["before_warp",*token.warp] if token.warp is not None else ["return"])
            require(boundary==comparison["boundary"],"different original terminal intent")
            updated,status=a.settle(admitted,token)
            readback=False
            if token.warp is not None:
                require(status=="warp_held" and updated is admitted and not a.save_allowed()
                        and a.settle(admitted,token)==(admitted,"warp_held"),
                        "unqualified warp or reward release")
            else:
                require(status=="settled" and a.save_allowed()
                        and a.settle(admitted,token)==(admitted,"stale"),
                        "different terminal consumption")
                wanted={InventorySlot(7):start.player_state.inventory[InventorySlot(7)]}
                if token.reward is not None:
                    wanted[InventorySlot(token.credit_slot)]=InventoryItem(InventorySlot(token.credit_slot),
                        ItemTemplateId(token.reward),dict(a._views[token.reward],**{TAG:True}))
                require(updated.player_state.inventory==wanted,"different settled bag")
                store.save(f"after-{i}",payload(updated))
                readback=decode_local_runtime_save(store.load(f"after-{i}"),
                    expected_contract_id=exchange.CONTRACT,expected_world_profile="recovered25")==LocalRuntimeSaveSnapshot(updated,occupancy)
                require(readback,"different saved settlement")
            require(store.load(key)==original_payload and payload(start)==original_payload
                    and updated.player_position==start.player_position,"changed original save or location")
            rows.append(dict(floor=row["floor"],mode=row["mode"],answers=row["answer_count"],
                             ticket_slot=ticket_slot,ticket_debited=True,**numeric_intent(token),
                             status=status,credited=token.reward is not None and status=="settled",
                             readback=readback,prior_save_unchanged=True))
    require(len(rows)==44 and sum(r["answers"] for r in rows)==398
            and sum(r["status"]=="warp_held" for r in rows)==36
            and sum(r["credited"] for r in rows)==1 and sum(r["readback"] for r in rows)==8,
            "different isolated transaction coverage")
    return dict(verified=True,rows=rows,answers=398,admissions=44,reward_intents=4,
                warp_held=36,completed=8,credited=1,temporary_save_readbacks=8,
                production_handler_enabled=False,live_npc_bound=False,actual_ticket_consumed=False,
                actual_reward=False,actual_warp=False,player_save_modified=False,
                question_text_exported=False)
