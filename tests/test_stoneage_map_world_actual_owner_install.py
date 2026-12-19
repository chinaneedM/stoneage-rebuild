from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from tools.stoneage_map_world_actual_owner_install import file_identity

class ActualOwnerInstallTests(TestCase):
    def test_stream_identity(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture"
            raw=b"a"*(1024*1024)+b"last block"
            p.write_bytes(raw)
            self.assertEqual(file_identity(p),{"bytes":len(raw),"sha256":sha256(raw).hexdigest()})
