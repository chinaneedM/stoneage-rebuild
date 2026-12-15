"""Owner-local Taiwan 1.0 UI preview art; no original artwork in public Git.

The admitted pack is derived from verified ADRN/REAL, initial Palet_0 and
row reversal. Pair colors and current button state mapping are a reference
presentation choice, not a verified native state machine.
"""
import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from PIL import Image

PACK_SHA256="6c7971dfdec178993af6fce5ec8be8f4620ac09d2e36d53dfc13683d7490a77f"
PACK_R2_SHA256="e91de7e44a524262eb83369c89232939c3be2045fffa9626445864a71a331108"
MENU_IDS=tuple(range(9249,9263))
DIMENSIONS={9200:(248,240),**{n:(92 if n<9261 else 88,24) for n in MENU_IDS}}

def load_classic_ui(path):
    raw=Path(path).read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest==PACK_SHA256:
        dimensions=DIMENSIONS
    elif digest==PACK_R2_SHA256:
        dimensions={**DIMENSIONS,9192:(272,360)}
    else:
        raise ValueError("原版界面素材包校验失败")
    result={}
    with ZipFile(BytesIO(raw)) as z:
        if sorted(z.namelist())!=sorted(f"{n}.png" for n in dimensions):
            raise ValueError("原版界面素材包目录不符")
        for n,size in dimensions.items():
            with Image.open(BytesIO(z.read(f"{n}.png"))) as image:
                if image.format!="PNG" or image.mode!="RGB" or image.size!=size:
                    raise ValueError("原版界面素材尺寸或格式不符")
                image.load()
                result[n]=image.copy()
    return result
