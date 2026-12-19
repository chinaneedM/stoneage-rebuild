"""Owner-local residual map image pack and verified readback.

No original data committed or uploaded. The pack is a visual resource bridge,
not an expanded game release. Trusted manifest hash comes from independent CI.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
import zipfile
from PIL import Image
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_residual_69_visual import run,ROOT,require

VISUAL="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-69-VISUAL-CI-20261219.json"
VISUAL_BLOB="ad6bdf551219421ef3a75b6228c173cfb60ee26d"
# Independent original-source CI: run 50506657961, job 155841632706.
ACCEPTED_MANIFEST_SHA256="2f7d5d0ca3b2390290e9eb624c2943ffcba96a13cfeea530a94d98b1bc76d33f"


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")


def manifest(records,scans,rows,late):
    require(len(rows)==69 and len(records)==5244 and len(late)==2524,"residual pack scope")
    require(set(records)==set().union(*(a for a,_ in scans.values())),"pixel coverage")
    return dict(schema="stoneage.map-world.residual-private-assets.r1",
                visual_receipt_blob=VISUAL_BLOB,selected_floor147_variant=None,
                records={str(k):{**{f:r[f] for f in ("width","height","xoff","yoff","indices_sha256",
                                                     "candidate_png_sha256")},
                                 "later_PC_fallback":k in late} for k,r in sorted(records.items())},
                layouts={r["layout"]:dict(floor=r["floor"],geometry=r["geometry"],
                    source_sha256=r["source_sha256"],source_kind=r["source_kind"],
                    event_plane_absent=r["event_plane_absent"],
                    aliases=sorted(scans[r["layout"]][0])) for r in rows})


def read_image(raw,record):
    require(digest(raw)==record["candidate_png_sha256"],"private PNG hash")
    with Image.open(BytesIO(raw)) as im:
        require(im.mode=="P" and im.size==(record["width"],record["height"]) and
                digest(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())==record["indices_sha256"],
                "private indexed pixel identity")
        return im.convert("RGBA")


class ResidualPrivateAssets:
    """Separate pack reader; cannot select a numeric floor147 by default."""
    def __init__(self,path,expected_manifest_sha256=ACCEPTED_MANIFEST_SHA256):
        self.archive=zipfile.ZipFile(path)
        try:
            raw=self.archive.read("manifest.json")
            require(digest(raw)==expected_manifest_sha256,"trusted manifest hash mismatch")
            m=json.loads(raw)
            require(canonical(m)==raw and m["schema"]=="stoneage.map-world.residual-private-assets.r1"
                    and m["visual_receipt_blob"]==VISUAL_BLOB and m["selected_floor147_variant"] is None,
                    "private manifest identity")
            self.records={int(k):v for k,v in m["records"].items()}
            self.layouts=m["layouts"]
            require(len(self.records)==5244 and len(self.layouts)==69 and
                    sum(r["later_PC_fallback"] for r in self.records.values())==2524,
                    "private manifest scope")
            require(set(self.records)==set().union(*(set(v["aliases"]) for v in self.layouts.values())),
                    "private layout alias coverage")
            names=self.archive.namelist()
            require(len(names)==len(set(names))==len(self.records)+1 and
                    set(names)=={"manifest.json",*(f"tiles/{k}.png" for k in self.records)},
                    "private archive inventory")
        except BaseException:
            self.archive.close()
            raise

    def close(self):
        self.archive.close()

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def load(self,layout,wanted):
        require(layout in self.layouts and set(wanted)<=set(self.layouts[layout]["aliases"]),
                "image request outside explicit layout scope")
        images={k:read_image(self.archive.read(f"tiles/{k}.png"),self.records[k]) for k in wanted}
        return images,{k:self.records[k] for k in wanted}

    def verify_all(self):
        for k,r in self.records.items():
            read_image(self.archive.read(f"tiles/{k}.png"),r)
        return len(self.records)


def export(client,server,adrn,real,palette,output,*,tw85_client_root=None):
    output=Path(output).resolve()
    require(not output.exists() and output!=ROOT and ROOT not in output.parents,
            "new private output outside repository required")
    accepted=json.loads(pinned(ROOT/VISUAL,VISUAL_BLOB))
    require(accepted["checks_passed"]==5 and accepted["job_id"]==155836835426,"accepted visual identity")
    captured={}
    created=False
    try:
        with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as archive:
            created=True
            def emit(records,pngs,scans,rows,late):
                m=manifest(records,scans,rows,late)
                raw=canonical(m)
                require(digest(raw)==ACCEPTED_MANIFEST_SHA256,"accepted manifest replay changed")
                captured.update(manifest_sha256=digest(raw),layout_count=len(m["layouts"]),
                                alias_count=len(m["records"]),later_alias_count=len(late))
                archive.writestr("manifest.json",raw)
                for k in sorted(pngs):
                    archive.writestr(f"tiles/{k}.png",pngs[k])
            result=run(client,server,adrn,real,palette,tw85_client_root=tw85_client_root,emit_assets=emit)
            require(result==accepted["result"],"accepted visual frames/source replay changed")
        with ResidualPrivateAssets(output) as pack:
            require(pack.verify_all()==captured["alias_count"],"private readback")
            for row in result["rows"]:
                require(pack.layouts[row["layout"]]["source_sha256"]==row["source_sha256"],
                        "private layout identity")
    except BaseException:
        if created:output.unlink(missing_ok=True)
        raise
    return dict(schema="stoneage.map-world.residual-private-assets-check.r1",**captured,
                frame_receipt_replayed=True,all_indexed_pixels_readback=True,
                selected_floor147_variant=None,production_bootstrap_changed=False,
                raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("client","server","adrn","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    p.add_argument("--output",type=Path,help="new owner-local ZIP, outside repository")
    a=p.parse_args()
    args=(a.client,a.server,a.adrn,a.real,a.palette)
    if a.output is not None:
        require(a.tw85_client_root is not None,"private export requires local later client")
        result=export(*args,a.output,tw85_client_root=a.tw85_client_root)
    else:
        with tempfile.TemporaryDirectory(prefix="stoneage-private-residual-") as temp:
            result=export(*args,Path(temp)/"assets.zip",tw85_client_root=a.tw85_client_root)
    print(json.dumps(result,sort_keys=True))
