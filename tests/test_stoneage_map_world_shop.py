"""Public index, synthetic counter boundaries, private data never needed here."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.test_stoneage_local_application_facade import ROOT, _Stack
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import (
    InMemoryLocalPersistenceStore, LocalRuntimeSessionCoordinator,
)
from tools import stoneage_map_world_shop as shop
from tools.stoneage_singleplayer_domain import MapPosition

RECT = (7, 5, 23, 21)
APPROACH = MapPosition(1001, 15, 13)


def reference(*, names=False, image=None):
    rows = shop._numeric_rows()
    if names:
        rows = tuple(replace(r, name="fixture " + str(r.item_id)) for r in rows)
    return shop.ShopReference("fixture", "synthetic", rows, 1.0,
                              "ITEMSET" if names else "INDEX_ONLY", image)


class ShopTests(unittest.TestCase):
    def setUp(self):
        profile = load_runtime_bootstrap_file(ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
        self.facade = LocalApplicationFacade(LocalRuntimeSessionCoordinator(
            stack=_Stack(profile), persistence=InMemoryLocalPersistenceStore()))
        self.session = replace(self.facade.new_game(1), player_position=APPROACH)
        self.registry = self.facade.coordinator.occupancy_registry
        self.registry.upsert(shop.COUNTER)
        self.ref = reference()

    def test_source_order_zero_numeric_only_and_no_synthetic_gold(self):
        rows = self.ref.rows_at(self.facade, self.session, RECT, (1, 0))
        self.assertEqual([r[0] for r in rows], shop.IDS)
        self.assertEqual(len(rows), 17)
        self.assertEqual(rows[0], (0, None, 65))
        self.assertTrue(all(r[1] is None and type(r[2]) is int for r in rows))
        self.assertNotIn("gold", self.session.player_state.character.fields)
        self.assertFalse(self.session.player_state.inventory)
        self.assertEqual(self.facade.coordinator.persistence.rows, {})
        self.assertNotIn("synthetic", repr(reference(names=True)))
        self.assertNotIn("fixture", repr(reference(names=True)))

    def test_only_exact_live_baseline_and_visible_position(self):
        for p in (MapPosition(1000, 15, 13), MapPosition(1001, 14, 13),
                  MapPosition(1001, 15, 14), shop.SHOP):
            self.assertFalse(self.ref.rows_at(self.facade, replace(self.session, player_position=p),
                                              RECT, (1, 0)))
        self.assertFalse(self.ref.rows_at(self.facade, self.session, (12, 10, 16, 15), (1, 0)))
        for facing in shop.DIRECTION:
            rows = self.ref.rows_at(self.facade, self.session, RECT, facing)
            self.assertEqual(bool(rows), facing == (1, 0))
        adjacent = replace(self.session, player_position=MapPosition(1001, 16, 14))
        self.assertEqual(len(self.ref.rows_at(self.facade, adjacent, RECT, (-1, 0))), 17)
        self.registry.remove(shop.COUNTER.object_id)
        self.registry.upsert(replace(shop.COUNTER, object_id="npc-placement:2614"))
        self.assertFalse(self.ref.visible(self.facade, self.session, RECT))
        for changes in (dict(provenance="unrelated"), dict(overable=False),
                        dict(position=MapPosition(1001, 17, 15))):
            self.registry.upsert(replace(shop.COUNTER, **changes))
            self.assertFalse(self.ref.visible(self.facade, self.session, RECT))

    def test_identity_check_before_deserializing_sources(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "fixture"
            path.write_bytes(b"not a zip")
            with self.assertRaisesRegex(ValueError, "identity"):
                shop._private_pack(path)
            with patch.object(shop, "NUMERIC", path), self.assertRaisesRegex(ValueError, "identity"):
                shop._numeric_rows()
            with self.assertRaisesRegex(ValueError, "outside local root"):
                shop._read(path, shop.INDEX_PIN, "test", root=Path(d) / "other")

    def test_read_without_table_never_accepts_bad_table_or_wrong_floor(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            npc, dat = root / "npc", root / "client-map"
            (npc / "genout").mkdir(parents=True)
            dat.mkdir()
            sample = {shop.CREATE: b"NPCCREATE\n{\nfloorid=1001\nborncorner=17,13,17,13\n"
                      b"dir=6\ngraphicname=16017\ncreatenum=1\ntime=0\nname=fixture\n"
                      b"enemy=npcgen_shop|file:genout/ss_1001_17_13\n}",
                      shop.TEMPLATE: b"NPCTEMPLATE\n{\ntemplatename=npcgen_shop\nfunctionset=ItemShop\n}",
                      shop.ARG: b"buy_rate:1.0\nspecial_item:\nmain_msg:test\nitemlist:" +
                                b",".join(str(i).encode() for i in shop.IDS), shop.DAT: b"fixture"}
            pins = {k:(len(v), sha256(v).hexdigest()) for k,v in sample.items()}
            for name, data in sample.items():
                (root / name).write_bytes(data)
            with patch.dict(shop.MEMBERS, pins), patch.object(shop, "_numeric_rows",
                                                            return_value=self.ref.stock):
                self.assertEqual(shop.load_first_shop(npc, dat).source, "INDEX_ONLY")
                (root / shop.TABLE).write_bytes(b"bad")
                with self.assertRaisesRegex(ValueError, "identity"):
                    shop.load_first_shop(npc, dat, private_pack=root / "unused")
                (root / shop.TABLE).unlink()
                (dat / "sub").mkdir()
                (dat / "sub/1001.DAT").write_bytes(b"fixture")
                with self.assertRaisesRegex(ValueError, "not unique"):
                    shop.load_first_shop(npc, dat)

    def test_table_numeric_disagreement_is_fatal(self):
        row = self.ref.stock[0]
        fields = [b""] * 94
        fields[shop.INDEX["name"]] = b"test"
        fields[shop.INDEX["cost"]] = str(row.raw_cost).encode()
        fields[shop.INDEX["imagenumber"]] = str(row.image_alias).encode()
        row = replace(row, source_row_sha256=sha256(b"body").hexdigest())
        with patch.object(shop, "parse_items", return_value=({0: (1, 0, b"body", fields)}, 13252)):
            self.assertEqual(shop._with_names((row,), b"")[0].name, "test")
            for bad in (replace(row, raw_cost=99), replace(row, image_alias=44),
                        replace(row, source_row_sha256="bad")):
                with self.assertRaisesRegex(ValueError, "row identity"):
                    shop._with_names((bad,), b"")


if __name__ == "__main__":
    unittest.main()
