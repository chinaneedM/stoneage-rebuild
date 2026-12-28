"""Same return hash can have a different active flag or failure setting."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_fullbag_item_controls as audit


class FullBagItemControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["case"]: r for r in cls.doc["entries"]}
        cls.data = audit.sequence.load_report()["observation"]["entrance"]
        cls.finish = audit.finish.report()["entries"]

    def test_indexed_positions_and_independent_controls(self):
        self.assertEqual(self.doc["summary"], dict(positions=5, indexed=2, additional=3, traces=3,
                         active=4, faults=dict(factory=1, insert=1), insert_attempts=4, retired_new=4,
                         cleared=0, inserted=0, quantity_controls=4))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest({k: v for k, v in self.doc.items() if k != "sha256"}))
        self.assertEqual({k: r["finish_position"] for k, r in self.rows.items() if r["finish_position"] is not None},
                         {"full_relay": 50, "without-flag": 52})
        self.assertEqual([i for i, r in enumerate(self.finish) if r["index"] == 17], [50, 52])
        self.assertEqual(self.doc["declaration"]["terms"], [[2417, 15]])
        for name, row in self.rows.items():
            raw = self.data
            for key in row["position"][2:]:
                raw = raw[key]
            self.assertEqual(row["trace"], audit.digest(raw))
            self.assertEqual((row["before"][0], row["post"]), (audit.SLOTS, [audit.SLOTS, [], [4], 1, 20]))
            self.assertEqual([row["returns"][k] for k in ("EventDelItem", "EventAddItem", "AcceptDel")],
                             [[1], [0], [1]])
            self.assertEqual(row["retired_new"], [] if name == "end-factory" else [2001])
            self.assertEqual(row["insert_attempted"], name != "end-factory")

    def test_equal_hashes_do_not_merge_receipts(self):
        self.assertEqual(self.doc["equal_traces"], [["full_relay", "full_interlock"], ["without-flag", "end-insert"]])
        for left, right in self.doc["equal_traces"]:
            a, b = self.rows[left], self.rows[right]
            self.assertEqual((a["trace"], a["post"]), (b["trace"], b["post"]))
            self.assertNotEqual(a["position"], b["position"])
            self.assertIsNone(b["finish_position"])
        for tag in ("full_relay", "full_interlock"):
            r = self.rows[tag]
            self.assertEqual(r["previous"]["position"], ["observation", "entrance", "chains", tag, 1])
            self.assertEqual(r["before"], self.data["chains"][tag][1]["post"])
        self.assertEqual((self.rows["end-insert"]["before"][1], self.rows["end-insert"]["fault"]), ([4], "insert"))
        self.assertEqual((self.rows["without-flag"]["before"][1], self.rows["without-flag"]["fault"]), ([], None))

    def test_reject_equal_hash_substitution_and_role_swap(self):
        for i, patch in ((50, dict(position=self.rows["full_interlock"]["position"])),
                         (52, dict(position=self.rows["end-insert"]["position"])),
                         (50, dict(interval=None, opening_witness=True)),
                         (52, dict(before=self.rows["end-insert"]["before"])),
                         (50, dict(index=18)), (52, dict(ordinal=False)), (52, dict(clear_inactive=1))):
            entries = list(self.finish)
            entries[i] = dict(entries[i], **patch)
            with self.subTest(index=i, patch=list(patch)), self.assertRaises(ValueError):
                audit._bind(self.doc["entries"], entries, self.doc["declaration"]["section"])

    def test_wrong_return_old_slot_and_new_handle(self):
        ref = next(iter(audit._cases(self.data)))
        for field, replacement in ((1, [False]), (2, 1), (3, []), (3, [1005])):
            args = deepcopy(ref)
            args[2]["attempts"][0][field] = replacement
            with self.subTest(field=field, value=replacement), self.assertRaises(ValueError):
                audit._observe(*args)
        for key in ("EventDelItem", "EventAddItem", "AcceptDel"):
            args = deepcopy(ref)
            args[2]["attempts"][0][4][key] = [int(key == "EventAddItem")]
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._observe(*args)
        args = deepcopy(ref)
        args[2]["post"][0][0][1] = 2418
        with self.assertRaises(ValueError):
            audit._observe(*args)

    def test_direct_quantity_controls_cannot_be_counted_as_windows(self):
        q = self.doc["quantity"]
        self.assertEqual([(r["held"], r["flag"], r["cleared"], r["remaining"]) for r in q["direct"]],
                         [(14, 0, 0, 14), (14, 1, 14, 0), (15, 0, 0, 15), (15, 1, 15, 0)])
        self.assertIsNone(q["windows"][0]["deletion"])
        self.assertEqual(q["windows"][1]["deletion"], q["direct"][2])
        bad = deepcopy(audit.fullbag.load_report()["quantity"])
        bad["windows"][1]["deletion"] = bad["direct"][3]
        with self.assertRaises(ValueError):
            audit._quantity(bad, self.doc["declaration"], self.data)

    def test_missing_attempt_or_wrong_previous_input(self):
        data = deepcopy(self.data)
        data["controls"]["end-factory"]["attempts"].clear()
        with self.assertRaises(ValueError):
            list(audit._cases(data))
        data = deepcopy(self.data)
        data["chains"]["full_relay"][1]["post"][1].clear()
        with self.assertRaises(ValueError):
            audit._observe(*next(iter(audit._cases(data))))


if __name__ == "__main__":
    unittest.main()
