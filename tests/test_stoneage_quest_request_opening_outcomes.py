"""Check the original ACCEPT input positions without joining different actors or branches."""
from collections import Counter
from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_opening_outcomes as audit
from tools import stoneage_quest_request_multiple_status as multiple
from tools.stoneage_quest_exchange_sites import _load


class OpeningOutcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_every_input_counted_once_even_with_several_observations(self):
        self.assertEqual([e["index"] for e in self.rows], list(range(178)))
        expected = dict(inserted=87, missing_item=1, changed=3, unchanged=2,
                        service_stop=12, declined=1, opening_only=72)
        self.assertEqual(Counter(e["status"] for e in self.rows), expected)
        summary = self.doc["summary"]
        self.assertEqual((summary["inputs"], summary["outcomes"], summary["returned"]), (178, expected, 93))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        for e in self.rows:
            self.assertEqual(e["field30"], 2 if e["number"] == 2 else None)
            self.assertEqual(bool(e["witnesses"]), e["status"] != "opening_only")

    def test_similar_inputs_cannot_supply_missing_replies(self):
        for i in (24, 47, 57, 58, 65):
            self.assertEqual(self.rows[i]["witnesses"], [], i)
        self.assertEqual(self.rows[24]["before"][0], [[5, 2414], [6, 2424], [7, 2425]])
        self.assertEqual(self.rows[57]["before"][3], 1)
        self.assertEqual(self.rows[58]["before"][4], 20)
        self.assertEqual(self.rows[48]["witnesses"][0]["post"][0], [[5, 2415]])
        self.assertEqual(self.rows[66]["witnesses"][0]["post"][0][-1], [7, 2508])

    def test_near_matches_retain_the_actual_difference(self):
        def differences(i):
            return [a["differs"] for a in self.rows[i]["alternatives"]]
        self.assertEqual(differences(24), [{"slots": [[5, 2414], [6, 2425], [7, 2424]]}])
        self.assertEqual(differences(47), [{"field30": 1}, {"field30": 8}])
        self.assertEqual(differences(48), [{"field30": 4}])
        self.assertEqual(differences(57), [{"level": 16}])
        self.assertEqual(differences(58), [{"field17": 21}])
        self.assertEqual(self.rows[61]["witnesses"][0]["selected"], [[3, 1], None, [3, 1], [3, 1]])

    def test_all_source_positions_resolve_to_the_original_receipts(self):
        load = cache(_load)
        services = audit.service.report()["entries"]
        counts = Counter()
        for entry in self.rows:
            for w in entry["witnesses"] + entry["alternatives"]:
                row = load(w["source"], w["blob"])
                for part in w["position"]:
                    row = row[part]
                if w["position"][0] == "trials":
                    call = services[w["position"][1]]
                    self.assertEqual(row, [call["scans"], call["reads_sha256"]])
                    self.assertEqual(audit.digest(call), w["trace"])
                    counts["service"] += 1
                elif w["position"][1] == "matrix":
                    self.assertEqual(row[-1], w["trace"])
                    counts["matrix"] += 1
                else:
                    self.assertEqual(audit.digest(row), w["trace"])
                    counts["direct"] += 1
        self.assertEqual(counts, dict(service=11, matrix=69, direct=35))

    def test_incomplete_or_invalid_confirmation_before_counting(self):
        row = audit.branches.load_report()["observations"]["2"]["routes"]["2"][1]
        self.assertEqual(audit._outcome(self.rows[48], row), "inserted")
        for changes in (dict(replies=[4, True]), dict(selected=[[1, 1]] * 2), dict(stop="unknown"),
                        dict(headers=[[12, 235]]), dict(inserted=[5.0]), dict(cleared=[5, 5]),
                        dict(cleared=[]), dict(requested=[2415, 2415]), dict(requested=[2415.0]),
                        dict(inserted=[]), dict(post=self.rows[48]["before"])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit._outcome(self.rows[48], dict(row, **changes))

    def test_full_bag_and_terminal_faults_do_not_create_rewards(self):
        full = self.rows[17]
        w = full["witnesses"][0]
        self.assertEqual((full["status"], w["requested"], w["inserted"]), ("missing_item", [2418], []))
        self.assertEqual(w["post"], [[[i, 2417] for i in range(5, 20)], [], [4], 1, 20])
        self.assertEqual(len(self.rows[82]["witnesses"]), 2)
        terminal = self.rows[177]
        self.assertEqual(terminal["status"], "inserted")
        self.assertCountEqual([w["inserted"] for w in terminal["witnesses"]], [[10], [], []])
        self.assertEqual(len({w["trace"] for w in terminal["witnesses"]}), 3)

    def test_service_stop_is_not_a_return_even_after_an_insertion(self):
        stops = [w for e in self.rows for w in e["witnesses"] if w["status"] == "service_stop"]
        self.assertEqual(Counter(w["stop"] for w in stops),
                         {"_NPC_EventAddPet": 10, "_NPC_RandItemGet": 1, "_NPC_EventWarpNpc": 1})
        self.assertTrue(all("post" not in w for w in stops))
        warp = self.rows[0]["witnesses"][0]
        self.assertEqual((warp["requested"], warp["inserted"]), ([2765], [5]))
        self.assertEqual(self.rows[43]["witnesses"][0]["replies"], [4, 32, 32, 32, 1])

    def test_confirmed_no_change_is_distinct_from_decline_or_flags_only(self):
        for i in (30, 35, 162):
            row = self.rows[i]
            w = row["witnesses"][0]
            self.assertEqual(w["post"], row["before"])
            self.assertEqual(w["replies"], [8] if i == 162 else [4, 1])
            self.assertEqual(row["status"], "declined" if i == 162 else "unchanged")
        self.assertEqual([r["index"] for r in self.rows if r["status"] == "changed"], [34, 42, 49])
        self.assertEqual(self.rows[34]["witnesses"][0]["post"], [[[5, 2487]], [], [20], 1, 20])
        self.assertEqual(self.rows[61]["witnesses"][0]["replies"], [32, 4, 1])

    def test_independent_inputs_do_not_extend_continuous_routes(self):
        starts, terminals = set(), {}
        for row in multiple.report()["entries"]:
            n = row["number"]
            requests = set(map(tuple, row["requests"]))
            ends = {tuple(a["key"]) for a in row["accepts"] if n in a["flags"]}
            for w in row["windows"]:
                requests.discard(tuple(w["request"]))
                ends.discard(tuple(w["accept"]))
            starts.update((n, *key) for key in requests)
            for path, ordinal in ends:
                match, = (r for r in self.rows if (r["script"], r["ordinal"]) == (path, ordinal))
                self.assertEqual((match["number"], match["group"]), (n, 1))
                terminals[match["index"]] = match["status"]
        self.assertEqual(Counter(s[0] for s in starts), {6: 1, 21: 1, 27: 1, 31: 2})
        self.assertEqual(terminals, {**dict.fromkeys((2, 3, 4, 5, 6, 19, 20), "service_stop"),
                                     **dict.fromkeys((11, 32, 53, 54), "opening_only"), 42: "changed"})

    def test_filters_preserve_indices_and_hash_only_selected_entries(self):
        for field, value in (("index", 0), ("number", 2), ("status", "unchanged")):
            result = audit.report(**{field: value})
            selected = [e for e in self.rows if e[field] == value]
            self.assertEqual(result["entries"], selected)
            self.assertEqual(result["summary"]["inputs"], len(selected))
            self.assertEqual(result["sha256"], audit.digest(selected))
        for query in (dict(index=True), dict(index=178), dict(index=-1), dict(number=2.0),
                      dict(number=999), dict(status="unknown"), dict(status=1), dict(index=47, number=2)):
            with self.subTest(query=query), self.assertRaises(ValueError):
                audit.report(**query)

    def test_relabelled_or_forged_rows_are_rejected(self):
        for case in ("direction", "inventory", "flag", "service", "position", "reply"):
            rows = deepcopy(self.rows)
            if case == "direction":
                rows[47]["field30"] = 1
            elif case == "inventory":
                rows[24]["before"][0][1:] = [[6, 2425], [7, 2424]]
            elif case == "flag":
                rows[58]["before"][4] = 21
            elif case == "service":
                rows[0]["witnesses"][0]["post"] = rows[0]["before"]
            elif case == "position":
                rows[26]["witnesses"], rows[27]["witnesses"] = rows[27]["witnesses"], rows[26]["witnesses"]
            else:
                rows[34]["witnesses"][0]["replies"][-1] = True
            with self.subTest(case=case), self.assertRaises(ValueError):
                audit._validate(rows)

    def test_results_do_not_share_mutable_receipts(self):
        audit.report()["entries"][17]["witnesses"][0]["post"][0].clear()
        self.assertEqual(len(audit.report(index=17)["entries"][0]["witnesses"][0]["post"][0]), 15)


if __name__ == "__main__":
    unittest.main()
