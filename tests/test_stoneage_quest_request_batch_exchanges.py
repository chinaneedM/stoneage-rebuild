import unittest

from tools import stoneage_quest_request_batch_exchanges as batch


class BatchExchangeTests(unittest.TestCase):
    def setUp(self):
        self.data = batch.report()
        self.entries = {(e["script"], e["ordinal"]): e for e in self.data["entries"]}
        self.multi = self.entries[batch.remaining.MULTI, 0]
        self.mary = self.entries[batch.remaining.MARY, 0]
        self.rows = [r for e in self.data["entries"] for r in e["observations"]]

    def test_scope_and_origins(self):
        self.assertEqual(self.data["summary"], dict(
            sections=31, with_observations=13, observations=99, departures=17, guards=6,
            sources=dict(boundaries=3, debit=10, pending=11, remaining=33, windows=42),
            evidence=dict(array_digest=24, stored=75),
            status=dict(complete=61, partial=19, no_room=3, capacity_stop=10,
                        factory_failure=1, insert_failure=5)))
        self.assertEqual(len({(r["source"], tuple(r["position"]), r.get("array_index"))
                              for r in self.rows}), 99)
        self.assertFalse(any(self.data["limits"].values()))
        self.assertTrue(all(("post" in r) == (r["source"] in ("pending", "remaining"))
                            and r.get("recheck", False) == (r["source"] == "debit") for r in self.rows))
        self.assertTrue(all(not self.entries[g["script"], g["ordinal"]]["observations"]
                            for g in self.data["guards"]))
        self.assertTrue(all((d["script"], d["selected"][-1][0]) not in self.entries
                            for d in self.data["departures"]))

    def test_direct_rows_and_array_positions(self):
        entry = self.entries["sainasu/event/nevent03_1", 0]
        partial, full = [r for r in entry["observations"] if r["evidence"] == "array_digest"]
        self.assertEqual(partial["position"], ["observations", 0, "original_effects_sha256"])
        self.assertEqual([partial["array_index"], partial["grid_index"]], [9, 14])
        self.assertEqual([partial["requested"], partial["inserted"]], [[2472, 2472], [19]])
        self.assertEqual([full["requested"], full["inserted"], full["grant"], full["outer"]],
                         [[2472], [], 0, 1])
        one = next(r for r in entry["observations"] if r.get("tag") == "Q08_field14")
        self.assertEqual([one["initial"], one["field8"], one["inserted"]],
                         [[[5, 2469]], [[5, 14]], [6, 7, 8, 9]])

    def test_multi_item_order_and_prefix(self):
        self.assertEqual(self.multi["terms"], [[2437, None], [11872, 2], [11863, None]])
        row = next(r for r in self.multi["observations"] if r.get("tag") == "size-2434-12")
        self.assertEqual(row["position"], ["windows", 14, "rows", 4])
        self.assertEqual(row["requested"], [2437, 11872, 11872, 11863])
        self.assertEqual(row["post"][-3:], [[17, 2437], [18, 11872], [19, 11872]])
        for change in (dict(requested=[2437, 11872, 11863, 11872]), dict(inserted=[17, 19, 18]),
                       dict(requested=row["requested"][:-1]), dict(grant=False), dict(post=[]),
                       dict(failure="insert")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                batch._effects(self.multi, {**row, **change})

    def test_changed_order_and_selection(self):
        row = next(r for r in self.multi["observations"] if r.get("tag") == "changed")
        self.assertEqual([row["initial"], row["changed"], row["selected"]],
                         [[[5, 2432]], [[5, 2434]], [[2, 1], [2, 1], [0, 1]]])
        switches = [r for r in self.mary["observations"] if r["changed"] is not None]
        self.assertEqual([r["selected"] for r in switches],
                         [[[1, 1], [0, 1], [0, 1]], [[1, 1], [1, 1], [0, 1]]])
        with self.assertRaisesRegex(ValueError, "selection order"):
            batch._selection(switches[0]["selected"], 2, [0, 1], False)

    def test_capacity_and_first_failure(self):
        by_tag = {r["tag"]: r for r in self.mary["observations"] if r["source"] == "pending"}
        blocked = by_tag["one-free-after-clear"]
        self.assertEqual([blocked["cleared"], blocked["grant"], blocked["post"]], [[], None, blocked["initial"]])
        with self.assertRaisesRegex(ValueError, "capacity stop"):
            batch._effects(self.mary, dict(blocked, requested=[18558]))
        for kind in ("factory", "insert"):
            row = by_tag[kind]
            self.assertEqual([row["failure"], row["cleared"], row["requested"], row["inserted"],
                              row["post"], row["grant"], row["outer"]], [kind, [5], [18558], [], [], 0, 1])
            with self.assertRaisesRegex(ValueError, "unexplained failure"):
                batch._effects(self.mary, dict(row, failure=None))

    def test_report_isolation(self):
        self.data["entries"][0]["terms"].clear()
        self.assertTrue(batch.report()["entries"][0]["terms"])


if __name__ == "__main__":
    unittest.main()
