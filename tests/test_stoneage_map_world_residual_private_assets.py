from unittest import TestCase
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from PIL import Image
from tools.stoneage_map_world_residual_private_assets import read_image,digest,canonical,ResidualPrivateAssets,ACCEPTED_MANIFEST_SHA256

class ResidualPrivateAssetsTests(TestCase):
    def test_pixel_hash_and_indexed_readback(self):
        im=Image.new("P",(2,2));im.putpalette([v for i in range(256) for v in (i,255-i,i//2)]);im.putdata([1,2,3,4])
        raw=BytesIO();im.save(raw,format="PNG",bits=8);raw=raw.getvalue()
        r=dict(width=2,height=2,candidate_png_sha256=digest(raw),
               indices_sha256=digest(bytes([3,4,1,2])))
        self.assertEqual(read_image(raw,r).size,(2,2))
        with self.assertRaisesRegex(ValueError,"PNG hash"):
            read_image(raw+b"x",r)
        r["indices_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"indexed pixel identity"):
            read_image(raw,r)

    def test_manifest_encoding_stable(self):
        self.assertEqual(canonical({"b":1,"a":2}),b'{"a":2,"b":1}')

    def test_default_reader_refuses_self_consistent_untrusted_manifest(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"wrong.zip"
            raw=canonical({"schema":"stoneage.map-world.residual-private-assets.r1"})
            self.assertNotEqual(digest(raw),ACCEPTED_MANIFEST_SHA256)
            with ZipFile(path,"w") as pack:
                pack.writestr("manifest.json",raw)
            with self.assertRaisesRegex(ValueError,"trusted manifest hash mismatch"):
                ResidualPrivateAssets(path)
