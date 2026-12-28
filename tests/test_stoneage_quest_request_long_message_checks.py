"""Keep compressed positions, reused scans and independent controls distinct."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_long_message_checks as audit


class LongMessageChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.targets = {r["script"]: r for r in audit.links.report()["entries"]}
        cls.direct = {(r["script"], *r["selected"]): r for r in cls.rows}
        cls.direct.update({(r["script"], 22, r["base_group"]): r["baseline"]["long"]
                           for r in cls.doc["masks"]})
        cls.raw = {}

    def observation(self, ref):
        source = ref["source"]
        if source not in self.raw:
            self.raw[source] = audit.links._load(source, ref["blob"])
        raw = self.raw[source]
        if "pattern_position" in ref:
            self.assertEqual(ref["pattern_position"], ["patterns", raw["indices"][ref["index"]]])
        for k in ref.get("pattern_position", ref["position"]):
            raw = raw[k]
        self.assertEqual(ref["trace"], audit.digest(raw))
        return raw

    def test_scope_and_lookup(self):
        self.assertEqual(self.doc["sha256"], audit.digest([self.rows, self.doc["repeats"], self.doc["masks"]]))
        self.assertEqual(self.doc["sha256"], "d47d553d2f9ce7939446374fc10609c0136c89a26faabbf51edb2c66fef1e1e8")
        self.assertEqual(self.doc["summary"], dict(long_addresses=25, keyword_addresses=47, paired=22,
                         extra_by_source=dict(path=13, handoff=11), extra_checks=24, equal_scans=23,
                         prior_controls=12, repeat_addresses=2, masks=12, minus_addresses=8))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([r["index"] for r in self.rows if r["handoff"] is None], [133, 454, 467])
        self.assertEqual(audit.report(index=569)["path"]["position"], ["runs", 3, 3, 0])
        for bad in (False, -1, 0, 14, 569.0, 722):
            with self.assertRaises(ValueError):
                audit.report(index=bad)

    def test_all_raw_positions_and_prefixes(self):
        used = set()
        for r in self.rows:
            self.assertEqual(r["position"], ["indices", r["index"]])
            self.assertEqual(self.observation(r), [r["checks"], r["groups"], r["header"], "return", None])
            self.assertEqual(r["selected"], [r["ordinal"], r["group"]])
            self.assertNotEqual(r["selected"], r["keyword_target"])
            for kind in ("path", "handoff"):
                w = r[kind]
                if not w:
                    continue
                pos = (w["source"], *w["position"])
                self.assertNotIn(pos, used)
                used.add(pos)
                raw = self.observation(w)
                values = raw if kind == "path" else [raw[k] for k in audit.keywords.COLUMNS]
                self.assertEqual(w["observation_trace"], audit.digest(values))
                self.assertEqual(r["path"]["trace"], w["observation_trace"])
                self.assertEqual([w[k] for k in audit.keywords.COLUMNS], values)
                self.assertEqual(w["before"], r["before"])
                self.assertEqual(w["post"], r["before"])
                pairs = list(zip(w["checks"], w["groups"], strict=True))
                original = list(zip(r["checks"], r["groups"], strict=True))
                self.assertEqual(pairs, ([(0, -1)] if w["extra_check"] else []) + original)
        self.assertEqual(len(used), 47)
        diff = audit.report(index=569)
        self.assertEqual(diff["handoff"]["position"], ["entries", 62])
        self.assertEqual(diff["handoff"]["extra_check"], [0, -1])
        self.assertFalse(diff["controls"])

    def test_reuse_beyond_prior_exact(self):
        for r in self.rows:
            for tag, ref in r["controls"].items():
                self.assertEqual(ref["position"][-1], tag)
                self.assertEqual(self.observation(ref), self.observation(r["path"]))
                self.assertIsNone(r["path"]["extra_check"])
        first = audit.report(index=467)
        self.assertFalse(first["path"]["prior_exact"])
        self.assertEqual(first["path"]["position"], ["runs", 2, 0, 1])
        for tag in ("with17", "with17_empty"):
            self.assertEqual(first["controls"][tag]["position"], ["observations", 31, tag])

    def test_repeated_header_different_level_and_order(self):
        a, b = self.doc["repeats"]
        self.assertEqual(self.observation(a), self.observation(b))
        self.assertEqual([a["position"], b["position"]], [["repeat_openings", 22], ["repeat_openings", 23]])
        self.assertEqual(a["long"]["index"], 14)
        self.assertEqual(a["long"]["targets"], [[22, 1], [22, 5], [22, 9]])
        self.assertEqual(a["long"]["before"][3], 1)
        self.assertEqual(a["before"][3], 5)
        self.assertEqual(a["differences"], ["level"])
        self.assertEqual(b["differences"], ["slots", "level"])
        self.assertEqual(b["before"][0], [[5, 2593], [6, 2589]])
        self.assertNotIn("checks", b)
        base = deepcopy(a["long"])
        base["before"] = a["before"]
        with self.assertRaises(ValueError):
            audit._repeats(audit.conditions.load_report(), base)

    def test_masks_retain_all_positions(self):
        masks = self.doc["masks"]
        self.assertEqual([r["minus"]["index"] for r in masks], [186, 193, 186, 182, 189, 182,
                                                                181, 188, 181, 180, 187, 180])
        for r in masks:
            raw = self.observation(r)
            before = self.observation(r["baseline"])
            self.assertEqual(before, self.observation(r["baseline"]["long"])[:3])
            self.assertEqual(r["position"][1], (r["base_group"]-1)*4 + r["mask"])
            self.assertEqual(r["differences"], ["slots"])
            self.assertEqual(raw[0], self.observation(r["minus"])[0]*2)
            self.assertNotEqual(r["before"][0], r["minus"]["before"][0])
            self.assertEqual(r["selected_section"], r["minus"]["section"])
            self.assertEqual(r["selected"], r["minus"]["selected"])

    def test_shifted_check_and_other_arm_post_rejected(self):
        r = audit.report(index=569)
        target = self.targets[r["script"]]
        row = deepcopy(self.observation(r["handoff"]))
        self.assertEqual(audit._compare(r, target, r["before"], row), [0, -1])
        for field, value in (("checks", [1, 0, *row["checks"][2:]]), ("groups", [-1, *row["groups"]]),
                             ("section", r["section"]), ("outer", True), ("post", [[[5, 2579]], [], [], 1, 20])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._compare(r, target, r["before"], dict(row, **{field: value}))
        with self.assertRaises(ValueError):
            audit._compare(r, target, [*r["before"][:3], True, 20], row)

    def test_duplicate_address_or_swapped_handoff(self):
        a, b = audit.paths.collect()
        adjacent = audit.handoffs.report()
        observations = list(audit._sources(a, b, adjacent))
        with self.assertRaises(ValueError):
            audit._join(self.direct, self.targets, [*observations, observations[0]])
        rows = adjacent["entries"]
        rows[62], rows[66] = rows[66], rows[62]
        with self.assertRaises(ValueError):
            list(audit._sources(a, b, adjacent))

    def test_same_section_wrong_minus_input_or_scan(self):
        doc, _, controls = audit.priority.collect()
        for field, value in (("before", self.doc["masks"][0]["before"]), ("index", 193)):
            offers = audit.positions.report()["entries"]
            next(r for r in offers if r["index"] == 186)[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._masks(self.direct, offers, doc, controls)


if __name__ == "__main__":
    unittest.main()
