"""Numerical cross-checks for unlinked request and terminal sections."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_multiple_gaps as audit


class MultipleGaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["number"]: r for r in cls.doc["entries"]}
        cls.original = {r["number"]: r for r in audit.multiple.report()["entries"]}
        cls.openings = audit.outcomes.report()["entries"]

    def test_distinct_request_and_terminal_denominators(self):
        self.assertEqual(self.doc["summary"], dict(numbers=7, request_numbers=4, requests=5,
                         request_samples=16, terminals=12,
                         independent=dict(changed=1, service_stop=7, opening_only=4),
                         other_intervals=5, comparisons=42, equal_inputs=3, only_field30=0, nearby_replies=3))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(set(self.rows), {4, 6, 10, 11, 21, 27, 31})
        self.assertEqual([n for n, r in self.rows.items() if r["requests"]], [6, 21, 27, 31])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_exact_complement_in_each_owner(self):
        for n, original in self.original.items():
            row = self.rows.get(n, dict(requests=[], terminals=[]))
            for field, endpoint, universe in (
                ("requests", "request", original["requests"]),
                ("terminals", "accept", [a["key"] for a in original["accepts"] if n in a["flags"]])
            ):
                missing = {tuple(t["key"]) for t in row[field]}
                seen = {tuple(w[endpoint]) for w in original["windows"]}
                self.assertFalse(missing & seen)
                self.assertEqual(missing | seen, set(map(tuple, universe)))
                self.assertEqual(len(missing), len(row[field]))

    def test_same_number_and_ordinal_do_not_replace_the_script(self):
        row = self.rows[4]
        terminal, = row["terminals"]
        other, = row["covered_intervals"]
        self.assertEqual(terminal["key"][1], other["accept"][1])
        self.assertNotEqual(terminal["key"][0], other["accept"][0])
        self.assertEqual(terminal["index"], 42)
        self.assertEqual(terminal["witness"]["position"][-2:], ["relay_first", 0])
        self.assertEqual(terminal["before"], [[], [], [], 30, 20])
        self.assertEqual(terminal["witness"]["post"], [[], [], [4], 30, 20])
        self.assertEqual(terminal["comparisons"], [])

    def test_other_ending_sections_and_same_header_controls_stay_out(self):
        for n, i, missing, seen, rejected in ((10, 53, 1, 0, 24), (11, 54, 0, 1, 20)):
            row = self.rows[n]
            terminal, = row["terminals"]
            self.assertEqual((terminal["index"], terminal["key"][1]), (i, missing))
            self.assertEqual(terminal["other_selections"], rejected)
            self.assertEqual(terminal["near"], [])
            self.assertIsNone(terminal["witness"])
            self.assertEqual([w["accept"][1] for w in row["covered_intervals"]], [seen, seen])

    def test_three_matching_inputs_have_no_continuation_at_the_terminal(self):
        matches = []
        for n, owner in self.rows.items():
            for t in owner["terminals"]:
                for ref in t["comparisons"]:
                    s = owner["requests"][ref["request"]]["samples"][ref["sample"]]
                    if not ref["differences"]:
                        self.assertEqual(s["comparison_state"], t["before"])
                        matches.append((n, t["index"], s["position"]))
        self.assertEqual(matches, [
            (6, 19, ["observations", "6", "route", 0]),
            (6, 19, ["observations", "cross", "1-6", "rows", 0]),
            (6, 19, ["observations", "cross", "2-6", "rows", 0]),
        ])
        self.assertEqual(self.rows[6]["boundary"]["early"], "decline")
        self.assertEqual(self.rows[6]["covered_intervals"], [])
        self.assertEqual(self.rows[6]["terminals"][0]["comparisons"][1]["differences"], ["slots", "end"])
        self.assertEqual(self.rows[6]["boundary"]["carried_input"][0], [[5, 2427], [6, 2414], [7, 2414]])

    def test_field30_stays_at_event_two_in_both_orders(self):
        branch = audit.multiple.sections.branches
        trials = branch.load_report()["observations"]["cross"]
        controls = {r["position"][2]: r for r in self.rows[6]["requests"][0]["samples"]
                    if r["position"][1] == "cross"}
        self.assertEqual(set(controls), {"1-2", "1-6", "2-2", "2-6"})
        for name, sample in controls.items():
            field, first = map(int, name.split("-"))
            self.assertEqual(sample["event2_field30"], field)
            self.assertIsNone(sample["field30"])
            trial = trials[name]
            values = [branch.field30_for_site(site, field) for site in trial["order"]]
            self.assertEqual(values, [field, field, None, None] if first == 2 else [None, None, field, field])
        self.assertEqual(branch.field30_for_site(21, 0), 0)
        self.assertIsNone(branch.field30_for_site(61, 0))
        with self.assertRaises(ValueError):
            branch.field30_for_site(21.0, 1)

    def test_two_equal_bags_in_crossovers_lead_to_a_different_request(self):
        samples = self.rows[6]["requests"][0]["samples"]
        terminal, single = self.rows[6]["terminals"]
        cross = [samples[r["sample"]] for r in terminal["comparisons"] if not r["differences"]
                 and samples[r["sample"]]["position"][1] == "cross"]
        self.assertEqual([c["event2_field30"] for c in cross], [1, 2])
        self.assertEqual([c["position"][2] for c in cross], ["1-6", "2-6"])
        for c in cross:
            self.assertEqual(c["comparison_state"], terminal["before"])
            self.assertNotEqual(c["following"]["script"], terminal["key"][0])
            self.assertEqual(c["last_post"][1:3], [[6], [2]])
        self.assertEqual([c["last_post"][0] for c in cross],
                         [[[5, 2414], [6, 2414], [7, 2414]], [[5, 2415]]])
        self.assertTrue(all("slots" in c["differences"] for c in single["comparisons"]))
        self.assertEqual(len({s["trace"] for s in [samples[0], *cross]}), 1)

    def test_pet_trial_indices_are_bound_to_scripts_not_scan_hashes(self):
        for n, positions in ((6, [26, 27]), (31, [13, 14, 15, 16, 17])):
            contacts = self.rows[n]["terminals"]
            self.assertEqual([t["witness"]["position"] for t in contacts], [["trials", i] for i in positions])
            for t in contacts:
                self.assertNotIn("post", t["witness"])
                self.assertEqual(t["witness"]["stop"], audit.outcomes.service.PET)
        calls = {(c["script"], c["ordinal"]): c for c in audit.pets.report()["calls"]}
        row = deepcopy(self.openings[2])
        row["witnesses"][0]["position"] = ["trials", 14]
        with self.assertRaises(ValueError):
            audit._independent(row, calls)
        row = deepcopy(self.openings[19])
        row["witnesses"][0]["post"] = row["before"]
        with self.assertRaises(ValueError):
            audit._independent(row, calls)

    def test_original_random_stop_has_no_selected_group_or_successor(self):
        owner = self.rows[21]
        b = owner["boundary"]
        self.assertEqual(b["stop"]["stop"], "_NPC_RandItemGet")
        self.assertNotIn("selected", b["stop"])
        self.assertNotIn("post", b["stop"])
        self.assertEqual(b["stop"]["before"], b["independent"]["before"])
        self.assertEqual((b["independent"]["event"], b["independent"]["trial"]), (22, 28))
        terminal, = owner["terminals"]
        self.assertEqual(terminal["index"], 32)
        self.assertEqual(terminal["comparisons"][0]["differences"], ["slots"])
        other, = terminal["near"]
        self.assertEqual(other["differences"], ["end"])
        self.assertEqual(other["before"][2], [20, 22])
        self.assertIsNone(terminal["witness"])

    def test_supplied_material_is_not_an_acquisition(self):
        owner = self.rows[27]
        b = owner["boundary"]
        self.assertEqual((b["item"], b["initial"], b["inserted"], b["removed_input"]), (2533, 2, 0, 2))
        terminal, = owner["terminals"]
        self.assertEqual(terminal["index"], 11)
        a, b = terminal["near"]
        self.assertEqual(a["trace"], b["trace"])
        self.assertNotEqual(a["before"], b["before"])
        self.assertEqual([a["differences"], b["differences"]], [["level"], ["now", "level"]])
        for trial in owner["requests"][0]["samples"]:
            self.assertNotIn(2533, dict(trial["comparison_state"][0]).values())

    def test_station_equal_states_preserve_first_and_second_insertion_origins(self):
        owner = self.rows[31]
        replacement, held = owner["requests"]
        self.assertEqual([replacement["key"][1], held["key"][1]], [1, 2])
        self.assertEqual([len(replacement["samples"]), len(held["samples"])], [3, 2])
        self.assertEqual(owner["boundary"]["excluded_full"], "28-full")
        trials = [*replacement["samples"][1:], held["samples"][1]]
        self.assertEqual([t["position"][1] for t in trials], [4, 5, 3])
        self.assertEqual([len(t["before"][0]) for t in trials], [5, 5, 6])
        self.assertTrue(all(t["after_take"] == trials[0]["after_take"] for t in trials))
        for t in owner["terminals"]:
            self.assertEqual(Counter(tuple(r["differences"]) for r in t["comparisons"]),
                             {("level",): 1, ("slots", "level"): 4})

    def test_active_revisit_and_failed_insert_cannot_count_as_a_take(self):
        station = audit.multiple.sections.stations
        controls = station.load_report()["observations"]["controls"]
        for tag, site, start, _ in station.controls():
            if tag in ("replace_insert", "keep31", "full_replace"):
                with self.assertRaises(ValueError):
                    audit._take(31, station.PATHS[site], audit._post(start), controls[tag], station.NAME, [tag])

    def test_ambiguous_opening_bad_section_or_boolean_group_rejected(self):
        terminal, = self.rows[27]["terminals"]
        opening = self.openings[terminal["index"]]
        key = (27, *terminal["key"])
        for group in ([], [opening, opening], [dict(opening, section="other")], [dict(opening, group=True)]):
            with self.assertRaises(ValueError):
                audit._opening(27, terminal, {key: group})

    def test_cannot_mark_unrelated_end_as_connected(self):
        for field, value in (("accept", self.rows[4]["terminals"][0]["key"]),
                             ("completed_flags", [12]), ("request", ["other", 1])):
            owner = deepcopy(self.original[10])
            owner["windows"][0][field] = value
            with self.assertRaises(ValueError):
                audit._missing(owner)

    def test_number_filter_is_detached_and_type_strict(self):
        local = audit.report(number=31)
        self.assertEqual(local["summary"]["comparisons"], 25)
        self.assertEqual(local["scope_sha256"], self.doc["sha256"])
        self.assertEqual(local["sha256"], audit.digest(local["entries"]))
        local["entries"][0]["terminals"].clear()
        self.assertEqual(audit.report(number=31)["entries"], [self.rows[31]])
        for n in (True, 31.0, "31", 28):
            with self.assertRaises(ValueError):
                audit.report(number=n)


if __name__ == "__main__":
    unittest.main()
