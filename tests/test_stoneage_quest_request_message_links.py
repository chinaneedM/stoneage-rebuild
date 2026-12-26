from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_message_links as links


class MessageLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = links._silent()
        cls.transfer = links.routes.load_report()["observation"]["transfer"]
        cls.origins = links.sequence.verify(links.sequence.load_report())
        cls.rows = links.credits.by_group()
        cls.controls = links.quiz.load_report()["observations"]["controls"]
        cls.offer = links._offer()

    def test_silent_change_and_later_cancel_are_distinct_from_first_offer(self):
        seven = links._seven(self.samples, self.transfer, self.origins)
        self.assertEqual(seven["controlled_origins"], [23, 24])
        self.assertEqual(seven["silent_post"], [[[5, 2414]], [7], [], 1, 20])
        self.assertEqual(seven["follow_requested"], [])
        self.assertEqual(seven["ordinary_requested"], [2425])

    def test_reject_stitched_transfer(self):
        transfer = deepcopy(self.transfer)
        transfer["numbered_message"]["follow"] = transfer["main"][0]
        with self.assertRaises(ValueError):
            links._seven(self.samples, transfer, self.origins)
        origins = deepcopy(self.origins)
        origins["from23"][1]["now"] = (7, 23)
        with self.assertRaises(ValueError):
            links._seven(self.samples, self.transfer, origins)

    def test_silent_control_must_match_earlier_exact_input(self):
        samples = deepcopy(self.samples)
        samples["absent"][1]["stop"] = "return"
        with self.assertRaises(ValueError):
            links._seven(samples, self.transfer, self.origins)

    def test_two_inputs_one_group_and_missing_item(self):
        result = links._forty_seven(self.rows, self.controls, self.offer)
        self.assertEqual((result["observations"], result["inserted"]), (2, [5, 19]))
        self.assertEqual((result["issued"], result["offer_required"]), ([2753], [2759]))
        self.assertEqual(result["catalogue_grants"], 0)

    def test_reject_relabelled_item_or_full_bag_claim(self):
        with self.assertRaises(ValueError):
            links._forty_seven(self.rows, self.controls, replace(self.offer, ids=(2753,)))
        rows = deepcopy(self.rows)
        rows[links.quiz.GIVE, 2, 1]["full"]["post"][1] = [47]
        with self.assertRaises(ValueError):
            links._forty_seven(rows, self.controls, self.offer)


if __name__ == "__main__":
    unittest.main()
