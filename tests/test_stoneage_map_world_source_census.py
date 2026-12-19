from hashlib import sha256
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_stoneage_server_static_map import _ls2map
from tools.stoneage_map_world_source_census import (
    client_inventory, server_hashes, server_inventory,
)


class SourceCensusTests(TestCase):
    def test_pinned_file_scope(self):
        pins = server_hashes()
        self.assertEqual(len(pins), 723)
        self.assertNotEqual(pins["family/130"], pins["extra/130"])

    def test_header_is_not_a_map_and_copies_are_not_collapsed(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            sources = {"mapset.txt": b"1 unused unused 1 0\n2 unused unused 1 0\n",
                       "variant-A": _ls2map(7, 1, 1, [1], [2]),
                       "variant-B": _ls2map(7, 1, 1, [1], [3]),
                       "bad": _ls2map(8, 1, 1, [1], [2]) + b"x"}
            pins = {k.casefold(): sha256(raw).hexdigest() for k, raw in sources.items()}
            for k, raw in sources.items():
                (root / k).write_bytes(raw)
            servers, rejected = server_inventory(root, pins)
            self.assertEqual(set(servers), {7})
            self.assertEqual([r["missing_mapset_entries"] for r in servers[7]], [0, 1])
            self.assertEqual(rejected, [pins["bad"]])
            (root / "bad").write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "source hash"):
                server_inventory(root, pins)

    def test_verify_unselected_dat_and_preserve_case(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            raw = struct.pack("<IIHHH", 1, 1, 0, 0, 3)
            data = {f: (len(raw), sha256(raw).hexdigest(), "unused", [1, 1]) for f in (1, 2)}
            for k in ("1.DAT", "2.dat"):
                (root / k).write_bytes(raw)
            (root / "0.DAT").write_bytes(b"")
            (root / "BGM0.DAT").write_bytes(b"xx")
            checked = client_inventory(root, data, {1})
            self.assertEqual(set(checked), {1})
            self.assertEqual(checked[1][-1][0], 3)
            (root / "2.dat").write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "DAT hash"):
                client_inventory(root, data, {1})
