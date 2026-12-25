from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_balance as balance
from tools.stoneage_quest_request_probe import RequestProbe, Start


def _fixture():
    # Only use the pure state helpers. No native context or private files.
    probe = object.__new__(balance.origin.OriginProbe)
    probe.fixture_gold = 300
    bag, _ = probe.start(Start((2414,), (23,), level=31))
    work = {(1, i): 8 + i for i in range(3)}
    return probe, bag, work


class BalanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(balance, "sources", side_effect=AssertionError("private dependency")):
            cls.report = balance._projection()
            cls.refs = balance._references()

    def test_public_projection_matches_observed_receipt(self):
        self.assertEqual(balance.digest(self.report),
                         "fdb5982f7c4e4bf53662d85fe6e2622c1c23dbe2dd928c595f01c849ed274275")
        summary = balance.verify_private(json.loads(json.dumps(self.report)))
        self.assertEqual(summary, dict(trials=4, windows=24, callbacks=96, external_switches=4,
                                       field9_read_phases=0, writes=0, prices=0, origin_still_active=4))
        self.assertEqual([k for k, v in self.report["limits"].items() if v], ["external_balance_inputs"])

    def test_boundary_terminal_and_full_trace_agree_for_both_inputs(self):
        for n in (23, 24):
            a, b = [r for r in self.report["trials"] if r["origin"] == n]
            self.assertEqual(a["balances"], [300, 0, 0, 0, 0, 0])
            self.assertEqual(b["balances"], [301, 1, 1, 1, 1, 1])
            self.assertEqual(a["trace_sha256"], b["trace_sha256"])
            self.assertEqual(a["carry_sha256"], b["carry_sha256"])
            for r in (a, b):
                self.assertEqual(r["boundary"], [[[5, 2414]], [n], [], 31, 20])
                self.assertEqual(r["terminal"], [[[5, 2414], [6, 1206]], [n], [7, 8], 31, 20])
                self.assertEqual(r["route_sha256"], balance.digest(self.refs[n]))
        self.assertEqual(len({r["trace_sha256"] for r in self.report["trials"]}), 2)

    def test_external_input_is_per_instance_and_keeps_exact_state(self):
        p, bag, work = _fixture()
        state = deepcopy((bag, work, p.state(bag)))
        self.assertEqual(p.gold, 300)
        balance._switch(p, bag, work, (23, 300, 0))
        self.assertEqual((p.gold, p.fixture_gold), (0, 0))
        self.assertEqual((bag, work, p.state(bag)), state)
        other = object.__new__(balance.origin.OriginProbe)
        other.start(Start(level=31))
        self.assertEqual((other.gold, other.fixture_gold, RequestProbe.fixture_gold), (99, 99, 99))
        with self.assertRaises(ValueError):
            balance._switch(p, bag, work, (23, 300, 0))

    def test_wrong_boundary_or_non_integer_input_fails_before_change(self):
        for label in ("pair", "type", "active", "level", "missing", "work", "wrong-before"):
            p, bag, work = _fixture()
            case = (23, 300, 0)
            if label == "pair":
                case = (23, 300, 1)
            elif label == "type":
                case = (23, 300, False)
            elif label == "active":
                p.now = {24}
            elif label == "level":
                p.level = 30
            elif label == "missing":
                bag.clear()
            elif label == "work":
                work.clear()
            else:
                p.gold = 301
            old = p.gold, p.fixture_gold
            with self.subTest(label=label), self.assertRaises(ValueError):
                balance._switch(p, bag, work, case)
            self.assertEqual((p.gold, p.fixture_gold), old)

    def test_public_verifier_rejects_counterfeit_service_or_drift(self):
        with patch.object(balance, "_references", return_value=self.refs):
            for key in ("trace_sha256", "carry_sha256", "route_sha256", "writes", "prices", "field9_read_phases",
                        "type", "switch", "boundary", "terminal", "service", "missing", "parent"):
                d = deepcopy(self.report)
                first = d["trials"][0]
                if key == "type":
                    first["balances"][1] = False
                elif key == "switch":
                    first["balances"][0] = 0
                elif key == "boundary":
                    first["boundary"][0] = []
                elif key == "terminal":
                    first["terminal"][1] = []
                elif key == "service":
                    d["limits"]["service_executed"] = True
                elif key == "missing":
                    d["trials"].pop()
                elif key == "parent":
                    d["sequence_blob"] = "0" * 40
                else:
                    first[key] = "0" * 64 if key.endswith("_sha256") else 1
                with self.subTest(key=key), self.assertRaises(ValueError):
                    balance.verify_private(d)


if __name__ == "__main__":
    unittest.main()
