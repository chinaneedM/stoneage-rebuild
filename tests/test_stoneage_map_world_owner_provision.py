from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from tools.stoneage_map_world_owner_provision import preflight,provision,metadata_selftest

class ProvisionTests(TestCase):
    def test_exact_generation_metadata(self):
        self.assertEqual(metadata_selftest(),dict(generation_metadata_files=5,first_layouts=174,
            residual_layouts=69,late_aliases=2524,client_dat_tokens=995,original_inputs_loaded=False))

    def test_missing_input_rejected_without_generation(self):
        with patch("tools.stoneage_map_world_owner_provision.install_from_local_sources") as install:
            with self.assertRaises(ValueError):provision(None,None,None,None,None)
            install.assert_not_called()

    def test_existing_expansion_rejected(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);(root/"expansion").mkdir()
            with self.assertRaisesRegex(ValueError,"拒绝覆盖"):
                preflight(root,root/"archive",root/"real",root/"palette",root/"tw85")
