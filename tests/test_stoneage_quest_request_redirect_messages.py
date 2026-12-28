"""Address, input, owner and opening-effect checks for MESSAGE redirects."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_redirect_messages as audit


class RedirectMessages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.by_index = {r["index"]: r for r in cls.rows}

    def test_scope_and_distinct_addresses(self):
        self.assertEqual(self.doc["comparison_scope"], dict(ordinary=1046, alternate=49, flag=107, debit=95))
        self.assertEqual(self.doc["summary"], dict(
            controls=56, scripts=20, request_sections=32, message_sections=28, message_groups=31,
            distinct_inputs=53, without_header=3, early_changes=3, links=78, addresses=38, same_input_addresses=18,
            ordinary=dict(same_input=12, different_input=35, redirected=6, outside=3),
            outcomes=dict(same_input=19, different_input=37),
            same_input_links=dict(ordinary=12, alternate=4, flag=2, debit=1)))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "b1380ce6bb9eaac5dd53dd5a1c687ac3af2027c310203300802e0d969a9e6cc1")
        self.assertFalse(any(self.doc["limits"].values()))

    def test_original_conditions_and_expanded_receipts(self):
        doc = audit.conditions.load_report()
        for r in self.rows:
            raw = doc["observations"][r["index"]]
            self.assertEqual(r["position"], ["observations", r["index"]])
            self.assertEqual(r["trace"], audit.digest(raw))
            self.assertEqual(raw, [r["selected"], r["stop"], r["header"], False, r["early_change"]])
            self.assertNotEqual(r["request"]["ordinal"], r["ordinal"])
            self.assertGreater(r["request"]["inverted"], 0)
            self.assertTrue(r["witnesses"])
        self.assertEqual([r["index"] for r in self.rows if r["outcome"] == "same_input"],
                         [4, 16, 33, 39, 60, 63, 70, 82, 88, 93, 96, 113, 120, 138, 150, 181, 196, 258, 276])
        docs = {}
        for r in self.rows:
            for w in r["witnesses"]:
                if w["source"] not in docs:
                    docs[w["source"]] = audit._load(w["source"], w["blob"])
                d = docs[w["source"]]
                field, index = w["position"]
                raw = d[field][index]
                if field == "indices":
                    self.assertEqual(w["pattern_position"], ["patterns", raw])
                    raw = d["patterns"][raw]
                self.assertEqual(w["trace"], audit.digest(raw))

    def test_same_input_tied_to_two_unrelated_request_controls(self):
        a, b = [self.by_index[i] for i in (113, 120)]
        self.assertNotEqual(a["request"]["key"], b["request"]["key"])
        self.assertEqual(a["witnesses"], b["witnesses"])
        first, redirected = a["witnesses"]
        self.assertEqual(first["position"], ["indices", 89])
        self.assertTrue(first["same_input"])
        self.assertEqual(redirected["position"], ["indices", 90])
        self.assertEqual(redirected["target"], [6, 1])
        self.assertEqual(redirected["selected"], [4, 1])
        self.assertEqual(redirected["differences"], ["slots"])

    def test_alternate_targets_and_reordered_slots(self):
        for index, alt in zip((60, 63, 93, 96), (10, 11, 12, 13), strict=True):
            r = self.by_index[index]
            self.assertEqual(r["ordinary_status"], "redirected")
            self.assertNotEqual(r["selected"], r["redirected_target"]["selected"])
            w, = r["witnesses"]
            self.assertEqual((w["kind"], w["position"], w["same_input"]), ("alternate", ["indices", alt], True))
        row = self.by_index[121]
        w, = row["witnesses"]
        self.assertEqual(w["position"], ["indices", 14])
        self.assertEqual(row["before"][0], [[5, 2391], [6, 2393], [7, 2394]])
        self.assertEqual(w["before"][0], [[5, 2391], [6, 2394], [7, 2393]])
        self.assertEqual(w["differences"], ["slots"])
        self.assertEqual(row["outcome"], "different_input")

    def test_silent_selections(self):
        self.assertEqual([r["index"] for r in self.rows if r["header"] is None], [146, 149, 150])
        for i in (146, 149):
            row = self.by_index[i]
            w, = row["witnesses"]
            self.assertEqual(w["differences"], ["end", "level"])
            self.assertIsNone(w["header"])
            self.assertEqual((row["before"][3], w["before"][3]), (0, 1))
        self.assertEqual(self.by_index[150]["outcome"], "same_input")

    def test_reassertions_and_removal(self):
        for i, pos, n in ((39, 9, 26), (70, 21, 25)):
            r = self.by_index[i]
            w, = r["witnesses"]
            self.assertEqual((w["kind"], w["position"]), ("flag", ["observations", pos]))
            self.assertEqual(w["early_change"], [[["take", n]], [], [], [], r["before"]])
        row = self.by_index[138]
        w, = row["witnesses"]
        self.assertEqual((w["kind"], w["position"]), ("debit", ["openings", 8]))
        self.assertEqual(w["early_change"], [[["remove"]], [5], [], [], [[], [], [], 5, 20]])
        self.assertEqual(w["before"][0], [[5, 2593]])

    def test_partial_empty_roster_is_separate(self):
        extras = self.doc["additional_controls"]
        self.assertEqual(self.doc["additional_sha256"], audit.digest(extras))
        extra, = extras
        self.assertEqual((extra["index"], extra["position"]), (258, ["entries", 22, "empty"]))
        self.assertTrue(extra["same_input"])
        self.assertFalse(extra["post_recorded"])
        self.assertNotIn("post", extra)
        self.assertEqual([w["kind"] for w in self.by_index[258]["witnesses"]], ["ordinary"])
        doc = audit._load(audit.SPECIAL, audit.SPECIAL_BLOB)
        doc["entries"][22]["empty"]["post"] = extra["before"]
        doc["entries_sha256"] = audit.digest(doc["entries"])
        blocks = {(b["script_path"], b["script_block_ordinal"]): b
                  for b in audit.frozen_catalogue()["source_event_blocks"]}
        with self.assertRaises(ValueError):
            audit._additional(self.rows, doc, blocks)

    def test_wrong_owner_changed_effect_and_reused_address(self):
        row = self.by_index[39]
        w, = row["witnesses"]
        for key, value in (("script", self.by_index[70]["script"]), ("selected", [4, True]),
                           ("header", None), ("physical_selected", [5, 1]), ("stop", "_rand"),
                           ("early_change", None), ("roster", [[95, 1]]), ("source", row["source"])):
            with self.subTest(field=key), self.assertRaises(ValueError):
                audit._compare(row, {**w, key: value})
        with self.assertRaises(ValueError):
            audit._join([row], [("flag", w), ("flag", deepcopy(w))])
        with self.assertRaises(ValueError):
            audit._summary([row, row])
        self.assertEqual(audit._join([row], [("flag", dict(w, stop="_rand"))])[0]["outcome"], "unwitnessed")
