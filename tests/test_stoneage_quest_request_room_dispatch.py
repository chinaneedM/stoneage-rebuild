from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_room_dispatch as d


class RoomDispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = d.report()
        cls.rows = cls.report["rows"]
        cls.poses = cls.report["poses"]

    def test_independent_boundaries_and_totals(self):
        r = self.report
        self.assertEqual((len(self.rows), r["trials_per_variant"], r["callbacks"], r["shop_callbacks"]),
                         (20, 720, 924, 100))
        self.assertEqual(r["stops_by_role"], [89, 89, 200, 0])
        self.assertEqual(r["natural_returns"], 342)
        self.assertIsNone(r["selected"])
        self.assertFalse(any(r["limits"].values()))
        names = d._Speech.native_functions
        self.assertTrue({d.order.TALK, d.overlap.TALK, d.order.CHECK, d.shop.TALK, d.shop.DIST} <= names)
        self.assertTrue({d.listener.CONNECTION, d.listener.WINDOW, d.shop.SELECT, d.shop.BUY,
                         d.listener.SLOTS[15], d.shop.REPLY, "_CHAR_login"}.isdisjoint(names))

    def test_array_control_and_all_field_combinations(self):
        for row in self.rows:
            if row["stage"] != "initial":
                self.assertFalse(row["controls"])
                continue
            draft, directed, *masks = row["controls"]
            first = row["chain"][0][2]
            self.assertEqual(draft, [0, [], [], [], [], [42], "return"])
            self.assertEqual(directed[:3], [2, [first], [first]])
            self.assertEqual(len(masks), 8)
            self.assertEqual([i for i, scan in enumerate(masks) if scan == draft], [0, 4])
            for i in (1, 2, 3, 5, 6, 7):
                self.assertEqual(masks[i][1:3], [[3, first], [first]])
                self.assertEqual(masks[i][-1], directed[-1])

    def test_head_follows_the_registered_chain_after_slot_reuse(self):
        for offset in range(0, 20, 5):
            group = self.rows[offset:offset+5]
            a, b = [r[2] for r in group[0]["chain"]]
            self.assertEqual([r["stage"] for r in group], list(d.occupants.STAGES[:5]))
            self.assertEqual([r["chain"][0][:2] for r in group], [[0, 1], [1, 2], [1, 2], [2, 1], [2, 1]])
            for r, first in zip(group, (a, b, b, a, a), strict=True):
                for pose, scans in zip(self.poses[r["floor"]], r["scans"], strict=True):
                    if pose[0] == "shared":
                        self.assertEqual(scans[1][1:3], [[3, first], [first]])
                        self.assertEqual(scans[0][2], [first] if pose[4] == 1 else [])
                        self.assertEqual(scans[1][-1], "before_window" if first == 1 else "before_connection")
                    else:
                        self.assertEqual(scans[1][2], [3])
                        self.assertEqual(scans[1][-1], "before_connection")

    def test_full_table_checked_with_original_record_numbers(self):
        full = self.report["full_table"]
        self.assertEqual((len(full), self.report["full_trials"]), (12, 48))
        for row, src in zip(full, d.indices._expected(), strict=True):
            self.assertEqual(self.report["listed_speaker_trials"], 48)
            self.assertEqual(row["listed_speaker_visits"], [[1, int(row["floor"] == 4014)]]*2)
            self.assertEqual(row["chain"], src["phases"][-1][5])
            a, b = src["indices"]
            order = [b, a] if row["case"] == "first_at_cap" else [a, b]
            self.assertEqual([c[3] for c in row["chain"]], order)
            first = src["labels"][src["indices"].index(order[0])]
            issue, shared = row["scans"]
            self.assertEqual([t[2] for t in issue], [[3], [3]])
            self.assertEqual([t[1] for t in shared], [[first], [3, first]])
            self.assertEqual([t[2] for t in shared], [[first], [first]])

    def test_natural_returns_continue_on_both_orders(self):
        trials = d._trials(self.rows)
        self.assertEqual(sum(t[1][:1] == [4] for t in trials), 60)
        self.assertEqual(sum(t[1][-1:] == [4] for t in trials), 40)
        for chain in ([1, 2], [2, 1]):
            both = [t for t in trials if [v for v in t[1] if v != 4] == [3, *chain]]
            self.assertEqual(len(both), 36)
            for t in both:
                self.assertEqual(t[0], 49)
                self.assertEqual(t[2:], [[], [96]*3, [], [], "return"])
        for _, seen, read, work, message, _, stop in trials:
            if read:
                self.assertEqual(read, seen[-1:])
                self.assertEqual(message, [0] if read == [1] else [])
                self.assertEqual(stop, "before_window" if read == [1] else "before_connection")
                self.assertEqual(work, [96]*sum(n != 4 for n in seen)+([87, 89] if read == [1] else []))

    def test_arrival_distance_and_opposite_target(self):
        adjacent = {f: [p[1:4] for p in poses if p[0] == "shared" and p[4] == 1 and p[5]]
                    for f, poses in self.poses.items()}
        self.assertEqual(adjacent, {3014: [[15, 17, 1], [16, 17, 0]], 4014: [[18, 16, 2]]})
        for row in self.rows:
            if row["floor"] == 3014:
                # The opposite of this pose targets the issuer, not empty space.
                self.assertIsNone(self.poses[3014][4][5])
                self.assertEqual([v[2] for v in row["scans"][4][2:]], [[3], [3]])
                self.assertEqual(row["scans"][7][0], [2, [], [], [], [], [], "return"])
                self.assertTrue(row["scans"][7][1][2])

    def test_reject_changed_chain_and_substitute_result(self):
        rooms = {r["floor"]: r for r in d.approach.report()["rooms"]}
        reference = d._expected(rooms, False)
        for change in ("index", "premature", "boolean", "missing"):
            altered = deepcopy(self.rows)
            if change == "index":
                altered[2]["chain"][0][0] = 2
            elif change == "premature":
                altered[0]["scans"][6][1][1] = [3]
            elif change == "boolean":
                altered[0]["scans"][6][1][2] = [True]
            else:
                altered.pop()
            with self.assertRaises(ValueError):
                d._check([reference, altered], rooms)

    def test_missing_original_never_falls_back(self):
        with TemporaryDirectory() as root, self.assertRaises((ValueError, FileNotFoundError)):
            d.report(root)


if __name__ == "__main__":
    unittest.main()
