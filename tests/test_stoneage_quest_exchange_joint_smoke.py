"""Public receipt-gate controls; not a private source acceptance claim."""
import unittest
from collections import Counter
from tools import stoneage_quest_exchange_joint_smoke as joint


def fixture():
    plans=joint.plans()
    held={p.site.key for p in plans if p.keyword}
    cases=[]
    for i,p in enumerate(plans):
        status="held_private_binding" if p.site.key in held else "settled_and_reloaded"
        row=dict(case=i,script=p.script,ordinal=p.ordinal,section=p.section,site=list(p.site.key),
                 keyword_required=bool(p.keyword),input_ids=list(p.ids),result=status)
        if status=="settled_and_reloaded":
            row.update(cancelled=2,keyword_refusals=2 if p.keyword else 0,removed_npc_refused=True)
        cases.append(row)
    count=Counter(r["result"] for r in cases)
    binding=dict(bound_sites=len({p.site.key for p in plans}-held),held_sites=len(held),
                 bound_cases=55-count["held_private_binding"],keyword_cases_bound=0,keyword_cases_held=6)
    return dict(schema="stoneage.quest.exchange.private-joint.r1",binding=binding,
                cases=cases,results=dict(count),**joint.LIMITS)


class JointReceiptGate(unittest.TestCase):
    def test_preserves_held_cases(self):
        report=fixture()
        summary=joint.validate_receipt(report)
        self.assertEqual(summary["cases"],55)
        self.assertEqual(summary["settled_sections"],11)
        self.assertEqual(summary["settled_keyword_cases"],0)
        self.assertEqual(summary["settled_sites"],summary["binding"]["bound_sites"])
        self.assertEqual(summary["results"],{"settled_and_reloaded":49,"held_private_binding":6})
        self.assertEqual(summary["binding"]["keyword_cases_held"],6)

    def test_rejects_private_or_native_fields(self):
        for target in ("root","row","binding"):
            r=fixture()
            box=r if target=="root" else r["cases"][0] if target=="row" else r["binding"]
            box["private_word"]="synthetic"
            with self.assertRaises(ValueError):
                joint.validate_receipt(r)
        r=fixture();r["native_callback"]=True
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)

    def test_rejects_wrong_or_reordered_cases(self):
        r=fixture()
        r["cases"][0],r["cases"][1]=r["cases"][1],r["cases"][0]
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
        r=fixture();r["cases"][0]["input_ids"].append(1)
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)

    def test_rejects_fake_success_and_changed_totals(self):
        r=fixture();r["results"]["settled_and_reloaded"]+=1
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
        r=fixture();r["binding"]["bound_cases"]+=1
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
        r=fixture()
        row=next(x for x in r["cases"] if x["result"]=="settled_and_reloaded")
        row["removed_npc_refused"]=False
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)


class CrossSiteSaveFixtures(unittest.TestCase):
    """Synthetic actors, labels, topology and canvas. Real R2 files and handlers.

    Nothing returned by this test fixture is published as source acceptance.
    """
    def setUp(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import Mock
        from tools.stoneage_local_application_facade import LocalApplicationFacade
        from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
        from tools.stoneage_character_npc_live_visual import LiveVisualGate
        from tests.test_stoneage_quest_exchange_runtime import RuntimeExchange

        self.workspace=TemporaryDirectory()
        directory=self.enterContext(self.workspace)
        RuntimeExchange.setUpClass()
        fixture_builder=RuntimeExchange()
        self.rows=joint.plans()
        self.pairs=joint._handoff_pairs(self.rows)
        sites={};words={};objects={};exchanges={}
        for p in self.rows:
            if p.site.key in sites:
                continue
            pack,adapter,base,_=fixture_builder.fixture(p,with_keywords=bool(p.keyword))
            sites.update(adapter._sites)
            words.update(adapter._words)
            objects.update(pack.live_gate.additions)
            exchanges.update(pack.exchanges)
        stack=SimpleNamespace(
            profile=SimpleNamespace(contract_id=base.contract_id,runtime_world_profile=base.world_profile),
            world_adapter=SimpleNamespace(topology=SimpleNamespace(is_valid_position=lambda pos:True)),
            create_fresh_start=lambda ordinal:SimpleNamespace(
                contract_id=base.contract_id,world_profile=base.world_profile,hometown_ordinal=ordinal,
                position=base.player_position,player_state=base.player_state))
        store=joint.LocalFilesystemPersistenceStore(directory)
        coordinator=LocalRuntimeSessionCoordinator(stack,store)
        self.facade=LocalApplicationFacade(coordinator,initial_reference_objects=tuple(objects.values()))
        gate=LiveVisualGate({},lambda:coordinator.occupancy_registry)
        gate.additions.update(objects)
        self.pack=SimpleNamespace(live_gate=gate,source_present=gate.allows,quest_runtime_enabled=True,
                                 exchanges=exchanges,draw=lambda canvas,point,*args:[
                                     k for k,o in objects.items() if o.position==point])
        self.runtime=joint.exchange.Runtime(self.pack,sites,fixture_builder.views,keywords=words)
        self.pack.quest_exchange_transactions=self.runtime
        app=self.app=object.__new__(joint.MapWorldDesktop)
        app.npc_visuals=self.pack;app.root=object();app.facade=self.facade
        class Variable:
            value = ""
            def set(self, value):
                self.value = value
            def get(self):
                return self.value
        app.status=Variable();app.summary=Variable();app.details=Variable();app.details_grid=None
        app.canvas=Mock();app.size=(960,640)

    def _run(self):
        import io
        import json
        from contextlib import redirect_stdout
        bound=[p for p in self.rows if joint._bound(self.runtime,p)]
        sites=len({p.site.key for p in bound})
        words=sum(bool(p.keyword) for p in bound)
        binding=dict(bound_sites=sites,held_sites=12-sites,bound_cases=len(bound),
                     keyword_cases_bound=words,keyword_cases_held=6-words)
        with redirect_stdout(io.StringIO()) as output:
            receipt=joint.verify(self.app,self.facade,self.pack,binding,workspace=self.workspace)
        summary=json.loads(output.getvalue())
        self.assertEqual(set(summary),{"exchange_handoff_fixtures"})
        counts=summary["exchange_handoff_fixtures"]
        self.assertTrue(all(type(v) is int for v in counts.values()))
        return joint.validate_receipt(receipt),counts

    def test_entire_reloaded_inventory_reused_for_every_branch(self):
        from unittest.mock import patch
        saved=[]
        original=self.facade.continue_game
        def load(key):
            state=original(key)
            if key==joint.SAVE_KEY:
                saved.append(state)
            return state
        primary=joint._fixture
        with patch.object(self.facade,"continue_game",side_effect=load), \
                patch.object(joint,"_fixture",wraps=primary) as seed, \
                patch.object(self.runtime,"open",wraps=self.runtime.open) as opened:
            summary,counts=self._run()
        self.assertEqual(len(saved),55)
        self.assertEqual(seed.call_count,55)
        self.assertEqual(counts,dict(candidate_pairs=28,held_pairs=0,second_save_reloads=28,
            remote_refusals=28,adjacent_fixtures=28,same_item_ids=6,walked_routes=0))
        self.assertEqual(summary["receipt_sha256"],
            "4033d6e17cbfeb1469a72dd726c6416462b5738370e669fc18df764ae204959a")
        calls=opened.call_args_list[-2*len(self.pairs):]
        for (i,j),far,near in zip(self.pairs,calls[::2],calls[1::2],strict=True):
            self.assertIs(far.args[2],saved[i])
            self.assertIs(near.args[2].player_state,saved[i].player_state)
            self.assertEqual(near.args[1],self.rows[j].site.key)
            self.assertNotEqual(near.args[2].player_position.floor_id,saved[i].player_position.floor_id)
        self.assertEqual(len(list(self.facade.coordinator.persistence.root.glob("*.save.json"))),29)

    def test_missing_endpoint_holds_only_affected_pairs(self):
        from unittest.mock import patch
        key=self.rows[self.pairs[0][0]].site.key
        sites={k:v for k,v in self.runtime._sites.items() if k!=key}
        with patch.object(self.runtime,"_sites",sites):
            summary,counts=self._run()
        missing=sum(p.site.key==key for p in self.rows)
        held=sum(key in (self.rows[i].site.key,self.rows[j].site.key) for i,j in self.pairs)
        self.assertGreater(held,0)
        self.assertLess(held,28)
        self.assertEqual(summary["results"]["held_private_binding"],missing)
        self.assertEqual(counts["held_pairs"],held)
        self.assertEqual(counts["second_save_reloads"],28-held)

    def test_reject_unrelated_save_directory_before_start(self):
        from tempfile import TemporaryDirectory
        unrelated=TemporaryDirectory()
        with unrelated,self.assertRaisesRegex(ValueError,"disposable"):
            joint.verify(self.app,self.facade,self.pack,{},workspace=unrelated)
        self.assertFalse(list(self.facade.coordinator.persistence.root.iterdir()))

    def test_wrong_second_disk_payload_rejected(self):
        from dataclasses import replace
        from unittest.mock import patch
        original=self.facade.continue_game
        def bad_readback(key):
            loaded=original(key)
            if key!=joint.SAVE_KEY:
                return replace(loaded,world_flags=frozenset({"drift"}))
            return loaded
        with patch.object(self.facade,"continue_game",side_effect=bad_readback), \
                self.assertRaisesRegex(ValueError,"second disk readback"):
            self._run()
