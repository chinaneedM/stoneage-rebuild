from copy import deepcopy
import unittest

from tools import stoneage_quest_request_two_lab as lab


class EventTwoLab(unittest.TestCase):
    def test_four_local_profiles_and_four_independent_stops(self):
        result = lab.report()
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual(set(result["local"]), set(lab.NAMES))
        for name, r in result["local"].items():
            b, bag = lab.NAMES[name]
            self.assertEqual((r["saved"], r["steps"]), (4, {1: 849, 2: 805}[b]))
            self.assertEqual((r["now"], r["end"], r["gold"], r["field17"]), ((), (2,), 1000000, 60))
            self.assertEqual(r["slots"][:-1], tuple(enumerate(lab.inputs.BAGS[bag], 5)))
            self.assertEqual(r["slots"][-1], (5 if bag == "empty" else 11, 2413 + b))
        self.assertEqual(set(result["service_stops"]), set(lab.STOPS))
        for name, r in result["service_stops"].items():
            self.assertEqual(r["stop"], lab.crossing.GATE if name.endswith("gate") else lab.crossing.SHOP)
            self.assertEqual((r["now"], r["end"], r["saved"], r["slots"]), ((), (1,), 8, ((5, 2427),)))
            self.assertEqual((r["gold"], r["field17"]), (99, 20))

    def test_no_join_by_field_alone_or_inverted_walk(self):
        actor = lab.inputs.birth.report()["drafts"][0]
        case = lab.inputs.report()["cases"][0]
        routes = lab.walks.report()["routes"]
        for change in ("wrong_ordinal", "wrong_origin", "borrow_reward", "other_stand", "wrong_start"):
            with self.subTest(change=change), self.assertRaises(ValueError):
                d, c, w = map(deepcopy, (actor, case, routes))
                if change == "wrong_ordinal":
                    d["birth"] = 4
                elif change == "wrong_origin":
                    c["origin"] = 21
                elif change == "borrow_reward":
                    c["pair"][1]["post"][0] = [[5, 2427]]
                elif change == "other_stand":
                    w[0]["stand"] = w[1]["stand"]
                else:
                    w[-1]["facing_start"] = 0
                lab._local(1, "empty", d, c, w)

    def test_reload_rejects_injected_field_and_replayed_profile(self):
        with lab._Local("birth1-empty") as a, lab._Local("birth1-six") as b:
            self.assertEqual(a.index, 0)
            a.store.save(lab.travel.SLOT, b.images[0])
            with self.assertRaises(ValueError):
                a.reopen()
            a.store.save(lab.travel.SLOT, a.images[0])
            a.reopen()
            self.assertTrue(a.travel(*a.next.ticket))
            step = a.next
            token, button = lab.seq._ready(a, step)
            player = a.snapshot.session.player_state
            player.character = lab.travel.PlayerState({**player.character.fields, "field30": 1})
            self.assertEqual(a.respond(step.path, token, button), "stale")
            a.reopen()
            self.assertNotIn("field30", a.snapshot.session.player_state.character.fields)
            self.assertIs(a.next, step)

    def test_refuse_incomplete_ticket_and_unmeasured_profiles(self):
        for factory, key in ((lab._Local, "birth4-empty"), (lab._Stop, "birth3-timed"), (lab._Stop, True)):
            with self.assertRaises(ValueError):
                factory(key)
        with lab._Local("birth2-six") as t:
            self.assertFalse(t.travel(*t.steps[2].ticket))
            self.assertFalse(t.travel(*t.next.ticket[:-1]))
            self.assertEqual(t.index, 0)
