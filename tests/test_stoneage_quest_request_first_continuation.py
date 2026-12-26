from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_continuation as check


class FirstContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = check.report()
        cls.stations = check.sites.site_report()
        cls.edges = check.home._inputs()[1]
        cls.field = check.home.source_scope()
        cls.quiz = check.quiz.source_scope()
        cls.cut = check.EXCLUDED, 297

    def test_same_actor_without_replacing_reward_or_completion(self):
        self.assertEqual(self.data["departures"], [[3, [3006, 21, 16], 1472], [4, [4006, 14, 20], 2066]])
        self.assertEqual(self.data["post"], [[[5, 2427]], [], [1], 1, 20])
        self.assertEqual(self.data["gold"], 99)
        self.assertFalse(any(self.data["limits"].values()))

    def test_borrowed_birth_or_other_state_rejected(self):
        profiles = check.lab.lab_report()["profiles"]
        for key, replacement in (("stop", profiles["birth4"]["stop"]), ("items", []), ("now", [3]),
                                 ("end", []), ("saved", 6), ("confirmed", 2), ("placements", 21)):
            invalid = deepcopy(profiles)
            invalid["birth3"][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                check._departures(invalid)

    def test_shared_arguments_are_counted_only_once(self):
        self.assertEqual((self.data["pairs"], self.data["distinct_scripts"]), (28, 25))
        self.assertEqual(self.data["classes"], dict(
            request=[3, 35, 44, 63], repeat=[1], notice=[32, 33, 34, 38, 39, 41, 42, 45, 64],
            random_boundary=[5, 8, 9, 13, 15, 16, 18, 19, 23, 24, 25, 26, 40, 65]))
        rows = self.data["readings"]
        self.assertEqual(len(rows), 25)
        self.assertEqual([r[0] for r in rows if len(r[0]) > 1], [[15, 16], [32, 33, 34]])
        self.assertEqual(len(self.data["same_sequence"]), 16)
        self.assertEqual(set(self.data["same_sequence"]) & set(self.data["classes"]["request"]), {3})

    def test_one_branch_lost_changed_or_reordered(self):
        rows = self.data["readings"]
        for index in (0, 1):
            for field, changed in enumerate(([63], [0, 1], [0, 4, 231], "_rand")):
                inputs = [deepcopy(rows), deepcopy(rows)]
                row, = [r for r in inputs[index] if r[0] == [3]]
                row[field] = changed
                with self.subTest(index=index, field=field), self.assertRaises(ValueError):
                    check._classify(self.stations, inputs, self.data["same_sequence"])
        for inputs in ([rows], [rows, rows[:-1]], [rows[::-1], rows[::-1]]):
            with self.assertRaises(ValueError):
                check._classify(self.stations, inputs, self.data["same_sequence"])

    def test_cannot_move_a_request_to_a_selected_notice(self):
        forged = deepcopy(self.stations)
        row, = [p for p in forged["pairs"] if p["number"] == 32]
        row["request"]["ordinal"] = 5
        with self.assertRaises(ValueError):
            check._groups(forged)

    def test_all_candidates_held_with_different_evidence(self):
        self.assertEqual(self.data["field_floor_upper_bound"], 226)
        self.assertEqual(self.data["quiz_exits"], [3138, 3140, 3196, 3198, 3264, 3266])
        self.assertEqual(self.data["candidates"], {
            "3": dict(floors=[1400], held="outside_floor_bound"),
            "35": dict(floors=[100], held="outside_field_component"),
            "44": dict(floors=[810, 850], held="disconnected_approaches"),
            "63": dict(floors=[5500], held="outside_floor_bound")})

    def test_field_exclusion_list_and_region_separation(self):
        for cut in ((check.EXCLUDED[1:], 297), (check.EXCLUDED, 201)):
            with self.assertRaises(ValueError):
                check._bound(self.edges, self.field, self.quiz, cut)
        floors, _, refs = check._bound(self.edges, self.field, self.quiz, self.cut)
        for bound in ((floors, 201, refs), (floors | {1400}, 297, refs), (floors | {5500}, 297, refs)):
            with self.assertRaises(ValueError):
                check._access(self.stations, [3, 35, 44, 63], bound)

    def test_unchanged_floor_and_reference_with_different_landing(self):
        for ref in (861, 3134, 3194, 3266):
            edges = [e._replace(destination=(e.destination[0], 0, 0)) if e.ref == ref else e
                     for e in self.edges]
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                check._bound(edges, self.field, self.quiz, self.cut)

    def test_competing_return_cannot_replace_selected_edge(self):
        forged = deepcopy(self.quiz)
        row = next(r for r in forged["transfers"] if not r["selected"])
        row["selected"] = True
        with self.assertRaises(ValueError):
            check._bound(self.edges, self.field, forged, self.cut)

    def test_missing_quiz_approach_or_changed_incoming_link(self):
        for key in ("arrivals", "unreachable_exits"):
            forged = deepcopy(self.quiz)
            forged["cuts"][1][key].pop()
            with self.assertRaises(ValueError):
                check._bound(self.edges, self.field, forged, self.cut)
        # Retain the floor pair while changing the individual arrival identity.
        edges = [e._replace(ref=999999) if e.ref == 3262 else e for e in self.edges]
        with self.assertRaises(ValueError):
            check._bound(edges, self.field, self.quiz, self.cut)


if __name__ == "__main__":
    unittest.main()
