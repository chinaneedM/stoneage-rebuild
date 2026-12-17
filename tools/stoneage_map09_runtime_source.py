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
VILLAGE_ALL = (7596102, "b0082942b61e49c9daba7f0f992c420c3670b8b50342d0e495f98ad4e280a047")
VILLAGE_ALL_RECEIPT = "721d9c9a91b935f772323791b1e62942b7a67cb7b702835db388fba0d431436e"
VILLAGE_ALL_FLOORS = {
    "1000": ("ae6f98ca63de56431d63f5ce6471a0504171434dfe4e7c77e4f9ae98a305a789", [160,160],730,47),
    "2000": ("2dc49464ae468b0ef337024855314726bb6de46245d73cb78cdba7b32f72f4a4", [150,150],588,98),
    "3000": ("552334627965251e54e6fafa9802dbe4fc8da3d0f311a298c204f63da6f50c5f", [150,150],999,275),
    "4000": ("2982d3a725a535e83070f43fe6faeb2523a514652e5d10d87d839a1419e70929", [150,150],413,41),
}
VILLAGE_PINS = {
    "2000": {"geometry":[150,150],"sha256":"d75231434c69118a518a8d5dd34f266264b8551fe4f2d55a20cdfa11b46584b3"},
    "4000": {"geometry":[150,150],"sha256":"9d327505c74ccb27b62bcce7259be246c9c4a0477c6ee0fceb78f921e7a0dfa5"},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(raw):
    return len(raw), sha256(raw).hexdigest()


# Only the fourteen source-ready stable-lineage DATs missing from MAP04's
# original 955-member archive. Never use this as a fallback for a bad old pin.
LINEAGE_SUPPLEMENT_FLOORS = frozenset({
    119, 400, 701, 1100, 1300, 3021, 3400, 5540, 5561, 5581,
    6000, 7104, 10920, 21201,
})


class LineageDATSupplement:
    """Exact owner-local recovered25 DAT files, independently parsed on read."""
    def __init__(self, root, old_pins):
        from tools.stoneage_world_map_library import LINEAGE_REPORT_REF, parse_stable_later_map_manifest
        report = Path(__file__).resolve().parents[1] / LINEAGE_REPORT_REF
        manifest = parse_stable_later_map_manifest(report.read_text(encoding="utf-8"))
        self.rows = {r.floor_id: r for r in manifest.candidates if r.floor_id in LINEAGE_SUPPLEMENT_FLOORS}
        require(set(self.rows) == LINEAGE_SUPPLEMENT_FLOORS, "lineage supplement inventory")
        require(not any(r.path in old_pins for r in self.rows.values()), "lineage supplement overlaps old DAT pin")
        self.pins = {r.path: (r.byte_length, r.sha256) for r in self.rows.values()}
        root = Path(root)
        require(root.is_dir(), "lineage DAT directory missing")
        self.paths = {}
        for path in root.iterdir():
            key = path.name.casefold()
            if path.is_file() and key in self.pins:
                require(key not in self.paths, "duplicate lineage DAT path")
                self.paths[key] = path

    def read(self, floor_id):
        require(floor_id in self.rows, "lineage DAT outside supplement")
        row = self.rows[floor_id]
        require(row.path in self.paths, "lineage DAT file missing")
        raw = self.paths[row.path].read_bytes()
        require(identity(raw) == self.pins[row.path], "lineage DAT identity")
        w, h = struct.unpack_from("<II", raw)
        require((w, h) == (row.width, row.height) and len(raw) == 8 + 6*w*h,
                "lineage DAT geometry")
        planes = tuple(struct.unpack_from(f"<{w*h}H", raw, 8+i*2*w*h) for i in range(3))
        return w, h, row.sha256, planes


class Map09RuntimeSource:
    def __init__(self, path: Path, *, village_exit: Path | None = None, village1000: Path | None = None, village3000: Path | None = None, village_all: Path | None = None, world_gap: Path | None = None, client_dat_dir: Path | None = None):
        self._file = Path(path).open("rb")
        self._zip = self._dat = self._village = self._village1000 = self._village3000 = self._village_all = None
        self.partial_maps = {}
        self.village_records = {}
        self.village1000_records = {}
        self.village3000_records = {}
        self.village_all_records = {}
        self.full_server_image_inventory = {}
        self._last = None
        self._world_gap = None
        try:
            require(village_all is None or all(v is None for v in (village_exit,village1000,village3000)),
                    "choose combined village image supplement or legacy supplements")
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
            from tools.stoneage_map08_private_dat_batch import pinned
            self._all_dat_pins=pinned()
            require(set(self._dat.namelist())==set(self._all_dat_pins),
                    "MAP09 full DAT member identity")
            self._lineage_dat = LineageDATSupplement(client_dat_dir, self._all_dat_pins) if client_dat_dir is not None else None
            if village_exit is not None:
                self._open_village(village_exit)
            if village1000 is not None:
                require(village_exit is not None,"village1000 image supplement needs prior village pack")
                self._open_village1000(village1000)
            if village3000 is not None:
                require(village1000 is not None,"village3000 requires earlier supplements")
                self._open_village3000(village3000)
            if village_all is not None:
                self._open_village_all(village_all)
            if world_gap is not None:
                from tools.stoneage_map_world_gap_assets import GapAssets
                self._world_gap=GapAssets(world_gap)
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

    def _open_village_all(self,path):
        with Path(path).open("rb") as f:
            raw=f.read(VILLAGE_ALL[0]+1)
        require(identity(raw)==VILLAGE_ALL,"combined village archive identity")
        self._village_all=zipfile.ZipFile(BytesIO(raw))
        receipt=self._village_all.read("receipt.json")
        require(sha256(receipt).hexdigest()==VILLAGE_ALL_RECEIPT,"combined village receipt identity")
        r=json.loads(receipt)
        require(r["schema"]=="stoneage.map-world.four-village-complete-image-inventory.r1" and
                r["prior_archive_sha256"]=={"map09":ARCHIVE[1],"village-exit":VILLAGE_EXIT[1],
                    "village1000":VILLAGE1000[1],"village3000":VILLAGE3000[1]} and
                r["canonical_server_full_image_inventory_complete"] is True and
                r["native_renderer_verified"] is False and r["actual_full_floor_walk_verified"] is False and
                r["actual_runtime_joint_verified"] is False,"combined village evidence scope")
        records=r["bitmap_records"]
        require(len(records)==599==r["combined_alias_count"] and
                r["prior_supplement_alias_count"]==165 and r["new_alias_count"]==434 and
                not set(records)&self.records.keys(),"combined village alias inventory")
        require(len(self._village_all.namelist())==600 and set(self._village_all.namelist())==
                {"receipt.json",*(f"tiles/{k}.png" for k in records)},"combined village archive inventory")
        qualified={int(k) for k in self.records.keys()|records.keys()}
        require(len(qualified)==4095 and set(r["floors"])==set(VILLAGE_ALL_FLOORS),
                "combined village floor inventory")
        all_new=set()
        for floor,(digest,geometry,count,new_count) in VILLAGE_ALL_FLOORS.items():
            row=r["floors"][floor]
            keys=row["all_image_keys"];new=row["new_aliases"]
            require(row["server_sha256"]==digest and row["geometry"]==geometry and
                    row["distinct_image_keys"]==count==len(keys)==len(set(keys)) and
                    len(new)==new_count==len(set(new)) and set(new)<=set(keys) and
                    row["prior_qualified_count"]==count-new_count and
                    all(type(k) is int and k>99 for k in keys) and set(keys)<=qualified,
                    "combined village image coverage mismatch")
            all_new.update(new)
            self.full_server_image_inventory[int(floor)]=(digest,frozenset(keys))
        require(len(all_new)==434 and all_new<={int(k) for k in records},"combined village new alias union")
        self.village_all_records=records
        self.partial_maps={k:dict(source_bytes=8+6*v["geometry"][0]*v["geometry"][1],
                                  source_sha256=v["sha256"],geometry=v["geometry"])
                           for k,v in VILLAGE_PINS.items()}
        require(not set(self.partial_maps)&self.maps.keys(),"partial floor cannot replace full source")

    def has_full_server_image_inventory(self,floor,digest):
        row=getattr(self,"full_server_image_inventory",{}).get(floor)
        return row is not None and row[0]==digest

    def qualified_image_keys(self):
        return {int(k) for k in (self.records.keys()|getattr(self,"village_records",{}).keys()|
                                getattr(self,"village1000_records",{}).keys()|
                                getattr(self,"village3000_records",{}).keys()|
                                getattr(self,"village_all_records",{}).keys())} | set(getattr(getattr(self,"_world_gap",None),"records",{}))

    def later_visual_fallback_keys(self,wanted):
        # Match load() precedence; an existing earlier image always wins.
        gap=getattr(self,"_world_gap",None)
        if gap is None:return []
        earlier=set(self.records)|set(getattr(self,"village_records",{}))|set(getattr(self,"village1000_records",{}))|set(getattr(self,"village3000_records",{}))|set(getattr(self,"village_all_records",{}))
        return sorted(k for k in wanted if str(k) not in earlier and
                      gap.records.get(k,{}).get("source_kind")=="LATER_PC_TW85_VISUAL_FALLBACK_NOT_EARLY_EQUIVALENCE")

    def supplemental_dat_pin(self, floor_id):
        source = getattr(self, "_lineage_dat", None)
        name = f"{floor_id}.dat"
        return source.pins.get(name) if source is not None and name in source.paths else None

    def supports_partial_floor(self,floor_id):
        return type(floor_id) is int and str(floor_id) not in self.maps and (
            str(floor_id) in getattr(self,"partial_maps",{}) or
            f"{floor_id}.dat" in getattr(self,"_all_dat_pins",{}) or
            self.supplemental_dat_pin(floor_id) is not None)

    def _hash_file(self):
        self._file.seek(0)
        return file_digest(self._file, "sha256").hexdigest()

    def close(self):
        if getattr(self,"_world_gap",None) is not None:
            self._world_gap.close()
        for handle in (getattr(self,"_village_all",None),getattr(self,"_village3000",None),getattr(self,"_village1000",None),getattr(self,"_village",None),self._dat, self._zip, self._file):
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
        if row is None:row=getattr(self,"partial_maps",{}).get(str(floor_id))
        if row is None and f"{floor_id}.dat" not in getattr(self,"_all_dat_pins",{}):
            require(self.supplemental_dat_pin(floor_id) is not None, "MAP09 DAT source missing")
            value = self._lineage_dat.read(floor_id)
            self._last = (floor_id,value)
            return value
        raw = self._dat.read(f"{floor_id}.dat")
        expected=(row["source_bytes"],row["source_sha256"]) if row is not None else self._all_dat_pins[f"{floor_id}.dat"]
        require(identity(raw)==expected,"MAP09 DAT identity")
        w,h = struct.unpack_from("<II", raw)
        require(w>0 and h>0 and len(raw)==8+6*w*h and
                (row is None or [w,h]==row["geometry"]), "MAP09 DAT geometry")
        planes = tuple(struct.unpack_from(f"<{w*h}H", raw, 8+i*2*w*h) for i in range(3))
        value = (w,h,expected[1],planes)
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
            all_extra=getattr(self,"village_all_records",{})
            existing=str(key) in self.records or str(key) in extra or str(key) in extra1000 or str(key) in extra3000 or str(key) in all_extra
            gap=getattr(self,"_world_gap",None)
            if not existing and gap is not None and key in gap.records:
                images[key],records[key]=gap.load(key)
                continue
            require(existing,"MAP09 image not admitted")
            row=self.records.get(str(key))
            archive=self._zip
            if row is None and str(key) in extra:
                row=extra[str(key)]
                archive=self._village
            if row is None and str(key) in extra1000:
                row=extra1000[str(key)]
                archive=self._village1000
            if row is None and str(key) in extra3000:
                row=extra3000[str(key)]
                archive=self._village3000
            if row is None:
                row=all_extra[str(key)]
                archive=self._village_all
            raw = archive.read(f"tiles/{key}.png")
            require(sha256(raw).hexdigest() == row["candidate_PNG_sha256"], "MAP09 PNG identity")
            with Image.open(BytesIO(raw)) as image:
                rgba=image.convert("RGBA")
            require(rgba.size == (row["width"],row["height"]) and
                    sha256(rgba.tobytes()).hexdigest() == row["candidate_RGBA_sha256"], "MAP09 pixel identity")
            images[key]=rgba
            records[key]={k:row[k] for k in ("xoff","yoff","width","height")}
        return images,records,{}
