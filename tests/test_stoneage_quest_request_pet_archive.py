"""Do not confuse a total, a shared pattern and a recorded service stop."""
from pathlib import Path
import tempfile
import unittest

from tools import stoneage_quest_request_pet_archive as audit


class PetArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.pins, cls.hits = audit._index((audit.ROOT / audit.REC).glob("STONEAGE-QUEST-REQUEST-*.json"))

    def test_reviewed_occurrences_exclude_summary_keys(self):
        doc = self.doc
        self.assertEqual(doc["occurrences_sha256"], audit.digest(doc["entries"]))
        self.assertEqual(doc["manifest_sha256"], audit.digest(self.pins))
        self.assertEqual(doc["summary"]["files"], len(self.pins))
        # Additional files may contribute unknown occurrences. They cannot
        # change the reviewed population without an explicit new binding.
        known = [r for r in doc["entries"] if r["kind"] != "unreviewed"]
        positions = [(r["source"], r["position"]) for r in known if r["role"] == "value"]
        self.assertEqual(len(positions), 26)
        self.assertEqual(audit.digest(positions), "dcdf225348b8ebee90030fe611e4235740eac121069fc716664e9fb309a4dde9")
        keys = [r for r in known if r["role"] == "key"]
        self.assertEqual([r["count"] for r in keys], [17, 17])
        self.assertTrue(all(r["kind"] == "counter" for r in keys))
        self.assertFalse(any(doc["limits"].values()))

    def test_only_seven_owned_decisions_are_in_scope(self):
        terms = [r for r in self.doc["entries"] if "opening" in r]
        self.assertEqual([r["opening"] for r in terms], [2, 3, 4, 5, 6, 19, 20])
        self.assertEqual([r["number"] for r in terms], [31]*5+[6]*2)
        self.assertEqual([r["position"] for r in terms],
                         [["trials", n, 0, 3, 4] for n in (13, 14, 15, 16, 17, 26, 27)])
        others = {r["trial"]: r for r in self.doc["entries"] if r["kind"] == "decision"}
        self.assertEqual(len(others), 17)
        self.assertEqual((others[42]["number"], others[51]["number"]), (64, 47))
        self.assertEqual([others[n]["position"][-2] for n in (33, 35, 40, 41)], [4, 4, 5, 6])

    def test_pattern_has_its_own_position_and_actual_selection(self):
        pattern, = [r for r in self.doc["entries"] if r["kind"] == "pattern"]
        self.assertEqual(pattern["position"], ["patterns", 106, 3])
        use, = pattern["references"]
        self.assertEqual((use["index"], use["target"], use["selected"]), (489, [1, 1], [0, 1]))
        self.assertEqual((use["same_site"], use["same_actor"]), ([33], [34]))
        events = {r["position"][1]: r for r in self.doc["entries"] if r["kind"] == "message"}
        self.assertEqual(set(events), {33, 34, 71, 72})
        self.assertEqual(use["script"], events[33]["script"])
        self.assertNotEqual(use["before"], events[33]["before"])
        self.assertEqual(use["before"], events[34]["before"])
        self.assertNotEqual(use["script"], events[34]["script"])

    def test_carried_comparisons_do_not_increase_service_trial_count(self):
        held = [r for r in self.doc["entries"] if r["kind"] == "carried"]
        self.assertEqual([r["position"][1] for r in held], ["44-0", "44-14", "63", "64"])
        self.assertEqual([r["comparable_trial"] for r in held], [47, 47, 41, 42])
        self.assertEqual([r["different"] for r in held], [[], ["slots"], [], ["completed"]])
        self.assertTrue(all("opening" not in r for r in held))

    def test_unknown_sources_cannot_claim_a_return_or_a_known_trial(self):
        entries = audit._known_entries()
        additions = [("new.json", "value", ("trials", 13, 0, 3, 4)),
                     ("new.json", "key", ("returns", audit.service.PET))]
        result = audit._classify(dict(self.pins, **{"new.json": "other"}), self.hits+additions, entries)
        self.assertEqual(result["summary"]["terminals"], self.doc["summary"]["terminals"])
        for row in result["entries"][-2:]:
            self.assertEqual(row["kind"], "unreviewed")
            self.assertNotIn("opening", row)
            self.assertNotIn("count", row)

    def test_reject_changed_pinned_files_or_missing_position(self):
        bad = dict(self.pins)
        bad[audit.service.NAME] = "0"*40
        known = audit._known_entries()
        missing = list(self.hits)
        missing.remove(next(iter(known)))
        for pins, hits in ((bad, self.hits), (self.pins, missing), (self.pins, self.hits+self.hits[:1])):
            with self.assertRaises(ValueError):
                audit._classify(pins, hits, known)

    def test_scalar_and_key_search_is_exact_and_duplicate_keys_are_rejected(self):
        value = audit.service.PET
        data = {value: [None, value, "prefix"+value], "literal": {value: 1}}
        self.assertEqual(list(audit._walk(data)), [("key", (value,)), ("value", (value, 1)),
                                                  ("key", ("literal", value))])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"test.json"
            path.write_text('{"same":1,"same":2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate receipt key"):
                audit._index([path])

    def test_public_report_cannot_mutate_internal_notes(self):
        copy = audit.report()
        pattern = next(r for r in copy["entries"] if r["kind"] == "pattern")
        pattern["references"].clear()
        self.assertEqual(audit.report()["entries"], self.doc["entries"])


if __name__ == "__main__":
    unittest.main()
