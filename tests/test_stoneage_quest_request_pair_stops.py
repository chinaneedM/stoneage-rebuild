import json
import unittest

from tools import stoneage_quest_request_pair_stops as audit


class PairStops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = audit._sources()
        cls.rows = {r["number"]: r for r in audit.report()["entries"]}

    def test_census_counts_pairs_separately_from_controls(self):
        summary = audit.summary()
        details = audit.report()
        self.assertEqual(details, json.loads(audit.serialize(details)))
        self.assertEqual(summary, {k: v for k, v in details.items() if k != "entries"})
        self.assertNotIn("entries", summary)
        self.assertEqual(summary["classes"], dict(offer_declined=[15, 16, 35, 44, 63, 64],
                                                  conflicting_flags=[38], service_stop=[45]))
        self.assertEqual(summary["counts"], dict(pairs=8, earlier_declines=12, verified_service_returns=0,
                                                new_same_sequence=0, independent_stops={
            "_NPC_EventAddPet": 3, "_NPC_EventDelPet": 19, "_NPC_EventWarpNpc": 6, "_NPC_RandItemGet": 2}))
        self.assertFalse(any(summary["limits"].values()))
        for n, r in self.rows.items():
            self.assertEqual(r["number"], n)
            self.assertNotIn("post", r)
            for endpoint in ("request", "accept"):
                self.assertEqual(r[endpoint]["group"], 1)
                self.assertEqual(len(r[endpoint]["section"]), 64)

    def test_equal_checks_do_not_identify_the_owner(self):
        a, b, c = [self.rows[n] for n in (15, 16, 35)]
        self.assertEqual([r["team"]["controls"] for r in (a, b, c)], [6, 6, 7])
        self.assertEqual(a["team"]["baseline_sha256"], c["team"]["baseline_sha256"])
        self.assertNotEqual(a["accept"]["script"], c["accept"]["script"])
        self.assertNotEqual(a["accept"]["section"], c["accept"]["section"])
        self.assertEqual([r["comparisons"][0]["differences"] for r in (a, b, c)], [[], [], ["slots"]])
        self.assertEqual(b["confirmation"]["before"], [[], [16], [15], 16, 20])
        self.assertEqual(c["comparisons"][0]["request_post"][0], [])
        self.assertEqual(c["confirmation"]["before"][0], [[5, 2607]])
        for r in (a, b, c):
            self.assertEqual(r["confirmation"]["stop"], audit.base.TEAM)
            self.assertEqual(r["team"]["stop"], audit.team.TRANSFER)
            self.assertEqual(len(r["comparisons"][0]["supplied_rosters"]), 2)

    def test_declines_and_confirmations_are_independent(self):
        quiz, p, m = [self.rows[n] for n in (44, 63, 64)]
        self.assertEqual([c["declined_post"][0][-1][0] for c in quiz["comparisons"]], [5, 19])
        self.assertEqual([c["declines"] for c in quiz["comparisons"]], [2, 2])
        self.assertEqual(quiz["confirmation"]["before"][0], [[5, 2753]])
        self.assertEqual(p["confirmation"]["headers"], [[0, 12, 235]] + [[0, 32, 430]] * 3 + [[0, 1, 430]])
        self.assertEqual(p["confirmation"]["replies"], [4, 32, 32, 32, 1])
        self.assertEqual(m["confirmation"]["replies"], [4, 1])
        self.assertEqual(m["comparisons"][0]["declined_post"][2], [63])
        self.assertEqual(m["empty_request_post"][:3], [[], [64], [63]])
        self.assertEqual(m["confirmation"]["before"][2], [])
        for r in (quiz, p, m):
            self.assertEqual(r["confirmation"]["stop"], audit.base.PET)
            self.assertEqual(r["confirmation"]["decline"], 8)
            self.assertNotIn("post", r["confirmation"])

    def test_conflict_and_warp_have_no_successor(self):
        mail = self.rows[38]
        self.assertEqual(mail["safe_prefix"][:3], [[[5, 2687]], [37], []])
        self.assertEqual(mail["rejected"][:3], [[[5, 2697]], [37], [37]])
        self.assertEqual(mail["confirmation"]["before"][:3], [[], [], [37]])
        self.assertEqual(mail["alternate"]["before"][:3], [[[5, 2697]], [38], [37]])
        controls = {r["case"]: r for r in self.rows[45]["trials"]}
        self.assertEqual(controls["duplicate"]["cleared"], [5, 6, 10, 7, 8, 9])
        self.assertEqual(controls["full_delivery"]["inserted"], [15])
        self.assertEqual(controls["without_flag"]["before"][1], [])
        for tag, trial in controls.items():
            self.assertEqual(trial["calls"][-2:], [["clear", 45], ["finish", 45]])
            self.assertEqual(trial["stop"], audit.items.SERVICE)
            self.assertNotIn("post", trial)
            self.assertEqual(bool(trial["inserted"]), tag not in ("delivery_factory", "delivery_insert"))

    def test_all_seven_service_inputs_reject_forged_effects_and_missing_checks(self):
        decisions = json.loads(self.source)["decisions"]
        self.assertEqual(set(decisions), {"15", "16", "35", "38", "44", "63", "64"})
        for key in decisions:
            for field in ("award", "service_return", "reads_sha256", "source", "cancel", "confirm"):
                source = json.loads(self.source)
                row = source["decisions"][key]
                if field == "cancel":
                    next(s for s in row["scans"] if s[0] == 8)[2] = {"EventDelItem": [1]}
                elif field == "confirm":
                    row["scans"][-2][1] = []
                else:
                    row[field] = {"award": 1, "service_return": True, "reads_sha256": "0"*64,
                                  "source": "unknown"}[field]
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    audit._review(source)

    def test_reject_changed_identity_inputs_forks_and_stops(self):
        edits = [
            (("decisions", "15", "script"), audit.region.PET),
            (("decisions", "16", "ordinal"), True),
            (("decisions", "63", "group"), True),
            (("decisions", "44", "section"), self.rows[63]["accept"]["section"]),
            (("teams", "35", 0), json.loads(self.source)["teams"]["15"][0]),
            (("teams", "16", 0, "final", 0, 2), 29),
            (("teams", "15", 1, "stop"), "return"),
            (("decisions", "35", "roster", 0, 0), 223),
            (("region", "offers35", "221", "both", "selected"), [2, 1]),
            (("quiz", "14", 2, "post", 0, -1, 0), 5),
            (("decisions", "44", "scans", 1, 0), 4),
            (("decisions", "63", "scans", 3, 3), [0, 1, 430]),
            (("poru", "63", "active", "replies"), [8]),
            (("decisions", "64", "before", 2), [63]),
            (("decisions", "64", "before", 0, 0, 1), 18557),
            (("poru", "64", "ready", "changes"), []),
            (("poru", "64", "request"), json.loads(self.source)["poru"]["64"]["preloaded"]),
            (("decisions", "38", "post"), [[], [], [37, 38], 50, 20]),
            (("alternate", "before", 1), [37]),
            (("region", "prefix", 1, "post", 1), [38]),
            (("warp", "matrix", "31", "post"), [[[5, 2765]], [], [45], 60, 20]),
            (("warp", "controls", "delivery_insert", "inserted"), [5]),
            (("warp", "controls", "duplicate", "cleared"), [5, 6, 7, 8, 9, 10])]
        for path, change in edits:
            source = parent = json.loads(self.source)
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = change
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit._review(source)


if __name__ == "__main__":
    unittest.main()
