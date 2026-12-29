from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from tools.stoneage_map_world_bundle import REQUIRED_DIRS,REQUIRED_FILES,COMBINED_FILES
from tools.stoneage_map_world_expansion_owner_layout import EXPANSION_FILES
from tools.stoneage_map_world_owner_migrate import migrate

def fixture(root):
    source=root/"old";target=root/"new"
    source.mkdir();target.mkdir()
    for name in REQUIRED_DIRS.values():(source/name).mkdir(parents=True)
    for name in (REQUIRED_FILES|COMBINED_FILES).values():
        path=source/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b"fixture")
    (target/"StoneAgeMap.exe").write_bytes(b"fixture")
    (target/"_internal").mkdir()
    return source,target

class OwnerMigrationTests(TestCase):
    def test_combined_package_names_both_next_commands_after_expansion_import(self):
        from unittest.mock import patch
        from tools.stoneage_map_world_owner_migrate import main
        for expanded, commands in ((False, True), (True, False), (True, True)):
            with TemporaryDirectory() as tmp:
                source, target = fixture(Path(tmp))
                if commands:
                    (target/"StartQuestCombined.cmd").touch()
                result = dict(expansion_paths_present=expanded, npc_extension_verified_and_copied=True)
                with patch("tkinter.Tk"), patch("tkinter.filedialog.askdirectory", return_value=str(source)), \
                        patch("tkinter.messagebox.showinfo") as info, \
                        patch("tools.stoneage_map_world_owner_migrate.migrate", return_value=result):
                    self.assertEqual(main(["--bundle", str(target)]), 0)
                notice = info.call_args.args[1]
                self.assertIn("旧存档未复制或删除", notice)
                for name in ("InstallNPCComplete.cmd", "StartQuestCombined.cmd"):
                    self.assertEqual(name in notice, expanded and commands)

    def test_base_migration_and_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            s,t=fixture(Path(tmp))
            (s/"save.dat").write_bytes(b"private save")
            result=migrate(s,t)
            self.assertEqual(result["copied"],["runtime","assets"])
            self.assertFalse(result["expansion_paths_present"])
            self.assertTrue(result["copy_sha256_verified"])
            self.assertFalse((t/"save.dat").exists())
            self.assertTrue((s/"save.dat").is_file())
            self.assertEqual((t/"runtime/setup.cf").read_bytes(),b"fixture")
            with self.assertRaises(ValueError):migrate(s,t)

    def test_complete_expansion_path_only(self):
        with TemporaryDirectory() as tmp:
            s,t=fixture(Path(tmp))
            (s/"expansion").mkdir()
            with self.assertRaises(ValueError):migrate(s,t)
            self.assertFalse((t/"runtime").exists())
            for name in EXPANSION_FILES.values():(s/"expansion"/name).write_bytes(b"fixture")
            self.assertTrue(migrate(s,t)["expansion_paths_present"])
            self.assertEqual((t/"expansion/recovered25.rar").read_bytes(),b"fixture")

    def test_overlap_rejected(self):
        with TemporaryDirectory() as tmp:
            s,t=fixture(Path(tmp))
            with self.assertRaises(ValueError):migrate(s,s)

    def test_corrupt_copy_rolls_back(self):
        from unittest.mock import patch
        import shutil
        with TemporaryDirectory() as tmp:
            s,t=fixture(Path(tmp))
            original=shutil.copytree
            injected=[]
            def corrupt(src,dst,*args,**kwargs):
                result=original(src,dst,*args,**kwargs)
                if Path(src).resolve()==(s/"runtime").resolve():
                    (Path(dst)/"setup.cf").write_bytes(b"corrupt")
                    injected.append(True)
                return result
            with patch("tools.stoneage_map_world_owner_migrate.shutil.copytree",side_effect=corrupt):
                with self.assertRaisesRegex(ValueError,"复制资源字节不一致"):migrate(s,t)
            self.assertEqual(injected,[True])
            self.assertFalse((t/"runtime").exists())
            self.assertFalse((t/"assets").exists())
            self.assertFalse((t/".owner-migrate-lock").exists())
            self.assertEqual((s/"runtime/setup.cf").read_bytes(),b"fixture")

    def test_npc_extension_copied_without_saves(self):
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            s,t=fixture(Path(tmp))
            (s/"expansion").mkdir()
            for name in EXPANSION_FILES.values():(s/"expansion"/name).write_bytes(b"fixture")
            (s/"npc-extension").mkdir()
            (s/"npc-extension/visuals.zip").write_bytes(b"fixture")
            (s/"saves").mkdir();(s/"saves/local.json").write_bytes(b"private save")
            with patch("tools.stoneage_map_world_owner_migrate.validate_npc_extension") as validate:
                result=migrate(s,t)
                self.assertEqual(validate.call_count,2)
                # Windows TEMP can use an 8.3 alias; migrate resolves the
                # owner path before validation. Compare the canonical path.
                self.assertEqual(validate.call_args_list[0].args,(s.resolve(strict=True),))
                staged=validate.call_args_list[1].args[0]
                self.assertEqual(staged.parent,t.resolve(strict=True))
                self.assertTrue(staged.name.startswith(".owner-migrate-"))
            self.assertTrue(result["npc_extension_verified_and_copied"])
            self.assertEqual((t/"npc-extension/visuals.zip").read_bytes(),b"fixture")
            self.assertFalse((t/"saves").exists())
            self.assertEqual((s/"saves/local.json").read_bytes(),b"private save")
    def test_unknown_npc_extension_refused_before_copy(self):
        with TemporaryDirectory() as tmp:
            s,t=fixture(Path(tmp))
            (s/"expansion").mkdir()
            for name in EXPANSION_FILES.values():(s/"expansion"/name).write_bytes(b"fixture")
            (s/"npc-extension").mkdir()
            (s/"npc-extension/unknown.txt").write_bytes(b"not permitted")
            with self.assertRaisesRegex(ValueError,"未知或缺失"):migrate(s,t)
            self.assertFalse((t/"runtime").exists())
            self.assertFalse((t/"npc-extension").exists())
            self.assertFalse((t/".owner-migrate-lock").exists())
