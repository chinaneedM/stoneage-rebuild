import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_exchange_runtime as runtime
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,ItemTemplateId,MapPosition,PlayerState,PersistentPlayerState
from tools.stoneage_map_world_start import configure_expansion,quest_exchange_saves,quest_courier_saves,default_saves


class RuntimeExchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans=tuple(runtime.catalogue().values())
        cls.views={n:dict(name=f"测试物品{n}",image_alias=r["imagenumber"],raw_type=r["type"],
                          raw_level=r["level"],source_row_sha256=r["sha256"]) for n,r in runtime.item_sources().items()}

    def fixture(self,p):
        # Synthetic gate only for exercising the real typed session adapter.
        site=p.site
        gate=SimpleNamespace(seeds={site.key:object()},additions={},shared_appearances={})
        row=dict(key=site.key,role="ExChangeMan",indexed=True,floor=site.floor,x=site.x,y=site.y,
                 graphic=site.graphic,sections=[dict(number=p.ordinal+1,branch="ACCEPT",source_line=1)])
        pack=SimpleNamespace(live_gate=gate,quest_runtime_enabled=True,exchanges={site.key:row},present=True)
        pack.source_present=lambda key:pack.present and key in gate.seeds
        adapter=runtime.Runtime(pack,{site.key:(site,runtime._row_signature(row,site))},self.views)
        pack.quest_exchange_transactions=adapter
        inventory={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(n),
                        dict(self.views[n],ordinary_reference_only=True)) for i,n in enumerate(p.ids)}
        player=PersistentPlayerState(character=PlayerState(dict(level=1,gold=99,transmigrations=0)),
                                     inventory=inventory)
        session=LocalRuntimeSessionState(runtime.CONTRACT,"recovered25",1,
                                         MapPosition(site.floor,site.x+1,site.y),player)
        return pack,adapter,session,{site.key}

    def test_all_archived_plans_and_keyword_hold(self):
        self.assertEqual(len(self.plans),55)
        self.assertEqual(len({(p.script,p.ordinal) for p in self.plans}),14)
        self.assertEqual(sum(p.keyword!=0 for p in self.plans),6)
        self.assertEqual(len({(p.script,p.ordinal) for p in self.plans if p.keyword==0}),11)
        for p in self.plans:
            if p.keyword:
                pack,a,s,v=self.fixture(p)
                self.assertIsNone(a.open(pack,p.site.key,s,v))

    def test_all_nonkeyword_receipts_execute_on_existing_session_codec(self):
        for p in self.plans:
            if p.keyword:continue
            with self.subTest(site=p.site.key,ids=p.ids):
                pack,a,s,v=self.fixture(p)
                before=encode_local_runtime_session(s)
                first=a.open(pack,p.site.key,s,v)
                self.assertIsNotNone(first)
                same,second=a.respond(pack,p.site.key,s,v,first,4)
                self.assertIs(same,s)
                self.assertIsInstance(second,runtime.Prompt)
                updated,result=a.respond(pack,p.site.key,s,v,second,1)
                self.assertEqual(result,"settled")
                self.assertEqual(encode_local_runtime_session(s),before)
                self.assertEqual(tuple(x.template_id.value for _,x in sorted(updated.player_state.inventory.items())),p.requested)
                self.assertEqual(updated.player_state.character,s.player_state.character)
                self.assertEqual(updated.world_flags,s.world_flags)
                self.assertEqual(decode_local_runtime_session(encode_local_runtime_session(updated)),updated)
                self.assertEqual(a.respond(pack,p.site.key,s,v,second,1),(s,"stale"))

    def example(self):
        p=next(p for p in self.plans if not p.keyword)
        return p,self.fixture(p)

    def test_cancel_and_two_stages(self):
        p,(pack,a,s,v)=self.example()
        before=encode_local_runtime_session(s)
        q=a.open(pack,p.site.key,s,v)
        self.assertEqual(a.respond(pack,p.site.key,s,v,q,1),(s,"invalid_reply"))
        q=a.open(pack,p.site.key,s,v)
        self.assertEqual(a.respond(pack,p.site.key,s,v,q,8),(s,"cancelled"))
        q=a.open(pack,p.site.key,s,v)
        _,q2=a.respond(pack,p.site.key,s,v,q,4)
        self.assertEqual(a.respond(pack,p.site.key,s,v,q2,8),(s,"cancelled"))
        self.assertEqual(encode_local_runtime_session(s),before)

    def test_reload_and_new_window_invalidate(self):
        p,(pack,a,s,v)=self.example()
        q=a.open(pack,p.site.key,s,v)
        _,last=a.respond(pack,p.site.key,s,v,q,4)
        loaded=decode_local_runtime_session(encode_local_runtime_session(s))
        self.assertEqual(a.respond(pack,p.site.key,loaded,v,last,1),(loaded,"stale"))
        old=a.open(pack,p.site.key,s,v)
        a.open(pack,p.site.key,s,v)
        self.assertEqual(a.respond(pack,p.site.key,s,v,old,4),(s,"stale"))

    def test_live_npc_and_descriptor_drift(self):
        p,(pack,a,s,v)=self.example()
        q=a.open(pack,p.site.key,s,v)
        _,last=a.respond(pack,p.site.key,s,v,q,4)
        pack.present=False
        self.assertEqual(a.respond(pack,p.site.key,s,v,last,1),(s,"stale"))
        self.assertIsNone(a.open(pack,p.site.key,s,v))
        pack.present=True
        pack.exchanges[p.site.key]["graphic"]+=1
        self.assertIsNone(a.open(pack,p.site.key,s,v))

    def test_strict_actor_boundaries(self):
        p,(pack,a,s,v)=self.example()
        for fields in (dict(level=2,gold=99,transmigrations=0),dict(level=1,gold=10000000,transmigrations=0),
                       dict(level=1,gold=99,transmigrations=1),dict(level=1,gold=99,transmigrations=0,dead=True)):
            changed=replace(s,player_state=replace(s.player_state,character=PlayerState(fields)))
            self.assertIsNone(a.open(pack,p.site.key,changed,v))
        self.assertIsNone(a.open(pack,p.site.key,replace(s,world_flags=frozenset({"other-task"})),v))
        self.assertIsNone(a.open(pack,p.site.key,replace(s,player_position=MapPosition(p.site.floor,p.site.x+2,p.site.y)),v))
        self.assertIsNone(a.open(pack,p.site.key,s,set()))
        old=s.player_state.inventory[InventorySlot(0)]
        s.player_state.inventory[InventorySlot(0)]=replace(old,view=dict(old.view,quantity=2))
        self.assertIsNone(a.open(pack,p.site.key,s,v))

    def test_bad_source_descriptor_rejected(self):
        p,(pack,a,s,v)=self.example()
        views={n:dict(r) for n,r in self.views.items()}
        views[p.ids[0]]["source_row_sha256"]="false"
        with self.assertRaises(ValueError):
            runtime.Runtime(pack,{},views)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"wrong"
            path.write_bytes(b"not an original")
            with self.assertRaises(ValueError):
                runtime._private_views(path,path)

    def test_binding_fails_without_private_and_live_gate(self):
        with TemporaryDirectory() as tmp:
            pack=SimpleNamespace(live_gate=None,quest_runtime_enabled=True)
            with self.assertRaises(ValueError):
                runtime.bind(pack,tmp,tmp,tmp)
            self.assertFalse(hasattr(pack,"quest_exchange_transactions"))

    def test_candidate_save_isolation(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture"
            p.write_bytes(b"layout only")
            opts=dict(expansion_1067=True,expansion_carrier=p,expansion_first=p,expansion_residual=p,
                      npc_fixed_reference=True,quest_reference=p,quest_runtime=True,quest_exchange_runtime=True,
                      priority_ingress=None,saves=None)
            args=SimpleNamespace(**opts)
            self.assertTrue(configure_expansion(args))
            self.assertEqual(args.saves,quest_exchange_saves())
            self.assertNotEqual(args.saves,quest_courier_saves())
            self.assertNotEqual(args.saves,default_saves())
            with self.assertRaises(ValueError):
                configure_expansion(SimpleNamespace(**dict(opts,quest_runtime=False)))
            with self.assertRaises(ValueError):
                configure_expansion(SimpleNamespace(**dict(opts,saves=quest_courier_saves())))
