"""Do not infer floor-42 delivery from a floor-42 source."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_passage as p
from tools.stoneage_map_collision_model import CollisionProfile, ImageCollisionMeta, MapCellImages, StaticCollisionMap


def _floor(number):
    cells = {(x, 0): MapCellImages(1, 1) for x in range(4)}
    return StaticCollisionMap(number, 4, 1, cells), CollisionProfile({1: ImageCollisionMeta(1, 1)})


class PassageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = p.load_report()
        cls.summary = p.verify(cls.report)
        cls.data = cls.report["observation"]
        cls.services = p.mugen.source_scope()
        cls.sources = p.timed.source_scope()

    def test_first_and_repeated_approaches_are_distinct(self):
        self.assertEqual(self.data["entry"]["steps"], 42)
        self.assertEqual(self.summary["segments"], 27)
        for name, lengths in (("approaches", [85, 82, 83, 85, 96]), ("repeat", [84, 81, 82, 84, 98])):
            self.assertEqual([self.data[name][str(s["placement"])]["steps"] for s in self.sources["timed"]],
                             lengths)
        self.assertFalse(any(self.report["limits"].values()))

    def test_unoccupied_cells_do_not_open_the_direct_route(self):
        for name, counts in (("41", [6077, 6079]), ("42", [6202, 6204])):
            rows = self.data["blocked"][name]
            self.assertEqual([r["cells"] for r in rows], counts)
            self.assertFalse(any(r["reached"] for r in rows))

    def test_configuration_changes_floors_at_two_sites(self):
        self.assertEqual([r["stand"][0] for r in self.data["gates"]], [41, 41, 42, 42])
        for row, back in zip(self.data["deliveries"], self.data["returns"], strict=True):
            self.assertEqual((row["stand"][0], row["steps"]), (41, 16))
            self.assertEqual((back["stand"][0], back["steps"]), (6000, 119))
            self.assertEqual(back["crossings"][-2:], [2787, 1315])
        self.assertEqual(self.summary["configured_delivery_floors"], [41])

    def test_conditional_source_can_receive_a_return_without_refiring(self):
        a, b = 1, 2
        maps = {a: _floor(a), b: _floor(b)}
        start, trigger, dest, target = (a, 0, 0), (a, 1, 0), (b, 0, 0), (b, 3, 0)
        links = {trigger: (1, dest), dest: (2, trigger)}
        result = p._segment(maps, links, {target}, {dest}, start, target)
        self.assertEqual(result["steps"], 3)
        self.assertEqual(result["crossings"], [1])
        self.assertFalse(p._segment(maps, links, {target}, {trigger}, start, target)["reached"])
        with self.assertRaises(ValueError):
            p.walk._replay(maps, links, {target}, start, target, dest, 2,
                           [(start, 2, trigger, 1, dest)], True, no_entry={trigger})

    def test_unobserved_branch_or_duplicate_return_rejected(self):
        for case in ("wrong_floor", "unblocked", "double", "timed", "repeat"):
            data = deepcopy(self.data)
            if case == "wrong_floor":
                data["deliveries"][2]["stand"][0] = 42
            elif case == "unblocked":
                data["blocked"]["41"][0] = data["deliveries"][0]
            elif case == "double":
                data["returns"][0]["crossings"].insert(-1, 2790)
            elif case == "timed":
                data["approaches"]["2786"]["crossings"].append(2786)
            else:
                data["repeat"] = data["approaches"]
            with self.subTest(case=case), self.assertRaises(ValueError):
                p._verify(data, self.services, self.sources)

    def test_claims_and_trace_identity_pinned(self):
        for case in ("scope", "witness"):
            r = deepcopy(self.report)
            if case == "scope":
                r["limits"]["live_route"] = True
            else:
                r["observation"]["entry"]["digest"] = "0" * 64
            with self.assertRaises(ValueError):
                p.verify(r)
