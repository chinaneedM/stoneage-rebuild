"""Pinned derived metadata for explicit owner-local observation modes."""
from pathlib import Path
from hashlib import sha1,sha256
ROOT=Path(__file__).resolve().parents[1]
PINS={
    "research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-IDENTITY-CI-20261220.json":"13e19548057033bb6bc9be0f107f276c4983a5a1",
    "research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-226-OBSERVATION-INDEX-20261220.json":"52228a3b37e0c17ab024f741c168315862c0801c",
    "research/recovered/STONEAGE-MAP-WORLD-CROSS-VERSION-ORIGINAL-TEN-CI-20261220.json":"ac4fbdf179bd2d932129545344f1db987701be68",
    "research/recovered/tw10-resource-metadata/COLLISION-ATTR-R1.tsv.gz":"717345308a1c2d2d5bcd32338f2c9a016de9ab02",
}
def observation_metadata(root=ROOT):
    out={}
    for name,pin in PINS.items():
        raw=(Path(root)/name).read_bytes()
        if sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=pin:
            raise ValueError("observation metadata drift: "+name)
        out[name]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    return out
