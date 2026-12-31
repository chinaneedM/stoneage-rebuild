import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import stoneage_quest_portable_metadata as meta


class QuizViewportSourceScope(unittest.TestCase):
    def test_exact_accepted_scope(self):
        from tools import stoneage_quest_quiz_viewport_probe as v
        rows=v.plan()
        self.assertEqual(len(rows),61)
        self.assertEqual(len({p for _,_,p in rows}),61)
        self.assertEqual(len({p[0] for _,_,p in rows}),28)
        self.assertEqual(len(v.BASE_INDEX),45)
        self.assertEqual(len(v.GAP_IDS),5)
        self.assertFalse(set(v.BASE_INDEX)&v.GAP_IDS)
        self.assertEqual({p for _,_,p in rows if p[0]==812},set(v.FOUR))

    def test_restricted_reader_refuses_unqualified_pixels(self):
        from tools import stoneage_quest_quiz_viewport_probe as v
        source=object.__new__(v.RestrictedSource)
        source.images={100:object()};source.records={100:dict(width=1,height=1)}
        self.assertEqual(source.qualified_image_keys(),{100})
        self.assertEqual(set(source.load({100})[0]),{100})
        with self.assertRaises(ValueError):
            source.load({100,9420})

    def test_independent_composition_known_binary_pixel(self):
        from types import SimpleNamespace
        from PIL import Image
        from tools import stoneage_quest_quiz_viewport_probe as v
        p=SimpleNamespace(x1=0,y1=0,x2=0,y2=0,tile_ids=(100,),object_ids=(101,))
        pos=SimpleNamespace(x=0,y=0)
        images={100:Image.new("RGBA",(2,1),(5,6,7,255)),
                101:Image.new("RGBA",(1,1),(0,0,0,0))}
        records={i:dict(xoff=0,yoff=0) for i in images}
        result,count=v.independent(p,pos,images,records)
        self.assertEqual(count,2)
        self.assertEqual(result.getpixel((480,320)),(5,6,7,255))
        self.assertEqual(result.getpixel((479,320)),(17,35,42,255))


class QuizFrozenPrivateReceipt(unittest.TestCase):
    def test_exact_original_and_world_rows_required(self):
        from tools import stoneage_map_world_portable_quiz_joint_ci as q
        p=q._load(q.PORTABLE_RECEIPT,q.PORTABLE_BLOB)
        w=q._load(q.WORLD_RECEIPT,q.WORLD_BLOB)["observation"]
        original=q._load(q.ROUND_RECEIPT,q.ROUND_BLOB)["observation"]
        by={(r["floor"],r["mode"]):r for r in original["rows"]}
        rows=[]
        for row in w["rows"]:
            o=by[row["floor"],row["mode"]]
            rows.append(dict(row,score=o["score"],history_sha256=o["history_sha256"],
                             kinds=[s["kind"] for s in o["steps"]]))
        got=dict(verified=True,rounds=44,answers=398,reward_credits=4,
            position_changes=36,temporary_save_readbacks=44,actual_tk_widgets=True,
            decline_verified=True,active_cancel_verified=True,pixel_viewport_rendered=False,
            verified_pixel_positions=[],position_fixture=True,natural_ticket_obtained=False,
            natural_route_verified=False,player_save_modified=False,raw_published=False,
            question_text_exported=False,frozen=True,private_install=p["private_install"],rows=rows)
        self.assertTrue(q.verify_receipt(got)["verified"])
        for changes in (dict(pixel_viewport_rendered=True),dict(natural_ticket_obtained=True),
                        dict(rows=rows[:-1]),dict(rows=[dict(rows[0],score=99),*rows[1:]]),
                        dict(rows=[dict(rows[0],destination=[800,0,0]),*rows[1:]]),
                        dict(rows=[dict(rows[0],history_sha256="wrong"),*rows[1:]]),
                        dict(private_install=dict(p["private_install"],tampered_refused=False))):
            with self.assertRaises(ValueError):
                q.verify_receipt(dict(got,**changes))

    def test_controlled_draws_are_independent_and_unique(self):
        from tools import stoneage_quest_quiz_private_acceptance as q
        from types import SimpleNamespace
        b=SimpleNamespace(rules={800:SimpleNamespace(eligible=(0,1,2,3),
                                count=3,border=((2,b"fixture"),(0,b"fixture")))},
                          _questions=tuple(((i,0,0,k,1),()) for i,k in enumerate((1,2,4,2))))
        self.assertEqual(q.controls(b,800,"threshold_met"),
                         ((2,0,1),(4,1,2),[3,1,1,2,2,1,1],2))
        self.assertEqual(q.controls(b,800,"threshold_missed"),
                         ((1,0,2),(2,1,4),[2,2,1,1,1,1,3],1))

    def test_private_selftest_dispatch_is_explicit(self):
        from tools import stoneage_map_world_portable_entry as e
        from tools import stoneage_quest_quiz_private_acceptance as q
        with patch.object(q,"main") as check:
            with patch.object(sys,"argv",["exe","--quiz-private-joint-selftest","--receipt","temp.json"]):
                self.assertEqual(e.main(),0)
            check.assert_called_once_with(["--receipt","temp.json"])


class QuizPortableMetadata(unittest.TestCase):
    def test_compact_exact_pins_and_isolated_saves(self):
        from tools import stoneage_quest_quiz_portable as q
        r=q.source_preflight()
        self.assertEqual(r,dict(metadata_files=2,metadata_bytes=115398,
            configurations=22,loaded_rows=149,items=4,targets=36,
            private_resources_loaded=False,gameplay_verified=False))
        self.assertTrue(q.isolated_save_selftest())
        with TemporaryDirectory() as folder:
            with self.assertRaises((ValueError,OSError)):
                q.metadata_manifest(folder)

    def test_quiz_only_metadata_fresh_process(self):
        from tools import stoneage_quest_quiz_portable as q
        script="""import os,sys,json
from pathlib import Path
from tools import stoneage_quest_quiz_portable as q
root=(q.ROOT/q.REC).resolve()
allowed={(q.ROOT/name).resolve() for name in q.PINS}
def audit(event,args):
    if event=='open' and isinstance(args[0],(str,bytes)):
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root) and p not in allowed:
            raise ValueError('unlisted quiz evidence')
sys.addaudithook(audit)
print(json.dumps(q.source_preflight(),sort_keys=True))
"""
        data=json.loads(subprocess.check_output([sys.executable,"-c",script],cwd=q.ROOT,text=True))
        self.assertEqual(data,q.source_preflight())

    def test_explicit_candidate_entry_and_install_never_accept_extra_flags(self):
        from tools import stoneage_quest_quiz_portable as q
        from tools import stoneage_map_world_portable_entry as e
        root=Path("fixture folder")
        args=["--bundle",str(root),"--quest-exchange-runtime","--quiz-question","private question"]
        with (patch.object(e,"default_bundle",return_value=root),
              patch.object(q,"owner_start_args",return_value=args) as fixed,
              patch.object(q.owner,"install_question",return_value=dict(verified=True)) as install,
              patch.object(e,"launch",return_value=0) as launch):
            for flag in ("--start-quest-quiz-candidate","--install-quiz-questions"):
                for extra in ("--saves","--bundle","--help"):
                    with patch.object(sys,"argv",["exe",flag,extra]),self.assertRaises(ValueError):
                        e.main()
            fixed.assert_not_called();install.assert_not_called();launch.assert_not_called()
            with patch.object(sys,"argv",["exe","--start-quest-quiz-candidate"]):
                self.assertEqual(e.main(),0)
                self.assertEqual(sys.argv,["exe",*args])
            fixed.assert_called_once_with(root);launch.assert_called_once_with()
            with patch.object(sys,"argv",["exe","--install-quiz-questions"]):
                self.assertEqual(e.main(),0)
            install.assert_called_once_with(root)
        with patch.object(q,"frozen_selftest") as check:
            with patch.object(sys,"argv",["exe","--quiz-metadata-selftest","receipt file.json"]):
                self.assertEqual(e.main(),0)
            check.assert_called_once_with("receipt file.json")


class QuestPortableMetadata(unittest.TestCase):
    def test_exact_package_metadata(self):
        rows=meta.metadata_manifest()
        self.assertEqual(len(rows),44)
        self.assertEqual(sum(r["bytes"] for r in rows.values()),7057227)
        self.assertTrue(all(k.startswith("research/recovered/") and Path(k).suffix in (".json",".txt") for k in rows))

    def test_fresh_process_uses_only_allowlisted_recovered_metadata(self):
        script="""import sys,os,json
from pathlib import Path
from tools import stoneage_quest_portable_metadata as m
root=(m.ROOT/m.REC).resolve()
allowed={(m.ROOT/p).resolve() for p in m.metadata_pins()}
def guard(event,args):
    if event=='open' and isinstance(args[0],(str,bytes)):
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root) and p not in allowed:
            raise ValueError('unlisted derived quest metadata: '+p.name)
sys.addaudithook(guard)
print(json.dumps(m.source_preflight(),sort_keys=True))
"""
        out=subprocess.check_output([sys.executable,"-c",script],cwd=meta.ROOT,text=True)
        result=json.loads(out)
        self.assertEqual(result["exchange_cases"],55)
        self.assertEqual(result["exchange_sections"],14)
        self.assertEqual(result["exchange_sites"],12)
        self.assertEqual(result["keyword_cases"],6)
        self.assertEqual(result["empty_ticket_issues"],4)
        self.assertEqual(result["courier_stages"],12)
        self.assertFalse(result["private_resources_loaded"])

    def test_missing_metadata_fails_closed(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises((OSError,ValueError)):
                meta.metadata_files(tmp)

    def test_fixed_owner_entry_and_no_legacy_save(self):
        base=["--bundle","fixture","--expansion-1067","--npc-live-reference","--npc-fixed-reference",
              "--npc-shop-itemset","item","--npc-shop-catalogue","catalogue","--npc-enemy-data","enemy"]
        with patch.object(meta,"source_preflight",return_value={}), \
                patch("tools.stoneage_map_world_npc_reference_materials.full_start_args",return_value=base):
            args=meta.owner_start_args("fixture")
            self.assertEqual(args[:len(base)],base)
            self.assertEqual(args[-4:],["--quest-reference",str(meta.ROOT/meta.REC/meta.INDEX),
                                       "--quest-runtime","--quest-exchange-runtime"])
            self.assertNotIn("--saves",args)
        self.assertTrue(meta.isolated_save_selftest())

    def test_portable_and_quest_checks_dispatch_independently(self):
        from tools import stoneage_map_world_portable_entry as entry
        with patch.object(entry, "frozen_selftest") as original, \
                patch.object(meta, "frozen_selftest") as quest:
            for option, target, other in (
                ("--portable-selftest", original, quest),
                ("--quest-metadata-selftest", quest, original),
            ):
                with self.subTest(option=option), patch.object(sys, "argv", ["exe", option, "out file.json"]):
                    self.assertEqual(entry.main(), 0)
                    target.assert_called_once_with("out file.json")
                    other.assert_not_called()
                    target.reset_mock()
                for args in ([], ["one", "two"]):
                    with patch.object(sys, "argv", ["exe", option, *args]), self.assertRaises(ValueError):
                        entry.main()
                    target.assert_not_called()
                    other.assert_not_called()

    def test_combined_entry_cannot_append_player_flags_or_select_existing_saves(self):
        from tools import stoneage_map_world_portable_entry as entry
        root = Path("fixture folder")
        args = ["--bundle", str(root), "--expansion-1067", "--quest-runtime", "--quest-exchange-runtime"]
        with patch.object(entry, "default_bundle", return_value=root), \
                patch.object(meta, "owner_start_args", return_value=args) as fixed, \
                patch.object(entry, "launch", return_value=0) as launch:
            for extra in (["--saves", "old"], ["--bundle", "other"], ["--help"]):
                with patch.object(sys, "argv", ["exe", "--start-quest-combined", *extra]), self.assertRaises(ValueError):
                    entry.main()
            fixed.assert_not_called()
            launch.assert_not_called()
            with patch.object(sys, "argv", ["exe", "--start-quest-combined"]):
                self.assertEqual(entry.main(), 0)
                self.assertEqual(sys.argv, ["exe", *args])
            fixed.assert_called_once_with(root)
            launch.assert_called_once_with()

    def test_real_owner_argument_builders_preserve_full_mode(self):
        # Stub only resource verification. Both production argument builders
        # run against an owner path containing non-ASCII text and spaces.
        from tools import stoneage_map_world_npc_reference_materials as ref
        from tools import stoneage_map_world_portable_npc as npc
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "测试 项目"
            root.mkdir()
            extension = {name:root/name for name in (
                "npc_visual_pack", "npc_shop_itemset", "npc_shop_catalogue", "npc_enemy_data")}
            with patch.object(npc, "resolve_bundle"), patch.object(npc, "resolve_expansion_bundle"), \
                    patch.object(npc, "extension_paths", return_value=extension), \
                    patch.object(ref, "extension_paths", return_value=extension), \
                    patch.object(ref, "validate_full", return_value=root/"full.zip"), \
                    patch.object(ref, "validate", return_value=root/ref.DIRECTORY), \
                    patch.object(meta, "source_preflight"):
                base = ref.full_start_args(root)
                actual = meta.owner_start_args(root)
            self.assertEqual(actual[:-4], base)
            self.assertEqual(actual[-4:], ["--quest-reference", str(meta.ROOT/meta.REC/meta.INDEX),
                                          "--quest-runtime", "--quest-exchange-runtime"])
            self.assertNotIn("--saves", actual)
            for flag in ("--npc-raw8-client", "--npc-raw8-spr-index", "--npc-raw8-spr",
                         "--npc-static-direction-report", "--npc-random-reference-report",
                         "--npc-live-reference", "--npc-fixed-reference", "--npc-visual-pack"):
                self.assertEqual(actual.count(flag), 1)
            self.assertEqual(actual[actual.index("--npc-visual-pack")+1], str(root/"full.zip"))
            self.assertEqual(actual[actual.index("--bundle")+1], str(root))
