"""Pin independent MESSAGE inputs without assuming a subsequent visit."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_unnumbered_messages as audit


class UnnumberedMessages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}

    def test_scope_and_returned_receipts(self):
        self.assertEqual(self.doc["sha256"], audit.digest([self.doc["entries"], self.doc["joint"]]))
        self.assertEqual(self.doc["sha256"], "d4c0557667100275e8dc1c74917991d4592356061f1c14271ab5ee1d4a04163b")
        self.assertEqual(self.doc["summary"], dict(
            groups=30, scripts=17, target_sections=51, comparisons=252, distinct_traces=11, exact_groups=13,
            flag_reassertions=3, foreign=102, joint_comparisons=79, joint_matches=0, joint_openings=7,
            matches=dict(debit=2, flag=3, ordinary=8), removals_to_original_input=2, reordered=1,
            same_script_addresses=dict(alternate=5, credit=15, debit=19, flag=33, long=4, ordinary=40),
            selected=dict(MESSAGE=9, REQUEST=4), without_same_script=[101, 103, 106, 108]))
        self.assertFalse(any(self.doc["limits"].values()))
        parent = audit.issues.report()
        for field in ("entries", "joint"):
            for row, original in zip(self.doc[field], parent[field], strict=True):
                self.assertEqual({k: row[k] for k in original}, original)
                self.assertEqual(row["opening"]["position"], ["observations", row["index"]])
                if field == "joint":
                    self.assertFalse(row["witnesses"])
                    self.assertNotIn("post", row)
        self.assertEqual(audit.report(index=279), self.rows[279])
        for index in (True, 284, 93):
            with self.assertRaises(ValueError):
                audit.report(index=index)

    def test_verified_positions_including_compressed_observations(self):
        exact = {13: 25, 37: 6, 58: 49, 61: 50, 68: 18, 78: 68, 84: 69, 91: 72,
                 94: 73, 122: 37, 136: 8, 172: 218, 279: 93}
        self.assertEqual({i for i, r in self.rows.items() if r["witnesses"]}, set(exact))
        seen = set()
        docs = {}
        for r in list(self.rows.values()) + self.doc["joint"]:
            for w in r["comparisons"] + r["witnesses"]:
                self.assertEqual(r["script"], w["script"])
                address = w["source"], tuple(w["position"])
                if address in seen:
                    continue
                seen.add(address)
                if w["source"] not in docs:
                    docs[w["source"]] = audit._load(w["source"], w["blob"])
                raw = docs[w["source"]]
                if w["position"][0] == "indices":
                    n = w["position"][1]
                    self.assertEqual(w["pattern_position"], ["patterns", raw["indices"][n]])
                for part in w.get("pattern_position", w["position"]):
                    raw = raw[part]
                self.assertEqual(audit.digest(raw), w["trace"])
        self.assertEqual(len(seen), 116)
        for i, pos in exact.items():
            r = self.rows[i]
            w, = r["witnesses"]
            self.assertEqual(w["position"][1], pos)
            self.assertEqual(w["before"], r["post"])
            self.assertEqual(w["roster"], [])
            self.assertEqual(w["stop"], "return")

    def test_four_trials_reselect_the_request(self):
        for a, b in ((58, 91), (61, 94)):
            left, = self.rows[a]["witnesses"]
            right, = self.rows[b]["witnesses"]
            self.assertEqual(left["trace"], right["trace"])
            self.assertNotEqual(left["position"], right["position"])
            self.assertNotEqual(left["script"], right["script"])
            for i, w in ((a, left), (b, right)):
                row = self.rows[i]
                self.assertEqual(w["target"], [1, row["group"]])
                self.assertEqual(w["selected"], [0, row["group"]])
                self.assertEqual(w["selected_type"], "REQUEST")
                self.assertEqual(w["selected_section"], row["section"])
                self.assertEqual(w["header"], [0, 32, 234])
                self.assertFalse(row["added"])
            with self.assertRaises(ValueError):
                audit._match(self.rows[a], right)

    def test_existing_flag_read_and_early_removal_have_separate_owners(self):
        for i, flag in ((37, 26), (68, 25), (122, 27)):
            r = self.rows[i]
            w, = r["witnesses"]
            self.assertEqual(w["selected_number"], flag)
            self.assertEqual(w["early_change"], [[["take", flag]], [], [], [], r["post"]])
            self.assertEqual(r["before"][1], [flag])
        for i, item in ((136, 2593), (279, 2603)):
            r = self.rows[i]
            w, = r["witnesses"]
            self.assertEqual(w["selected_type"], "MESSAGE")
            self.assertEqual(w["before"][0], [[5, item]])
            self.assertEqual(w["early_change"], [[["remove"]], [5], [], [], r["before"]])
            wrong = deepcopy(w)
            wrong["early_change"][1] = [6]
            with self.assertRaises(ValueError):
                audit._match(r, wrong)

    def test_same_items_cannot_hide_slot_order_level_or_end_flags(self):
        r = self.rows[117]
        alt, = [w for w in r["comparisons"] if w["reordered"]]
        self.assertEqual(alt["position"], ["indices", 14])
        self.assertEqual(alt["differences"], ["slots"])
        self.assertEqual(alt["before"][0][1:], [[6, 2394], [7, 2393]])
        self.assertEqual(r["post"][0][1:], [[6, 2393], [7, 2394]])
        with self.assertRaises(ValueError):
            audit._match(r, alt)
        for i, address, diff in ((277, 93, ["end", "level"]), (279, 94, ["level"]), (279, 77, ["end"])):
            w, = [w for w in self.rows[i]["comparisons"] if w["position"] == ["openings", address]]
            self.assertEqual(w["differences"], diff)
        for i in (101, 103, 106, 108, 174, 177, 263, 266):
            self.assertFalse(self.rows[i]["witnesses"])
            self.assertTrue(self.rows[i]["foreign"])
            self.assertTrue(all(w["script"] != self.rows[i]["script"] for w in self.rows[i]["foreign"]))

    def test_supplemental_trials_and_relocated_primary_addresses(self):
        rows = [w for w in self.rows[136]["comparisons"] if w["kind"] == "long"]
        self.assertEqual([w["position"][1] for w in rows], [14, 15, 16, 17])
        self.assertEqual([len(w["targets"]) for w in rows], [3]*4)
        self.assertTrue(all(w["differences"] == ["slots", "level"] for w in rows))
        rows = [w for w in self.rows[37]["comparisons"] if w["kind"] == "credit"]
        self.assertEqual([w["case"] for w in rows], ["primary", "one_free", "full"])
        primary = [*audit.messages._ordinary(), *audit.messages._operations()]
        primary[49], primary[72] = primary[72], primary[49]
        with self.assertRaises(ValueError):
            audit._join(audit.issues.report(), primary, [], [])
