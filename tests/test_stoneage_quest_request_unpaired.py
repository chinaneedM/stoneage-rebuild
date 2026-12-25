from copy import deepcopy
from hashlib import sha256
import unittest

from tools import stoneage_quest_request_unpaired as u


class UnpairedRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = u.load_report()
        cls.src = cls.doc["sources"]
        cls.obs = cls.doc["observations"]

    def test_distinct_requests_and_source_writers(self):
        events = self.src["events"]
        self.assertEqual(sorted(map(int, events)), [29, 30, 37, 54, 66, 67, 68, 69, 70, 72, 173])
        self.assertEqual({n: [w["event_no"] for w in r["setters"]] for n, r in events.items()},
                         {"29": [-1], "30": [-1], "37": [38], "54": [-1, -1],
                          "66": [55], "67": [56], "68": [57], "69": [-1], "70": [-1],
                          "72": [-1], "173": []})
        for key, event in events.items():
            request = self.obs["requests"][key]
            self.assertEqual(request["selected"][0], [event["request"]["ordinal"], 1])
            self.assertEqual(request["changes"][0][1][-1], ["take", int(key)])
            self.assertTrue(request["decline"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_overlap_never_becomes_an_input(self):
        self.assertEqual(self.doc["summary"]["overlap"], ["29/1", "30/6", "37/0", "54/3", "69/1"])
        for key in self.doc["summary"]["overlap"]:
            target = int(key.split("/")[0])
            post = self.obs["writers"][key]["post"]
            self.assertEqual(set(post[1]) & set(post[2]), {target})
        for src in list(self.doc["independent_inputs"].values()) + [r["start"] for r in self.src["events"].values()]:
            self.assertFalse(set(src[1]) & set(src[2]))
        self.assertEqual([self.obs["requests"]["37"], self.obs["writers"]["37/0"]],
                         u.previous.load_report()["observations"]["prefix"])

    def test_carried_letter_and_two_54_branches(self):
        self.assertEqual(self.obs["requests"]["54"]["post"][0], [])
        self.assertEqual(self.obs["carried_54"]["post"][0], [[5, 2549]])
        self.assertEqual(self.obs["writers"]["30/6"]["post"][0], [[5, 2549], [6, 2547]])
        self.assertEqual(self.doc["writer_prefixes"]["30/6"], [30, 54])
        self.assertEqual(self.obs["writers"]["54/2"]["post"][0], [[5, 2547]])
        self.assertEqual(self.obs["writers"]["54/3"]["cleared"], [5])
        self.assertEqual(self.doc["independent_inputs"]["54/3"][0], [[5, 2532]])

    def test_six_offers_stop_after_decline(self):
        self.assertEqual(len(self.doc["summary"]["declined_pet_offers"]), 6)
        for key in self.doc["summary"]["declined_pet_offers"]:
            row = self.obs["writers"][key]
            prior = (self.doc["independent_inputs"][key] if key in self.doc["independent_inputs"]
                     else self.obs["requests"][key.split("/")[0]]["post"])
            self.assertEqual(row["headers"][-1], [0, 12, 235])
            self.assertTrue(row["decline"])
            self.assertEqual(prior, row["post"])

    def test_no_173_setter_or_service(self):
        entry = self.src["events"]["173"]
        self.assertTrue(entry["missing_setter"])
        self.assertEqual(entry["private_condition_counts"], [0]*5)
        self.assertEqual([r[2] for r in self.src["owners"][entry["request"]["script"]]], [41, 42])
        self.assertEqual(len(self.src["services"]), 10)
        self.assertFalse(any(173 in r["active"] + r["completed"] for r in self.src["services"]))

    def test_wrong_flag_or_same_number_accept(self):
        cat = u.frozen_catalogue()
        blocks = cat["source_event_blocks"]
        for name, i, change in (("poru/mary04", 4, dict(event_number=66)),
                                (u.K+"1", 3, dict(end_set_flags=[173])),
                                (u.G+"2", 2, dict(condition_expression_decoded_cp950_UTF8_sha256="0"*64))):
            modified = [dict(r, **change) if r["script_path"] == name and r["script_block_ordinal"] == i else r
                        for r in blocks]
            with self.assertRaises(ValueError):
                u._catalogue(dict(cat, source_event_blocks=modified))

    def test_literal_boundaries_and_malformed_term(self):
        self.assertEqual(self.src["excluded_malformed_term"], [u.G+"1", 2])
        self.assertEqual(self.src["events"]["29"]["private_condition_counts"], [4, 0, 11, 0, 14])
        refs = {("test", 0): b"NOWEV=1730&ENDEV=1173", (u.G+"1", 2): b"ENDEV=4ENDEV=29"}
        def match():
            rows = {k: dict(condition_expression_decoded_cp950_UTF8_sha256=sha256(v).hexdigest())
                    for k, v in refs.items()}
            u._check_flags(rows, refs)
        from unittest.mock import patch
        with patch.object(u, "COUNTS", {n: [0]*5 for n in u.REQUESTS}):
            match()
            for changed in (b"NOWEV=173", b"ENDEV=29", b"ENDEV=2ENDEV=173"):
                refs["test", 0] = changed
                with self.assertRaises(ValueError):
                    match()

    def test_corrupt_observations_are_rejected(self):
        for target, change in (("29/1", dict(post=[[[5, 2548], [6, 2551]], [54], [4, 29, 30], 1, 20])),
                               ("37/0", dict(decline=1)), ("67/4", dict(requested=[1])),
                               ("72/1", dict(headers=[[0, 12, 235]]))):
            obs = deepcopy(self.obs)
            obs["writers"][target].update(change)
            with self.assertRaises(ValueError):
                u._package(obs, self.src)
        doc = deepcopy(self.doc)
        doc["limits"]["completed"] = True
        with self.assertRaises(ValueError):
            u.verify(doc)


if __name__ == "__main__":
    unittest.main()
