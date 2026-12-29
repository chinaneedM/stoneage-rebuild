from dataclasses import FrozenInstanceError, fields, replace
import unittest
from unittest.mock import patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tools import stoneage_quest_exchange_guide as guide
from tools import stoneage_quest_exchange_runtime as runtime
from tools import stoneage_quest_ticket_directions as directions
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, encode_local_runtime_session as encode
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)


def numbers(items):
    return tuple(item.number for item in items for _ in range(item.count))


def coords(plan):
    return plan.site.floor, plan.site.x, plan.site.y


class ExchangeGuideTests(unittest.TestCase):
    def setUp(self):
        self.pack = combined_pack()
        self.adapter = self.pack.quest_exchange_transactions
        self.plans = tuple(runtime.catalogue().values())
        self.home = (1012, 18, 16)

    def actor(self, ids=(), *, gold=99):
        inventory = {}
        for i, n in enumerate(ids):
            slot = InventorySlot(i)
            view = dict(self.adapter._views[n], quest_exchange_reference_only=True)
            inventory[slot] = InventoryItem(slot, ItemTemplateId(n), view)
        fields = dict(level=1, transmigrations=0, gold=gold, name="private actor")
        return LocalRuntimeSessionState(runtime.CONTRACT, "recovered25", 1, MapPosition(1006, 15, 22),
                                        PersistentPlayerState(character=PlayerState(fields), inventory=inventory))

    def read(self, state):
        before = encode(state)
        rows = guide.entries(self.pack, state)
        self.assertEqual(encode(state), before)
        self.assertIs(type(rows), tuple)
        self.assertEqual([r.site for r in rows], sorted({r.site for r in rows}))
        return {r.site: r for r in rows}

    def test_search_map_exact_id_name_and_qualification_do_not_mutate_order(self):
        all_rows = tuple(self.read(self.actor()).values())
        self.assertEqual(guide.search(all_rows, " "), all_rows)
        self.assertEqual(guide.search(all_rows, "", True), tuple(r for r in all_rows if r.ticket))
        self.assertEqual([r.site for r in guide.search(all_rows, " 10605 ")],
                         [(10605, 42, 32), (10605, 42, 34)])
        self.assertFalse(guide.search(all_rows, "106"))
        self.assertFalse(guide.search(all_rows, "10605", True))
        self.assertEqual(len(guide.search(all_rows, "2446")), 2)
        self.assertEqual(len(guide.search(all_rows, "2449")), 2)
        rows = guide.search(all_rows, "2708")
        self.assertEqual(len(rows), 1)
        name = self.adapter._views[2708]["name"]
        self.assertEqual(rows, guide.search(all_rows, name.upper()))
        self.assertIn(name, guide.item_list(rows[0].offers[0].inputs))

    def test_full_ordered_source_catalogue_visible_even_for_ineligible_wallet(self):
        rows = self.read(self.actor(gold=10_000_000))
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(len(r.offers) for r in rows.values()), 55)
        self.assertEqual(sum(o.keyword for r in rows.values() for o in r.offers), 6)
        self.assertEqual(sum(r.ticket for r in rows.values()), 4)
        for site, row in rows.items():
            self.assertFalse(row.matches)
            self.assertIn("测试余额", row.reason)
            self.assertNotIn("10000000", row.reason)
            self.assertFalse(any(o.matches for o in row.offers))
            wanted = [(p.ids, p.requested, bool(p.keyword)) for p in self.plans if coords(p) == site]
            actual = [(numbers(o.inputs), numbers(o.outputs), o.keyword) for o in row.offers]
            self.assertCountEqual(actual, wanted)
            for offer in row.offers:
                for item in (*offer.inputs, *offer.outputs):
                    self.assertEqual(item.name, f"fixture-{item.number}")
            if row.ticket:
                self.assertEqual(row.counter, (site[0], 16, 16))
                self.assertEqual(row.issue.inputs, ())
                self.assertEqual(numbers(row.issue.outputs), (2520+site[0]//1000,))
                self.assertFalse(row.issue.matches)
            else:
                self.assertEqual(row.counter, (10605, 40, site[2]) if site[0]==10605 else None)
                self.assertIsNone(row.issue)

    def test_every_nonempty_observation_and_keyword_alternative_matches_at_a_distance(self):
        for ids in {p.ids for p in self.plans}:
            state = self.actor(ids)
            matches = []
            for row in self.read(state).values():
                self.assertEqual(row.matches, any(o.matches for o in row.offers))
                if row.issue:
                    self.assertFalse(row.issue.matches)
                for offer in row.offers:
                    if offer.matches:
                        self.assertEqual(numbers(offer.inputs), ids)
                        matches.append((row.site, numbers(offer.outputs), offer.keyword))
                        self.assertIn("仅核对", row.reason)
                        self.assertEqual("原词" in row.reason, offer.keyword)
            self.assertCountEqual(matches, [(coords(p), p.requested, bool(p.keyword))
                                            for p in self.plans if p.ids == ids])
        by_run = self.read(self.actor((2469,)*8))[(10605, 42, 32)]
        match, = [o for o in by_run.offers if o.matches]
        self.assertEqual(([i.count for i in match.inputs], [o.count for o in match.outputs]), ([8], [2]))
        runs = guide._items(self.adapter, (2521, 2522, 2521))
        self.assertEqual([v.number for v in runs], [2521, 2522, 2521])

    def test_empty_ticket_is_separate_and_repeat_explained(self):
        for row in self.read(self.actor()).values():
            self.assertEqual(row.matches, row.ticket)
            self.assertFalse(any(o.matches for o in row.offers))
            if row.ticket:
                self.assertTrue(row.issue.matches)
        rows = self.read(self.actor((2521,)))
        self.assertFalse(rows[self.home].matches)
        self.assertIn("已持有本村票", rows[self.home].reason)
        self.assertEqual([r.site[0] for r in rows.values() if r.matches], [2012, 3012, 4012])

    def test_four_departures_and_only_two_walked_whole_bag_connections(self):
        rows = self.read(self.actor(gold=10_000_000))
        self.assertEqual([r.site for r in rows.values() if r.route], [r.site for r in rows.values() if r.ticket])
        for home in range(1, 5):
            row = rows[(home * 1000 + 12, *directions.ISSUER)]
            self.assertFalse(row.matches)
            self.assertEqual(len(row.route), 2 if home <= 2 else 1)
            local = row.route[0]
            self.assertEqual(local.gates, directions.gates(home))
            self.assertEqual((local.site, local.counter), (row.site, row.counter))
            self.assertIs(local.offer, row.issue)
            with self.assertRaises(FrozenInstanceError):
                local.gates = ()
            if home <= 2:
                target = rows[((3 - home) * 1000 + 12, *directions.ISSUER)]
                linked = row.route[1]
                self.assertEqual(linked.gates, directions.gates(home, crossing=True))
                self.assertEqual((linked.site, linked.counter), (target.site, target.counter))
                self.assertTrue(any(linked.offer is o for o in target.offers))
                self.assertEqual(linked.offer.inputs, row.issue.outputs)
                self.assertEqual(linked.offer.outputs, target.issue.outputs)
                self.assertFalse(linked.offer.keyword or linked.offer.matches)
        self.assertFalse(any(r.route for r in rows.values() if r.counter and not r.ticket))

    def test_station_walks_use_the_original_departure_only_and_never_a_guessed_connection(self):
        from tools.stoneage_quest_exchange_station_routes import _network, plan_routes
        _, graph = _network(None)
        directed = {(e.source, e.destination) for edges in graph.values() for e in edges}
        _, plan = plan_routes()
        level, = [g for g in plan["excluded_gates"] if g["station_floor"] == 10605]
        self.assertEqual(level["condition"], "LV>0")
        sites = {(3105, 14, 15): ((3105, 13, 15), 3), (3305, 12, 14): ((3305, 11, 15), 0),
                 (10605, 42, 32): ((10605, 40, 32), 48), (10605, 42, 34): ((10605, 40, 34), 50)}
        for home in range(1, 5):
            state = replace(self.actor(gold=10_000_000), hometown_ordinal=home,
                            player_position=MapPosition(4006 if home <= 2 else 1006, 1, 1))
            rows = self.read(state)
            self.assertEqual({r.site for r in rows.values() if r.station}, set(sites))
            self.assertEqual(sum(r.has_directions for r in rows.values()), 8)
            for site, (stand, steps) in sites.items():
                row = rows[site]
                self.assertFalse(row.matches or row.ticket or row.issue or row.route)
                path = row.station
                self.assertEqual((path.stand, path.final_steps), (stand, steps))
                with self.assertRaises(FrozenInstanceError):
                    path.approach = ()
                mine = site[0] == 10605
                self.assertEqual(path.origins, (1, 2) if mine else (3, 4))
                if home not in path.origins:
                    self.assertFalse(path.approach or path.level or path.interior)
                    continue
                self.assertEqual(path.approach[0], directions.gates(home)[0])
                self.assertTrue(set(path.approach + path.interior) <= directed)
                if mine:
                    self.assertEqual(path.level, (tuple(level["source"]), tuple(level["landing"])))
                    self.assertNotIn(path.level, directed)
                    self.assertEqual([b[0] for _, b in path.approach], level["approaches"][home-1]["leg_targets"])
                    self.assertEqual([b[0] for _, b in path.interior], level["after_gate"]["leg_targets"])
                    if home == 2:
                        self.assertEqual(path.approach[1], ((2000, 74, 33), (100, 79, 614)))
                        self.assertNotEqual(path.approach[1], directions.gates(2, crossing=True)[1])
                else:
                    self.assertFalse(path.level or path.interior)
                    self.assertEqual([b[0] for _, b in path.approach], [1000*home, 200, site[0]-5, site[0]])
                    if site[0] == 3105:
                        self.assertEqual(path.approach[2], ((200, 480, 95), (3100, 84, 80)) if home == 3
                                         else ((200, 427, 94), (3100, 33, 79)))
                    else:
                        self.assertEqual(path.approach[-1][1], path.stand)
                        self.assertIn(path.stand, {a for a, b in directed if b[0] == 3300})

    def test_unknown_origin_or_missing_counter_cannot_supply_a_complete_station_route(self):
        site = (10605, 42, 32)
        for home in (None, 0, 5, True, 1.0, "1"):
            path = guide.for_site(site, home)
            self.assertFalse(path.approach or path.level or path.interior)
        for invalid in ((10605, 42, 33), (10605, 42, 32.0), (3105, 13, 15), (20712, 42, 32)):
            self.assertIsNone(guide.for_site(invalid, 1))
        key = next(p.site.key for p in self.plans if coords(p) == site)
        with patch.object(runtime, "mine_counters", return_value={}):
            self.assertFalse(self.read(self.actor())[site].has_directions)
        with patch.dict(self.pack.exchanges[key], y=34):
            self.assertNotIn(site, self.read(self.actor()))

    def test_crossing_is_rebuilt_from_current_peers_and_never_a_partial_input(self):
        state = self.actor((2521,))
        peer = (2012, *directions.ISSUER)
        initial = self.read(state)
        self.assertTrue(initial[self.home].route[1].offer.matches)
        self.assertTrue(initial[(3012, *directions.ISSUER)].matches)
        source = next(p for p in self.plans if coords(p) == peer and p.ids == (2521,))
        key = source.site.key
        original = self.adapter._options
        # The two-ticket and nine-item observations still contain ticket
        # 2521. Neither is a full input match for the one-ticket handoff.
        for replacements in ((), (replace(source, keyword=1),), (source, source),
                             (replace(source, requested=(2521,)),)):
            def options(k, site):
                plans = original(k, site)
                return tuple(p for p in plans if p != source) + replacements if k == key else plans
            with patch.object(self.adapter, "_options", side_effect=options):
                rows = self.read(state)
                self.assertIn(peer, rows)
                self.assertEqual(len(rows[self.home].route), 1)
        def drift(k, site):
            return tuple(replace(p, ids=(2521.0,)) if p == source else p for p in original(k, site))
        with patch.object(self.adapter, "_options", side_effect=drift):
            rows = self.read(state)
            self.assertNotIn(peer, rows)
            self.assertEqual(len(rows[self.home].route), 1)
        with patch.dict(self.pack.exchanges[key], x=19):
            rows = self.read(state)
            self.assertNotIn(peer, rows)
            self.assertEqual(len(rows[self.home].route), 1)
        self.assertEqual(len(initial[self.home].route), 2)

    def test_unavailable_or_wrong_direction_never_falls_back_to_another_gate(self):
        state = self.actor()
        birth = directions.gates(1)
        with patch.object(directions, "gates", side_effect=ValueError):
            rows = self.read(state)
            self.assertEqual(len(rows), 12)
            self.assertFalse(any(r.route for r in rows.values()))
        with patch.object(directions, "gates", return_value=birth[::-1]):
            self.assertFalse(any(r.route for r in self.read(state).values()))
        original = directions.gates
        def reverse(home, *, crossing=False):
            return original(3 - home, crossing=True) if crossing else original(home)
        with patch.object(directions, "gates", side_effect=reverse):
            self.assertEqual([len(r.route) for r in self.read(state).values() if r.ticket], [1, 1, 1, 1])

    def test_actor_and_exact_single_units_checked_by_original_runtime(self):
        state = self.actor((2522,))
        item = state.player_state.inventory[InventorySlot(0)]
        changed = replace(state, world_flags=frozenset({"private flag"}))
        self.assertFalse(self.read(changed)[self.home].matches)
        self.assertNotIn("private flag", self.read(changed)[self.home].reason)
        for update in (dict(level=2), dict(transmigrations=1), dict(dead=True), dict(battle_mode=False)):
            character = PlayerState({**state.player_state.character.fields, **update})
            bad = replace(state, player_state=replace(state.player_state, character=character))
            row = self.read(bad)[self.home]
            self.assertFalse(row.matches)
            self.assertEqual(row.reason, runtime._actor_input(bad, ticket_counter=True)[1])
        for change in (dict(quantity=2), dict(name="injected"), dict(quest_exchange_reference_only=1),
                       dict(raw_level=float(item.view["raw_level"])), dict(source_row_sha256="wrong")):
            bad_item = replace(item, view=dict(item.view, **change))
            bad = replace(state, player_state=replace(state.player_state, inventory={item.slot: bad_item}))
            row = self.read(bad)[self.home]
            self.assertFalse(row.matches)
            self.assertIn("单件", row.reason)
        ordered = next(p.ids for p in self.plans if coords(p) == self.home and len(p.ids) == 9)
        self.assertTrue(self.read(self.actor(ordered))[self.home].matches)
        self.assertFalse(self.read(self.actor(ordered[::-1]))[self.home].matches)

    def test_no_quote_visibility_or_prompt_change_at_either_confirmation(self):
        issue = next(p for p in self.plans if coords(p) == self.home and p.ids == (2522,))
        key = issue.site.key
        distant = self.actor(issue.ids)
        self.assertIsNone(self.adapter.open(self.pack, key, distant, {key}))
        actor = replace(distant, player_position=MapPosition(1012, 17, 16))
        self.assertIsNone(self.adapter.open(self.pack, key, actor, set()))
        prompt = self.adapter.open(self.pack, key, actor, {key})
        for phase, reply in ((0, 4), (1, 1)):
            self.assertEqual(prompt.phase, phase)
            with patch.multiple(self.adapter, **{k: None for k in
                    ("_quote", "_eligible", "_live_site", "clear", "open", "respond")}):
                self.assertTrue(self.read(distant)[self.home].matches)
            self.assertIs(self.adapter._pending, prompt)
            self.assertIs(self.adapter._session, actor)
            after, prompt = self.adapter.respond(self.pack, key, actor, {key}, prompt, reply)
        self.assertEqual(prompt, "settled")
        self.assertEqual(after.player_state.inventory[InventorySlot(0)].template_id.value, 2521)

    def test_no_private_words_script_paths_mutable_values_or_player_data(self):
        original = self.adapter
        words = {k: {i: f"hidden-word-{i}" for i in v} for k, v in original._words.items()}
        views = {n: dict(v) for n, v in original._views.items()}
        self.pack.quest_exchange_transactions = runtime.Runtime(self.pack, original._sites, views, keywords=words)
        views[2708]["name"] = "forged-name"
        rows = guide.entries(self.pack, self.actor((2708,)))
        self.assertEqual(len(rows), 12)
        def inspect(value):
            if type(value) in (guide.GuideEntry, guide.TicketLeg, guide.StationRoute, guide.Offer, guide.Item):
                for field in fields(value):
                    inspect(getattr(value, field.name))
            elif type(value) is tuple:
                for element in value:
                    inspect(element)
            elif type(value) is str:
                self.assertFalse(any(v in value for v in
                                     ("hidden-word", "private actor", "forged-name", *(p.script for p in self.plans))))
            else:
                self.assertIn(type(value), (int, bool, type(None)))
        inspect(rows)
        with self.assertRaises(FrozenInstanceError):
            rows[0].matches = False
        with self.assertRaises(FrozenInstanceError):
            rows[0].offers[0].inputs[0].name = "new name"

    def test_unbound_changed_overlapping_or_missing_sites_are_omitted(self):
        state = self.actor()
        key = next(p.site.key for p in self.plans if coords(p) == self.home)
        self.assertEqual(guide.entries(None, state), ())
        self.assertEqual(guide.entries(self.pack, None), ())
        self.assertEqual(guide.entries(self.pack, replace(state, contract_id="legacy")), ())
        self.assertEqual(guide.entries(self.pack, replace(state, world_profile="other")), ())
        with patch.object(self.pack, "quest_runtime_enabled", False):
            self.assertEqual(self.read(state), {})
        with patch.object(self.pack, "live_gate", combined_pack().live_gate):
            self.assertEqual(self.read(state), {})
        with patch.dict(self.pack.exchanges[key], x=19):
            self.assertNotIn(self.home, self.read(state))
        with patch.object(self.adapter, "_words", {}):
            self.assertNotIn((300, 407, 298), self.read(state))
        registry = self.pack.live_gate.registry_provider()
        one = self.adapter._objects[key]
        other = registry.register_character(object_id="overlap", position=one.position,
                                            overable=False, provenance="fixture")
        self.assertNotIn(self.home, self.read(state))
        registry.remove(other.object_id)
        self.assertIn(self.home, self.read(state))
        registry.remove(one.object_id)
        self.assertEqual(len(self.read(state)), 11)
        self.assertNotIn(self.home, self.read(state))

    def test_no_guessed_rows_when_metadata_or_item_identity_is_missing(self):
        state = self.actor()
        with patch.object(runtime, "ticket_issues", side_effect=ValueError("private source changed")):
            self.assertEqual(self.read(state), {})
        changed = dict(self.adapter._views)
        changed[2709] = dict(changed[2709], source_row_sha256="unknown", name="unverified name")
        with patch.object(self.adapter, "_views", changed):
            rows = self.read(state)
        self.assertEqual(len(rows), 11)
        self.assertNotIn((300, 407, 298), rows)


if __name__ == "__main__":
    unittest.main()
