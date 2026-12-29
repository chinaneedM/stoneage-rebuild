"""Combined launcher's first counter, using no private resources."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tests.test_stoneage_local_application_facade import ROOT, _Stack
from tools import stoneage_quest_first_counter as bridge
from tools import stoneage_quest_request_courier_roundtrip as lab
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import InMemoryLocalPersistenceStore, LocalRuntimeSessionCoordinator
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState

shop, exchange = bridge.counter, bridge.exchange
RECT = (7, 5, 23, 21)


def synthetic_table():
    # Keep the public numeric row order and descriptors. Only the synthetic
    # row and file digests will be substituted in positive tests.
    stock = {r.item_id: r for r in shop._numeric_rows()}
    bodies = []
    for n in range(13252):
        cells = [b""] * 94
        cells[shop.INDEX["id"]] = str(n).encode()
        cells[shop.INDEX["name"]] = f"fixture-{n}".encode()
        if n in stock:
            row = stock[n]
            for field, value in (("cost", row.raw_cost), ("type", row.raw_type),
                                 ("level", row.raw_level), ("imagenumber", row.image_alias)):
                cells[shop.INDEX[field]] = str(value).encode()
            cells[37:43] = [str(v).encode() for v in row.raw_six]
        body = b",".join(cells)
        if n in stock:
            stock[n] = replace(row, source_row_sha256=sha256(body).hexdigest())
        bodies.append(body)
    return b"\n".join(bodies), tuple(stock.values())


def combined_pack():
    # Exercise the real courier/Runtime bindings without loading artwork or
    # original words. The registry is deliberately empty of shop occupants.
    fixture = lab.bind_fixture()
    pack = object.__new__(bridge.NpcVisualPack)
    pack.rows = fixture.rows
    pack.quest_references = fixture.quest_references
    pack.quest_grants = fixture.quest_grants
    registry = RuntimeDynamicOccupancyRegistry()
    gate = pack.live_gate = bridge.LiveVisualGate({}, lambda: registry)
    lab.runtime.bind_runtime(pack, lab.INDEX)
    pack.exchanges = {}
    bindings, words = {}, {}
    sites = {p.site.key: p.site for p in exchange.catalogue().values()}
    for key, site in sites.items():
        gate.additions[key] = registry.register_character(
            object_id="fixture:" + site.block_sha, position=MapPosition(site.floor, site.x, site.y),
            overable=False, provenance=site.block_sha)
        plans = [p for p in exchange.catalogue().values() if p.site == site]
        sections = [dict(number=n + 1, branch="ACCEPT", source_line=n + 1)
                    for n in sorted({p.ordinal for p in plans})]
        row = dict(key=key, role="ExChangeMan", indexed=True, floor=site.floor, x=site.x, y=site.y,
                   graphic=site.graphic, sections=sections)
        pack.exchanges[key] = row
        bindings[key] = (site, exchange._row_signature(row, site))
        if any(p.keyword for p in plans):
            words[key] = {i: f"fixture-{i}" for i in (1, 2, 3)}
    views = {n: dict(name=f"fixture-{n}", image_alias=r["imagenumber"], raw_type=r["type"],
                     raw_level=r["level"], source_row_sha256=r["sha256"])
             for n, r in exchange.item_sources().items()}
    pack.quest_exchange_transactions = exchange.Runtime(pack, bindings, views, keywords=words)
    return pack


class QuestFirstCounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, rows = synthetic_table()
        cls.index = shop.ShopReference("test", "counter", rows, 1.0, "INDEX_ONLY",
                                       normal_sell_rate=0.2, sell_type="OFFENCE")

    def setUp(self):
        self.pack = combined_pack()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve() / "npc-extension" / "itemset.txt"
        self.path.parent.mkdir()
        self.path.write_bytes(self.data)
        pin = len(self.data), sha256(self.data).hexdigest()
        for mock in (patch.dict(shop.MEMBERS, {shop.TABLE: pin}),
                     patch.dict(bridge.EXPECTED, {"data/itemset.txt": pin}),
                     patch.object(shop, "_numeric_rows", return_value=self.index.stock)):
            mock.start()
            self.addCleanup(mock.stop)

    def test_extension_supplies_17_named_rows_without_sale_or_weapon_reference(self):
        named = bridge.attach_counter(self.index, self.pack, self.path)
        self.assertEqual(named.source, "ITEMSET")
        self.assertEqual([r.item_id for r in named.stock], shop.IDS)
        self.assertEqual([r.name for r in named.stock], [f"fixture-{n}" for n in shop.IDS])
        self.assertTrue(all(r.name is None for r in self.index.stock))
        self.assertIsNone(named.normal_sell_rate)
        self.assertIsNone(named.sell_type)
        self.assertEqual(named.first_weapon_inputs, ())
        self.assertFalse(shop.first_weapon_input_receipt(named)["first_weapon_input_row_verified"])
        self.assertIsNone(self.pack.quest_exchange_transactions._pending)

    def test_normal_purchase_still_requires_original_live_counter_and_facing(self):
        named = bridge.attach_counter(self.index, self.pack, self.path)
        profile = load_runtime_bootstrap_file(ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
        store = InMemoryLocalPersistenceStore()
        facade = LocalApplicationFacade(LocalRuntimeSessionCoordinator(stack=_Stack(profile), persistence=store))
        base = facade.new_game(1)
        player = replace(base.player_state, character=PlayerState({"gold": 10_000_000, "transmigrations": 0}))
        start = replace(base, player_position=MapPosition(1001, 15, 13), player_state=player)
        with self.assertRaises(ValueError):
            named.purchase_at(facade, start, RECT, (1, 0), 110)
        facade.coordinator.occupancy_registry.upsert(shop.COUNTER)
        with self.assertRaises(ValueError):
            named.purchase_at(facade, start, RECT, (-1, 0), 110)
        current = start
        for n in (110, 620):
            result = named.purchase_at(facade, current, RECT, (1, 0), n)
            self.assertTrue(result.purchased)
            current = result.session
        self.assertEqual(current.player_state.character.fields["gold"], 9_999_000)
        self.assertEqual([r.template_id.value for r in current.player_state.inventory.values()], [110, 620])
        self.assertEqual(named.sale_quotes_at(facade, current, RECT, (1, 0)), ())
        self.assertEqual(start.player_state.character.fields["gold"], 10_000_000)
        self.assertFalse(start.player_state.inventory)
        self.assertEqual(store.rows, {})

    def test_existing_full_counter_is_not_rebuilt(self):
        for source in ("ITEMSET", "SCENE14"):
            old = replace(self.index, source=source, first_weapon_inputs=("existing",))
            self.assertIs(bridge.attach_counter(old, None, None), old)

    def test_missing_corrupt_and_different_table_pins_do_not_fall_back(self):
        with patch.dict(shop.MEMBERS, {shop.TABLE: (len(self.data), "0"*64)}):
            self.assertRaises(ValueError, bridge.attach_counter, self.index, self.pack, self.path)
        self.path.write_bytes(b"x" + self.data[1:])
        self.assertRaises(ValueError, bridge.attach_counter, self.index, self.pack, self.path)
        self.path.unlink()
        self.assertRaises(ValueError, bridge.attach_counter, self.index, self.pack, self.path)
        self.assertEqual(self.index.source, "INDEX_ONLY")

    def test_reject_file_and_ancestor_links_even_with_matching_bytes(self):
        alias = self.path.parent / "link.txt"
        folder = self.path.parent.parent / "link"
        try:
            alias.symlink_to(self.path)
            folder.symlink_to(self.path.parent, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable on this host")
        for path in (alias, folder / self.path.name):
            self.assertRaises(ValueError, bridge.attach_counter, self.index, self.pack, path)

    def test_deny_forged_or_stale_pack_before_opening_the_table(self):
        runtime = self.pack.quest_exchange_transactions
        other = combined_pack()
        with patch.object(bridge, "_table") as read:
            for actor in (None, SimpleNamespace(quest_runtime_enabled=True), lab.bind_fixture(),
                          SimpleNamespace(**vars(self.pack))):
                self.assertRaises(ValueError, bridge.attach_counter, self.index, actor, self.path)
            for change in (patch.object(self.pack, "quest_runtime_enabled", False),
                           patch.object(self.pack, "live_gate", other.live_gate),
                           patch.object(self.pack, "quest_exchange_transactions", other.quest_exchange_transactions),
                           patch.object(self.pack, "quest_grants", {}),
                           patch.object(self.pack, "quest_references", {}),
                           patch.object(runtime, "_sites", {}), patch.object(runtime, "_words", {}),
                           patch.dict(next(iter(self.pack.exchanges.values())), x=-1)):
                with change:
                    self.assertRaises(ValueError, bridge.attach_counter, self.index, self.pack, self.path)
            read.assert_not_called()

    def test_index_must_match_exactly_including_zero_and_rate_types(self):
        first, *rest = self.index.stock
        for change in (dict(stock=tuple(rest)), dict(stock=tuple(reversed(self.index.stock))),
                       dict(stock=(replace(first, item_id=False), *rest)),
                       dict(stock=(replace(first, raw_cost=first.raw_cost + 1), *rest)),
                       dict(stock=(replace(first, name="injected"), *rest)),
                       dict(source="unknown"), dict(buy_rate=True), dict(buy_rate=1.1)):
            self.assertRaises(ValueError, bridge.attach_counter, replace(self.index, **change), self.pack, self.path)

    def test_bound_name_must_match_same_table(self):
        view = next(iter(self.pack.quest_grants.values()))["item_view"]
        with patch.dict(view, name="wrong private name"):
            with self.assertRaises(ValueError) as exc:
                bridge.attach_counter(self.index, self.pack, self.path)
            self.assertNotIn("wrong private name", str(exc.exception))

    def test_matching_file_pin_cannot_replace_the_shop_row_pins(self):
        data = self.data.replace(b"fixture-110,", b"changed-110,", 1)
        self.assertNotEqual(data, self.data)
        self.path.write_bytes(data)
        pin = len(data), sha256(data).hexdigest()
        with patch.dict(shop.MEMBERS, {shop.TABLE: pin}), patch.dict(bridge.EXPECTED, {"data/itemset.txt": pin}):
            self.assertRaises(ValueError, bridge.attach_counter, self.index, self.pack, self.path)


if __name__ == "__main__":
    unittest.main()
