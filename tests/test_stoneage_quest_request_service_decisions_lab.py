from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_service_decisions_lab as lab


class ServiceSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = lab._records()

    def test_coverage_and_substitutions(self):
        doc = lab.report()
        self.assertEqual(doc["profiles"], 126)
        self.assertEqual(doc["counts"], dict(cancelled=63, team_refused=12, service_refused=51))
        self.assertEqual(doc["debits_refused"], dict(slot_cleared=26, returned_without_clear=5, not_entered=32))
        self.assertEqual(doc["substitutions_rejected"], dict(opposite=126, sibling=16, other_source=126))
        self.assertFalse(any(doc["limits"].values()))

    def test_no_save_after_initial_fixture(self):
        for name, record in self.records.items():
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(trial.store.root, root.resolve())
                before = trial.last
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe save")):
                    self.assertEqual(trial.apply(record), trial.plan[0][1])
                    trial.reopen()
                    self.assertEqual(lab._post(trial.state), record["before"])
                    self.assertEqual(trial.store.load(lab.SLOT), before)
                    self.assertEqual(trial.apply(record), "closed")
            self.assertFalse(root.exists())

    def test_extra_pages_remain_on_the_correct_branch(self):
        pages, first = [], 0
        for name, record in self.records.items():
            scans = record["scans"]
            replies = [s[0] for s in scans]
            intro = record["header"] == [0,32,235]
            first += int(intro)
            prefix = [None,32] if intro else [None]
            if record["branch"] == "cancel":
                self.assertEqual(replies, prefix+[8])
                continue
            extra = [i for i, s in enumerate(scans) if s[3] == [0,32,430]]
            self.assertEqual(replies, prefix+[4]+[32]*len(extra)+[1])
            if extra:
                pages.append(len(extra))
                bad = deepcopy(record)
                del bad["scans"][extra[0]+1]
                with lab._Trial(name) as trial:
                    self.assertEqual(trial.apply(bad), "unexpected")
                    self.assertEqual(trial.index, 0)
                    self.assertEqual(trial.apply(record), trial.plan[0][1])
        self.assertEqual(first, 6)
        self.assertEqual(sorted(pages), [1,2,3])

    def test_forged_return_or_missing_clear_cannot_commit(self):
        name, row = next((n,r) for n,r in self.records.items() if r["scans"][-1][6])
        with lab._Trial(name) as trial:
            for index, replacement in ((2,{"AcceptDel":[1]}),(4,"return"),(5,[]),(6,[]),(7,[1004])):
                bad = deepcopy(row)
                bad["scans"][-1][index] = replacement
                self.assertEqual(trial.apply(bad), "unexpected")
                self.assertEqual(trial.index, 0)
                with self.assertRaises(ValueError):
                    lab._classify(bad, trial.state)
            self.assertEqual(trial.apply(row), "service_refused")
            trial.reopen()
            self.assertEqual(lab._post(trial.state), row["before"])

    def test_modified_roster_and_cancel_cannot_replace_confirmation(self):
        name, row = next((n,r) for n,r in self.records.items() if r.get("status") == "team_stop")
        with lab._Trial(name) as trial:
            for change in (dict(roster=[]), dict(group=True), dict(reads_sha256="0"*64)):
                self.assertEqual(trial.apply(dict(row,**change)), "unexpected")
            peers = lab._peers(row, self.records)
            self.assertEqual(trial.apply(peers["opposite"]), "unexpected")
            self.assertEqual(trial.index, 0)
            self.assertEqual(trial.apply(row), "team_refused")

    def test_identical_player_cannot_use_opposite_profile(self):
        name = next(n for n in self.records if n.endswith("-cancel"))
        opposite = name.removesuffix("-cancel")+"-confirm"
        with lab._Trial(name) as a, lab._Trial(opposite) as b:
            self.assertEqual(a.state, b.state)
            self.assertNotEqual(a.last, b.last)
            a.store.save(lab.SLOT, b.last)
            with self.assertRaises(ValueError):
                a.reopen()
            with self.assertRaises(ValueError):
                a.apply(self.records[name])

    def test_all_branches_reject_changed_reads_and_invented_effects(self):
        for name, row in self.records.items():
            state = lab._plans()[name][0]
            for field, altered in (("post", row["before"]), ("award", True), ("service_return", True), ("reads_sha256", "0"*64)):
                with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                    lab._classify(dict(row, **{field:altered}), state)
            if row["branch"] == "confirm":
                for col, value in ((1, []), (2, {})):
                    bad = deepcopy(row)
                    bad["scans"][-2][col] = value
                    with self.subTest(name=name, col=col), self.assertRaises(ValueError):
                        lab._classify(bad, state)

                extra = deepcopy(row)
                extra["scans"][-1][2]["EventItem"] = [1]
                with self.subTest(name=name), self.assertRaises(ValueError):
                    lab._classify(extra, state)

    def test_unassigned_service_result_cannot_be_lost_when_splitting(self):
        entries = lab.audit.report()["entries"]
        for entry in entries:
            for field, value in (("post", entry["before"]), ("award", True), ("reads_sha256", "0"*64)):
                with self.subTest(script=entry["script"], field=field), self.assertRaises(ValueError):
                    list(lab._split(dict(entry, **{field:value})))
        row = entries[28]
        self.assertEqual(row["script"], "jaruga/event/event20_4")
        for field, value in (("post", row["before"]), ("service_return", True), ("award", 2488),
                             ("source", "paired"), ("debit", "returned_without_clear")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                list(lab._split(dict(row, **{field:value})))
        row["scans"][-1][2]["EventDelItem"] = [1]
        with self.assertRaises(ValueError):
            lab._build(entries)
        self.assertNotIn("EventDelItem", lab.audit.verified_row(row)["scans"][-1][2])

    def test_missing_or_extra_cancellation_rejected(self):
        row = next(r for r in self.records.values() if r["branch"] == "confirm")
        with self.assertRaises(ValueError):
            list(lab._split(row))
        bad = deepcopy(row)
        bad["scans"][1:1] = [[8,[],{},None,"return",[],[],[]]]*2
        with self.assertRaises(ValueError):
            list(lab._split(bad))


if __name__ == "__main__":
    unittest.main()
