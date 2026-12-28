from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_message_reply_links as audit


class MessageReplyLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {(r["archive"], r["index"]): r for r in cls.doc["entries"]}
        cls.load = staticmethod(cache(audit._load))
        cls.blocks = {(b["script_path"], b["script_block_ordinal"]): b
                      for b in audit.frozen_catalogue()["source_event_blocks"]}

    def test_all_openings_and_independent_addresses(self):
        self.assertEqual(self.doc["summary"], dict(
            openings=dict(ordinary=1046, alternate=49), controls=529, transfer_main=1,
            matched=16, redirected=2, results=dict(reply=11, silent=4, request=1),
            links=19, addresses=18, kinds=dict(reply=10, silent=4, issued=1, factory=1, insert=1, drift=1)))
        self.assertEqual(len(self.doc["sources"]), 16)
        self.assertEqual(len(self.rows), 16)
        starts = {(src.NAME, audit.serialize(pos)): (path, audit._post(state), bits)
                  for src, pos, path, state, bits in audit._starts()}
        self.assertEqual(len(starts), 530)
        for (archive, index), r in self.rows.items():
            self.assertEqual(r["position"], ["indices", index])
            self.assertEqual(audit._opening(r, self.blocks, self.load), r)
            for w in r["links"]:
                self.assertEqual(self.doc["sources"][w["source"]], w["blob"])
                self.assertNotEqual(w["source"], r["source"])
                self.assertEqual(starts[audit._address(w)], (r["script"], r["before"], None))
                raw = audit._at(self.load(w["source"], w["blob"]), w["position"])
                self.assertEqual(w["trace"], audit.digest(raw))
                self.assertEqual({k: w[k] for k in raw}, raw)
                self.assertEqual(w["selected"][0], r["selected"])
                self.assertEqual(r["redirected"], r["target"] != r["selected"])
                self.assertEqual(r["section"] != r["target_section"], r["redirected"])
        self.assertEqual(self.doc["witnesses"], audit._unique(self.doc["entries"]))
        self.assertEqual(audit.digest(self.doc["entries"]), self.doc["sha256"])
        self.assertEqual(self.doc["sha256"], "d6d78b21a539c96fbf609a5ab02d996754f9a9b5c7c92783c1dd6c4d7b4156fa")

    def test_silent_and_replied_messages_have_independent_returns(self):
        tags = {128: "missing_2706", 148: "held_7", 500: "without_4", 609: "end63", 630: "without_63",
                704: "with47_0", 705: "end0", 707: "with47_1", 708: "end1", 709: "end1", 732: "no-4-0"}
        silent = {("ordinary", 178): "wrong-site", ("ordinary", 198): 0, ("ordinary", 718): "3-done",
                  ("alternate", 15): "end-7"}
        for key, r in self.rows.items():
            if r["result"] == "request":
                continue
            w, = r["links"]
            self.assertEqual((r["selected_type"], r["number"]), ("MESSAGE", -1))
            self.assertEqual([w[k] for k in ("changes", "cleared", "requested", "inserted")], [[], [], [], []])
            self.assertEqual((w["stop"], w["post"], w["decline"]), ("return", r["before"], False))
            if key in silent:
                self.assertIsNone(r["header"])
                self.assertEqual(w["position"][-1], silent[key])
                self.assertEqual((w["kind"], w["selected"], w["headers"], w["replies"]),
                                 ("silent", [r["selected"]], [], []))
            else:
                self.assertEqual(key[0], "ordinary")
                self.assertEqual(w["position"][-1], tags[key[1]])
                self.assertEqual(r["header"], [0, 4, 231])
                self.assertEqual((w["kind"], w["selected"], w["headers"], w["replies"]),
                                 ("reply", [r["selected"], None], [[4, 231]], [4]))
        self.assertEqual(self.rows["ordinary", 198]["links"][0]["position"], ["observations", "without_22", 0])
        self.assertEqual(self.rows["ordinary", 630]["links"][0]["position"],
                         ["observations", "64", "controls", "without_63"])

    def test_same_trace_and_same_address_are_different_questions(self):
        a, b, c, d = [self.rows["ordinary", i] for i in (704, 707, 708, 709)]
        self.assertNotEqual(a["script"], b["script"])
        self.assertEqual(a["links"][0]["trace"], b["links"][0]["trace"])
        self.assertEqual(len(audit._unique([a, b])), 2)
        self.assertEqual((c["target"], d["target"], d["selected"]), ([3, 1], [5, 1], [3, 1]))
        self.assertEqual(c["links"], d["links"])
        self.assertEqual(len(audit._unique([c, d])), 1)
        self.assertEqual(len(audit._unique([a, b, c, d])), 3)
        with self.assertRaisesRegex(ValueError, "conflicting reply address"):
            audit._unique([c, dict(d, links=[dict(d["links"][0], trace="other")])])
        with self.assertRaisesRegex(ValueError, "conflicting reply address"):
            audit._unique([dict(d, links=d["links"]*2)])
        first = next(audit._starts())
        with self.assertRaisesRegex(ValueError, "duplicate trial address"):
            list(audit._candidates([first, first], self.load))

    def test_request_redirect_has_four_distinct_trials(self):
        r = self.rows["ordinary", 177]
        self.assertEqual((r["target"], r["selected"], r["selected_type"], r["number"]),
                         ([3, 1], [1, 1], "REQUEST", 7))
        self.assertEqual(r["before"], [[[5, 2414]], [], [], 1, 20])
        factory, insert, drift, issued = r["links"]
        self.assertEqual([w["kind"] for w in r["links"]], ["factory", "insert", "drift", "issued"])
        self.assertEqual([w["position"][-1] for w in r["links"]], ["0-factory", "0-insert", "0-pass-lost-1", 0])
        for w, ops in ((factory, [["create"]]), (insert, [["create"], ["insert"]])):
            self.assertEqual([w["requested"], w["changes"], w["inserted"]], [[2425], [[1, ops]], []])
            self.assertEqual((w["replies"], w["post"], w["decline"]), ([4], r["before"], False))
        self.assertEqual((drift["requested"], drift["changes"], drift["inserted"]), ([], [], []))
        self.assertEqual((drift["selected"], drift["replies"]), ([[1, 1], [-1, -1], None], [4, 1]))
        self.assertEqual(drift["post"], [[], [], [], 1, 20])
        self.assertEqual(issued["position"], ["observation", "transfer", "main", 0])
        self.assertEqual((issued["replies"], issued["decline"]), ([4, 1], True))
        self.assertEqual(issued["changes"], [[1, [["create"], ["insert"], ["take", 7]]]])
        self.assertEqual((issued["requested"], issued["inserted"]), ([2425], [6]))
        self.assertEqual(issued["post"], [[[5, 2414], [6, 2425]], [7], [], 1, 20])

    def test_reject_different_input_reassigned_replies_and_unobserved_writes(self):
        r = self.rows["ordinary", 177]
        w, _, drift, issued = r["links"]
        raw = audit._at(self.load(w["source"], w["blob"]), w["position"])
        for change in (dict(before=[[[5, 2414]], [], [], True, 20]), dict(field30=0),
                       dict(script="other"), dict(source=r["source"]), dict(position=issued["position"]),
                       dict(position=drift["position"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._compare(r, dict(w, **change), raw)
        for change in (dict(inserted=[6]), dict(post=issued["post"]), dict(requested=[]),
                       dict(replies=[4, 1]), dict(changes=[[0, [["create"]]]]), dict(decline=0)):
            changed = dict(raw, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._compare(r, dict(w, trace=audit.digest(changed)), changed)
        silent = self.rows["alternate", 15]
        only, = silent["links"]
        raw = audit._at(self.load(only["source"], only["blob"]), only["position"])
        changed = dict(raw, replies=[4])
        with self.assertRaises(ValueError):
            audit._compare(silent, dict(only, trace=audit.digest(changed)), changed)

    def test_reject_pattern_alias_and_reselection(self):
        row = self.rows["ordinary", 709]
        for change in (dict(selected=row["target"]), dict(physical_selected=row["target"]),
                       dict(position=["indices", False]), dict(pattern_position=["patterns", 0]),
                       dict(header=None), dict(roster=[[719, 29]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._opening(dict(row, **change), self.blocks, self.load)
        raw = deepcopy(self.load(row["source"], row["blob"]))
        pattern = audit._at(raw, row["pattern_position"])
        pattern[1][0] = 1
        with self.assertRaisesRegex(ValueError, "changed opening scan"):
            audit._opening(dict(row, trace=audit.digest(pattern)), self.blocks, lambda name, blob: raw)


if __name__ == "__main__":
    unittest.main()
