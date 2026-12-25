import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_debits_lab as guard


class MessageProfiles(unittest.TestCase):
    def test_all_openings_disposable(self):
        doc = guard.report()
        self.assertEqual(doc["profiles"],95)
        self.assertEqual(doc["counts"],dict(returned=1,unchanged=63,removed=19,reasserted=5,
                                            retained=2,incomplete=2,service=4))
        self.assertFalse(any(doc["limits"].values()))

    def test_no_early_publication_or_fabricated_confirmation(self):
        count = 0
        for key in guard._plans():
            with self.subTest(key=key),guard._Trial(key) as trial:
                for text,goal in trial.plan:
                    row = json.loads(text)
                    if type(goal) is not str:
                        self.assertEqual(trial.apply(row),"returned")
                        continue
                    before = trial.last
                    with patch.object(type(trial.store),"save",side_effect=AssertionError("unsafe save")):
                        self.assertEqual(trial.apply(dict(row,confirmed=True)),"unexpected")
                        self.assertEqual(trial.apply(row),goal)
                        self.assertEqual(trial.apply(row),"closed")
                    trial.reopen()
                    self.assertEqual(trial.store.load(guard.lab.SLOT),before)
                    count += 1
        self.assertEqual(count,95)

    def test_return_after_grant_and_failed_replace(self):
        with guard._Trial("return") as t:
            grant,visit = (json.loads(text) for text,_ in t.plan)
            original = t.last
            self.assertEqual(t.apply(visit),"unexpected")
            with patch("tools.stoneage_local_filesystem_persistence.os.replace",side_effect=OSError):
                self.assertEqual(t.apply(grant),"failed")
            t.reopen()
            self.assertEqual((t.last,t.index),(original,0))
            self.assertEqual(t.apply(grant),"returned")
            t.reopen()
            retained = t.last
            self.assertEqual(t.apply(grant),"unexpected")
            self.assertEqual(t.apply(dict(visit,cleared=[])),"unexpected")
            self.assertEqual(t.apply(visit),"removed")
            t.reopen()
            self.assertEqual(t.store.load(guard.lab.SLOT),retained)
            self.assertEqual(guard.audit._post(t.state),[[[5,2603]],[],[4,32,33,34],1,20])

    def test_foreign_unchanged_save_is_not_a_retry(self):
        with guard._Trial("input-0") as first, guard._Trial("input-1") as other:
            first.store.save(guard.lab.SLOT,other.last)
            with self.assertRaises(ValueError):
                first.reopen()


if __name__ == "__main__":
    unittest.main()
