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


VILLAGE_EXIT = (387808, "a13f59ea61160db82013fedf146af2602168be4487deedfad27f790cf217a899")
VILLAGE_RECEIPT = "0340ac4fb9501d3ddcfd2eb69bb4ad56deacc912aa9efae2265e9d08aefaf7ed"
VILLAGE1000 = (311692, "9a3f64d5ace0dd6ec14128d2497f242c201249b3de3c3f4d4cc95e7f11b8cbe1")
VILLAGE3000 = (533228, "468432d4273a3b1db513bac81537c1666732620090420fefe3dc0a7f3946f980")
VILLAGE3000_RECEIPT = "4458aee03bc6c2719115aa2473d299d800a6013e7534a4da7f6b09a2ab4f0beb"
VILLAGE1000_RECEIPT = "da3390521f74ceacb21a27862999dda41b7dbcd7f19c15ba445b984343c88db0"
VILLAGE_PINS = {
    "2000": {"geometry":[150,150],"sha256":"d75231434c69118a518a8d5dd34f266264b8551fe4f2d55a20cdfa11b46584b3"},
    "4000": {"geometry":[150,150],"sha256":"9d327505c74ccb27b62bcce7259be246c9c4a0477c6ee0fceb78f921e7a0dfa5"},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(raw):
    return len(raw), sha256(raw).hexdigest()


class Map09RuntimeSource:
    def __init__(self, path: Path, *, village_exit: Path | None = None, village1000: Path | None = None, village3000: Path | None = None):
        self._file = Path(path).open("rb")
        self._zip = self._dat = self._village = self._village1000 = self._village3000 = None
        self.partial_maps = {}
        self.village_records = {}
        self.village1000_records = {}
        self.village3000_records = {}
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
            if village_exit is not None:
                self._open_village(village_exit)
            if village1000 is not None:
                require(village_exit is not None,"village1000 image supplement needs prior village pack")
                self._open_village1000(village1000)
            if village3000 is not None:
                require(village1000 is not None,"village3000 requires earlier supplements")
                self._open_village3000(village3000)
        except BaseException:
            self.close()
            raise

    def _open_village(self,path):
        with Path(path).open("rb") as f:
            raw=f.read(VILLAGE_EXIT[0]+1)
        require(identity(raw)==VILLAGE_EXIT,"village exit archive identity")
        self._village=zipfile.ZipFile(BytesIO(raw))
        receipt=self._village.read("receipt.json")
        require(sha256(receipt).hexdigest()==VILLAGE_RECEIPT,"village exit receipt identity")
        r=json.loads(receipt)
        require(r["schema"]=="stoneage.map-world.village-exit-source-preflight.r1"
                and r["map09_archive_sha256"]==ARCHIVE[1] and r["floor_pins"]==VILLAGE_PINS
                and r["full_floor_admission"] is False and r["actual_warp_execution"] is False
                and r["native_rendering_verified"] is False,"village exit scope")
        records=r["new_bitmap_records"]
        require(len(records)==27 and not set(records)&self.records.keys(),"village exit image inventory")
        require(len(self._village.namelist())==28 and set(self._village.namelist())==
                {"receipt.json",*(f"tiles/{k}.png" for k in records)},"village exit archive members")
        self.partial_maps={k:dict(source_bytes=8+6*v["geometry"][0]*v["geometry"][1],
                                  source_sha256=v["sha256"],geometry=v["geometry"])
                           for k,v in VILLAGE_PINS.items()}
        require(not set(self.partial_maps)&self.maps.keys(),"partial floor cannot replace full source")
        self.village_records=records

    def _open_village1000(self,path):
        with Path(path).open("rb") as f:
            raw=f.read(VILLAGE1000[0]+1)
        require(identity(raw)==VILLAGE1000,"village1000 archive identity")
        self._village1000=zipfile.ZipFile(BytesIO(raw))
        receipt=self._village1000.read("receipt.json")
        require(sha256(receipt).hexdigest()==VILLAGE1000_RECEIPT,"village1000 receipt identity")
        r=json.loads(receipt)
        require(r["schema"]=="stoneage.map-world.village1000-client-visual-reference.r1" and
                r["source_archive_sha256"]["base"]==ARCHIVE[1] and
                r["source_archive_sha256"]["previous"]==VILLAGE_EXIT[1] and
                r["canonical_server_region_verified"] is False and r["full_floor_admission"] is False,
                "village1000 reference scope")
        require(identity(self._village1000.read("source/1000.dat"))==
                (153608,"94b19cb59d72b7b48da70d2741ba68516caad970297fd48ed11ef720fa3ea97e"),
                "village1000 source DAT identity")
        records=r["new_bitmap_records"]
        require(len(records)==11 and not set(records)&(self.records.keys()|self.village_records.keys()),
                "village1000 alias overlap")
        require(len(self._village1000.namelist())==13 and set(self._village1000.namelist())==
                {"receipt.json","source/1000.dat",*(f"tiles/{k}.png" for k in records)},
                "village1000 archive inventory")
        self.village1000_records=records

    def _open_village3000(self,path):
        with Path(path).open("rb") as f:
            raw=f.read(VILLAGE3000[0]+1)
        require(identity(raw)==VILLAGE3000,"village3000 archive identity")
        self._village3000=zipfile.ZipFile(BytesIO(raw))
        receipt=self._village3000.read("receipt.json")
        require(sha256(receipt).hexdigest()==VILLAGE3000_RECEIPT,"village3000 receipt identity")
        r=json.loads(receipt)
        require(r["schema"]=="stoneage.map-world.village3000-image-source.r1" and
                r["source_run_id"]==49528895085 and r["source_job_id"]==152487642877 and
                r["native_rendering_verified"] is False and r["full_floor_admission"] is False and
                r["actual_private_runtime_verified"] is False,"village3000 source scope")
        records=r["new_bitmap_records"]
        require(len(records)==127 and set(records)=={str(k) for k in r["required_new_aliases"]} and
                not set(records)&{str(k) for k in self.qualified_image_keys()},"village3000 alias inventory")
        require(len(self._village3000.namelist())==128 and set(self._village3000.namelist())==
                {"receipt.json",*(f"tiles/{k}.png" for k in records)},"village3000 archive members")
        self.village3000_records=records

    def qualified_image_keys(self):
        return {int(k) for k in (self.records.keys()|getattr(self,"village_records",{}).keys()|
                                getattr(self,"village1000_records",{}).keys()|
                                getattr(self,"village3000_records",{}).keys())}

    def supports_partial_floor(self,floor_id):
        return type(floor_id) is int and str(floor_id) in getattr(self,"partial_maps",{})

    def _hash_file(self):
        self._file.seek(0)
        return file_digest(self._file, "sha256").hexdigest()

    def close(self):
        for handle in (getattr(self,"_village3000",None),getattr(self,"_village1000",None),getattr(self,"_village",None),self._dat, self._zip, self._file):
            if handle is not None:
                handle.close()
        self._last = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def floor(self, floor_id):
        require(type(floor_id) is int and (str(floor_id) in self.maps or
                self.supports_partial_floor(floor_id)), "MAP09 floor not source-ready")
        if self._last is not None and self._last[0] == floor_id:
            return self._last[1]
        row = self.maps.get(str(floor_id))
        if row is None:row=self.partial_maps[str(floor_id)]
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
        if self.supports_partial_floor(p.floor_id):
            # Per-viewport qualification, never full-floor admission.
            admitted={str(k) for k in self.qualified_image_keys()}
            require(all(str(k) in admitted for plane in (p.tile_ids,p.object_ids) for k in plane if k>99),
                    "village exit viewport has an unqualified image")

    def load(self, wanted):
        images, records = {}, {}
        for key in sorted(wanted):
            require(type(key) is int, "MAP09 image not admitted")
            extra=getattr(self,"village_records",{})
            extra1000=getattr(self,"village1000_records",{})
            extra3000=getattr(self,"village3000_records",{})
            require(str(key) in self.records or str(key) in extra or str(key) in extra1000 or str(key) in extra3000,"MAP09 image not admitted")
            row=self.records.get(str(key))
            archive=self._zip
            if row is None and str(key) in extra:
                row=extra[str(key)]
                archive=self._village
            if row is None and str(key) in extra1000:
                row=extra1000[str(key)]
                archive=self._village1000
            if row is None:
                row=extra3000[str(key)]
                archive=self._village3000
            raw = archive.read(f"tiles/{key}.png")
            require(sha256(raw).hexdigest() == row["candidate_PNG_sha256"], "MAP09 PNG identity")
            with Image.open(BytesIO(raw)) as image:
                rgba=image.convert("RGBA")
            require(rgba.size == (row["width"],row["height"]) and
                    sha256(rgba.tobytes()).hexdigest() == row["candidate_RGBA_sha256"], "MAP09 pixel identity")
            images[key]=rgba
            records[key]={k:row[k] for k in ("xoff","yoff","width","height")}
        return images,records,{}
