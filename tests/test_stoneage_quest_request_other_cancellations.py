"""A matched refusal is not a service result. Reuse an address without counting it twice."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_other_cancellations as audit


class OtherCancellations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.evidence = cls.doc["evidence"]
        cls.offers = audit.offers.collect()

    def links(self, index):
        return [(ref, self.evidence[ref["evidence_index"]]) for ref in self.rows[index]["comparisons"]]

    def test_group_and_address_denominators(self):
        self.assertEqual(self.doc["sha256"], audit.digest([self.doc["entries"], self.evidence]))
        self.assertEqual(self.doc["sha256"], "cc70c3da92cd8868a4802072852d12a8e7e8a6bbc30444022e1d44f03cecef9b")
        self.assertEqual(self.doc["summary"], dict(
            cancellations=14, groups=10, numbers=7, cross_number=3, evidence_addresses=78, evidence_traces=68,
            comparison_links=131, revisits=38, full=dict(returned=2, stopped=6, decline_only=2),
            all_cases=dict(returned=3, stopped=6, decline_only=5),
            kinds=dict(earlier_decline=3, earlier_stop=1, returned=54, redirected=8, service_stop=6, transfer_stop=6)))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_only_original_cancellations(self):
        self.assertEqual(list(self.rows), [0, 7, 8, 11, 13, 15, 17, 26, 27, 36, 37, 46, 47, 51])
        for i, op in self.rows.items():
            case = self.offers["cases"][i]
            old = self.offers["observations"][i]
            self.assertTrue(old["declined"])
            self.assertEqual([op["script"], op["ordinal"], op["group"], op["case"]], case)
            self.assertEqual(op["position"], ["observations", i])
            self.assertEqual(op["trace"], audit.digest(old))
            self.assertEqual(op["case_trace"], audit.digest(case))
            self.assertEqual(op["selected"], old["selected"])
            self.assertFalse({"post", "finish", "replies", "requested"} & op.keys())

    def test_evidence_addresses_and_references(self):
        sources = [audit.batch.quartet, audit.batch.routes, audit.batch.other, audit.teams, audit.decisions,
                   audit.offers.divergent, audit.offers.unpaired]
        blobs = {m.NAME: m.BLOB for m in sources}
        docs = {m.NAME: audit._load(m.NAME, m.BLOB) for m in sources}
        locations = set()
        for w in self.evidence:
            key = (w["source"], tuple(w["position"]))
            self.assertNotIn(key, locations)
            locations.add(key)
            self.assertEqual(w["blob"], blobs[w["source"]])
            raw = docs[w["source"]]
            for k in w["position"]:
                raw = raw[k]
            self.assertEqual(w["trace"], audit.digest(raw))
        self.assertEqual(len(locations), 78)
        prior = audit._load(audit.revisits.NAME, audit.revisits.BLOB)
        repeats = [w for w in self.evidence if w.get("revisit")]
        self.assertEqual(len({w["revisit"]["position"][-1] for w in repeats}), 38)
        for w in repeats:
            row = prior["checks"][w["revisit"]["position"][-1]]
            self.assertEqual(w["revisit"]["trace"], audit.digest(row))
            self.assertEqual(row[2], [w["requested"], w["inserted"], w["post"]])
            self.assertEqual(row[3], [[], [], w["post"]])

    def test_two_material_inputs_share_one_indexed_set(self):
        full = self.links(0)
        union = self.links(7)
        self.assertEqual([r["evidence_index"] for r, _ in full], [r["evidence_index"] for r, _ in union])
        self.assertEqual(len(full), 46)
        match, = [w for r, w in full if not r["differences"]]
        self.assertEqual(match["position"], ["observations", "required"])
        self.assertEqual(match["inserted"], [9, 10, 11])
        self.assertEqual(match["finish"], [53])
        exact = [(r, w) for r, w in union if not r["differences"]]
        self.assertEqual(len(exact), 23)
        self.assertEqual(sum(r["changed"] for r, _ in exact), 16)
        self.assertEqual(sum(bool(r["fault"]) for r, _ in exact), 6)
        self.assertEqual(sum(w["kind"] == "redirected" for _, w in exact), 8)
        self.assertFalse(any(w["cleared"] for _, w in union))

    def test_equal_quartet_responses_keep_their_positions(self):
        rows = self.links(51)
        self.assertEqual(len(rows), 16)
        unchanged = [w for r, w in rows if not r["differences"] and not r["fault"]]
        self.assertEqual(len(unchanged), 6)
        self.assertEqual(len({w["trace"] for w in unchanged}), 1)
        self.assertEqual(len({tuple(w["position"]) for w in unchanged}), 6)
        self.assertEqual(sum(bool(r["fault"]) for r, _ in rows), 4)
        self.assertEqual(sum(bool(r["differences"]) for r, _ in rows), 6)
        self.assertTrue(all(w["finish"] == [] for _, w in rows))
        self.assertTrue(all(w["requested"] == [2419, 2420] for w in unchanged))

    def test_different_writers_and_random_boundary(self):
        for first, team, number, flag in ((11, 17, 55, 66), (15, 27, 56, 67), (13, 37, 57, 68)):
            self.assertEqual([self.rows[k]["number"] for k in (first, team)], [number, number])
            self.assertEqual(self.rows[first]["end_flags"], [flag])
            self.assertEqual(self.rows[team]["end_flags"], [number])
            self.assertEqual({w["kind"] for _, w in self.links(first)}, {"earlier_decline", "service_stop"})
            self.assertTrue(all(w["script"] == self.rows[first]["script"] for _, w in self.links(first)))
        prior, = [w for _, w in self.links(8) if w["kind"] == "earlier_stop"]
        self.assertEqual(prior["position"], ["observations", "initial", 6])
        self.assertEqual(prior["previous_position"], ["observations", "initial", 5])
        self.assertNotEqual(prior["previous_script"], prior["script"])
        self.assertNotIn("selected", prior)
        self.assertTrue(all("post" not in w for w in self.evidence if w["kind"].endswith("stop")))

    def test_fifth_roster_does_not_match_transfer_control(self):
        self.assertEqual([i for i, op in self.rows.items() if op["status"] == "decline_only"], [17, 26, 27, 36, 46])
        self.assertEqual(self.rows[37]["status"], "stopped")
        same = [(r, w) for r, w in self.links(37) if w["kind"] == "transfer_stop"]
        self.assertEqual(sum(not r["changed"] for r, _ in same), 1)
        self.assertTrue(all(r["differences"] == ["roster"] for r, _ in self.links(46)))
        fifth, = [w for _, w in same if w["trial"] == "fifth"]
        self.assertEqual(fifth["final_roster"][0], [525, 0, 15])
        self.assertEqual(self.rows[46]["roster"][0], [722, 0, 33])
        self.assertEqual(fifth["final_roster"][-1], self.rows[46]["roster"][-1])

    def test_reject_duplicated_or_foreign_evidence(self):
        with self.assertRaises(ValueError):
            audit._join(deepcopy(self.doc["entries"]), self.evidence+self.evidence[:1])
        other = deepcopy(self.links(11)[0][1])
        other["section"] = self.rows[17]["section"]
        with self.assertRaises(ValueError):
            audit._links(self.rows[11], [other])
        wrong = deepcopy(self.links(0)[0][1])
        with self.assertRaises(ValueError):
            audit._revisit({"53-test": (0, ["53-test", "", [], []])}, "test", wrong)
