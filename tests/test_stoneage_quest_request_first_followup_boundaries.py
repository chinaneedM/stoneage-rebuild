from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_followup_boundaries as source


class FirstBoundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = source.report()
        cls.expected = tuple(cls.data[k] for k in ("observations", "failures", "offer"))

    def test_grant_on_final_reply_then_no_duplicate(self):
        observations = self.data["observations"]
        grant = observations["grant"]
        self.assertEqual(grant["headers"], [[12, 235], [1, 430]])
        self.assertEqual(grant["changes"][0][0], 2)
        self.assertEqual(grant["inserted"], [6, 7])
        self.assertEqual(observations["direct"], observations["revisit"])
        self.assertEqual(observations["repeat"]["changes"], [[0, [["take", 6]]]])
        for key in ("grant", "direct", "repeat", "revisit"):
            self.assertEqual(observations[key]["post"], [[[5, 2427], [6, 2414], [7, 2414]], [6], [1], 1, 20])

    def test_partial_grant_retries_only_the_missing_unit(self):
        self.assertEqual(set(self.data["failures"]), set(source.FAULTS))
        for fault, (first, retry) in self.data["failures"].items():
            partial = fault.startswith("next_")
            self.assertEqual(first["inserted"], [6] if partial else [])
            self.assertEqual(retry["inserted"], [7] if partial else [6, 7])
            self.assertEqual(retry["selected"][0], [2 if partial else 0, 1])
            self.assertEqual(retry["post"], source.FULL)
            self.assertEqual(first["post"][1:], source.FULL[1:])

    def test_three_distinct_receivers_do_not_supply_materials(self):
        self.assertEqual(self.data["no_indexed_issue"], [2457, 2458, 2459])
        for k in ("171", "172", "173"):
            row = self.data["observations"][k]
            self.assertEqual(row["post"], [[[5, 2427], [6, 2505]], [17], [1], 1, 20])
            self.assertEqual((row["stop"], row["selected"], row["changes"]), ("_rand", [[-1, -1]], []))
        blocks = list(source.frozen_catalogue()["source_event_blocks"])
        forged = deepcopy(blocks[0])
        forged["item_numeric_refs"]["GetItem"] = [2457]
        with self.assertRaises(ValueError):
            source._materials([forged, *blocks[1:]])

    def test_stop_before_service_result_or_item_debit(self):
        self.assertEqual(self.data["offer"][-1], [1, [0, 0], None, "_NPC_EventAddPet", [], [], []])
        self.assertFalse(any(self.data["limits"].values()))
        for mode in (0, 1):
            for case in range(3):
                batches = [deepcopy(self.expected), deepcopy(self.expected)]
                rows, faults, scans = batches[mode]
                if case == 0:
                    rows["grant"]["post"][2].append(6)
                elif case == 1:
                    faults["next_insert"][1]["inserted"].append(8)
                else:
                    scans[-1][3] = "return"
                with self.assertRaises(ValueError):
                    source._check(self.expected, batches)


if __name__ == "__main__":
    unittest.main()
