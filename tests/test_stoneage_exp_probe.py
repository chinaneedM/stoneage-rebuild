import contextlib,io,tempfile,unittest
from pathlib import Path
from tools.stoneage_exp_probe import analyze,emit

class ExpProbeTests(unittest.TestCase):
    def test_exp_and_setup(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);e=r/"exp.txt";s=r/"setup.cf"
            e.write_text("# c\n1 10\n2 20 # x\n3 40\nbad\n",encoding="utf-8")
            s.write_text("USEREXP=data/exp.txt\nMAXLEVEL=140\nOTHER=1\n",encoding="utf-8")
            out=analyze(e,s)
            self.assertEqual(out["values"],[10,20,40])
            self.assertEqual(out["cumulative"],[10,30,70])
            self.assertEqual(len(out["malformed"]),1)
            self.assertTrue(out["sequential_labels"])
            self.assertEqual(out["setup"]["MAXLEVEL"],"140")
            buf=io.StringIO()
            with contextlib.redirect_stdout(buf):emit(out)
            self.assertIn("EXP_ROWS|3",buf.getvalue())
            self.assertIn("LEVEL_SAMPLE|2|need=20|cumulative=30",buf.getvalue())

class Recovered25ExpRuntimeTests(unittest.TestCase):
    def test_source_index_and_actual_pet_transition(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        from tools.stoneage_pet_growth_model import (
            PetLevelGrowthRolls, resolve_pet_exp_growth_transition,
        )
        # Explicit synthetic input, row 1 is zero, row 2 is Lv1 -> Lv2.
        runtime = Recovered25ExpRuntime((0, 2, 6, 10), "synthetic-test")
        self.assertEqual(dict(runtime.thresholds()), {1: 2, 2: 6, 3: 10})
        result = resolve_pet_exp_growth_transition(
            1, 0, 3, runtime.threshold(1), profile=runtime.profile,
            next_max_exp_by_level=runtime.thresholds(),
            growth_base=(20,20,20,20), rank=5,
            current_internal_stats=(200,200,200,200), current_variable_ai=0,
            level_rolls=(PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), 550),))
        self.assertEqual((result.end_level, result.end_exp, result.next_max_exp), (2,1,6))
        with self.assertRaises(ValueError):
            runtime.threshold(4)
        with self.assertRaises(ValueError):
            Recovered25ExpRuntime((0,2), "synthetic", profile="legacy_cumulative")

    def test_loader_rejects_missing_config_and_wrong_fingerprint(self):
        from tools.stoneage_recovered25_exp_runtime import load_recovered25_exp_runtime
        with tempfile.TemporaryDirectory() as td:
            data=Path(td); setup=data/"setup.cf"
            (data/"exp.txt").write_text("1 0\n2 2\n")
            setup.write_text("OTHER=1\n")
            with self.assertRaisesRegex(ValueError, "USEREXP is missing"):
                load_recovered25_exp_runtime(data_dir=data, setup=setup)
            setup.write_text("USEREXP=data/exp.txt\n")
            with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
                load_recovered25_exp_runtime(data_dir=data, setup=setup)


if __name__=="__main__":unittest.main()
