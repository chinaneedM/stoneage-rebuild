"""Match intact, ordered 28/31 inventories and reject rebadged station evidence."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_station_outcomes as audit


class StationOutcomes(unittest.TestCase):
    def setUp(self):
        doc = audit.report()
        self.entries, self.other = doc["entries"], doc["different_inputs"]
        self.rows = {e["index"]: e for e in self.entries}

    def test_original_opening_indices_and_owned_inputs(self):
        self.assertEqual(set(self.rows), set(range(2, 7)) | set(range(62, 178)))
        self.assertEqual(Counter(e["status"] for e in self.entries),
                         dict(opening_only=45, declined=1, returned=70, service_stop=5))
        self.assertEqual(Counter(e["source"] for e in self.other), dict(offers=5, chain=4, controls=3))
        self.assertEqual(audit.report()["summary"]["multiple"], [82, 177])
        self.assertEqual([(w["source"], w["position"]) for w in self.rows[82]["witnesses"]],
                         [("matrix", 14), ("chain", 1)])
        self.assertEqual(self.rows[65]["status"], "opening_only")
        self.assertEqual(self.rows[66]["before"][0], [[5, 2508], [6, 2507]])
        both, = self.rows[66]["witnesses"]
        self.assertEqual((both["position"], both["post"][0][-1]), ("both", [7, 2508]))
        left, right = self.rows[65], self.rows[66]
        self.assertEqual(left["before"][0], [[5, 2507], [6, 2508]])
        self.assertEqual(left["witnesses"], [])
        self.assertNotEqual(audit._key(left["script"], [0, 1], left["before"]),
                            audit._key(right["script"], [0, 1], right["before"]))

    def test_site_21_no_borrowed_confirmation(self):
        group = audit.report(site=21)
        self.assertEqual(group["scope_sha256"], audit.ROWS_SHA256)
        self.assertEqual(group["sha256"], audit.digest([group["entries"], group["different_inputs"]]))
        self.assertEqual(group["summary"]["outcomes"], dict(opening_only=2, declined=1, returned=2))
        self.assertEqual(group["entries"], [self.rows[i] for i in range(162, 167)])
        empty, = audit.report(index=162)["entries"]
        self.assertEqual((empty["point"], empty["ordinal"], empty["group"]), ([31705, 36, 41], 2, 1))
        decline, = empty["witnesses"]
        self.assertEqual((decline["position"], decline["replies"], decline["post"]), (62, [8], empty["before"]))
        for i in (163, 164):
            grant, = self.rows[i]["witnesses"]
            self.assertEqual(grant["post"][0], self.rows[i]["before"][0]+[[6, 2516]])
        for i in (165, 166):
            self.assertEqual((self.rows[i]["ordinal"], self.rows[i]["witnesses"]), (0, []))

    def test_a_section_match_alone_would_hide_all_45_missing_replies(self):
        pending = [r for r in self.entries if r["status"] == "opening_only"]
        returned = [r for r in self.entries if r["status"] == "returned"]
        unordered = []
        for row in pending:
            same = [r for r in returned if (r["script"], r["ordinal"], r["group"], r["before"][1:])
                    == (row["script"], row["ordinal"], row["group"], row["before"][1:])]
            self.assertTrue(same)
            ids = sorted(v for _, v in row["before"][0])
            self.assertEqual(len(ids), 2)
            for match in same:
                self.assertNotEqual(row["before"][0], match["before"][0])
                if ids == sorted(v for _, v in match["before"][0]):
                    unordered.append((row["index"], match["index"]))
        self.assertEqual(unordered, [(65, 66)])

    def test_terminal_faults_do_not_overwrite_the_normal_return(self):
        entry = self.rows[177]
        self.assertEqual(entry["before"][0], [[5+i, x] for i, x in enumerate(audit.stations.REQUIRED)])
        normal, factory, insertion = entry["witnesses"]
        self.assertEqual(normal["post"][0], entry["before"][0]+[[10, 2517]])
        for w in (factory, insertion):
            self.assertEqual(w["status"], "missing_item")
            self.assertEqual(w["post"], [entry["before"][0], [], [28], 31, 20])
        self.assertNotEqual(factory["trace"], insertion["trace"])

    def test_pet_stop_and_carried_refusal_are_different_inputs(self):
        self.assertEqual(len({self.rows[i]["section"] for i in range(2, 7)}), 5)
        for i in range(2, 7):
            site = audit.report(site=23+i)
            e, = site["entries"]
            carried, = site["different_inputs"]
            self.assertEqual(e["before"], [[[5, 2517]], [31], [28], 1, 20])
            self.assertEqual((carried["before"][0][-1], carried["before"][3]), ([10, 2517], 31))
            self.assertEqual((carried["replies"], carried["post"]), ([8], carried["before"]))
            stop, = e["witnesses"]
            self.assertEqual((stop["position"], stop["replies"], stop["stop"]),
                             (i+11, [4, 1], audit.service.PET))
            self.assertTrue(stop["side_decline"])
            self.assertNotIn("post", stop)

    def test_all_five_service_stops_keep_original_positions_and_checks(self):
        for i in range(2, 7):
            entry = self.rows[i]
            row = audit.service.verified_row(entry)
            pos = entry["witnesses"][0]["position"]
            audit._stop(entry, row, position=pos)
            with self.assertRaises(ValueError):
                audit._stop(entry, row, position=pos+1)
            cancel, confirm = deepcopy(row), deepcopy(row)
            cancel["scans"][1][2] = {"EventDelItem": [1]}
            confirm["scans"][-2][1] = []
            for changed in (cancel, confirm, dict(row, award=True), dict(row, service_return=True),
                            dict(row, reads_sha256="0"*64)):
                with self.subTest(index=i), self.assertRaises(ValueError):
                    audit._stop(entry, changed, position=pos)

    def test_swapping_positions_or_inventing_a_post_state_breaks_the_pin(self):
        for case in ("service_site", "same_site", "reordered_items", "refusal", "fault", "different_input"):
            with self.subTest(case=case):
                doc = audit.report()
                entries, other = doc["entries"], doc["different_inputs"]
                witnesses = {r["index"]: r["witnesses"] for r in entries}
                if case == "service_site":
                    witnesses[2][0], witnesses[3][0] = witnesses[3][0], witnesses[2][0]
                elif case == "same_site":
                    witnesses[82].reverse()
                elif case == "reordered_items":
                    witnesses[65].append(witnesses[66].pop())
                elif case == "refusal":
                    witnesses[162][0]["post"][0].append([5, 2516])
                elif case == "fault":
                    witnesses[177][1]["post"] = witnesses[177][0]["post"]
                else:
                    next(r for r in other if r["source"] == "offers")["before"][3] = 1
                with self.assertRaisesRegex(ValueError, "source position"):
                    audit._validate(entries, other)
        self.assertEqual(audit.report()["entries"], self.entries)

    def test_bad_slot_request_or_ack_is_not_a_grant(self):
        entry = self.rows[177]
        raw = audit.stations.load_report()["observations"]["chain"][6]
        for changes in (dict(inserted=[10, 11]), dict(inserted=[10.0]), dict(inserted=[11]),
                        dict(requested=[2517, 2517]), dict(requested=[2517.0]), dict(requested=[]),
                        dict(post=entry["before"]), dict(replies=[4, True]), dict(replies=[4, 1, 1])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit._returned(24, entry["before"], dict(raw, **changes))

    def test_same_final_bag_has_three_distinct_histories(self):
        doc = audit.handoff()
        normal, factory, insert, full = doc["pairs"]
        self.assertEqual([r["index"] for r in doc["pairs"]], [3, 4, 5, 6])
        self.assertEqual([r["insertion_step"] for r in doc["pairs"]], [0, 1, 1, None])
        self.assertEqual(normal["after"], factory["after"])
        self.assertEqual(normal["after"], insert["after"])
        self.assertEqual(len({r["first"] for r in (normal, factory, insert)}), 3)
        self.assertEqual(factory["again"], insert["again"])
        self.assertEqual(full["after"][1:3], [[], [28]])
        self.assertNotIn(2517, dict(full["after"][0]).values())
        self.assertFalse(any(doc["limits"].values()))

    def test_no_matching_confirmation_even_after_isolated_replacement(self):
        doc = audit.handoff()
        for row in doc["pairs"][:3]:
            self.assertEqual([r["trial"] for r in row["comparisons"]], list(range(13, 18)))
            self.assertTrue(all(r["same_decline_input"] and r["confirmation_differences"] == ["slots", "level"]
                                for r in row["comparisons"]))
        self.assertTrue(all(r["confirmation_differences"] == ["level"] for r in doc["isolated"]["comparisons"]))

    def test_final_slot_cannot_be_grafted_onto_a_failed_first_contact(self):
        from tools import stoneage_quest_request_delivery_revisits as revisits
        failed = revisits.report()["entries"][4]
        failed["first"]["post"][0] = failed["again"]["post"][0]
        with self.assertRaises(ValueError):
            audit._origin(failed)
        failed["first"]["inserted"] = [10]
        with self.assertRaises(ValueError):
            audit._origin(failed)

    def test_unknown_or_ambiguous_queries(self):
        for query in (dict(site=True), dict(index=2.0), dict(index=1), dict(site=0), dict(site=21, index=162)):
            with self.subTest(query=query), self.assertRaises(ValueError):
                audit.report(**query)


if __name__ == "__main__":
    unittest.main()
