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
from tools.stoneage_character_npc_live_visual import LiveVisualGate
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_map_world_desktop import MapWorldDesktop,SAVE_KEY
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import LocalRuntimeSaveSnapshot,build_local_runtime_occupancy_delta,encode_local_runtime_save,decode_local_runtime_save
from hashlib import sha256


class RuntimeExchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans=tuple(runtime.catalogue().values())
        cls.views={n:dict(name=f"测试物品{n}",image_alias=r["imagenumber"],raw_type=r["type"],
                          raw_level=r["level"],source_row_sha256=r["sha256"]) for n,r in runtime.item_sources().items()}

    def fixture(self,p,*,with_keywords=False):
        # Explicit synthetic participants, using the real live registry/gate.
        site=p.site
        registry=RuntimeDynamicOccupancyRegistry()
        obj=registry.register_character(object_id="fixture:"+site.block_sha,position=MapPosition(site.floor,site.x,site.y),
                                        overable=False,provenance=site.block_sha)
        gate=LiveVisualGate({},lambda:registry)
        gate.additions[site.key]=obj
        row=dict(key=site.key,role="ExChangeMan",indexed=True,floor=site.floor,x=site.x,y=site.y,
                 graphic=site.graphic,sections=[dict(number=p.ordinal+1,branch="ACCEPT",source_line=1)])
        pack=SimpleNamespace(live_gate=gate,quest_runtime_enabled=True,exchanges={site.key:row},registry=registry)
        pack.source_present=gate.allows
        # Synthetic literals for this regression only; no original words are
        # included in public tests or outputs.
        words={site.key:{1:"fixture-a",2:"fixture-b",3:"fixture-c"}} if with_keywords else None
        adapter=runtime.Runtime(pack,{site.key:(site,runtime._row_signature(row,site))},self.views,keywords=words)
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
        obj=pack.live_gate.additions[p.site.key]
        pack.registry.remove(obj.object_id)
        self.assertEqual(a.respond(pack,p.site.key,s,v,last,1),(s,"stale"))
        self.assertIsNone(a.open(pack,p.site.key,s,v))
        pack.registry.upsert(obj)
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

    def test_equal_numbers_with_wrong_types_never_authorize_a_debit(self):
        for p in self.plans:
            pack, adapter, state, visible = self.fixture(p, with_keywords=bool(p.keyword))
            key = p.site.key
            word = ("fixture-a", "fixture-b", "fixture-c")[p.keyword-1] if p.keyword else None
            slot = InventorySlot(0)
            original = state.player_state.inventory[slot]
            for field in ("image_alias", "raw_type", "raw_level"):
                with self.subTest(site=key, field=field):
                    first = adapter.open(pack, key, state, visible, keyword=word)
                    _, last = adapter.respond(pack, key, state, visible, first, 4)
                    invalid = dict(original.view)
                    invalid[field] = float(original.view[field])
                    self.assertEqual(invalid, original.view)
                    state.player_state.inventory[slot] = replace(original, view=invalid)
                    before = encode_local_runtime_session(state)
                    self.assertEqual(adapter.respond(pack, key, state, visible, last, 1), (state, "stale"))
                    self.assertIsNone(adapter.open(pack, key, state, visible, keyword=word))
                    self.assertEqual(encode_local_runtime_session(state), before)
                    state.player_state.inventory[slot] = original
        p, (pack, adapter, state, visible) = self.example()
        for field, value in (("dead", 0), ("battle_mode", False), ("battle_mode", 0.0)):
            fields = dict(state.player_state.character.fields)
            fields[field] = value
            player = replace(state.player_state, character=PlayerState(fields))
            self.assertIsNone(adapter.open(pack, p.site.key, replace(state, player_state=player), visible))
        state.player_state.dead_pet_count = False
        self.assertIsNone(adapter.open(pack, p.site.key, state, visible))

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

    def test_six_keyword_transactions_only_with_bound_exact_text(self):
        for p in self.plans:
            if not p.keyword:continue
            pack,a,s,v=self.fixture(p,with_keywords=True)
            self.assertTrue(a.needs_keyword(pack,p.site.key,s,v))
            word=("fixture-a","fixture-b","fixture-c")[p.keyword-1]
            for wrong in (None,p.keyword," "+word,word.upper(),"unknown"):
                self.assertIsNone(a.open(pack,p.site.key,s,v,keyword=wrong))
            q=a.open(pack,p.site.key,s,v,keyword=word)
            self.assertIsNotNone(q)
            self.assertEqual(q.quote.plan,p)
            _,last=a.respond(pack,p.site.key,s,v,q,4)
            updated,status=a.respond(pack,p.site.key,s,v,last,1)
            self.assertEqual(status,"settled")
            self.assertEqual(tuple(x.template_id.value for _,x in sorted(updated.player_state.inventory.items())),p.requested)

    def test_private_keyword_parser_rejects_wrong_order_and_duplicate(self):
        # Fixture bytes reproduce the observed control shape, not source text.
        raw=b"TYPE:MESSAGE\nEventEnd\n"+b"".join(
            b"TYPE:ACCEPT\nKeyWord:fixture-"+bytes([letter])+b"\nEventEnd\n" for letter in b"abc")
        blocks={(runtime.SINK,i):dict(raw_type="ACCEPT",source_type_line=3+(i-1)*3) for i in (1,2,3)}
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture"
            path.write_bytes(raw)
            self.assertEqual(runtime._keywords(path,raw,blocks),{1:"fixture-a",2:"fixture-b",3:"fixture-c"})
            wrong=dict(blocks)
            wrong[runtime.SINK,1]=blocks[runtime.SINK,2]
            with self.assertRaises(ValueError):
                runtime._keywords(path,raw,wrong)
            duplicate=raw.replace(b"fixture-b",b"fixture-a")
            path.write_bytes(duplicate)
            with self.assertRaises(ValueError):
                runtime._keywords(path,duplicate,blocks)

    def test_rebound_and_occupied_source_identity_refused(self):
        p,(pack,a,s,v)=self.example()
        site=p.site
        q=a.open(pack,site.key,s,v)
        _,last=a.respond(pack,site.key,s,v,q,4)
        obj=pack.live_gate.additions[site.key]
        other=pack.registry.register_character(object_id="other",position=obj.position,
                                                overable=False,provenance=obj.provenance)
        self.assertEqual(a.respond(pack,site.key,s,v,last,1),(s,"stale"))
        self.assertIsNone(a.open(pack,site.key,s,v))
        pack.registry.remove(obj.object_id)
        pack.live_gate.additions[site.key]=other
        self.assertTrue(pack.source_present(site.key))
        self.assertIsNone(a.open(pack,site.key,s,v))

    def test_desktop_modal_and_atomic_temporary_save(self):
        from unittest.mock import Mock
        from tools.stoneage_local_runtime_save import restore_local_runtime_occupancy_registry
        for p in (next(p for p in self.plans if not p.keyword),next(p for p in self.plans if p.keyword)):
            pack,a,s,v=self.fixture(p,with_keywords=bool(p.keyword))
            app=object.__new__(MapWorldDesktop)
            app.ready=True;app.session=s;app.npc_visuals=pack;app.npc_visible_keys=v
            app.root=object();app.canvas=Mock();app.status=Mock();app.summary=Mock()
            app._position_label=lambda:"测试位置"
            app.dirty=False
            key=p.site.key
            def snapshot(session):
                return LocalRuntimeSaveSnapshot(session,build_local_runtime_occupancy_delta(
                    registry=pack.registry,initial_occupancy=None))
            with TemporaryDirectory() as tmp:
                store=LocalFilesystemPersistenceStore(Path(tmp))
                store.save(SAVE_KEY,encode_local_runtime_save(snapshot(s)))
                original=store.load(SAVE_KEY)
                # Real save codec and filesystem store, bounded facade test
                # double. No private original map stack is asserted here.
                app.facade=SimpleNamespace(save_revision=lambda k:sha256(store.load(k).encode()).hexdigest(),
                    pending_save_revision=lambda session:sha256(encode_local_runtime_save(snapshot(session)).encode()).hexdigest(),
                    save_game=lambda k,session:store.save(k,encode_local_runtime_save(snapshot(session))))
                app.revision=app.facade.save_revision(SAVE_KEY)
                word=("fixture-a","fixture-b","fixture-c")[p.keyword-1] if p.keyword else None
                with patch("tools.stoneage_map_world_desktop.simpledialog.askstring",return_value=word), \
                        patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=[True,False]) as ask:
                    app._open_original_exchange(key)
                    self.assertEqual(ask.call_count,2)
                self.assertIs(app.session,s)
                self.assertFalse(app.dirty)
                self.assertEqual(store.load(SAVE_KEY),original)
                def removed(*args,**kwargs):
                    obj=pack.live_gate.additions[key]
                    pack.registry.remove(obj.object_id)
                    return True
                with patch("tools.stoneage_map_world_desktop.simpledialog.askstring",return_value=word), \
                        patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as ask:
                    # Change presence during the second modal, not before it.
                    def during(*args,**kwargs):
                        if ask.call_count==2:return removed()
                        return True
                    ask.side_effect=during
                    app._open_original_exchange(key)
                self.assertIs(app.session,s)
                self.assertFalse(app.dirty)
                self.assertEqual(store.load(SAVE_KEY),original)
                pack.registry.upsert(pack.live_gate.additions[key])
                with patch("tools.stoneage_map_world_desktop.simpledialog.askstring",return_value=word), \
                        patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                    app._open_original_exchange(key)
                self.assertTrue(app.dirty)
                self.assertIsNot(app.session,s)
                self.assertEqual(store.load(SAVE_KEY),original)
                app.save()
                self.assertFalse(app.dirty)
                loaded=decode_local_runtime_save(store.load(SAVE_KEY),expected_contract_id=runtime.CONTRACT,
                                                 expected_world_profile="recovered25")
                self.assertEqual(loaded.session,app.session)
                self.assertEqual(restore_local_runtime_occupancy_registry(delta=loaded.occupancy,
                    initial_occupancy=None).objects,pack.registry.objects)
                self.assertEqual(tuple(x.template_id.value for _,x in sorted(loaded.session.player_state.inventory.items())),p.requested)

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
