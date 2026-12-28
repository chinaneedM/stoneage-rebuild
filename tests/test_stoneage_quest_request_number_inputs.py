"""Ensure each number can be queried without changing an interval or a denominator."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_number_inputs as audit


class NumberInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_independent_denominators(self):
        self.assertEqual(self.doc["summary"], dict(
            comparisons=dict(intervals=48, same_input=10, same_address=9, other_sources=23),
            request_sections=81, unnumbered_sections=23, numbers=52,
            number_scope=dict(array=38, roster=3, no_same_number_accept=11),
            accept_sections=134, condition_groups=dict(array=132, roster=3, masked=23),
            opening_inputs=178, team_inputs=21, witness_addresses=109, numbers_with_returns=16,
            numbers_with_end_flag=13, numbers_with_pending=20, pending_and_returned=[2, 7, 21, 28]))
        self.assertEqual(sum(len(e["requests"]) for e in self.rows), 58)
        self.assertEqual(sorted(v["index"] for e in self.rows for v in e["openings"]), list(range(178)))
        self.assertEqual(sorted(v["position"] for e in self.rows for v in e["team_inputs"]), list(range(21)))
        self.assertEqual(sum(len(e["end_flag_indices"]) for e in self.rows), 16)
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_different_address_and_writer_are_still_explainable(self):
        same_actor, = audit.report(40)["intervals"]
        self.assertFalse(same_actor["same_address"])
        self.assertEqual(same_actor["differing_fields"], [])
        self.assertEqual(len([r for r in audit.report(2)["intervals"]
                              if r["differing_fields"] == ["field30"]]), 3)
        links = {s["kind"]: s for s in audit.report(72)["other_sources"]}
        self.assertEqual(links["unpaired"]["comparisons"][0]["end_flags"], [71])
        self.assertEqual(links["writer"]["comparisons"][0]["end_flags"], [72])
        self.assertFalse(audit.report(72)["openings"])

    def test_every_interval_class_is_preserved(self):
        prior = audit.status.report()
        for r, e in zip(prior["entries"], self.rows, strict=True):
            self.assertEqual((e["number"], e["request_class"], e["request_status"], e["review_sha256"]),
                             (r["number"], r["group"], r["status"], audit.digest(r["review"])))
            self.assertEqual({tuple(g["key"][:2]) for g in e["groups"]},
                             set(map(tuple, r["same_number_accepts"])))
            self.assertEqual(len(e["openings"]), e["returned"] + sum(e["outcomes"].get(k, 0)
                             for k in ("declined", "service_stop", "opening_only")))
        self.assertEqual(self.doc["shared_conflict"], [37, 38])
        self.assertEqual(audit.report(37)["scope"], "no_same_number_accept")
        self.assertEqual(audit.report(38)["request_status"], "flag_conflict")
        self.assertEqual(audit.report(38)["outcomes"], {"service_stop": 1})

    def test_multiple_inputs_do_not_fill_a_masked_group(self):
        e = audit.report(28)
        self.assertEqual(e["outcomes"], dict(inserted=70, opening_only=45, declined=1))
        self.assertEqual(e["end_flag_indices"], [177])
        self.assertEqual(e["request_status"], "retained_inputs")
        masked = [g for g in e["groups"] if g["coverage"] == "masked"]
        self.assertEqual(len(masked), 23)
        self.assertTrue(all(g["key"][1:] == [2, 2] and g["positions"] == [] for g in masked))
        self.assertEqual(sum(len(r["witnesses"]) for r in e["openings"]), 74)
        self.assertEqual(audit.report(21)["request_status"], "random_stop")
        self.assertEqual(audit.report(21)["outcomes"], dict(unchanged=2, opening_only=4))

    def test_ending_flag_and_item_insertion_are_separate(self):
        e = audit.report(4)
        self.assertEqual(e["end_flag_indices"], [17, 42])
        by_index = {o["index"]: o["witnesses"][0] for o in e["openings"]}
        self.assertEqual(by_index[17]["added"], [])
        self.assertEqual(by_index[17]["end_added"], [4])
        self.assertTrue(by_index[18]["added"])
        self.assertFalse(by_index[18]["end_added"])
        self.assertEqual(audit.report(6)["outcomes"], dict(inserted=2, service_stop=2))

    def test_roster_and_unpaired_stay_outside_array(self):
        for n in (15, 16, 35):
            e = audit.report(n)
            self.assertEqual((len(e["team_inputs"]), e["openings"], e["returned"]), (7, [], 0))
            self.assertEqual(len(e["groups"]), 1)
            self.assertEqual(e["groups"][0]["coverage"], "roster")
        self.assertEqual(audit.report(173)["groups"], [])
        for n in (-1, 12, 0, True, 1.0, "1"):
            with self.subTest(number=n), self.assertRaises(ValueError):
                audit.report(n)

    def test_source_positions_are_not_interchangeable(self):
        rows = audit.outcomes.report()["entries"]
        ret, stops = audit.effects.report()["entries"], audit.services.report()["entries"]
        for patch in ({"index": True}, {"header": []}, {"section": rows[0]["section"]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._addresses(rows, [dict(ret[0], **patch), *ret[1:]], stops)
        with self.assertRaises(ValueError):
            audit._addresses(rows, ret + ret[:1], stops)
        for patch in ({"post": []}, {"service_return_observed": True}, {"post_observed": 0}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._addresses(rows, ret, [dict(stops[0], **patch), *stops[1:]])
        with self.assertRaises(ValueError):
            audit._addresses(rows, ret[1:], [*stops, ret[0]])
        i = next(i for i, r in enumerate(ret) if r["index"] == 13)
        for patch in ({"added": [[19, 2479]]}, {"end_added": []}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._addresses(rows, ret[:i]+[dict(ret[i], **patch)]+ret[i+1:], stops)

    def test_group_identity_and_read_isolation(self):
        row = audit.outcomes.report()["entries"][0]
        key = row["script"], row["ordinal"], row["group"]
        groups = {key: dict(number=row["number"], section=row["section"], coverage="array", positions=[0])}
        with self.assertRaises(ValueError):
            audit._assign(groups, row, "roster", 0)
        with self.assertRaises(ValueError):
            audit._assign(groups, dict(row, group=True), "array", 1)
        changed = audit.report(28)
        changed["groups"][0]["positions"].clear()
        self.assertNotEqual(changed, audit.report(28))
        view = list(audit.table(deepcopy(self.rows)))
        self.assertEqual(len(view), 54)
        self.assertTrue(all(line.count("|") == 12 for line in view))

    def test_published_table_matches_every_archived_number(self):
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-NUMBER-INPUTS-20261228.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual([line for line in lines if line.startswith("|")], list(audit.table(self.rows)))

    def test_reject_same_number_different_site_or_repeated_interval(self):
        for mode in ("swap", "copy", "claim"):
            multi = audit.multiple.report()
            rows = multi["entries"]
            r = next(r for r in rows if r["index"] == 26)
            if mode == "swap":
                r["index"] = 27
            elif mode == "copy":
                rows[1] = deepcopy(rows[0])
            else:
                r["comparisons"][0]["same_address"] = False
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._comparisons(deepcopy(self.rows), audit.pairs.report(), multi, audit.other.report())

    def test_masked_keys_survive_json_round_trip_but_not_reordering(self):
        raw = audit.outcomes.openings.collect()
        data = audit.json.loads(audit.serialize(raw))
        index = audit.outcomes.openings.index.collect()[1]
        args = (audit.status.report()["entries"], audit.outcomes.openings._targets(index))
        samples = (audit.outcomes.report()["entries"], audit.teams.report()["entries"])
        self.assertEqual(audit._groups(*args, raw, *samples), audit._groups(*args, data, *samples))
        data["masked"].reverse()
        with self.assertRaises(ValueError):
            audit._groups(*args, data, *samples)
