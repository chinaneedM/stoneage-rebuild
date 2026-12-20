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

    def test_portable_png_exact_standard_zlib_receipts(self):
        import hashlib
        import io
        import random
        from PIL import Image
        from tools.stoneage_item06_mixed25_item_pixels import ordinary_zlib_png
        # Synthetic images only. Independent Linux Pillow 12.3.0/zlib 1.3.1
        # reference hashes; the second fixture crosses multiple IDAT chunks.
        for w,h,expected in (
            (76,80,"a083bd22c3d01e3544d0959594fed545dfb6048015accd764ed04bf59915100a"),
            (640,738,"b48a91d2276c91eee683dd33933858cf939a372eba42b0b42fe5ca2aa2b58596"),
        ):
            im=Image.frombytes("P",(w,h),random.Random(42).randbytes(w*h))
            im.putpalette(bytes(range(256))*3)
            buf=io.BytesIO();im.save(buf,"PNG",transparency=0)
            raw=ordinary_zlib_png(buf.getvalue())
            self.assertEqual(hashlib.sha256(raw).hexdigest(),expected)
            with Image.open(io.BytesIO(raw)) as restored:
                self.assertEqual(restored.convert("RGBA").tobytes(),Image.open(io.BytesIO(buf.getvalue())).convert("RGBA").tobytes())

    def test_portable_png_scope_restores_after_failure(self):
        from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding,_PORTABLE_PNG
        self.assertFalse(_PORTABLE_PNG.get())
        with self.assertRaises(RuntimeError):
            with portable_png_encoding():
                self.assertTrue(_PORTABLE_PNG.get())
                raise RuntimeError("test")
        self.assertFalse(_PORTABLE_PNG.get())

    def test_redirected_windows_output_survives_success(self):
        import io
        import json
        from tools.stoneage_map_world_owner_provision import main
        raw=io.BytesIO()
        stream=io.TextIOWrapper(raw,encoding="cp1252",errors="strict")
        try:
            result=dict(original_carrier_verified=True, private_packs_readback=True,
                        path="原始资源")
            with patch("sys.stdout",stream), patch(
                    "tools.stoneage_map_world_owner_provision.provision",return_value=result) as provision:
                self.assertEqual(main(["--bundle","owner","--carrier","a.rar","--real","real.bin",
                    "--palette","palette.sap","--tw85-client-root","tw85"]),0)
                provision.assert_called_once()
            stream.flush()
            lines=raw.getvalue().decode("utf-8").splitlines()
            self.assertEqual(json.loads(lines[0]),result)
            self.assertEqual(lines[1],"扩展资源已验证并安装。")
        finally:
            stream.detach()
