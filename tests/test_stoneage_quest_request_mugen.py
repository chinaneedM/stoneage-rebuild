from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_mugen as mugen


def _synthetic():
    fields = {k: b"3" for k in mugen.FIELDS}
    fields.update({b"start msg": b"", b"end msg": b"", b"deniedmsg": b"test-only",
                   b"enemyno": b",".join([b"9", b"8"] * 5)})
    return b"".join(k + b":" + v + b"\n" for k, v in fields.items()) + b"\n"


class MugenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.npc, cls.graphic = mugen.read(mugen.gate.NPC), mugen.read(mugen.gate.GRAPHICS)
        with patch.object(mugen, "private_check", side_effect=AssertionError("private dependency")):
            cls.report = mugen.source_scope()

    def test_pinned_numeric_projection(self):
        r = self.report
        self.assertEqual(r, json.loads(json.dumps(r)))
        self.assertEqual(mugen.gate.digest(r), "f9dfa7918cd9b4fd0d71814759842bc2f5a05519ff772b967e990f73c8dad3fe")
        self.assertEqual(r["summary"], dict(sites=4, arguments=2, same_floor=2, cross_floor=2,
                                             changed_argument_fields=["warpx"], destination_floors=[41]))
        self.assertFalse(any(r["limits"].values()))
        self.assertTrue(r["evidence"]["static_candidate"])

    def test_destination_floor_is_never_inherited_from_create(self):
        sites = self.report["sites"]
        self.assertEqual([s["source"] for s in sites], [[41, 34, 41], [41, 33, 41], [42, 34, 41], [42, 33, 41]])
        self.assertEqual([s["destination"] for s in sites], [[41, 34, 39], [41, 33, 39]] * 2)
        self.assertEqual([s["cross_floor"] for s in sites], [False, False, True, True])
        self.assertEqual(len({s["block_sha256"] for s in sites}), 4)
        for i, site in enumerate(sites):
            self.assertEqual(site["key"], [mugen.CREATE, i])
            self.assertEqual((site["template_index"], site["argument_index"]), (i % 2, i % 2))
            self.assertEqual(site["borncenter"], site["source"][1:] + [1, 1])
            self.assertEqual(site["time"], 60000)
            t = self.report["templates"][site["template_index"]]
            self.assertEqual((t["function"], t["type"]), ("NPCEnemy", site["graphic"]))

    def test_argument_time_and_onebattle_stay_absent(self):
        left, right = self.report["arguments"]
        self.assertNotEqual(left["sha256"], right["sha256"])
        a, b = left["parameters"], right["parameters"]
        self.assertEqual([k for k in a if a[k] != b[k]], ["warpx"])
        self.assertEqual([a["warpx"], b["warpx"]], [34, 33])
        for p in (a, b):
            self.assertEqual((p["entype"], p["dieact"], p["warpfl"], p["warpy"]), (2, 1, 41, 39))
            self.assertIsNone(p["time"])
            self.assertIsNone(p["onebattle"])
            self.assertEqual((p["enemyno_count"], p["distinct_numbers"]), (10, 4))
            self.assertNotIn("enemyno", p)

    def test_wrong_floor_owner_and_function_are_rejected(self):
        for case in ("floor", "owner", "template", "graphic", "carrier", "file"):
            n, g = deepcopy(self.npc), deepcopy(self.graphic)
            rows = mugen.indexed(n["create_rows"])
            row = rows[mugen.CREATE, 2]
            if case == "floor":
                row[5] = 41
            elif case == "owner":
                row[15] = rows[mugen.CREATE, 3][15]
            elif case == "template":
                mugen.indexed(n["template_rows"])[mugen.TEMPLATE, 0][4] = "Warp"
            elif case == "graphic":
                mugen.indexed(g["create_source_rows"])[mugen.CREATE, 2][3] = 100346
            elif case == "carrier":
                g["original_private_RAR_sha256"] = "0" * 64
            else:
                next(r for r in n["source_files"] if r[0] == mugen.ARGUMENTS[1])[2] = mugen.PINS_LOCAL[mugen.ARGUMENTS[0]][1]
            with self.subTest(case=case), self.assertRaises(ValueError):
                mugen._scope(n, g)

    def test_parse_all_fields_reject_extra_controls_and_drop_text(self):
        raw = _synthetic()
        params = mugen._parameters(raw)
        self.assertEqual(params["distinct_numbers"], 2)
        self.assertEqual(params["warpfl"], 3)
        self.assertNotIn("test-only", json.dumps(params))
        for bad in (raw[:-1], raw.replace(b"warpx:3", b"warpx:-3"), raw.replace(b"8,9", b"8,,9"),
                    raw.replace(b"start msg:", b"startmsg:"), raw.replace(b"end msg:", b"end msg:2"),
                    raw.replace(b"warpfl:3", b"warpx:3"), raw.replace(b"test-only", b"\0"),
                    raw[:-1] + b"time:0\n\n", raw[:-1] + b"onebattle:0\n\n"):
            with self.assertRaises(ValueError):
                mugen._parameters(bad)


if __name__ == "__main__":
    unittest.main()
