"""Read the exact owner-local MAP09 archive; no original asset export."""
from __future__ import annotations
from hashlib import sha256, file_digest
from io import BytesIO
import json
from pathlib import Path
import struct
import zipfile
from PIL import Image

ARCHIVE = (46844444, "d84d0800dd600798769dfb7251a1d7816588ac061ccc27812ac64a37922d4a8a")
REPORT = (398220, "bff796baed613c0308162602038b4f3a23db55f689ac97b9d8f62547550ea193")
DAT_ARCHIVE = (1988312, "c079a1c25bfa11902b69c1f2839058d4fb20f025ef15c93f649f636c7e5f833a")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(raw):
    return len(raw), sha256(raw).hexdigest()


class Map09RuntimeSource:
    def __init__(self, path: Path):
        self._file = Path(path).open("rb")
        self._zip = self._dat = None
        self._last = None
        try:
            require((self._file.seek(0, 2), self._hash_file()) == ARCHIVE, "MAP09 archive identity")
            self._file.seek(0)
            self._zip = zipfile.ZipFile(self._file)
            require(len(self._zip.namelist()) == len(set(self._zip.namelist())) == 4195, "MAP09 inventory")
            raw = self._zip.read("scene-source-receipt.json")
            require(identity(raw) == REPORT, "MAP09 public receipt identity")
            report = json.loads(raw)
            raw = self._zip.read("private-image-source-records.json")
            require(sha256(raw).hexdigest() == report["private_image_source_records_sha256"], "MAP09 image receipt identity")
            self.records = json.loads(raw)
            self.maps = report["maps"]
            require(len(self.maps) == 691 and len(self.records) == 3496 and
                    set(self.records) == {str(x) for x in report["qualified_image_aliases"]}, "MAP09 qualified inventory")
            raw = self._zip.read("source-all-955-original-DAT.zip")
            require(identity(raw) == DAT_ARCHIVE, "MAP09 nested DAT archive identity")
            self._dat = zipfile.ZipFile(BytesIO(raw))
            require(len(self._dat.namelist()) == len(set(self._dat.namelist())) == 955, "MAP09 DAT inventory")
        except BaseException:
            self.close()
            raise

    def _hash_file(self):
        self._file.seek(0)
        return file_digest(self._file, "sha256").hexdigest()

    def close(self):
        for handle in (self._dat, self._zip, self._file):
            if handle is not None:
                handle.close()
        self._last = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def floor(self, floor_id):
        require(type(floor_id) is int and str(floor_id) in self.maps, "MAP09 floor not source-ready")
        if self._last is not None and self._last[0] == floor_id:
            return self._last[1]
        row = self.maps[str(floor_id)]
        raw = self._dat.read(f"{floor_id}.dat")
        require(identity(raw) == (row["source_bytes"], row["source_sha256"]), "MAP09 DAT identity")
        w,h = struct.unpack_from("<II", raw)
        require([w,h] == row["geometry"] and len(raw) == 8+6*w*h, "MAP09 DAT geometry")
        planes = tuple(struct.unpack_from(f"<{w*h}H", raw, 8+i*2*w*h) for i in range(3))
        value = (w,h,row["source_sha256"],planes)
        self._last = (floor_id,value)
        return value

    def verify_region(self, p):
        w,h,digest,planes = self.floor(p.floor_id)
        require((p.map_width,p.map_height,p.payload_sha256)==(w,h,digest), "MAP09 runtime source mismatch")
        require(0<=p.x1<=p.x2<w and 0<=p.y1<=p.y2<h, "MAP09 rectangle outside source")
        for expected, actual in zip(planes,(p.tile_ids,p.object_ids,p.event_ids)):
            values=tuple(expected[y*w+x] for y in range(p.y1,p.y2+1) for x in range(p.x1,p.x2+1))
            require(actual == values, "MAP09 runtime plane differs from exact DAT")

    def load(self, wanted):
        images, records = {}, {}
        for key in sorted(wanted):
            require(type(key) is int and str(key) in self.records, "MAP09 image not admitted")
            row = self.records[str(key)]
            raw = self._zip.read(f"tiles/{key}.png")
            require(sha256(raw).hexdigest() == row["candidate_PNG_sha256"], "MAP09 PNG identity")
            with Image.open(BytesIO(raw)) as image:
                rgba=image.convert("RGBA")
            require(rgba.size == (row["width"],row["height"]) and
                    sha256(rgba.tobytes()).hexdigest() == row["candidate_RGBA_sha256"], "MAP09 pixel identity")
            images[key]=rgba
            records[key]={k:row[k] for k in ("xoff","yoff","width","height")}
        return images,records,{}
