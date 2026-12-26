import json
import unittest

from tools import stoneage_quest_request_unpaired_status as audit


class UnpairedStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = audit._sources()
        cls.doc = audit.report()
        cls.by = {r["number"]: r for r in cls.doc["entries"]}

    def test_counts_differentiate_observed_writes_and_usable_completions(self):
        self.assertEqual(list(self.by), [29, 30, 37, 54, 66, 67, 68, 69, 70, 72, 173])
        self.assertEqual(self.doc["counts"], dict(writers=11, same_request_prefixes=6, end_added=5,
                                                 clean_returns=0, continuous_completions=0,
                                                 independent_pet_stops=6))
        self.assertEqual(self.doc["denominator"], len(self.by))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(audit.summary(), {k: v for k, v in self.doc.items() if k != "entries"})
        for n, r in self.by.items():
            self.assertIn(n, self.doc["classes"][r["status"]])
            self.assertEqual(r["request"], list(audit.event.REQUESTS[n][:2]))
            self.assertIn(n, r["request_post"][1])
            self.assertNotIn(n, r["request_post"][2])
            for w in r["writers"]:
                self.assertNotEqual(w["event_number"], n)
                self.assertEqual(w["end_added"], n in w["post"][2])
                self.assertEqual(w["overlap"], [n] if w["end_added"] else [])
                self.assertFalse(w["clean_return"])

    def test_extra_request_54_is_not_the_empty_bag_sample(self):
        a, b, c = [self.by[n] for n in (29, 30, 54)]
        self.assertEqual(a["writers"][0]["missing_after_request"], [])
        self.assertEqual(a["writers"][0]["post"][0], [[5, 2548], [6, 2551]])
        self.assertEqual(b["writers"][0]["missing_after_request"], [["NOWEV", "=", 54]])
        self.assertEqual(b["writers"][0]["prefix"], [30, 54])
        self.assertEqual(b["retained"], [[[5, 2549]], [30, 54], [4], 1, 20])
        self.assertEqual(c["request_post"], [[], [30, 54], [4], 1, 20])
        for w, item, result in zip(c["writers"], (2547, 2532), ("unchanged", "overlap"), strict=True):
            self.assertEqual(w["before"], [[[5, item]], [54], [4, 29, 30], 1, 20])
            self.assertFalse(w["follows_request"])
            self.assertEqual(w["outcome"], result)
            self.assertEqual(w["missing_after_request"],
                             [["ENDEV", "=", 29], ["ENDEV", "=", 30], ["ITEM", "=", item]])

    def test_mail_reuse_and_missing_173(self):
        mail, final = self.by[37], self.by[173]
        self.assertEqual(mail["profile"], "other_lab.shared")
        self.assertEqual(mail["status"], "reused_conflict")
        self.assertEqual(mail["retained"][0], [[5, 2687]])
        w, = mail["writers"]
        self.assertEqual((w["event_number"], w["type"]), (38, "REQUEST"))
        self.assertEqual(w["post"][:3], [[[5, 2697]], [37], [37]])
        self.assertEqual(final["status"], "missing_writer")
        self.assertEqual(final["retained"][1], [172, 173])
        self.assertEqual(final["writers"], [])

    def test_writer_69_is_in_request_70_history(self):
        a, b, c = [self.by[n] for n in (69, 70, 72)]
        w, = a["writers"]
        self.assertEqual(a["missing_for_request_70"], [["ITEM", "=", 19623]])
        self.assertEqual(w["missing_after_request"], [["NOWEV", "=", 70]])
        self.assertEqual(w["prefix"], [70])
        self.assertFalse(w["follows_request"])
        self.assertEqual(w["before"], b["request_post"])
        self.assertEqual(b["start"][0], [[5, 19623]])
        self.assertEqual(b["writers"][0]["missing_after_request"], [["ENDEV", "=", 69]])
        self.assertEqual(c["writers"][0]["missing_after_request"], [["ENDEV", "=", 71]])

    def test_decline_and_confirmation_are_not_one_trace(self):
        for n, replies in ((54, [4, 32, 1]), (66, [4, 1]), (67, [4, 1]), (68, [4, 1]),
                           (70, [4, 32, 32, 1]), (72, [32, 4, 1])):
            w = self.by[n]["writers"][0]
            self.assertEqual(w["follows_request"], n in (66, 67, 68))
            self.assertEqual(w["before"], w["post"])
            trial = w["independent_confirmation"]
            self.assertFalse(trial["same_trace"])
            self.assertEqual(trial["stop"], "_NPC_EventAddPet")
            self.assertEqual(trial["replies"], replies)
            self.assertNotIn("post", trial)

    def test_reject_repaired_conflicts_and_cross_profile_substitution(self):
        sample = json.loads(self.source)
        obs = sample["receipt"]["observations"]
        for path, replacement in (
            (("receipt", "writer_prefixes", "30/6"), [30]),
            (("receipt", "writer_prefixes", "69/1"), [69, 70]),
            (("receipt", "independent_inputs", "54/2", 0), [[5, 2532]]),
            (("receipt", "independent_inputs", "70/12", 2), [4]),
            (("receipt", "observations", "carried_54"), obs["requests"]["54"]),
            (("receipt", "observations", "writers", "29/1", "post", 1), [54]),
            (("receipt", "observations", "writers", "69/1", "post", 2), [4]),
            (("receipt", "observations", "writers", "66/4", "decline"), 1),
            (("receipt", "observations", "writers", "72/1", "headers"), [[0, 12, 235]]),
            (("previous", 1, "post", 1), [38]),
            (("shared", "post"), obs["writers"]["37/0"]["post"]),
            (("profiles", "30", "post"), obs["writers"]["30/6"]["post"]),
            (("profiles", "independent-54-3", "outcomes"), ["returned"]),
            (("profiles", "70", "outcomes"), ["returned", "unchanged"]),
            (("trials", 0, "before", 4), 19),
            (("trials", 1, "group"), True),
            (("trials", 2, "post"), []),
            (("trials", 3, "section"), sample["trials"][4]["section"]),
            (("trials", 4, "scans", -1, 2, "EventFile"), [2]),
            (("trials", 5, "stop"), "return"),
        ):
            data = parent = json.loads(self.source)
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit._join(data)

    def test_no_invented_assignment_or_same_number_accept(self):
        for field, replacement in (("other_flag_writers", [self.by[37]["writers"][0]]),
                                   ("accept_keys", [["seimu/event/event01_2", 1]]),
                                   ("request_keys", [["seimu/event/event01_2", False]])):
            data = json.loads(self.source)
            group, = [r for r in data["groups"] if r["event_number"] == 173]
            group[field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._join(data)


if __name__ == "__main__":
    unittest.main()
