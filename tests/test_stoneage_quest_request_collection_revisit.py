import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_revisit as model


class PostReplacementTests(unittest.TestCase):
    def test_only_the_successful_openings_continue_with_a_choice(self):
        rows = model.report(details=True)["entries"]
        self.assertEqual(len(rows), 112)
        self.assertEqual({(mask, hole) for mask, hole, *_ in rows},
                         {(m, h) for m in model.replacement.MASKS for h in (None, *range(5, 20))})
        for mask, hole, first, branches in rows:
            self.assertEqual(first, model.replacement.plans()[mask, hole, None][2])
            self.assertEqual(branches[:2], branches[2:])
            self.assertEqual([row["replies"] for row in branches[:2]], [[8, 1], [4, 1]])
            self.assertEqual({tuple(row["headers"][0]) for row in branches}, {(12, 232)})

    def test_no_item_is_modified_by_either_reply(self):
        for (m, h, interrupted, button), step in model.plans().items():
            self.assertEqual(step.post_slots, step.slots)
            self.assertEqual(step.before.ids.count(2431), 1)
            self.assertEqual(step.after.ids, step.before.ids)
            self.assertFalse(step.after.end)
            if button == 4:
                self.assertEqual(step.after.field17, 19)
                self.assertEqual(step.after.now, ())
                self.assertEqual(step.commit_index, 0)
            else:
                self.assertEqual(step.before, step.after)
                self.assertEqual(step.commit_index, -1)

    def test_changed_interrupted_path_rejected_even_with_its_own_digest(self):
        rows = model._expand()
        rows[0][3][-1]["post"][0] = []
        with patch.object(model, "TRACE", model.digest(rows)), self.assertRaises(ValueError):
            model._bind(rows)
