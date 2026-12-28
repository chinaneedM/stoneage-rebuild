from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_pair_inputs as audit


class PairInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        audit._archive.cache_clear()
        with patch.object(audit.recovery, "_replay", side_effect=AssertionError("disk replay")), \
             patch.object(audit.recovery, "_plan", side_effect=AssertionError("save image")):
            cls.baseline = audit.report()

    def setUp(self):
        self.data = deepcopy(self.baseline)
        self.rows = {row["number"]: row for row in self.data["entries"]}

    def reject_rehashed(self):
        self.data.pop("sha256")
        self.data["sha256"] = audit.digest(self.data)
        with self.assertRaises(ValueError):
            audit.verify(self.data)

    def test_keep_pairs_profiles_and_inputs_distinct(self):
        summary = self.data["summary"]
        self.assertEqual((len(self.rows), summary["profiles"], summary["delivery_endpoints"],
                          summary["distinct_inputs"]), (28, 21, 30, 27))
        self.assertEqual(summary["classes"], dict(same_sequence=16, materials_preloaded=4,
                                                  service_stops=7, flag_conflict=1))
        self.assertEqual([sum(len(r["endpoints"]) for r in self.rows.values() if r["status"] == kind)
                          for kind in ("same_sequence", "materials_preloaded")], [21, 9])
        self.assertEqual((summary["matching_inputs"], summary["different_inputs"]), (4, 26))
        self.assertEqual(summary["differing_fields"], dict(slots=15, now=7, end=11, level=18, field17=3))
        self.assertEqual(summary["new_replies"], 0)
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(audit.verify(self.data), self.baseline)

    def test_equal_input_and_equal_observation_do_not_identify_the_receipt(self):
        matched = {n: r["opening_index"] for n, r in self.rows.items()
                   if any(not e["differences"] for e in r.get("endpoints", []))}
        self.assertEqual(matched, {1: 16, 3: 49, 40: 13, 41: 56})
        for n in matched:
            case, = self.rows[n]["endpoints"]
            witness = case["witness"]
            self.assertTrue(witness["same_trace"] and witness["same_post"])
            self.assertEqual(witness["same_address"], n != 40)
        case, = self.rows[40]["endpoints"]
        self.assertNotEqual(case["witness"]["blob"], case["delivery"]["blob"])
        case["witness"]["same_address"] = True
        self.reject_rehashed()

    def test_matching_post_with_a_different_active_flag(self):
        case, = self.rows[32]["endpoints"]
        self.assertEqual(case["differences"], ["now"])
        self.assertTrue(case["witness"]["same_post"])
        self.assertFalse(case["witness"]["same_trace"])
        self.assertEqual(self.data["summary"]["other_input_same_post"], 1)
        case["before"][1] = []
        case["differences"] = []
        self.reject_rehashed()

    def test_no_pending_contact_is_promoted(self):
        pending = [r for r in self.rows.values() if r.get("opening_status") == "opening_only"]
        self.assertEqual((len(pending), sum(len(r["endpoints"]) for r in pending)), (12, 22))
        self.assertTrue(all(e["differences"] and e["witness"] is None
                            for r in pending for e in r["endpoints"]))
        case, = self.rows[42]["endpoints"]
        self.assertEqual(case["differences"], ["field17"])
        self.assertEqual((self.rows[42]["opening_before"][4], case["before"][4]), (20, 21))
        case["witness"] = self.rows[41]["endpoints"][0]["witness"]
        self.reject_rehashed()

    def test_issuance_and_last_contact_before_delivery_are_distinct(self):
        a, b = self.rows[9]["endpoints"]
        self.assertEqual(a["before"], b["before"])
        self.assertEqual({a["profile"], b["profile"]}, {"route-10", "route-11"})
        for trial in (a, b):
            self.assertEqual([trial[k]["position"][-1] for k in ("request", "preceding", "delivery")],
                             [0, 5, 6])
            self.assertEqual(trial["differences"], ["slots", "now", "end", "level", "field17"])
        b["preceding"] = a["preceding"]
        self.reject_rehashed()

    def test_all_six_material_orders_survive(self):
        cases = self.rows[13]["endpoints"]
        self.assertEqual(len({audit.serialize(e["before"]) for e in cases}), 6)
        self.assertTrue(all(e["before"][0][-1] == [8, 2431] and e["differences"] == ["slots", "level"]
                            for e in cases))
        self.assertTrue(all(e["delivery"]["position"][-3:] == ["complete", 1, "result"] for e in cases))
        cases[1]["before"] = cases[0]["before"]
        self.reject_rehashed()

    def test_no_service_or_conflict_can_supply_a_pair_endpoint(self):
        held = {n for n, row in self.rows.items() if "boundary" in row}
        self.assertEqual(held, {15, 16, 35, 38, 44, 45, 63, 64})
        self.assertTrue(all("endpoints" not in self.rows[n] for n in held))
        self.assertEqual({n for n in held if "opening_index" not in self.rows[n]}, {15, 16, 35})
        self.assertEqual(self.rows[38]["boundary"], dict(independent_inputs=2, overlap=[37]))
        self.assertEqual(self.rows[44]["boundary"]["inputs"], ["44-0", "44-14"])
        self.rows[38]["endpoints"] = self.rows[39]["endpoints"]
        self.reject_rehashed()

    def test_wrong_controlled_field_or_boolean_group_rejected_before_comparison(self):
        row = self.rows[1]
        e, = row["endpoints"]
        opening = audit.openings.report()["entries"][row["opening_index"]]
        raw = audit._load(e["delivery"]["source"], e["delivery"]["blob"])
        for key in e["delivery"]["position"]:
            raw = raw[key]
        for change in ({"field30": 2}, {"group": True}, {"header": [0, 32, 235]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._comparison(dict(opening, **change), e["delivery"], e["before"], raw)

    def test_wrong_actor_at_identical_address_is_rejected(self):
        row = self.rows[3]
        e, = row["endpoints"]
        opening = audit.openings.report()["entries"][row["opening_index"]]
        altered = deepcopy(e["before"])
        altered[0][0][0] += 1
        with self.assertRaisesRegex(ValueError, "same address"):
            audit._comparison(opening, e["delivery"], altered, {"headers": [[12, 235]], "post": []})
