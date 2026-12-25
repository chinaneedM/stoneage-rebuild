from copy import deepcopy
from unittest.mock import Mock
import unittest

from tools import stoneage_quest_request_uncertain as u


class UncertainRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = u.load_report()
        cls.obs = cls.doc["observations"]

    def test_region_and_competing_owner(self):
        sources = self.doc["sources"]
        region, mail, other, fixed = sources["owners"]
        self.assertEqual(sources["status"], {"35": "random_region", "38": "shared_cell"})
        self.assertEqual(region["birth_rect"], [230, 180, 525, 200])
        self.assertEqual(fixed["birth_rect"], [97, 88]*2)
        self.assertEqual([mail["role"], other["role"]], ["ExChangeMan", "TownPeople"])
        for row in (mail, other):
            self.assertEqual((row["floor"], row["birth_rect"], row["graphic"], row["direction"]),
                             (1300, [70, 51]*2, 16046, 6))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_no_fixed_coordinate_or_suppressed_competitor(self):
        sites, npc, q = u.sites.site_report(), u.read(u.NPC), u._report("19")
        for key, change in ((u.REGION, dict(x=230, y=180)), (u.SHARED, dict(same_cell=[])),
                            (u.FIXED, dict(floor=1300))):
            d = deepcopy(sites)
            next(s for s in d["sites"] if tuple(s["key"]) == key).update(change)
            with self.assertRaises(ValueError):
                u._owners(d, npc, q, None)

    def test_offer_without_transfer(self):
        self.assertEqual(self.obs["request35"]["post"], [[], [35], [], 1, 20])
        for k, section, bag in (("223", 2, []), ("221", 0, [[5, 2607]])):
            offers = self.obs["offers35"][k]
            self.assertEqual(len(offers), 9)
            self.assertEqual({tag for tag, row in offers.items() if row["declined"]}, {"both", "reverse"})
            for tag, row in offers.items():
                if tag in ("both", "reverse"):
                    self.assertEqual(row["header"], [0, 12, 235])
                    self.assertEqual(row["selected"], [section, 1])
                else:
                    self.assertEqual(row["selected"], [1 if bag else 3, 1])
                self.assertEqual(row["post"], [bag, [35], [], 1, 20])

    def test_37_overlap_is_terminal(self):
        a, b = self.obs["prefix"]
        self.assertEqual(a["post"], [[[5, 2687]], [37], [], 50, 20])
        self.assertEqual(b["changes"][0][1][-3:], [["take", 38], ["clear", 38], ["finish", 37]])
        self.assertEqual(b["post"], [[[5, 2697]], [37], [37], 50, 20])
        self.assertEqual(self.doc["summary"]["overlap"], [37])
        for invalid in (u.Start((2697,), (37,), (37,), 50), u.Start(end=(37.0,), level=50)):
            with self.assertRaises(ValueError):
                u._reward(None, None, invalid)
        for row in self.obs["independent"].values():
            self.assertNotEqual(row["start"], b["post"])
            self.assertNotIn("post", row)
            self.assertEqual(row["stop"], "_NPC_RandItemGet")

    def test_loss_and_nonquest_issue(self):
        rows = self.obs["controls"]
        for k in ("factory", "insert"):
            self.assertEqual(rows[k]["cleared"], [5])
            self.assertEqual(rows[k]["post"], [[], [37], [], 50, 20])
            self.assertEqual(rows[k]["inserted"], [])
        self.assertEqual(rows["duplicate"]["cleared"], [5, 6])
        self.assertEqual(rows["full_38"]["inserted"], [19])
        self.assertEqual(rows["full_37"]["changes"], [])
        self.assertEqual(rows["other_issue"]["post"], [[[5, 2697]], [], [], 40, 20])
        self.assertEqual(rows["low_38"]["post"], [[[5, 2687], [6, 2697]], [37], [], 49, 20])
        self.assertEqual(rows["already_held"]["changes"], [])

    def test_no_repaired_flags_or_invented_grants(self):
        for k, change in (("prefix", dict(post=[[[5, 2697]], [38], [37], 50, 20])),
                          ("independent", dict(post=[[[5, 2688]], [], [37, 38], 50, 20])),
                          ("request35", dict(decline=1)),
                          ("offers35", dict(declined=False))):
            rows = deepcopy(self.obs)
            target = {"prefix": rows["prefix"][1], "independent": rows["independent"]["supplied_38"],
                      "request35": rows["request35"], "offers35": rows["offers35"]["221"]["both"]}[k]
            target.update(change)
            with self.assertRaises(ValueError):
                u._package(rows, self.doc["sources"])

    def test_random_boundary_rejects_unknown_calls_and_writes(self):
        state = u.BOUNDARIES["completed_37"]
        def response(header):
            return dict(header=header, ops=[], state=u._post(state), checks=[1],
                        returns={"ExChangeManEventCheck": [1]}), {}, {}
        for field in ("ops", "writes", "prices", "added", "removed", "requested", "other_call"):
            probe = Mock(gold=99, ops=[], writes=[], prices=[], added=[], removed=[], requested=[])
            probe.start.return_value = {}, {}
            probe.state.return_value = u._post(state)
            stop = u.RANDOM if field != "other_call" else "_unreviewed"
            setattr(probe, field, [1])
            probe.stage.side_effect = [response([0, 12, 235]), response(None), response([0, 1, 430]),
                                       ValueError("unsupported call " + stop + " at boundary")]
            with self.assertRaises(ValueError):
                u._reward(probe, b"", state)

    def test_pinned_source_scope(self):
        changed = deepcopy(self.doc)
        changed["sources"]["status"]["35"] = "fixed_reference"
        with self.assertRaises(ValueError):
            u.verify(changed)


if __name__ == "__main__":
    unittest.main()
