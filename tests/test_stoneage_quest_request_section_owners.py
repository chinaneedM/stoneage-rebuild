"""Check both CREATE ordinal systems and all request/accept ownership joins."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_section_owners as audit
from tools import stoneage_quest_request_number_inputs as numbers


class SectionOwners(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.entries, cls.sites = cls.doc["entries"], cls.doc["owners"]

    def test_every_owner_and_section_accounted_for(self):
        expected = dict(sections=215, scripts=108, owners=111, create_files=35, floors=63, prior_owners=39,
                        associations=dict(REQUEST=83, ACCEPT=138), multi_owner_sections=6,
                        multi_owner_scripts=["quiz/equiz_01", "quiz/equiz_02", "seimu/event/event01_2"],
                        shapes=dict(point=100, shared_cell=1, short_center=1, unit_center=8, region=1))
        self.assertEqual(self.doc["summary"], expected)
        self.assertEqual(len({r["section"] for r in self.entries}), 215)
        self.assertEqual(len({r["block"] for r in self.sites}), 111)
        self.assertEqual(len({(r["key"][0], r["create"], r["script"], r["script_sha256"], r["floor"])
                              for r in self.sites}), 111)
        self.assertEqual(self.doc["sha256"], audit.digest([self.entries, self.sites]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_same_script_does_not_select_a_floor(self):
        for n, floors in ((44, [810, 850]), (173, [41, 42])):
            for r in numbers.report(n)["source_sections"]:
                self.assertEqual([o["floor"] for o in r["owners"]], floors)
                self.assertEqual(len({o["block"] for o in r["owners"]}), 2)
        refs = [r for n in (32, 33, 34) for r in numbers.report(n)["source_sections"] if r["role"] == "ACCEPT"]
        self.assertEqual([[o["floor"] for o in r["owners"]] for r in refs], [[41, 42]]*3)

    def test_one_exact_shift_and_no_ordinal_fallback(self):
        site, = [o for o in self.sites if o["key"][1] != o["raw_brace_ordinal"]]
        self.assertEqual((site["key"], site["raw_brace_ordinal"]), (list(audit.sites.SINK), 14))
        self.assertEqual(numbers.report(40)["source_sections"][0]["owners"], [site])
        cat, prior = audit.frozen_catalogue(), deepcopy(audit.sites.site_report())
        _, scripts = audit._sections(cat)
        ref, = [o for o in prior["sites"] if o["key"] == site["key"]]
        for k, v in (("raw_brace_ordinal", 12), ("block_sha256", "0"*64), ("floor", 0)):
            changed = deepcopy(prior)
            changed["sites"][prior["sites"].index(ref)][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit._identities(cat, audit.read(audit.NPC), scripts, changed)

    def test_irregular_rows_are_not_promoted(self):
        short, = [o for o in self.sites if o["shape"] == "short_center"]
        self.assertEqual(short["script"], "my/chengren/chengren.arg")
        self.assertFalse(any(k in short for k in ("x", "y", "width", "height")))
        shared, = [o for o in self.sites if o["shape"] == "shared_cell"]
        self.assertEqual((shared["script"], len(shared["shared_with"])), ("extra/event/marju", 1))
        self.assertEqual([(r["script"], r["ordinal"], r["role"]) for r in self.entries if not r["closed"]],
                         [("poru/titan", 7, "REQUEST")])

    def test_forged_section_cannot_bind_to_another_role(self):
        doc = deepcopy(self.doc)
        doc["entries"][0]["role"] = "MESSAGE"
        with self.assertRaises(ValueError):
            numbers._attach_sources(numbers.report()["entries"], numbers.status.report()["anonymous"], doc)

    def test_cannot_select_a_single_floor_or_silently_shift_a_brace(self):
        sink = audit.sink.load_report()["sources"]["sections"][0]
        quiz = audit.quiz.load_report()["points"]
        relay = audit.unpaired.load_report()["sources"]["owners"]["seimu/event/event01_2"]
        for a, b, c in ((sink, quiz[:-1], relay), (sink, quiz, relay[:1]),
                        (sink[:6]+[12]+sink[7:], quiz, relay)):
            with self.assertRaises(ValueError):
                audit._crosscheck(self.sites, self.entries, a, b, c)
