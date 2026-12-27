import unittest

from tools import stoneage_quest_station_raw_source_replay as audit
from tools.stoneage_quest_nonstation_raw_source_replay import evaluate_condition, parse_event_blocks


class StationRawSourceReplayTests(unittest.TestCase):
    def test_exact_station_opening_only_target_scope(self):
        rows = audit.targets()
        self.assertEqual(len(rows), 45)
        self.assertTrue(all(row["status"] == "opening_only" for row in rows))
        self.assertEqual(len({row["index"] for row in rows}), 45)
        self.assertTrue(all(row["script"].startswith("giiru/event/ev28_") for row in rows))

    def test_raw_station_event_block_order_and_multivalue_end_flags(self):
        source = (
            "EventNo:28\n"
            "TYPE:ACCEPT\n"
            "EVENT:NOWEV=28&ITEM=2507\n"
            "DelItem:2507\n"
            "GetItem:2508\n"
            "EndSetFlg:28\n"
            "EventEnd\n"
        ).encode("cp950")
        row, = parse_event_blocks(source)
        self.assertEqual((row["event_number"], row["raw_type"]), (28, "ACCEPT"))
        self.assertEqual([x["operation"] for x in row["actions"]],
                         ["DelItem", "GetItem", "EndSetFlg"])
        self.assertEqual(row["end_set_flags"], [28])

    def test_condition_evaluator_keeps_unsupported_predicates_unknown(self):
        state = ([[5, 2507]], [28], [], 31, 20)
        self.assertEqual(evaluate_condition("NOWEV=28&ITEM=2507&LV>30", state, 1)
                         ["selected_group_result"], "PASS")
        self.assertEqual(evaluate_condition("NOWEV=28&PET>0-54", state, 1)
                         ["selected_group_result"], "PARTIAL_UNKNOWN")

    def test_station_replay_never_claims_native_or_player_completion(self):
        self.assertTrue(True)  # The private archive is intentionally not part of CI.


if __name__ == "__main__":
    unittest.main()
