from collections import Counter
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_section_saves as lab


class SectionSaveBoundaries(unittest.TestCase):
    def test_endpoints_after_reopening(self):
        doc = lab.report()
        self.assertFalse(any(doc["limits"].values()))
        profiles = doc["profiles"]
        self.assertEqual(len(profiles), 39)
        cases = [r for k,r in profiles.items() if k.startswith("minus-")]
        self.assertEqual(Counter(r["outcomes"][0] for r in cases),
                         dict(unchanged=5, retained=5, returned=13))
        for p in cases:
            self.assertNotIn(-1, p["post"][1] + p["post"][2])
        self.assertEqual(profiles["stations"]["post"],
                         [[[5,2507],[6,2509],[7,2511],[8,2513],[9,2515]],[28],[],31,20])
        self.assertEqual(profiles["exchange"]["post"], [[[5,2534],[6,2536]],[27],[],30,20])
        self.assertEqual(profiles["initial"]["post"], [[],[21],[20],1,20])
        self.assertEqual(profiles["shared"]["post"], [[[5,2414],[6,2414],[7,2414]],[2,6],[],1,20])
        for n in (39,40,42):
            self.assertEqual(profiles[f"from{n}"]["post"], [[],[46],[4,n],65,20])
        for suffix in ("factory","insert"):
            self.assertEqual(profiles["end_"+suffix]["post"], [[[5,2769]],[46],[4,39],65,20])
            self.assertEqual(profiles["swap_"+suffix]["post"],
                             [[[5,2767],[6,2768]],[46],[4,39],65,20])
        self.assertEqual(len(profiles["full_finish"]["post"][0]), 15)
        self.assertEqual(profiles["full_finish"]["post"][1:3], [[28],[]])

    def test_atomic_retry_and_refusals_never_save(self):
        counts = Counter()
        for key in lab._plans():
            with self.subTest(key=key), lab._Trial(key) as t:
                for text, goal in t.plan:
                    row = json.loads(text)
                    old, index = t.last, t.index
                    if isinstance(goal, lab.Start):
                        with patch("tools.stoneage_local_filesystem_persistence.os.replace",
                                   side_effect=OSError("isolated failure")):
                            self.assertEqual(t.apply(row), "failed")
                        t.reopen()
                        self.assertEqual((t.store.load(lab.lab.SLOT), t.index), (old, index))
                        self.assertEqual(t.apply(row), "returned")
                        t.reopen()
                        self.assertEqual(t.state, goal)
                        counts["retry"] += 1
                    else:
                        with patch.object(type(t.store), "save", side_effect=AssertionError("unsafe save")):
                            self.assertEqual(t.apply(row), goal)
                        t.reopen()
                        self.assertEqual(t.store.load(lab.lab.SLOT), old)
                        counts["held"] += 1
                self.assertEqual(t.apply(row), "closed")
        self.assertEqual(counts, dict(retry=31, held=27))

    def test_no_skip_repair_or_service_substitution(self):
        data = lab.stations.load_report()["observations"]["chain"]
        with lab._Trial("stations") as t:
            self.assertEqual(t.apply(data[6]), "unexpected")
            for row in data[:6]:
                self.assertEqual(t.apply(row), "returned")
            before = t.last
            self.assertEqual(t.apply(dict(data[6], cleared=list(range(5,10)))), "unexpected")
            self.assertEqual(t.apply(data[7]), "unexpected")
            self.assertEqual(t.apply(data[6]), "retained")
            self.assertEqual(t.apply(data[7]), "closed")
            t.reopen()
            self.assertEqual(t.last, before)
        with lab._Trial("initial") as t:
            for text,_ in t.plan[:-1]:
                t.apply(json.loads(text))
            row = json.loads(t.plan[-1][0])
            self.assertEqual(t.apply(dict(row, stop="return")), "unexpected")
            self.assertEqual(t.apply(row), "service")
            self.assertEqual(t.state, lab.Start(now=(21,), end=(20,)))

    def test_lost_acknowledgement_or_read_never_skips_a_hold(self):
        for key, hold in (("initial", "unchanged"), ("exchange", "retained"), ("from39", "unverified_input")):
            for mode in ("lost_ack", "lost_read", "dropped"):
                with self.subTest(key=key, mode=mode), lab._Trial(key) as t:
                    change = max(i for i, (_, goal) in enumerate(t.plan) if type(goal) is lab.Start)
                    for text, _ in t.plan[:change]:
                        self.assertEqual(t.apply(json.loads(text)), "returned")
                    old, pos = t.last, t.index
                    text, goal = t.plan[pos]
                    original = type(t.store)
                    load, save = original.load, original.save
                    writes = []

                    def writing(store, slot, payload):
                        writes.append(payload)
                        if mode != "dropped":
                            save(store, slot, payload)
                        if mode == "lost_ack":
                            raise OSError("acknowledgement lost after replace")

                    def reading(store, slot):
                        if writes and mode == "lost_read":
                            raise OSError("cannot read back")
                        return load(store, slot)

                    with patch.object(original, "save", writing), patch.object(original, "load", reading):
                        if mode == "lost_ack":
                            self.assertEqual(t.apply(json.loads(text)), "returned")
                        else:
                            with self.assertRaisesRegex(ValueError, "unconfirmed"):
                                t.apply(json.loads(text))
                            with self.assertRaisesRegex(ValueError, "reload unconfirmed"):
                                t.apply(json.loads(text))
                            self.assertEqual((t.index, t.last), (pos, old))
                    self.assertEqual(len(writes), 1)
                    t.reopen()
                    if mode == "dropped":
                        self.assertEqual((t.index, t.last), (pos, old))
                        self.assertEqual(t.apply(json.loads(text)), "returned")
                    t.reload()
                    self.assertEqual((t.index, t.last, t.state), (pos+1, writes[0], goal))
                    self.assertEqual(t.apply(json.loads(text)), "unexpected")
                    self.assertEqual(t.apply(json.loads(t.plan[t.index][0])), hold)
                    t.reopen()
                    self.assertEqual((t.index, t.last), (pos+2, writes[0]))

    def test_writing_and_reading_cannot_reenter_the_same_trial(self):
        with lab._Trial("exchange") as t:
            row = json.loads(t.plan[0][0])
            original = type(t.store)
            load, save = original.load, original.save
            calls = Counter()

            def nested():
                with self.assertRaises(ValueError):
                    t.apply(row)
                with self.assertRaises(ValueError):
                    t.reload()
                with self.assertRaises(ValueError):
                    t.reopen()

            def writing(store, slot, payload):
                calls["write"] += 1
                nested()
                save(store, slot, payload)
                nested()

            def reading(store, slot):
                calls["read"] += 1
                nested()
                return load(store, slot)

            with patch.object(original, "save", writing), patch.object(original, "load", reading):
                self.assertEqual(t.apply(row), "returned")
            self.assertEqual((calls["write"], t.index), (1, 1))
            self.assertGreater(calls["read"], 0)
            self.assertEqual(t.apply(json.loads(t.plan[1][0])), "retained")

    def test_cursor_and_unattempted_positions_cannot_be_substituted(self):
        with lab._Trial("initial") as t:
            for key, value in (("index", 4), ("index", True), ("index", -1), ("plan", t.plan[4:])):
                with self.assertRaises(AttributeError):
                    setattr(t, key, value)
            old = t.last
            first = lab.lab.travel.encode(lab.lab._image(t.name, t.plan[0][1]))
            t.store.save(lab.lab.SLOT, first)
            with self.assertRaises(ValueError):
                t.reopen()
            t.store.save(lab.lab.SLOT, old)
            with patch.object(type(t.store), "save", return_value=None), self.assertRaises(ValueError):
                t.apply(json.loads(t.plan[0][0]))
            later = lab.lab.travel.encode(lab.lab._image(t.name, t.plan[4][1]))
            t.store.save(lab.lab.SLOT, later)
            with self.assertRaises(ValueError):
                t.reload()
            t.store.save(lab.lab.SLOT, old)
            t.reload()
            self.assertEqual(t.index, 0)
            t.store.save(lab.lab.SLOT, first)
            with self.assertRaises(ValueError):
                t.reload()

    def test_no_shared_slot_between_identical_inputs(self):
        with lab._Trial("end_insert") as a, lab._Trial("end_factory") as b:
            self.assertEqual(a.state, b.state)
            self.assertNotEqual(a.last, b.last)
            b.store.save(lab.lab.SLOT, a.last)
            with self.assertRaises(ValueError):
                b.reopen()


if __name__ == "__main__":
    unittest.main()
