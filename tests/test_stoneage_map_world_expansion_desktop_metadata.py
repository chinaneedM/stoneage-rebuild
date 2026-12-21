"""The standalone 1067 desktop must ship every admission dependency."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_map_world_103_corridor_admission as corridor
from tools import stoneage_map_world_30607_safe_admission as exit30607
from tools import stoneage_map_world_5107_safe_admission as exit5107
from tools import stoneage_map_world_preserved_admission as preserved
from tools import stoneage_map_world_six_table_admission as six
from tools.stoneage_map_world_expansion_desktop_metadata import (
    ROOT, admission_metadata, desktop_runtime_metadata,
)
from tools.stoneage_map_world_r3_probe_stack import FRONTIER
from tools.stoneage_map_world_start import run_expansion_stack


class ExpansionMetadataTests(TestCase):
    def test_admission_files_follow_actual_reader_paths(self):
        required = (preserved.REPORT, preserved.CARRIER_RECEIPT, FRONTIER, corridor.ACCEPTED,
                    exit5107.RECEIPT, exit30607.RECEIPT, six.REPLAY, six.CONTINUATION)
        rows = admission_metadata()
        self.assertEqual(set(rows), {p.relative_to(ROOT).as_posix() for p in required})
        self.assertEqual(sum(row["bytes"] for row in rows.values()), 146752)
        desktop = desktop_runtime_metadata()
        self.assertEqual(len(desktop), 43)
        self.assertEqual({name: desktop[name] for name in rows}, rows)
        self.assertIn(corridor.RECEIPT.relative_to(ROOT).as_posix(), desktop)

    def test_each_missing_or_modified_receipt_fails_in_staged_directory(self):
        with TemporaryDirectory() as folder:
            staged = Path(folder)
            expected = admission_metadata()
            for name in expected:
                path = staged / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / name).read_bytes())
            self.assertEqual(admission_metadata(staged), expected)
            for name in expected:
                with self.subTest(name=name):
                    path = staged / name
                    raw = path.read_bytes()
                    path.unlink()
                    with self.assertRaises(FileNotFoundError):
                        admission_metadata(staged)
                    path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
                    with self.assertRaisesRegex(ValueError, path.name):
                        admission_metadata(staged)
                    path.write_bytes(raw)

    def test_current_and_historical_checks_run_before_inspection(self):
        args = SimpleNamespace(expansion_carrier=None, client_dat_dir=None, npc_dir=None,
                               server_map_root=Path("owner"), setup=None, mapset=None, client_adrn=None)
        stages = (preserved, corridor, exit5107, exit30607, six)

        def check_stage(stage):
            def apply(previous, source):
                self.assertEqual(source, args.server_map_root / "mapwarp.txt")
                return previous + (stage,)
            return apply

        def dispatch(*args, inspect_stack, **kwargs):
            return inspect_stack(())

        with ExitStack() as context:
            context.enter_context(patch("tools.stoneage_map_world_947_stack_candidate.run", dispatch))
            for stage in stages:
                context.enter_context(patch.object(stage, "admit", check_stage(stage)))
            self.assertEqual(run_expansion_stack(args, tuple), stages)
            self.assertEqual(run_expansion_stack(args, tuple, historical_2808=True), stages[:-1])
