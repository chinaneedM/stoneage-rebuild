"""Check the exact bag and initial branch within every batch digest."""
from collections import Counter
from copy import deepcopy
from dataclasses import asdict, replace
import unittest

from tools import stoneage_quest_request_minus_site_checks as audit


class SiteChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {op["index"]:op for op in cls.doc["entries"]}
        cls.matrix = audit.sites._load(audit.SITE_RECEIPT, audit.SITE_BLOB)["matrix"]
        cls.old = audit.sites._load(audit.sites.BOUNDARIES)
        cls.windows = audit.sites._load(audit.sites.WINDOWS)
        cls.parent = audit.positions.report()

    def test_exact_batch_addresses_and_bag_offsets(self):
        obs = audit.outcomes.load_outcomes()
        seen = set()
        for index, op in self.rows.items():
            original = self.parent["entries"][op["input_index"]]
            self.assertEqual(original["index"], index)
            self.assertTrue(all(audit._same(op[k],v) for k,v in original.items()))
            ref = op["site"]
            row = self.matrix["rows"][ref["position"][-1]]
            self.assertEqual(ref["trace"], audit.digest(row))
            self.assertEqual(row["section_sha256"], op["section"])
            baseline, = [w for w in op["witnesses"] if not w["differences"]]
            self.assertEqual(op["baseline"], {k:baseline[k] for k in ("position","bag_index","effect_index")})
            self.assertEqual(baseline["input"], {"slots":op["before"][0]})
            for w in op["witnesses"]:
                i = w["position"][1]
                batch = self.windows["observations"][i]
                self.assertEqual(w["position"], ["observations",i])
                self.assertEqual(w["trace"], audit.digest(batch))
                self.assertEqual(w["original_effects_sha256"], batch["original_effects_sha256"])
                ids = tuple(item for _,item in w["input"]["slots"])
                path = audit.outcomes.PATHS[batch["group"]][batch["script_index"]]
                self.assertEqual(op["script"], path)
                outcome = obs.pop((path, ids))
                self.assertEqual(w["selection"], [outcome.ordinal, outcome.branch])
                self.assertEqual(op["selected"], w["selection"])
                self.assertEqual(w["projection_trace"], audit.digest([w["bag_index"],asdict(outcome)]))
                for k in ("cleared","inserted","requested"):
                    self.assertEqual(w[k], list(getattr(outcome,k)))
                self.assertEqual(w["differences"], [] if w["input"]["slots"] == op["before"][0] else ["slots"])
                seen.add((i, w["bag_index"], w["effect_index"]))
        self.assertFalse(obs)
        outcomes = audit.outcomes.load_outcomes()
        expected = set()
        for i,b in enumerate(self.windows["observations"]):
            q, n = b["group"], b["script_index"]
            path = audit.outcomes.PATHS[q][n]
            offsets = [j for j,ids in enumerate(audit.outcomes._bags(q,n)) if (path,ids) in outcomes]
            expected.update((i,j,k) for k,j in enumerate(offsets))
        self.assertEqual(seen, expected)
        self.assertEqual(len(seen), 429)

    def test_counts_and_limits(self):
        s = self.doc["summary"]
        self.assertEqual([s[k] for k in ("scripts","sections","groups","observations","selector_only")],
                         [7,22,31,429,43])
        self.assertEqual(s["results"], dict(complete=246, partial=6, failed=34, no_call=143))
        self.assertEqual(s["same_slots"], dict(observations=31, cleared_slots=80, requested=42, inserted_slots=39,
            kinds=dict(accepted=27, ack_only=3, no_accept=1), results=dict(complete=24, partial=3, no_call=4)))
        self.assertEqual(s["different_slots"]["observations"], 398)
        for op in self.rows.values():
            self.assertEqual(op["unknown"], ["now","end","level","field17","keyword","gold"])
            self.assertTrue(op["boundary_level_matches"])
            self.assertEqual(op["boundary_level"], self.old["protocol"]["level"])
            self.assertTrue(all("post" not in w and "keyword" not in w["input"] for w in op["witnesses"]))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "ba1f9f7a3093fd103baeeb5924c2527d0267b4fb94667e140699a3a7d1bf4d93")

    def test_same_section_different_groups_and_redirects(self):
        for base in (352,362,372):
            first, second = self.rows[base], self.rows[base+1]
            self.assertEqual(first["site"], second["site"])
            self.assertEqual([w["bag_index"] for w in first["witnesses"]], [9,10])
            self.assertEqual([w["bag_index"] for w in second["witnesses"]], [8])
            self.assertEqual([self.rows[base+j]["group"] for j in (3,4,5)], [1,2,3])
            self.assertEqual([self.rows[base+j]["baseline"]["bag_index"] for j in (3,4,5)], [7,6,5])
            for j in (-2,-1,2):
                self.assertNotIn(base+j, self.rows)
        self.assertEqual(self.rows[344]["baseline"], dict(position=["observations",6],bag_index=10,effect_index=0))

    def test_partial_and_failed_do_not_borrow_another_grant(self):
        for i in (348,358,368):
            same, other = self.rows[i]["witnesses"]
            self.assertEqual([same["result"],other["result"]], ["partial","failed"])
            self.assertEqual([same["inserted"],other["inserted"]], [[19],[]])
            self.assertEqual([same["grant"],same["outer"],other["grant"],other["outer"]], [0,1,0,1])
            self.assertEqual([len(same["requested"]),len(other["requested"])], [2,1])
            self.assertEqual(Counter(w["result"] for w in self.rows[i+1]["witnesses"]), {"complete":2,"partial":1})
        for i, kind in [(208,"no_accept"),(210,"ack_only"),(211,"ack_only"),(212,"ack_only")]:
            for w in self.rows[i]["witnesses"]:
                self.assertEqual([w["kind"],w["result"],w["grant"],w["outer"]], [kind,"no_call",None,None])

    def test_reject_changed_address_section_and_unbound_group(self):
        for key, value in [("group",2),("keyword",True),("before",[[],[],[],1,20]),("index",210)]:
            parent = deepcopy(self.parent)
            parent["entries"][self.rows[208]["input_index"]][key] = value
            parent["sha256"] = audit.digest([parent["entries"],parent["controls"]])
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._join(parent)
        matrix = deepcopy(self.matrix)
        matrix["rows"][21]["section_sha256"] = matrix["rows"][20]["section_sha256"]
        with self.assertRaises(ValueError):
            audit._sections(self.parent, matrix, self.old, self.windows)

    def test_reject_invalid_callbacks_and_unsupported_effects(self):
        src = self.rows[348]
        slots = src["before"][0]
        observed = audit.outcomes.load_outcomes()[src["script"],tuple(n for _,n in slots)]
        for changes in (dict(outer=True),dict(grant=False),dict(cleared=(20,)),dict(inserted=(5,)),
                        dict(inserted=(19,19)),dict(kind="ack_only"),dict(kind="no_accept")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit._effects(slots, replace(observed, **changes))


if __name__ == "__main__":
    unittest.main()
