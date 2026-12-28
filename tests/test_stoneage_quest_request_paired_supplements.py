"""A satisfied condition need not own the measured offer or its reply."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_paired_supplements as audit


class PairedSupplements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.sites = {r["site"]: r for r in cls.doc["entries"] if r["result"] == "masked"}
        cls.teams = {r["number"]: r for r in cls.doc["entries"] if r["result"] == "service_stop"}
        cls.targets = audit.paired._targets(audit.paired.index.collect()[1])
        cls.archive = audit.paired.collect()
        cls.vectors = list(audit.paired._vectors(cls.targets, cls.archive["inputs"]))
        cls.station = audit.stations.load_report()

    def test_scope(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "6f53a7bbc59965da6609c1fc9893b367975d870211856f0170efe893d5cfc528")
        self.assertEqual(self.doc["summary"], dict(
            groups=26, results=dict(masked=23, service_stop=3), masking_openings=46,
            station_addresses=53, station_inputs=52, extra_inputs=6,
            other_selection_outcomes=dict(returned=50, declined=1, no_request=1, missing_item=1),
            ordered_inputs=21, independent_declines=6, carried_stops=19, different_initial_rosters=16))
        self.assertFalse(any(self.doc["limits"].values()))
        teams = set(audit.paired._roster_cases(self.targets))
        for container in (list, tuple):
            keys = [container(key) for key in self.archive["masked"]]
            audit._partition(self.targets, dict(self.archive,masked=keys), self.vectors, teams)
            for changed in (keys[::-1], keys[:-1], [container((keys[0][0],2,2.0)),*keys[1:]]):
                with self.assertRaises(ValueError):
                    audit._partition(self.targets, dict(self.archive,masked=changed), self.vectors, teams)
        array = {(p, i, j) for p, i, j, _ in self.vectors}
        universe = {(p, i, j) for (p, i), t in self.targets.items() for j in range(1, len(t["group_sizes"])+1)}
        self.assertEqual({(r["script"], r["ordinal"], r["group"]) for r in self.doc["entries"]}, universe-array)

    def test_station_selection_and_addresses(self):
        seen = set()
        selections = Counter()
        for site, entry in self.sites.items():
            self.assertEqual(list(self.archive["masked"][entry["position"][1]]), [entry["script"], 2, 2])
            self.assertFalse({"selected", "post", "replies"} & entry.keys())
            for opening in entry["openings"]:
                i = opening["index"]
                self.assertEqual(opening["trace"], audit.digest(self.archive["openings"][i]))
                self.assertEqual(opening["before"], audit._post(self.vectors[i][-1]))
            for w in entry["comparisons"]:
                self.assertEqual(w["selected_section"], self.targets[entry["script"], w["selected"][0]]["section"])
                self.assertIn(2, w["matched"])
                self.assertNotEqual(w["selected"], [2, 2])
                selections[tuple(w["selected"])] += 1
                key = tuple(w["position"])
                self.assertNotIn(key, seen)
                seen.add(key)
                raw = self.station
                for part in key:
                    raw = raw[part]
                self.assertEqual(w["trace"], audit.digest(raw))
                self.assertEqual(w["trial_trace"], raw[-1] if key[1] == "matrix" else w["trace"])
        self.assertEqual(selections, {(2, 1): 29, (0, 1): 22, (1, 1): 2})

    def test_reversed_pair_and_full_controls(self):
        entry = self.sites[5]
        self.assertEqual([(o["index"], o["selected"]) for o in entry["openings"]], [(82, [2, 1]), (84, [1, 1])])
        matrix, chain, _, new, held = entry["comparisons"]
        self.assertEqual(matrix["before"], chain["before"])
        self.assertNotEqual(matrix["trace"], chain["trace"])
        self.assertEqual([(o["position"][-1], o["requested"], o["inserted"]) for o in (new, held)],
                         [("full_new", [], []), ("full_held", [2507], [])])
        carried = [(site, w["position"][-1]) for site, r in self.sites.items() for w in r["comparisons"]
                   if w["position"][1] == "chain" and w["opening_index"] is None]
        self.assertEqual(sorted(carried), [(8, 2), (12, 3), (15, 4), (19, 5)])

    def test_decline_owner_is_first_group(self):
        refusal, other = self.sites[21]["comparisons"]
        self.assertEqual((refusal["position"], refusal["selected"], refusal["replies"]),
                         (["observations", "matrix", 62], [2, 1], [8]))
        self.assertEqual(refusal["before"], refusal["post"])
        self.assertEqual(other["selected"], [0, 1])
        self.assertEqual(other["status"], "returned")

    def test_ordered_rosters(self):
        self.assertEqual({n: r["position"] for n, r in self.teams.items()},
                         {15: ["trials", 52], 16: ["trials", 53], 35: ["trials", 60]})
        for n, entry in self.teams.items():
            self.assertNotIn("post", entry)
            self.assertEqual(entry["stop"], audit.rosters.decisions.TEAM)
            self.assertEqual(len(entry["inputs"]), 7)
            for o in entry["inputs"]:
                if "decline" in o:
                    self.assertEqual(o["decline"]["post"], entry["before"])
                if "carried" in o:
                    self.assertNotIn("post", o["carried"])
                    self.assertEqual(o["carried"]["stop"], audit.rosters.checks.TRANSFER)
                    self.assertEqual(o["final_control"]["same_initial_roster"], o["roster"] == entry["roster"])
                else:
                    self.assertIn(n, (15, 16))
                    self.assertEqual(o["result"], "declined")
                    self.assertEqual(o["decline"]["position"][-1], "fifth")

    def test_reject_repeated_address_and_changed_reply(self):
        for mode in ("duplicate", "wrong_source", "wrong_input"):
            station = deepcopy(audit.outcomes.report())
            row = next(r for r in station["entries"] if r["index"] == 82)
            if mode == "duplicate":
                row["witnesses"].append(row["witnesses"][0])
            elif mode == "wrong_source":
                row["witnesses"][0]["position"] = 13
            else:
                row["before"][3] += 1
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._masked(self.targets, self.archive, self.vectors, station, self.station)

    def test_reject_promoted_second_group_and_changed_slots(self):
        first, second = self.sites[5]["openings"]
        with self.assertRaises(ValueError):
            audit._matches(5, self.targets, first["before"], [2, 2])
        slots = deepcopy(second["before"])
        slots[0][0][0] += 1
        with self.assertRaises(ValueError):
            audit._matches(5, self.targets, slots, second["selected"])

    def test_reject_borrowed_decline_or_switched_final(self):
        modules = (audit.paired.roster, audit.rosters.carried, audit.rosters.checks, audit.rosters.decisions)
        archive = {m.NAME: audit._load(m.NAME, m.BLOB) for m in modules}
        for mode in ("decline", "control"):
            rows = [r for r in audit.rosters.report()["entries"] if r["number"] == 15]
            key = (rows[0]["script"], 0, 1)
            if mode == "decline":
                a, b = [r for r in rows if "decline" in r]
                a["decline"], b["decline"] = b["decline"], a["decline"]
            else:
                control = rows[0]["carried"]["final_control"]
                control["same_initial_roster"] = not control["same_initial_roster"]
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._team(self.targets, key, rows, archive)
