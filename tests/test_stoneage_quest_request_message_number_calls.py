from pathlib import Path
import unittest

from tools import stoneage_quest_request_message_number_calls as audit


class NumberCalls(unittest.TestCase):
    def test_sections_and_calls(self):
        data = audit.report()
        self.assertEqual(data["sha256"], "32b554d12a993604fbfb7fdc017960ef63388bbaad6a1cdf4fcbb0cbb5f4a988")
        self.assertEqual(data["sha256"], audit.digest([data["entries"],data["credit_links"]]))
        self.assertEqual(data["summary"], dict(positions=135, numbers=23, sections=43, selected=64, writes=56,
            silent=7, results=dict(activated=3, no_call=8, reasserted=53, redirected=31, stopped=40),
            activated=[7,47], without_accept=[66,67,68], without_request=[47,55,56,57]))
        self.assertFalse(any(data["limits"].values()))

    def test_silent_same_trace_different_prestate(self):
        owner, = audit.report(number=7)["entries"]
        new, old = [t for t in owner["trials"] if t["calls"]]
        self.assertEqual((new["index"],old["index"]),(43,44))
        self.assertEqual(new["trace"],old["trace"])
        self.assertNotEqual(new["input_trace"],old["input_trace"])
        self.assertEqual((new["result"],old["result"]),("activated","reasserted"))
        self.assertEqual((new["header"],old["header"]),(None,None))
        self.assertEqual((new["before_active"],new["after_active"]),( [], [7]))
        self.assertEqual(old["before_active"],old["after_active"])

    def test_credit_calls_and_retained_station_slots(self):
        trial, = audit.report(number=47)["entries"]
        self.assertEqual(trial["counts"],dict(activated=2,no_call=1))
        self.assertEqual([t["index"] for t in trial["trials"] if t["calls"]],[91,92])
        station, = audit.report(number=28)["entries"]
        self.assertEqual(station["counts"],dict(reasserted=5))
        self.assertEqual(len([r for r in station["same_number"] if r["role"]=="ACCEPT"]),70)

    def test_redirects_bind_direct_owner_once(self):
        data = audit.report()
        self.assertEqual([w["flag_index"] for w in data["credit_links"]],[82,88,94,100,103,106])
        self.assertEqual([w["flag_index"] for w in data["credit_links"] if w["same_input"]],[106])
        scoped = audit.report(number=55)
        self.assertEqual([w["flag_index"] for w in scoped["credit_links"]],[82])
        self.assertEqual(len(scoped["entries"]),3)
        self.assertEqual(scoped["scope_sha256"],data["sha256"])
        self.assertEqual(scoped["sha256"],audit.digest([scoped["entries"],scoped["credit_links"]]))

    def test_reject_changed_state_or_operation(self):
        for field, value in (("ops",[]),("selected_number",True),("selected_section","old")):
            r = audit.flags.report(index=43)
            r[field] = value
            with self.assertRaises(ValueError):
                audit._trial(r,audit.report(number=7)["entries"][0])
        r = audit.credits.report(index=91)
        r["post"][1] = []
        with self.assertRaises(ValueError):
            audit._trial(r,audit.report(number=47)["entries"][0])

    def test_reject_aliases_and_unwitnessed_sources(self):
        for n in (-1,0,7.0,True,"7",1007):
            with self.assertRaises(ValueError):
                audit.report(number=n)
        rows = audit.flags.report()["credits"]
        rows[0]["roster"] = []
        with self.assertRaises(ValueError):
            audit._credit_links(rows,audit.neighbors.report()["entries"])
        with self.assertRaises(ValueError):
            audit._join(audit.frozen_catalogue()["source_event_blocks"],{})

    def test_table(self):
        path = Path(__file__).resolve().parents[1]/"docs/continuity/STONEAGE-QUEST-MESSAGE-NUMBERS-20261228.md"
        self.assertIn("\n".join(audit.table(audit.report()["entries"])), path.read_text(encoding="utf-8"))
