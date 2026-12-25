import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_sites as sites
from tools.stoneage_quest_exchange_audit import Case, audit


class ExchangeSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.links = sites.audit_sites()
        cls.result = sites.site_summary()

    def test_all_candidates_even_without_detail(self):
        _, candidates = audit()
        self.assertEqual(self.links.keys(), candidates.keys())
        for key, record in candidates.items():
            self.assertIsInstance(self.links[key], tuple)
            if isinstance(record, Case):
                self.assertEqual(record.sites, self.links[key])
        r = self.result
        self.assertEqual((r["candidate_sections"], r["candidate_scripts"], r["source_configurations"]),
                         (51, 27, 31))
        self.assertEqual((r["fixed_sections"], r["fixed_scripts"], r["fixed_sites"],
                          r["fixed_floors"], r["section_site_pairs"]), (48, 25, 29, 19, 54))
        self.assertFalse(any(r["limits"].values()))
        self.assertEqual(json.loads(json.dumps(r)), r)

    def test_centre_projections_do_not_supply_fixed_corners(self):
        self.assertEqual({k for k, v in self.links.items() if not v},
                         {("poru/boy05", 0), ("poru/mary12", 0), ("poru/mary12", 1)})
        self.assertEqual(self.result["without_fixed_site_sections"], 3)
        held = self.result["held"]
        self.assertEqual([(r["key"], r["borncenter"], r["sections"]) for r in held], [
            (["poru/poru01.create", 24], [172, 358, 1, 1], [0]),
            (["poru/poru02.create", 15], [44, 7, 1, 1], [0, 1])])
        for r in held:
            self.assertEqual(r["projected_birth_rect"], r["borncenter"][:2] * 2)
            self.assertEqual(r["time_status"], "MISSING")
            self.assertEqual(r["issues"], ["RESPAWN_UNRESOLVED_OR_DISABLED"])

    def test_window_membership_and_outcomes_are_independent(self):
        w = self.result["window"]
        self.assertEqual((w["scripts"], w["sections"], w["sites"], w["floors"], w["section_site_pairs"]),
                         (7, 22, 8, 4, 23))
        self.assertEqual(w["section_outcomes"], {"accepted": 18, "ack_only": 3, "no_accept": 1})
        self.assertEqual(w["generation_sample_matches"], 0)
        self.assertEqual(w["time_status"], "NOT_COVERED_BY_GENERATION_SAMPLE")
        self.assertEqual([(r["key"][1], r["floor"], r["x"], r["y"], r["graphic"], r["direction"])
                          for r in w["configurations"]], [
            (0, 10605, 42, 32, 16017, 6), (1, 10605, 42, 34, 16018, 6),
            (2, 10605, 42, 36, 16025, 6), (2, 201, 19, 13, 16067, 6),
            (3, 201, 19, 14, 16036, 6), (4, 201, 19, 15, 16065, 6),
            (1, 3305, 12, 14, 16215, 4), (3, 3105, 14, 15, 16057, 4)])
        for r in w["configurations"]:
            self.assertEqual(r["population_cap"], 1)
            for field in ("file_sha256", "script_sha256", "block_sha256"):
                self.assertRegex(r[field], "^[0-9a-f]{64}$")

    def test_neighbouring_q28_blocks_are_distinct(self):
        path = "sainasu/event/nevent02_2"
        actual = self.links[path, 0]
        neighbour = next(v for (p, _), v in self.links.items() if p == "sainasu/event/nevent02_3")
        self.assertEqual([s.key[1] for s in actual], [1, 3])
        self.assertEqual([s.key[1] for s in neighbour], [0, 2])
        name = next(name for q, name, _ in sites.SPECS if q == "28")
        report = sites._load(f"STONEAGE-QUEST28-{name}-R1.json", sites.REPORTS["28"])
        rows = sites.indexed(sites.read(sites.NPC)["create_rows"])
        with self.assertRaisesRegex(ValueError, "Q28 placement"):
            sites._check_report("28", report, neighbour[0], path, rows[neighbour[0].key])

    def test_changed_cap_cannot_silently_drop_a_site(self):
        npc = sites.read(sites.NPC)
        key = self.links["sainasu/event/nevent02_2", 0][1].key
        sites.indexed(npc["create_rows"])[key][9] = 2
        with patch.object(sites, "read", return_value=npc):
            with self.assertRaisesRegex(ValueError, "candidate CREATE coverage"):
                sites.audit_sites()

    def test_window_identity_does_not_follow_script_order_alone(self):
        pr, win = sites._load(sites.BOUNDARIES), sites._load(sites.WINDOWS)
        win["observations"][0]["prior_projection_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "window script identity"):
            sites._sections(sites.frozen_catalogue(), pr, win)

    def test_generation_sample_cannot_override_a_fixed_record(self):
        sample = sites._load(sites.GENERATION)["result"]
        sample["source_rows"][0]["key"] = list(self.links["sainasu/event/nevent02_2", 0][0].key)
        load = sites._load
        with patch.object(sites, "_load", side_effect=lambda n: {"result": sample}
                          if n == sites.GENERATION else load(n)):
            with self.assertRaisesRegex(ValueError, "generation sample overlap"):
                sites.audit_sites()


if __name__ == "__main__":
    unittest.main()
