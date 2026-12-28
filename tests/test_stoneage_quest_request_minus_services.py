"""Recover all three positions even when states or interrupted trials repeat."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_services as audit


class MinusServices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.parent = audit.positions.report()["entries"]
        cls.source = audit.positions.openings.collect()
        cls.archive, cls.records = audit.decisions.collect()
        cls.catalogue = audit.frozen_catalogue()["source_event_blocks"]

    def test_every_address_and_phase(self):
        self.assertEqual(list(self.rows), [r["index"] for r in self.parent if r["category"] == "service_decisions"])
        self.assertEqual([r["decision"]["position"][1] for r in self.rows.values()],
                         [i for i,r in enumerate(self.records) if r["source"] == "ordinary"])
        for i,r in self.rows.items():
            j, ref = r["input_index"], r["decision"]
            self.assertEqual(r["input_position"], ["inputs", j])
            self.assertEqual(r["input_trace"], audit.digest(self.source["inputs"][j]))
            self.assertEqual(r["position"], ["scans", i])
            self.assertEqual(r["trace"], audit.digest(self.source["scans"][i]))
            k = ref["position"][1]
            raw = self.archive["trials"][k]
            scans, reads = raw
            self.assertEqual(ref, dict(source=audit.decisions.NAME, blob=audit.decisions.BLOB,
                                       position=["trials",k], trace=audit.digest(raw), reads_sha256=reads))
            self.assertEqual(r["before"], self.records[k]["before"])
            self.assertEqual(r["final_selection"], r["physical_selected"])
            self.assertEqual(r["final_checks"]["EventFile"], [r["group"]])
            fork = r["decline"]["position"][-1]
            self.assertEqual(r["decline"]["position"], ["trials",k,0,fork])
            self.assertEqual(scans[fork], [8, [], {}, None, "return", [], [], []])
            self.assertEqual(scans[r["decline"]["from_scan"]][3], [0,12,235])
            path = r["scan_indices"]
            self.assertEqual(sorted([fork,*path]), list(range(len(scans))))
            self.assertEqual(r["replies"], [scans[p][0] for p in path[1:]])
            self.assertEqual(r["headers"], [scans[p][3] for p in path[:-1]])
            self.assertNotIn(8, r["replies"])
            self.assertEqual(scans[-1][4], r["stop"])
            self.assertNotIn("post", r)
            self.assertFalse(r["service_return_observed"] or r["post_observed"])
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "c487c0af68ad65c6f474c42180e25b18f4cd00c387dbe01e52c3c7a5d3611783")
        self.assertFalse(any(self.doc["limits"].values()))

    def test_equal_trials_do_not_collapse_their_inputs(self):
        self.assertEqual(self.doc["summary"], dict(
            groups=35, sections=34, scripts=22, distinct_trial_payloads=21,
            decision_scans=146, declines=35, before_offer=[289,414,415], after_offer=[273,298],
            stops={audit.decisions.RANDOM:32, audit.decisions.PET:3},
            debits=dict(not_entered=4, returned_without_clear=5, slot_cleared=26),
            declared_not_entered=[273], service_returns=0, returned_states=0))
        counts = Counter(r["decision"]["trace"] for r in self.rows.values())
        self.assertEqual(counts[self.rows[35]["decision"]["trace"]], 15)
        a,b = self.rows[35], self.rows[227]
        self.assertEqual(a["decision"]["trace"], b["decision"]["trace"])
        self.assertNotEqual(a["decision"]["position"], b["decision"]["position"])
        self.assertEqual([a["slot_items"],b["slot_items"]], [[[5,2697]],[[5,2766]]])

    def test_distinct_groups_at_the_same_section_and_page_order(self):
        a,b = self.rows[414], self.rows[415]
        self.assertEqual(a["section"], b["section"])
        self.assertEqual([a["input_index"], b["input_index"]], [408,409])
        self.assertEqual([a["final_selection"], b["final_selection"]], [[4,1],[4,2]])
        self.assertEqual([a["before"][2:4],b["before"][2:4]], [[[4,32,33,34],1],[[],35]])
        for i in (289,414,415):
            self.assertEqual(self.rows[i]["replies"], [32,4,1])
            self.assertEqual(self.rows[i]["scan_indices"], [0,1,3,4])
        self.assertEqual(self.rows[273]["replies"], [4,32,1])
        self.assertEqual(self.rows[298]["replies"], [4,32,32,1])

    def test_declaration_return_and_slot_callback(self):
        self.assertEqual(self.rows[273]["declared_debit"], [2547])
        self.assertEqual(self.rows[273]["stop"], audit.decisions.PET)
        for i,r in self.rows.items():
            if i in (273,280,289,298):
                self.assertNotIn("EventDelItem", r["final_checks"])
                self.assertEqual(r["debit"], "not_entered")
            else:
                self.assertEqual(r["final_checks"]["EventDelItem"], [1])
            if i in (72,294,295,296,297):
                self.assertEqual(r["debit"], "returned_without_clear")
            if r["debit"] == "slot_cleared":
                self.assertEqual([r["ops"],r["cleared"],r["retired"]], [[["remove"]],[5],[1005]])
                self.assertEqual(r["slot_items"], [r["before"][0][0]])
            else:
                self.assertFalse(any(r[k] for k in ("ops","cleared","retired","slot_items")))

    def test_reject_same_payload_at_the_wrong_position_or_group(self):
        a = self.rows[35]
        scan, block = self.source["scans"][35], self.catalogue[a["catalogue_index"]]
        for i, j in [(3,4),(4,4),(3,29)]:
            with self.subTest(i=i,j=j), self.assertRaises(ValueError):
                audit._bind(a, scan, i, self.archive["trials"][i], self.records[j], block)
        b = self.rows[414]
        with self.assertRaises(ValueError):
            audit._bind(b, self.source["scans"][414], 59, self.archive["trials"][59], self.records[59],
                        self.catalogue[b["catalogue_index"]])

    def test_reject_wrong_offsets_changed_input_or_invented_refusal(self):
        for key,value in [("input_index",414),("index",415),("input_position",["inputs",414]),
                          ("before",self.rows[415]["before"]),("physical_selected",[4,True]),("keyword",0)]:
            rows = list(self.parent)
            rows[408] = dict(rows[408], **{key:value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                list(audit._openings(rows, self.source))
        for step, column, value in [(0,1,[0,4]),(1,0,8),(2,0,32),(2,5,[["remove"]]),
                                    (3,3,None),(4,0,True),(4,4,"return")]:
            scans = deepcopy(self.archive["trials"][58][0])
            scans[step][column] = value
            with self.subTest(step=step,column=column), self.assertRaises(ValueError):
                audit._path(scans, self.source["scans"][414], audit.decisions.RANDOM)

    def test_query_requires_scan_position_and_is_isolated(self):
        for i in (False, 3, 408, "414", 414.0, -1, 417):
            with self.assertRaises(ValueError):
                audit.report(index=i)
        audit.report(index=414)["slot_items"].clear()
        self.assertEqual(audit.report(index=414)["slot_items"], [[5,2603]])


if __name__ == "__main__":
    unittest.main()
