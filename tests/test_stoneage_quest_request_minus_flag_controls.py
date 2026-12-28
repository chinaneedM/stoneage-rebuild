"""Only directly stored replies qualify as same-input witnesses."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_flag_controls as audit


class MinusFlagControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.parent = audit.positions.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.raw = {src.NAME:audit._load(src.NAME,src.BLOB) for src in (audit.flag,audit.masks,audit.debit)}
        cls.masks, cls.history, cls.exceptions = (cls.raw[src.NAME] for src in (audit.masks,audit.flag,audit.debit))

    def test_retained_addresses_inputs_and_scope(self):
        self.assertEqual(list(self.rows), [277,278,279])
        self.assertEqual(self.doc["summary"], dict(
            groups=3, witnesses=4, statuses=dict(complete=3,declined=1), cleared_slots=9, inserted_slots=2,
            controls=7, differences=dict(end=1,slots=6), redirects=2, debit_trials=14,
            same_input_debits=3, debit_conflicts=9))
        self.assertFalse(any(self.doc["limits"].values()))
        seen = set()
        for op in self.rows.values():
            self.assertTrue(all(audit._same(v,op[k]) for k,v in self.parent["entries"][op["input_index"]].items()))
            for label in ("witnesses","controls","redirects","debit_trials"):
                for w in op[label]:
                    key = w["source"], tuple(w["position"])
                    self.assertNotIn(key, seen)
                    seen.add(key)
                    doc = self.raw[w["source"]]
                    row, actor = doc, doc
                    for k in w["position"]:
                        row = row[k]
                    for k in w["input_position"]:
                        actor = actor[k]
                    self.assertEqual(w["trace"], audit.digest(row))
                    self.assertEqual(w["same_input"], op["before"] == w["before"])
                    if label == "debit_trials":
                        self.assertEqual(w["input_trace"], audit.digest(actor))
                        actor = actor[2]
                        self.assertIsNone(w["replies"])
                        self.assertIsNone(w["headers"])
                    else:
                        self.assertEqual(w["replies"], row["replies"])
                        self.assertEqual(w["same_input"], label == "witnesses")
                    self.assertEqual(actor, w["before"])
        self.assertEqual(len(seen), 27)
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "9af716fefdb854fcfc104968cabbd32de5fd035de53f09a436f754ace6511049")

    def test_three_explicit_masks_not_all_expanded_rows(self):
        self.assertEqual([len(self.masks["witnesses"]),self.masks["summary"]["inputs"]], [11,512])
        for i, j, mask, pages, count in [(277,10,496,0,5),(278,5,15,2,4),(279,0,0,6,0)]:
            op = self.rows[i]
            w, = [r for r in op["witnesses"] if r["source"] == audit.masks.NAME]
            self.assertEqual(w["position"], ["witnesses",j,"trace"])
            self.assertEqual([w["before"],w["mask"]], [op["before"],mask])
            self.assertEqual(w["selected"], [op["selected"]]+[None]*pages+[op["selected"]]*2)
            self.assertEqual(w["replies"], [32]*pages+[4,1])
            self.assertEqual(w["cleared"], list(range(5,5+count)))
            self.assertEqual(w["finish_calls"], [122,123] if i == 277 else [])
            self.assertEqual(w["post"][1], [71])
        unchanged, = self.rows[279]["witnesses"]
        self.assertEqual(unchanged["post"], unchanged["before"])
        self.assertFalse(unchanged["changes"])

    def test_independent_refusal_and_redirects(self):
        op = self.rows[277]
        refusal, = [w for w in op["witnesses"] if w["status"] == "declined"]
        self.assertEqual(refusal["position"], ["independent",0,1])
        self.assertEqual(refusal["replies"], [8])
        self.assertFalse(refusal["decline"])
        self.assertEqual(refusal["post"], op["before"])
        end, = [w for w in op["controls"] if w["differences"] == ["end"]]
        self.assertEqual([end["before"][2],end["replies"]], [[4,69,70,122],[8]])
        for i,redirect in enumerate(op["redirects"],2):
            self.assertEqual(redirect["position"], ["independent",i,1])
            self.assertIn(123, redirect["before"][2])
            self.assertEqual(redirect["selected"], [[0,1],None])
            self.assertFalse(redirect["same_selection"])

    def test_preserve_noncontiguous_slots_within_each_route(self):
        for w in self.rows[277]["controls"]:
            if w["differences"] != ["slots"]:
                continue
            self.assertEqual(w["input_position"], [*w["position"][:-1],1,"post"])
            self.assertEqual(w["cleared"], [9,10,11,12,5])
            self.assertEqual(w["before"][0][0], [5,19645])
            self.assertEqual([p for p,_ in w["before"][0]], [5,9,10,11,12])
            self.assertEqual(w["post"][2], [4,69,70,122,123])
        for w in self.rows[278]["controls"]:
            self.assertEqual(w["removed"], self.rows[278]["before"][0])
            self.assertEqual([p for p,_ in w["post"][0]], [5,9,10,11,12])

    def test_debit_attempts_are_not_replies(self):
        rows = self.rows[277]["debit_trials"]
        self.assertEqual([r["cleared"] for r in rows[:2]], [[10,11,12,13,5,6,7,8,9],[5,10,6,7,8,9]])
        self.assertTrue(all(r["overlap"] and r["differences"] == ["now"] for r in rows[2:11]))
        same = [w for w in rows if w["same_input"]]
        self.assertEqual([w["position"][1] for w in same], [31,32,33])
        self.assertEqual([w["fault"] for w in same], [None,"factory","insert"])
        self.assertEqual([w["inserted"] for w in same], [[5],[],[]])
        self.assertNotIn(["insert"], same[1]["ops"])
        self.assertIn(["insert"], same[2]["ops"])
        for w in same:
            self.assertEqual(w["ops"][-2:], [["finish",122],["finish",123]])
            self.assertEqual(w["post"][1:3], [[71],[4,69,70,122,123]])
            self.assertEqual(w["selected"], [[1,1]]*3)

    def test_reject_changed_mask_response_and_returned_slot(self):
        for path, value in [(["mask"],True), (["trace","selected",1],[1,2]), (["trace","replies",0],8),
                            (["trace","post",0],[]), (["trace","cleared",0],7), (["trace","post",1],[])]:
            matrix = deepcopy(self.masks)
            row = matrix["witnesses"][10]
            for k in path[:-1]:
                row = row[k]
            row[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit._join(self.parent, matrix, self.history, self.exceptions)

    def test_reject_fabricated_refusal_bag_or_debit_input(self):
        for path,value in [(["independent",0,1,"replies",0],4), (["routes","normal","rows",1,"post",0],[])]:
            history = deepcopy(self.history)
            raw = history
            for k in path[:-1]:
                raw = raw[k]
            raw[path[-1]] = value
            with self.assertRaises(ValueError):
                audit._join(self.parent,self.masks,history,self.exceptions)
        debit = deepcopy(self.exceptions)
        debit["inputs"][32][3] = "insert"
        with self.assertRaises(ValueError):
            audit._join(self.parent,self.masks,self.history,debit)


if __name__ == "__main__":
    unittest.main()
