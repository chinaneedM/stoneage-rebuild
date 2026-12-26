import unittest
from copy import deepcopy
from unittest.mock import patch

from tools import stoneage_quest_request_two_crossing as crossing


class TwoCrossingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = crossing.report()
        cls.sources = crossing._sources()
        cls.trips = {(r["kind"], r["birth"]): r for r in cls.data["routes"]}

    def test_stops_before_item_service(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(len(self.data["segments"]), 15)
        for n, refs, steps, axis in ((3, [4257, 1071], 527, 623), (4, [4303, 1089], 347, 512)):
            row = self.trips["gate", n]
            self.assertEqual(row["placements"], refs + [1648, 1645])
            self.assertEqual(row["stand"], [10202, 21, 32])
            self.assertEqual((row["facing"], row["steps"], row["cardinal_steps"]), (2, steps, axis))
            self.assertFalse(row["requires_clock"])
        self.assertEqual([(s["source"], s["target"], s["item"], s["money"]) for s in self.data["gates"]],
                         [([10202, 22, 28], [10202, 21, 33], 2422, -1),
                          ([10202, 22, 32], [10202, 21, 27], 2422, -1)])

    def test_both_sides_require_a_service(self):
        bounds = self.data["bounds"]
        self.assertEqual((bounds["edges"], bounds["uncut"]), (2828, 242))
        self.assertEqual([(r["withheld"], r["arrivals"], r["floors"]) for r in bounds["cuts"]],
                         [(1643, [1645], 132), (1644, [1642], 120)])
        self.assertEqual([(r["placement"], r["cells"]) for r in self.data["samples"]["regions"]],
                         [(1644, 248), (1643, 331)])
        ordinary, timed = crossing.home.access._classic()
        edges = ordinary + crossing.home.access._extension() + timed
        for ref, target in ((1642, (10202, 33, 49)), (1646, (10202, 9, 7)), (1071, (100, 501, 300))):
            changed = [e._replace(destination=target) if e.ref == ref else e for e in edges]
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                crossing._bounds(changed)

    def test_ticket_is_a_listing_and_not_a_grant(self):
        item = self.data["stock"]
        self.assertEqual(item["shops"], [[4000, 99, 85], [1100, 86, 107]])
        self.assertEqual((item["item"], item["cost_field"], item["numeric_task_grants"]), (2422, 200, 0))
        for n, steps in ((3, 534), (4, 81)):
            row = self.trips["shop", n]
            self.assertEqual((row["stand"], row["steps"]), ([4000, 98, 85], steps))
        rows = deepcopy(self.sources[0])
        rows[crossing.SHOPS[4000]][7][0] += 1
        with self.assertRaises(ValueError):
            crossing._stock(rows)

    def test_listing_does_not_bypass_argument_rejection(self):
        rows = self.data["ordinary_buy"]
        self.assertEqual([(v["floor"], v["line"], v["issue"]) for v in rows],
                         [(4000, 6, "non_ascii_key"), (1100, 7, "missing_separator")])
        self.assertTrue(all(v["reason"] == "unknown_argument_grammar" and v["quote"] is None for v in rows))
        synthetic = b"buy_msg:x\nitemlist:2422\nbuy_rate:1.0\nsell_rate:0.5\nother_msg:x\n"
        crossing._reject_offer(4000, synthetic + b"bad\xff:x")
        crossing._reject_offer(1100, synthetic + b"hint_msg:a\nmissing")
        for raw in (synthetic, synthetic + b"unknown:x", synthetic + b"missing"):
            with self.assertRaises(ValueError):
                crossing._reject_offer(4000, raw)

    def test_timed_script_ambiguity_preserved(self):
        for n, ref, steps in ((3, 4270, 27), (4, 4309, 33)):
            trip = self.trips["timed", n]
            self.assertTrue(trip["requires_clock"])
            self.assertEqual((trip["placements"][-1], trip["steps"]), (ref, steps))
            conflict = self.data["timed_conflicts"][n-3]
            self.assertEqual(conflict["target"], [2000, 65, 58])
            self.assertEqual(conflict["competing_warp_triples"], 0)
            self.assertEqual(len(set(conflict["pins"])), 2)

    def test_reject_removed_clock_wrong_reverse_or_missing_occupant(self):
        rows, actors, edges, _ = self.sources
        for ref, change in ((4270, dict(condition=None)), (1644, dict(destination=(10203, 31, 46))),
                            (1648, dict(condition="clock"))):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                crossing._plans(actors, {**edges, ref: edges[ref]._replace(**change)})
        for p, keys in (((3014, 16, 16), [("genout/newbie2.create", 2)]),
                        (crossing.GATE, [("genout/10200npc.create", 1)])):
            with self.subTest(point=p), self.assertRaises(ValueError):
                crossing._plans({**actors, p: keys}, edges)
        rows = deepcopy(rows)
        rows["genout/10200npc.create", 1][15] = rows["genout/10200npc.create", 0][15]
        with self.assertRaises(ValueError):
            crossing._services(rows)

    def test_missing_private_source_and_altered_samples(self):
        with patch.object(crossing, "checked", side_effect=ValueError("missing")), self.assertRaisesRegex(
                ValueError, "missing"):
            crossing.report(".")
        data = deepcopy(crossing.SAMPLES)
        data["regions"][1]["free_neighbors"].append([33, 49])
        with patch.object(crossing, "SAMPLES", data), self.assertRaises(ValueError):
            crossing.report()
