"""Keep prior links, independent service inputs and unobserved groups separate."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_warp_checks as audit


class MinusWarpChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.catalogue = audit.frozen_catalogue()["source_event_blocks"]
        cls.ruri = audit.ruri.load_report()
        cls.poru = audit.poru.load_report()

    def test_all_declared_groups_and_no_inferred_return(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "839d7fe8cacd9d644a3e90ecfddfcb7a0033c885fab9fc84fa72ee0d1c4375d6")
        self.assertEqual(self.doc["summary"], dict(
            groups=69, sections=45, scripts=10, prior_groups=5, prior_links=27,
            additional_groups=[266, 316, 317], additional_records=7,
            additional_differences=dict(end=7, now=2, slots=5),
            additional_statuses=dict(open_notice=1, service_stop=6),
            opening_only=61, statuses=dict(open_notice=2, service_stop=32), closed=0))
        self.assertFalse(any(self.doc["limits"].values()))
        parent = {r["index"]: r for r in audit.positions.report()["entries"]}
        addresses = set()
        for i, op in self.rows.items():
            self.assertEqual({k: op[k] for k in parent[i]}, parent[i])
            self.assertFalse(op["prior"] and op["witnesses"])
            for w in op["prior"]+op["witnesses"]:
                address = w["source"], tuple(w["position"])
                self.assertNotIn(address, addresses)
                addresses.add(address)
                self.assertFalse(w["closed"])
                self.assertFalse({"post", "post_slots", "destination", "service_result"} & w.keys())
        self.assertEqual(len(addresses), 34)

    def test_existing_links_stay_at_their_positions(self):
        self.assertEqual([(i, len(r["prior"])) for i, r in self.rows.items() if r["prior"]],
                         [(73, 7), (94, 5), (104, 5), (115, 5), (126, 5)])
        for source in (audit.adjacent, audit.stops):
            for entry in source.report()["entries"]:
                if entry["index"] not in self.rows:
                    continue
                pointers = self.rows[entry["index"]]["prior"]
                for link, raw in zip(pointers, entry["witnesses"], strict=True):
                    for k in ("source", "blob", "position", "trace", "before", "differences", "same_input"):
                        self.assertEqual(link[k], raw[k])
        self.assertEqual(sum(1 for op in self.rows.values() if op["script"] == "poru/samugiru"
                             and not op["prior"] and not op["witnesses"]), 5)

    def test_additional_source_addresses(self):
        for index, source, receipt in ((266, audit.ruri, self.ruri), (316, audit.poru, self.poru),
                                       (317, audit.poru, self.poru)):
            op = self.rows[index]
            owner = op["owner"]
            event = audit._report(owner["report"])
            for key in owner["position"]:
                event = event[key]
            self.assertEqual(event["section_sha256"], op["section"])
            self.assertEqual(audit.digest(event), owner["trace"])
            for w in op["witnesses"]:
                self.assertEqual([w["source"], w["blob"]], [source.NAME, source.BLOB])
                raw = receipt
                for key in w["position"]:
                    raw = raw[key]
                self.assertEqual(w["trace"], audit.digest(raw))
                self.assertEqual({k: w[k] for k in raw}, raw)
                self.assertEqual(w["selected"], [op["selected"]]*2)
                self.assertEqual(w["differences"], ["slots", "end"] if index == 266 else ["now", "end"])
                self.assertFalse(w["same_input"])

    def test_ruri_faults_and_unanswered_notice(self):
        rows = {r["tag"]: r for r in self.rows[266]["witnesses"]}
        self.assertEqual(rows["boundary"]["before"], self.ruri["observations"]["route"][0]["post"])
        self.assertEqual(rows["boundary"]["inserted"], [6])
        self.assertEqual(rows["last"]["inserted"], [19])
        self.assertEqual(rows["factory"]["calls"], [["create"]])
        self.assertEqual(rows["insert"]["calls"], [["create"], ["insert"]])
        self.assertEqual(rows["insert"]["inserted"], [])
        self.assertEqual(rows["full"]["stop"], "return")
        self.assertEqual(rows["full"]["next_header"], [0, 1, 231])
        self.assertEqual(rows["full"]["requested"], [])

    def test_independent_poru_input_not_a_service_successor(self):
        first, = self.rows[317]["witnesses"]
        second, = self.rows[316]["witnesses"]
        self.assertEqual(first["predecessor"]["position"], ["observations", "65", "active"])
        self.assertEqual(first["before"], [[], [64, 65], [63], 1, 20])
        self.assertEqual(first["inserted"], [5])
        self.assertIsNone(second["predecessor"])
        self.assertEqual(second["input_position"], ["service_inputs", "second"])
        self.assertEqual(second["before"], [[[5, 18551]], [64, 65], [63], 1, 20])
        self.assertEqual(second["inserted"], [6])
        with self.assertRaises(ValueError):
            audit._poru(self.rows[317], self.poru, "second")
        changed = deepcopy(self.poru)
        changed["observations"]["65"]["active"]["changes"].clear()
        with self.assertRaises(ValueError):
            audit._poru(self.rows[317], changed, "first")

    def test_reject_relocated_prior_pointer_and_fabricated_post(self):
        parent = audit.positions.report()
        earlier = audit.stops.report()
        earlier["entries"][0]["witnesses"][0]["position"] = ["trials", 5]
        earlier["sha256"] = audit.digest(earlier["entries"])
        with self.assertRaises(ValueError):
            audit._link(audit._targets(parent, self.catalogue), audit.stops, earlier)
        data = deepcopy(self.ruri)
        data["observations"]["boundary"]["post"] = data["observations"]["route"][0]["post"]
        with self.assertRaises(ValueError):
            list(audit._ruri(self.rows[266], data))
        owner = self.rows[316]
        report = audit._report("23")
        events = report["source_scripts"][owner["owner"]["position"][1]]["events"]
        events[2], events[3] = events[3], events[2]
        with self.assertRaises(ValueError):
            audit._owner(owner, self.catalogue[owner["catalogue_index"]], "23", report)
