"""Offline consistency and guard checks for the derived two-window observations."""
from collections import Counter
import json
import unittest
from unittest.mock import Mock

from tests.test_stoneage_quest_exchange_probe import expected_rows
from tools.stoneage_quest_exchange_audit import ROOT, REC, git_blob
from tools.stoneage_quest_exchange_factory_probe import verify
from tools.stoneage_quest_exchange_initialization import BOUNDARIES, PINS, audit, read
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_window import (
    changes, check_dialogue, check_scans, delimiter_copy, paths,
)

RECEIPT = ROOT / REC / "STONEAGE-QUEST-EXCHANGE-WINDOWS-20261225.json"


class WindowObservations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = json.loads(RECEIPT.read_bytes())
        cls.prior = json.loads(read(BOUNDARIES))

    def test_inputs_and_distinct_experiments(self):
        self.assertEqual(git_blob(RECEIPT.read_bytes()), "629501350978bf5b1b81fa9c7c4acff51129b49f")
        self.assertEqual(self.current["previous_blob"], PINS[BOUNDARIES])
        self.assertEqual(self.current["exe_sha256"], self.prior["exe_sha256"])
        self.assertEqual(self.current["template_audit"], json.loads(json.dumps(audit())))
        verify(self.current["factory"])
        self.assertEqual({k for k, v in self.current["limits"].items() if v},
                         {"distance_and_facing_stubbed", "isolated_factory_experiment"})
        self.assertEqual(self.current["windows"], dict(confirm=[[0, 12, 235], [0, 1, 430]],
                                                       acknowledge=[[0, 1, 231]]))
        self.assertEqual(self.current["responses"], dict(decline=[8], confirm=[4, 1], acknowledge=[1]))

    def test_original_windows_against_each_prior_state(self):
        files = {s["sha256"]: {v["ordinal"]: v for v in s["sections"]}
                 for s in self.prior["inputs"]["files"] if s["focus"]}
        total = Counter()
        self.assertEqual(len(self.current["observations"]), 7)
        for old, new in zip(self.prior["observations"], self.current["observations"], strict=True):
            q, i = old["group"], old["script_index"]
            self.assertEqual((new["group"], new["script_index"]), (q, i))
            self.assertEqual(new["prior_projection_sha256"], old["effects_sha256"])
            actual, section_counts, counts = [], Counter(), Counter()
            for j, (k, prefix, _, _, effect) in enumerate(expected_rows(q, i, files[old["script_sha256"]])):
                if effect is None:
                    counts["selector_only"] += 1
                    continue
                if q == "17" and i == 2:
                    kind, scans = "ack_only", 2
                elif (q, i, k) == ("17", 1, 7):
                    kind, scans = "no_accept", 4
                else:
                    kind, scans = "accepted", 5
                    cleared, requested, added, _, granted, _ = effect
                    counts.update(with_clear=int(bool(cleared)), cleared=len(cleared),
                                  requested=len(requested), inserted=len(added),
                                  grant_zero=1-granted, partial=int(not granted and bool(added)))
                counts.update(dialogues=1, checks=scans * len(prefix), declines=int(kind != "ack_only"))
                counts[kind] += 1
                section_counts[k, kind] += 1
                actual.append([j, k, prefix[-1], kind, effect if kind == "accepted" else None])
            counts.update(insert_controls=counts["ack_only"] + counts["no_accept"],
                          reverse_controls=6 if (q, i) == ("17", 0) else 0)
            self.assertEqual(new["section_counts"], [[*k, n] for k, n in sorted(section_counts.items())])
            self.assertEqual(new["original_effects_sha256"], digest(actual))
            self.assertEqual(new["counts"], dict(counts))
            total.update(counts)
        self.assertEqual(dict(total), self.current["base_counts"])
        self.assertEqual(dict(total), dict(selector_only=43, dialogues=429, declines=299,
            checks=11725, accepted=286, ack_only=130, no_accept=13, with_clear=18, cleared=165,
            requested=316, inserted=276, grant_zero=40, partial=6, insert_controls=143, reverse_controls=6))

    def test_changes_preserve_order_and_recheck(self):
        controls = self.current["controls"]
        self.assertEqual(set(controls), {tag for tag, *_ in changes()})
        self.assertEqual(Counter(r["outcome"] for r in controls.values()),
                         dict(accepted=28, no_accept=22, ack_only=3))
        for tag, row in controls.items():
            initial, first, last = row["choices"]
            if row["outcome"] == "ack_only":
                self.assertEqual([first, last, row["effects"]], [None] * 3)
                continue
            self.assertEqual(first, last if tag.endswith("-first") else initial)
            self.assertEqual(row["effects"] is not None, row["outcome"] == "accepted")
            self.assertEqual(row["empty_flag_checks"], sum(x == [-1, -1] for x in (first, last)))
        for when in ("first", "last"):
            self.assertEqual(controls["08-0-lower-" + when]["choices"][-1], [2, 2])
            self.assertEqual(controls["08-0-lower-" + when]["effects"][0], list(range(5, 13)))
            self.assertEqual(controls["08-0-same_section-" + when]["choices"][::2], [[2, 2], [2, 1]])
            self.assertEqual(controls["17-0-pair-" + when]["outcome"], "accepted")
            self.assertEqual(controls["17-1-pair-" + when]["outcome"], "no_accept")
            self.assertIsNone(controls["28-0-short-" + when]["effects"])
            self.assertEqual(len(controls["28-0-extra-" + when]["effects"][0]), 11)
        for failure in ("factory", "insert"):
            cleared, requested, inserted, retired, add, outer = controls["28-0-" + failure]["effects"]
            self.assertEqual((len(cleared), requested, inserted, add, outer), (11, [2449], [], 0, 1))
            self.assertEqual(2001 in retired, failure == "insert")

    def test_delimiter_variant_changes_one_byte_in_one_block(self):
        original = b"EventEnd".join([b"AcceptMsg:x|ThanksMsgx"] * 9)
        changed = delimiter_copy(original, 7, b"ThanksMsg", True)
        self.assertEqual(len(changed), len(original) + 1)
        self.assertEqual(changed.count(b"ThanksMsg:x"), 1)
        self.assertEqual(delimiter_copy(changed, 7, b"ThanksMsg", False), original)
        for invalid in (changed, b"EventEnd".join([b"ThanksMsgx|ThanksMsgy"] * 9)):
            with self.assertRaises(ValueError):
                delimiter_copy(invalid, 7, b"ThanksMsg", True)

    def test_no_unsolicited_confirmation_or_mismatched_rescan(self):
        probe = Mock()
        probe.phase.return_value = dict(header=[0, 1, 231])
        steps = paths(probe, b"", {})
        self.assertEqual((steps[1], steps[3]), (None, None))
        probe.reply.assert_called_once_with(b"", {}, steps[0], 1)
        with self.assertRaisesRegex(ValueError, "second window"):
            paths(probe, b"", {}, at_last={})
        with self.assertRaisesRegex(ValueError, "acknowledgement"):
            check_dialogue([dict(header=[0, 1, 231], modes=[]), None, {}, None])
        with self.assertRaisesRegex(ValueError, "prefix"):
            check_scans(dict(checks=[0, 1, 0, 1], returns=dict(ExChangeManEventCheck=[-1, 1, -1, 2])), 2)


if __name__ == "__main__":
    unittest.main()
