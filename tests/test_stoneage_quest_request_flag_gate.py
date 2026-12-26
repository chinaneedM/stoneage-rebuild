from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_flag_gate as gate


class FlagGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.source_scope()

    def test_numeric_references_are_not_activation(self):
        doc = self.doc
        self.assertEqual([(r["ordinal"], r["floor"], r["template"][1]) for r in doc["owners"]],
                         [(10, 30619, 0), (12, 30691, 0)])
        self.assertEqual([r["argument"] for r in doc["owners"]],
                         ["king/event69_13.arg", "king/event69_15.arg"])
        self.assertEqual(doc["pairs"], [[23, True, 24, 30691], [29, False, 30, 30619]])
        self.assertEqual(doc["catalogue"]["active_declarations"], 0)
        self.assertEqual(doc["catalogue"]["completion_reference"], 818)
        self.assertEqual(len(doc["free_reads"]), 10)
        self.assertEqual([sum(r[i] for r in doc["free_reads"]) for i in (2, 3)], [6, 6])
        self.assertFalse(any(doc["limits"].values()))

    def test_count_lines_separately_from_numbers(self):
        evidence = self.doc["number_71"]
        fields = evidence["fields"]
        self.assertEqual(evidence["files"], 56)
        self.assertEqual([sum(v[i] for v in fields.values()) for i in (0, 1)], [116, 167])
        self.assertEqual(fields["EVENT"], [32, 54])
        self.assertEqual(fields["FREE"], [10, 12])
        self.assertEqual(fields["EndSetFlg"], [1, 1])
        self.assertNotIn("EventNo", fields)

    def test_collisions_excluded(self):
        evidence = self.doc["group_collisions"]
        self.assertEqual([evidence[k] for k in ("files", "lines", "tokens")], [22, 115, 138])
        self.assertEqual(evidence["roles"]["floorid"], 36)
        self.assertEqual(evidence["roles"]["npcgen_warp"], 24)
        self.assertEqual(self.doc["variant_tokens"], 0)
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "missing or external"):
                gate.private_check(root)
            for token, failure in ((b"1669", "variant token"), (b"838", "group collision")):
                with patch.object(gate, "checked", return_value=token), self.assertRaisesRegex(ValueError, failure):
                    gate._originals(root, [("sample", 0, "")])

    def test_wrong_owner_and_floor_function(self):
        npc = gate.read(gate.NPC)
        templates = npc["template_rows"]
        for key in (("king/event69_13.template", 0), ("king/event69_15.template", 0),
                    ("genout/npcgen.template", 21)):
            rows = [r[:4]+["other"]+r[5:] if tuple(r[:2]) == key else r for r in templates]
            with self.assertRaises(ValueError):
                gate._owners(dict(npc, template_rows=rows))

    def test_new_declaration_or_second_completion(self):
        blocks = gate.frozen_catalogue()["source_event_blocks"]
        for change in (dict(event_number=71), dict(event_number_literals=[71]), dict(end_set_flags=[71])):
            with self.assertRaises(ValueError):
                gate._catalogue([dict(blocks[0], **change), *blocks[1:]])

    def test_swapped_operands_or_variant_link(self):
        a, b = [b""]*30, [b""]*13
        a[14], a[15] = b"item:1292", b"enemyno:"+b"0,"*8+b"0"
        b[8], b[12] = b"warpfl:30696", b"enemyno:"+b"0,"*9+b"0"
        for i, equal, j, floor in gate.PAIRS:
            a[i-1] = b"FREE:NOWEV=71&"+(b"EQUIT=1292" if equal else b"EQUIT!=1292")
            a[j-1] = ("WARP:%d" % floor).encode()
        gate._arguments(a, b)
        for i, value in ((22, a[28]), (29, a[23]), (15, a[15][:-1]+b"1669"), (14, b"item:19645")):
            with self.assertRaises(ValueError):
                gate._arguments([*a[:i], value, *a[i+1:]], b)


if __name__ == "__main__":
    unittest.main()
