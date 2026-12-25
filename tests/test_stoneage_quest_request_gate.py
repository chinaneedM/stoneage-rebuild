from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate as gate


def _synthetic(guard=False):
    fields = gate.GUARD_FIELDS if guard else gate.ARG_FIELDS
    values = {k: b"7" for k in fields}
    values.update({b"end msg": b"", b"enemyno": b",".join([b"3", b"4"] * 5),
                   b"deniedmsg": b"opaque-test-value"})
    return b"".join(k + b":" + v + b"\n" for k, v in values.items())


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.npc, cls.graphics = gate.read(gate.NPC), gate.read(gate.GRAPHICS)
        with patch.object(gate, "private_check", side_effect=AssertionError("private dependency")):
            cls.scope = gate.source_scope()

    def test_public_numbers_match_the_four_file_measurement(self):
        r = self.scope
        self.assertEqual(r, json.loads(json.dumps(r)))
        self.assertEqual(gate.digest(r), "7961e14473b8832f22cd4defaf86b32f370cf306dc9fc0826b4352d2601ea826")
        self.assertEqual(r["source"], [11214, 41, 36])
        self.assertEqual(r["destination"], [11215, 9, 16])
        self.assertEqual(r["create"]["key"], ["100/sb_geno.create", 2])
        self.assertEqual(r["create"]["borncenter"], [41, 36, 1, 1])
        self.assertEqual(r["create"]["time"], 60000)
        self.assertEqual(r["template"]["key"], ["100/sb_geno.template", 1])
        self.assertEqual(r["template"]["function"], "NPCEnemy")
        p = r["parameters"]
        self.assertEqual([p[k] for k in ("entype", "dieact", "onebattle")], [2, 1, 0])
        self.assertEqual([p[k] for k in ("warpfl", "warpx", "warpy")], r["destination"])
        self.assertEqual((p["enemyno_count"], p["distinct_numbers"]), (10, 5))
        self.assertNotIn("enemyno", p)
        self.assertFalse(any(r["limits"].values()))
        self.assertTrue(r["evidence"]["static_candidate"])

    def test_no_reverse_warp_is_inferred(self):
        geometry = self.scope["geometry"]
        self.assertEqual(geometry["classic_inbound"], 0)
        self.assertEqual(geometry["exits"], [[2420, 9, 17], [2421, 10, 17], [2422, 8, 17]])
        self.assertEqual(geometry["return_point"], [11214, 41, 41])
        self.assertNotEqual(geometry["return_point"], self.scope["source"])
        self.assertNotIn(self.scope["destination"][1:], [s[1:] for s in geometry["exits"]])

    def test_two_guards_have_distinct_create_and_argument_time_fields(self):
        g = self.scope["guards"]
        self.assertEqual([s["source"] for s in g["sites"]], [[11208, 26, 40], [11208, 42, 38]])
        self.assertEqual([s["time"] for s in g["sites"]], [60000, 60000])
        self.assertEqual(g["template"]["key"], ["100/sb_geno.template", 0])
        self.assertEqual(g["parameters"], dict(entype=2, dieact=0, onebattle=0, time=180))
        self.assertIsNone(g["destination"])
        self.assertEqual(len({s["block_sha256"] for s in g["sites"]}), 2)

    def test_reject_foreign_template_nearby_owner_and_other_carrier(self):
        for case in ("template", "guard", "alias", "role", "carrier", "bytes"):
            n, graphics = deepcopy(self.npc), deepcopy(self.graphics)
            rows = gate.indexed(n["create_rows"])
            if case == "template":
                rows[gate.CREATE][13][0][1] = 0
            elif case == "guard":
                rows[gate.CREATE[0], 0][8][0] = 42
            elif case == "alias":
                rows[gate.CREATE[0], 1][15] = rows[gate.CREATE][15]
            elif case == "role":
                gate.indexed(graphics["create_source_rows"])[gate.CREATE][2] = "Warp"
            elif case == "carrier":
                n["original_rar_sha256"] = "0" * 64
            else:
                next(r for r in n["source_files"] if r[0] == gate.ARG)[1] += 1
            with self.subTest(case=case), self.assertRaises(ValueError):
                gate._binding(n, graphics)

    def test_strict_numeric_parser_never_returns_message_fields(self):
        data = _synthetic()
        out = gate._parameters(data)
        self.assertEqual(out["distinct_numbers"], 2)
        self.assertEqual(out["warpfl"], 7)
        self.assertNotIn("opaque", json.dumps(out))
        self.assertEqual(gate._parameters(_synthetic(True), guard=True),
                         dict(entype=7, dieact=7, onebattle=7, time=7))
        for bad in (data + b"warpx:3\n", data.replace(b"warpy:7", b"warpy:07"),
                    data.replace(b"end msg:", b"endmsg:"), data.replace(b"warpx:7", b"warpx:+7"),
                    data.replace(b"3,4", b"3,"), data.replace(b"3,4,", b"", 1),
                    data.replace(b"3,4", b"0,4"), data.replace(b"opaque", b"\x00"), _synthetic(True)):
            with self.assertRaises(ValueError):
                gate._parameters(bad)
        with self.assertRaises(ValueError):
            gate._parameters(_synthetic(True) + b"warpfl:7\n", guard=True)

    def test_fail_closed_on_reordered_or_changed_block(self):
        first, second = b"{\nnumber=1\n}\n", b"{\nnumber=2\n}\n"
        pins = {i: gate.sha256(block).hexdigest() for i, block in enumerate((first, second))}
        self.assertEqual(gate._blocks(first + second, pins, (b"number",))[1], {b"number": b"2"})
        for bad in (second + first, first, first + first, first + second + first):
            with self.assertRaises(ValueError):
                gate._blocks(bad, pins, (b"number",))


if __name__ == "__main__":
    unittest.main()
