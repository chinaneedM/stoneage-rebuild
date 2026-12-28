"""Raw input offsets, catalogue owners and selected targets must remain distinct."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_positions as positions


class MinusPositions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = positions.report()
        cls.raw = positions.openings.collect()
        cls.targets = positions.openings._targets()
        cls.catalogue = positions.frozen_catalogue()["source_event_blocks"]
        cls.prior = positions._load(positions.competing.NAME, positions.competing.BLOB)
        cls.rows = {r["index"]: r for r in cls.doc["entries"] + cls.doc["controls"]}

    def test_order_and_categories(self):
        entries, controls = self.doc["entries"], self.doc["controls"]
        self.assertEqual(self.doc["summary"], dict(
            scripts=113, sections=287, groups=411, selected=395, controls=6, scans=417,
            shifted=325, remapped=6, scan_traces=77, cases=dict(no_word=4, with2769=1, without160=1),
            categories=dict(keyword_competing=72, service_decisions=35, prior_exchange=60,
                            other=228, redirected=16)))
        self.assertEqual(self.doc["sha256"], positions.digest([entries, controls]))
        self.assertEqual(self.doc["sha256"], "b5a0d0176179d5d83eaff8b70d7c406886398bd20a2e5e76e18eab1b6e151d85")
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(sorted(self.rows), list(range(417)))
        self.assertEqual([r["input_index"] for r in entries], list(range(411)))
        self.assertEqual([r["index"] for r in controls], [86, 88, 90, 221, 225, 347])
        self.assertEqual([r["index"] for r in entries if r["category"] == "redirected"],
                         [63, 66, 106, 117, 128, 224, 284, 350, 351, 354, 360, 361, 364, 370, 371, 374])
        self.assertEqual(Counter(r["category"] for r in entries
                                 if positions.classify_block(self.catalogue[r["catalogue_index"]])
                                 == "ITEM_ONLY_ACCEPT_REVIEW"), {"prior_exchange": 60, "redirected": 9})

    def test_every_input_and_physical_scan(self):
        keys = positions.openings._keys(self.targets)
        for i, row in self.rows.items():
            j = row["input_index"]
            self.assertEqual((row["script"], row["ordinal"], row["group"]), keys[j])
            self.assertEqual([row["source"], row["blob"]], [positions.openings.NAME, positions.openings.BLOB])
            self.assertEqual([row["position"], row["input_position"]], [["scans", i], ["inputs", j]])
            raw, scan = self.raw["inputs"][j], self.raw["scans"][i]
            self.assertEqual([row["input_trace"], row["trace"]], [positions.digest(raw), positions.digest(scan)])
            self.assertEqual([row["physical_selected"], row["header"], row["display"]],
                             [[scan[0][-1], scan[1]], scan[2], scan[3]])
            ids, now, end, level = raw
            slots = [[s, item] for s, item in enumerate(ids, 5)]
            self.assertEqual(row["before"], [[[5, 2769]] if i == 225 else slots, now,
                                             end + ([160] if i == 220 else []), level, 20])
            self.assertIs(row["keyword"], i in (85, 87, 89, 346))
            self.assertEqual(row["category"] == "control", row["case"] != "standard")
            self.assertFalse({"post", "replies", "requested", "cleared", "inserted"} & row.keys())

    def test_catalogue_offsets_and_selected_owners(self):
        for row in self.rows.values():
            for k, ordinal in (("", row["ordinal"]), ("selected_", row["selected"][0])):
                b = self.catalogue[row[k+"catalogue_index"]]
                self.assertEqual([b["script_path"], b["script_block_ordinal"], b[positions.SECTION]],
                                 [row["script"], ordinal, row[k+"section"]])
            self.assertEqual(row["status"] == "selected", row["selected"] == [row["ordinal"], row["group"]])
        self.assertEqual(sorted(i for i, r in self.rows.items() if r["selected"] != r["physical_selected"]),
                         list(range(22, 28)))
        self.assertEqual(self.rows[22]["physical_selected"], [6, 1])
        self.assertEqual(self.rows[22]["selected"], [5, 1])
        self.assertEqual(self.rows[221]["selected_type"], "MESSAGE")
        self.assertIsNone(self.rows[221]["header"])
        self.assertEqual(self.rows[225]["selected_number"], 46)
        self.assertEqual(self.rows[224]["selected_number"], -1)
        self.assertEqual(self.rows[224]["category"], "redirected")

    def test_two_identical_traces_can_have_different_targets(self):
        for i, j in ((86, 88), (88, 90), (1, 346)):
            a, b = self.rows[i], self.rows[j]
            for key in ("trace", "input_trace", "before"):
                self.assertEqual(a[key], b[key])
            for key in ("input_position", "position", "catalogue_index"):
                self.assertNotEqual(a[key], b[key])

    def test_refuse_altered_slot_and_same_selection_with_foreign_target(self):
        changed = deepcopy(self.raw)
        changed["inputs"][22][0].reverse()
        with self.assertRaises(ValueError):
            positions._positions(self.targets, self.catalogue, changed, self.prior)
        swapped = deepcopy(self.targets)
        key = "giiru/event/sink/sink03", 2
        swapped[key]["section"] = self.rows[85]["section"]
        with self.assertRaises(ValueError):
            positions._positions(swapped, self.catalogue, self.raw, self.prior)
        changed = deepcopy(self.prior)
        changed["keys"][0], changed["keys"][1] = changed["keys"][1], changed["keys"][0]
        with self.assertRaises(ValueError):
            positions._positions(self.targets, self.catalogue, self.raw, changed)

    def test_report_is_detached(self):
        doc = positions.report()
        doc["entries"][0]["selected"].clear()
        self.assertEqual(positions.report(), self.doc)
