import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_pending_birth as birth


class PendingBirthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = birth.birth_report()
        cls.sections = birth.source_report()["sections"]

    def test_three_sections_share_two_visual_references_without_new_sites(self):
        report = json.loads(json.dumps(self.report))
        self.assertEqual(report["summary"], dict(sections=3, single_cell_references=2,
                                                 missing_time=2, new_live_sites=0))
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual([(s["path"], s["ordinals"], s["key"], s["floor"], s["point"],
                           s["visual_status"]) for s in report["sites"]], [
            ("poru/boy05", [0], ["poru/poru01.create", 24], 500, [172, 358],
             "QUALIFIED_TEMPORARY_ADDITION"),
            ("poru/mary12", [0, 1], ["poru/poru02.create", 15], 5541, [44, 7],
             "REUSED_EXISTING_SEED"),
        ])
        for site in report["sites"]:
            self.assertEqual(site["birth_rect"], site["point"] * 2)
            self.assertEqual(site["borncenter"], site["point"] + [1, 1])
            self.assertEqual((site["time_status"], site["delay_ms"], site["live_presence"]),
                             ("MISSING", None, "UNVERIFIED"))

    def test_rejects_changes_to_the_source_visual_and_interaction_join(self):
        key = ("poru/poru02.create", 15)
        for target, field, value, error in (
            ("SOURCE", "time_value", 0, "missing time"),
            ("SOURCE", "birth_rect", [44, 7, 45, 7], "geometry"),
            ("REUSE", "status", "QUALIFIED_TEMPORARY_ADDITION", "occupancy"),
            ("REUSE", "point", [45, 7], "visual point"),
            ("INTERACTIONS", "argument_ref", birth.BOY, "argument identity"),
            ("INTERACTIONS", "argument_sha256", "0" * 64, "argument identity"),
        ):
            with self.subTest(target=target, field=field):
                docs = {k: birth._receipt(k) for k in ("SOURCE", "REUSE", "INTERACTIONS")}
                rows = docs[target]["source_rows" if target == "SOURCE" else "rows"]
                birth._row(rows, key)[field] = value
                with self.assertRaisesRegex(ValueError, error):
                    birth._site(birth.MARY, self.sections, *docs.values())

    def test_time_gate_is_strict_and_subject_to_population_and_block_flags(self):
        gate = self.report["gate"]
        cases = birth.fixtures()
        self.assertEqual((gate["cases"], len(gate["allowed"]), gate["rejected"]), (28, 10, 18))
        self.assertTrue(gate["synthetic_records"])
        self.assertEqual([i for i, c in enumerate(cases) if birth.expected_gate(**c)], gate["allowed"])
        base = dict(index=0, count=1, cap=1, occupied=0, blocked=0, delay=1,
                    last=(100, 999000), now=(101, 1))
        self.assertTrue(birth.expected_gate(**base))
        for change in (dict(now=(101, 0)), dict(delay=-1), dict(occupied=1), dict(blocked=1),
                       dict(index=1), dict(index=-1), dict(cap=0)):
            self.assertFalse(birth.expected_gate(**dict(base, **change)))

    def test_rejects_unproven_default_promotion_and_changed_predicate(self):
        source, default, reuse = map(birth._receipt, ("SOURCE", "DEFAULT", "REUSE"))
        with self.assertRaisesRegex(ValueError, "loader path"):
            birth._gate(source, dict(default, native_default_proven=True), reuse)
        with patch.object(birth, "ENTRY", 0):
            with self.assertRaisesRegex(ValueError, "generation predicate"):
                birth._gate(source, default, reuse)

    def test_private_field_check_rejects_guessed_time_or_alternate_geometry(self):
        site = dict(path="demo/actor", borncenter=[2, 3, 1, 1], birth_rect=[2, 3, 2, 3],
                    population_cap=1, floor=7, graphic=9, direction=2)
        fields = [(b"name", b"fixture"), (b"floorid", b"7"), (b"borncenter", b"2,3,1,1"),
                  (b"dir", b"2"), (b"createnum", b"1"), (b"enemy", b"test|file:demo/actor"),
                  (b"graphicname", b"9")]
        birth._verify_fields(fields, site)
        for extra in [(b"time", b"0"), (b"borncorner", b"2,3,2,3"), (b"createnum", b"1")]:
            with self.assertRaisesRegex(ValueError, "CREATE fields"):
                birth._verify_fields(fields + [extra], site)
        with self.assertRaisesRegex(ValueError, "CREATE values"):
            birth._verify_fields(fields, dict(site, birth_rect=[2, 3, 3, 3]))


if __name__ == "__main__":
    unittest.main()
