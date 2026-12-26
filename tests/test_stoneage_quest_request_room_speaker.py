import struct
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_speaker as speaker


def _fixture(seconds=0):
    draft = bytearray(speaker.SIZE)
    struct.pack_into("<i", draft, speaker.WORK+80*4, -1)
    fields = draft.copy()
    for n in (65, 66, 67, 68, 69, 79, 91, 98, 99, 100, 101, 103, 104, 105, 106, 107, 116, 192):
        struct.pack_into("<i", fields, speaker.WORK+n*4, -1)
    for n in (113, 115):
        struct.pack_into("<i", fields, speaker.WORK+n*4, seconds)
    return bytes(draft), bytes(draft), bytes(fields)


class RoomSpeakerTests(unittest.TestCase):
    def test_first_insert_does_not_set_the_three_work_fields(self):
        data = speaker.report()
        self.assertEqual(data["work_indices"], (98, 99, 100))
        self.assertEqual((data["slot"], data["trials"], data["work_writes_per_trial"]), (0, 8, 35))
        self.assertIs(data["array_copy_identical"], True)
        self.assertEqual([r[:2] for r in data["rows"]], [[i, t] for i in range(4) for t in (0, 1234)])
        for _, _, draft, staged, fields, unbound, _ in data["rows"]:
            self.assertEqual(draft, [0, 0, 0])
            self.assertEqual(staged, draft)
            self.assertEqual(fields, [-1, -1, -1])
            self.assertEqual(unbound, [-1]*3)

    def test_clock_affects_other_fields_only(self):
        for seconds in (0, 1234):
            states = _fixture(seconds)
            speaker._check_bytes(*states, seconds)
            self.assertEqual(speaker._row(0, seconds, *states)[-1], [seconds, seconds])
            with self.assertRaises(ValueError):
                speaker._check_bytes(*states, 1234-seconds)
        for early, late in zip(*[iter(speaker.report()["rows"])]*2):
            self.assertEqual(early[2:-1], late[2:-1])
            self.assertEqual((early[-1], late[-1]), ([0, 0], [1234, 1234]))

    def test_a_three_word_patch_is_not_a_completed_initializer(self):
        draft, staged, fields = _fixture()
        partial = bytearray(staged)
        struct.pack_into("<3i", partial, speaker.WORK+4*98, -1, -1, -1)
        self.assertEqual(speaker._work(partial, speaker.TARGETS), [-1]*3)
        with self.assertRaises(ValueError):
            speaker._check_bytes(draft, staged, partial, 0)
        with self.assertRaises(ValueError):
            speaker._check_bytes(draft, partial, fields, 0)

    def test_other_mutations_and_bound_field_are_rejected(self):
        for index, offset in ((0, 30*4+4), (1, 0), (2, 117*4+4), (2, speaker.WORK+80*4),
                              (2, speaker.WORK+99*4), (2, speaker.SIZE-1)):
            states = list(_fixture())
            bad = bytearray(states[index])
            bad[offset] ^= 1
            states[index] = bytes(bad)
            with self.subTest(stage=index, offset=offset), self.assertRaises(ValueError):
                speaker._check_bytes(*states, 0)
        for invalid in (False, 1, -1):
            with self.assertRaises(ValueError):
                speaker._check_bytes(*_fixture(), invalid)

    def test_trace_must_keep_binding_and_caller_outside_the_probe(self):
        self.assertTrue({speaker.birth.ARRAY, speaker.INIT, speaker.READ, speaker.WRITE}
                        <= speaker._Speaker.native_functions)
        self.assertTrue({"_CHAR_login", "_getfdFromCharaIndex", "_CHAR_Talk", "_CONNECT_setCharaindex"}
                        .isdisjoint(speaker._Speaker.native_functions))
        self.assertEqual([r for r in speaker._trace(0) if r[0] in (80, 98, 99, 100)],
                         [[98, -1], [99, -1], [100, -1], [80, -1]])
        report = speaker.report()
        self.assertFalse(any(report["limits"].values()))
        self.assertIsNone(report["selected"])

    def test_public_report_rejects_changed_raw_observations(self):
        for column, value in ((0, False), (1, 1234), (3, [-1]*3), (4, [-1, 0, -1]), (5, [0]*3)):
            rows = speaker._expected()
            rows[0][column] = value
            with patch.object(speaker, "_measure", return_value=rows), self.assertRaises(ValueError):
                speaker.report("unused")
        with patch.object(speaker, "TARGETS", (99, 98, 100)), self.assertRaises(ValueError):
            speaker.report()


if __name__ == "__main__":
    unittest.main()
