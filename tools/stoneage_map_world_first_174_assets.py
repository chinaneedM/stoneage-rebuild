"""Private resource bridge for the first 174 accepted expansion floors.

Replays all previously accepted sample frames from the actual preserved sources.
Only source-qualified PC pixels enter this pack; no runtime topology is changed.
"""
import argparse
import json
from pathlib import Path
import tempfile
import zipfile
from tools.stoneage_map_world_inventory_audit import dat_inventory, server_hashes, require, unique
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_residual_69_visual import select_pixels, replay_later
from tools.stoneage_map_world_residual_private_assets import canonical, digest, read_image
from tools.stoneage_map_world_twenty_visual_candidate import region
from tools.stoneage_map_world_server_residual_visual import server_region
from tools.stoneage_map_world_owner_visual_acceptance import sample_positions
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_map_world_gap_assets import verify_equivalent
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_server_static_map import parse_ls2map

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="stoneage.map-world.first-174-private-assets.r1"
# Independent source replay: run 50507720515, job 155844883162.
ACCEPTED_MANIFEST_SHA256="096d3c8c9f540981a8d6887393d229ba94a9dbaa2cb8d6df2229e91a9435a538"
PINS={
    "TWENTY-VISUAL":("987ebf4d38ab2ed6384d8250efad2ab758956ea2",5,155777627359),
    "FIVE-RESIDUAL-VISUAL":("f58eb264f842beb7224d6ca83c46cf23ee66534e",5,155826518626),
    "MIXED-101-VISUAL":("0bf5a28ed69628de1ffc99280fdf241136906e17",6,155797428715),
    "SERVER-RESIDUAL-VISUAL":("cc711d58d734ac232485ecd3fbeceba8f897ee56",5,155830576825),
    "TW85-155-PIXELS":("51e1ad176c5206875479e707af9dcd31b2705a10",5,155775964311),
}


def receipt(key):
    blob,checks,job=PINS[key]
    q=json.loads(pinned(ROOT/f"research/recovered/STONEAGE-MAP-WORLD-{key}-CI-20261219.json",blob))
    require(q["checks_passed"]==checks and q["job_id"]==job,"receipt identity")
    return q["result"]


def accepted_rows():
    early=receipt("TWENTY-VISUAL")["rows"]
    five=receipt("FIVE-RESIDUAL-VISUAL")["visual"]["rows"]
    mixed=receipt("MIXED-101-VISUAL")["rows"]
    server=[r for r in receipt("SERVER-RESIDUAL-VISUAL")["rows"] if r["sample_frames"]]
    require(tuple(map(len,(early,five,mixed,server)))==(20,5,101,48),"accepted partition")
    rows=early+five+mixed+server
    require(len({r["floor"] for r in rows})==174 and all(r["floor"]!=147 for r in rows),
            "unique floor scope")
    require(all(r["sample_frames"] and not r.get("missing_pixels") and
                not r.get("missing_same_source_pixels") and not r.get("missing_visual_aliases")
                for r in rows),"incomplete accepted visual rows")
    require(sum(len(r["sample_frames"]) for r in rows)==457,"sample frame scope")
    late=receipt("TW85-155-PIXELS")["rows"]
    require(len(late)==155 and all(r["unique_strict_later_pixel_candidate"] and
                len(r["candidates"])==1 for r in late),"late pixel qualification")
    refs={r["alias"]:r["candidates"][0] for r in late}
    require(set(refs)==set().union(*(set(r["late_visual_aliases"]) for r in mixed)),
            "exact late scope")
    return rows,refs


def sources(rows,client,server):
    dat,_,_,_=dat_inventory()
    hashes=server_hashes()
    paths=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    spaths=unique((p.relative_to(server).as_posix().casefold(),p)
                  for p in server.rglob("*") if p.is_file())
    for r in rows:
        f=r["floor"]; expected=r["source_sha256"]
        if "server_path" in r:
            name=r["server_path"]
            raw=spaths[name].read_bytes()
            require(digest(raw)==expected==hashes[name],"server identity")
            m=parse_ls2map(raw)
            require(m.floor_id==f,"server floor")
            w,h,t,p,e=m.width,m.height,m.tile_ids,m.object_ids,None
            key="LS2MAP/"+name
        else:
            path=paths[f"{f}.dat"];raw=path.read_bytes()
            size,sha,_,geometry=dat[f]
            require((len(raw),digest(raw))==(size,sha) and sha==expected and
                    geometry==r["geometry"],"DAT identity")
            w,h,t,p,e=parse_dat(path);m=None
            key=f"DAT/{f}"
        require([w,h]==r["geometry"] and len(t)==len(p)==w*h and
                (e is None or len(e)==w*h),"layout geometry")
        keys,positions,_=sample_positions(w,h,t,p)
        gaps=set(r.get("late_visual_aliases",[]))
        if gaps:
            hit=next((i for plane in (t,p) for i,k in enumerate(plane) if k in gaps),None)
            require(hit is not None,"late alias location")
            positions=sorted(set(positions)|{(hit%w,hit//w)})
        require([list(v) for v in positions]==[s["center"] for s in r["sample_frames"]],
                "accepted sample positions")
        if "visual_aliases" in r:
            require(len(keys)==r["visual_aliases"],"accepted alias count")
        yield key,r,w,h,tuple(t),tuple(p),None if e is None else tuple(e),m,set(keys)


class First174Assets:
    def __init__(self,path,expected_manifest_sha256=ACCEPTED_MANIFEST_SHA256):
        self.archive=zipfile.ZipFile(path)
        try:
            raw=self.archive.read("manifest.json")
            require(digest(raw)==expected_manifest_sha256,"trusted manifest hash mismatch")
            manifest=json.loads(raw)
            require(canonical(manifest)==raw and manifest["schema"]==SCHEMA and
                    manifest["source_receipts"]=={k:v[0] for k,v in PINS.items()},
                    "manifest source identity")
            self.records={int(k):v for k,v in manifest["records"].items()}
            self.layouts=manifest["layouts"]
            require(len(self.layouts)==174 and len({r["floor"] for r in self.layouts.values()})==174
                    and all(r["floor"]!=147 for r in self.layouts.values())
                    and sum(r["later_PC_fallback"] for r in self.records.values())==155,
                    "manifest scope")
            require(set(self.records)==set().union(*(set(r["aliases"]) for r in self.layouts.values())),
                    "layout coverage")
            names=self.archive.namelist()
            require(len(names)==len(set(names)) and
                    set(names)=={"manifest.json",*(f"tiles/{k}.png" for k in self.records)},
                    "archive inventory")
        except BaseException:
            self.archive.close()
            raise

    def __enter__(self):return self
    def __exit__(self,*args):self.archive.close()

    def load(self,layout,wanted):
        require(layout in self.layouts and set(wanted)<=set(self.layouts[layout]["aliases"]),
                "image request outside explicit layout scope")
        return ({k:read_image(self.archive.read(f"tiles/{k}.png"),self.records[k]) for k in wanted},
                {k:self.records[k] for k in wanted})

    def verify_all(self):
        for k,r in self.records.items():
            read_image(self.archive.read(f"tiles/{k}.png"),r)
        return len(self.records)


def export(client,server,adrn,real,palette,output,*,tw85_client_root=None):
    output=Path(output).resolve()
    require(not output.exists() and output!=ROOT and ROOT not in output.parents,
            "new private output outside repository required")
    rows,refs=accepted_rows()
    floors=list(sources(rows,client,server))
    wanted=set().union(*(f[-1] for f in floors))
    requests=[dict(floor_id=r["floor"],missing_image_aliases=sorted(keys),
                   client_crosswalk_required=False) for _,r,*_,keys in floors]
    pngs={}
    early=verify_missing_images(dict(missing_distinct_aliases=len(wanted),visual_gap_details=requests),
        adrn,real,palette,emit_png=lambda k,p:pngs.__setitem__(k,p))
    records={r["alias"]:r for r in early["records"] if r["status"]=="strict"}
    extra={}
    eq=verify_equivalent(adrn,real,palette,emit_png=lambda k,p:extra.__setitem__(k,p))
    equivalent=wanted&set(eq)
    late=select_pixels(wanted,early["records"],set(records),equivalent,set(refs))
    require(late==set(refs),"exact late union")
    for k in equivalent:records[k]=eq[k];pngs[k]=extra[k]
    records.update(replay_later(refs,lambda k,p:pngs.__setitem__(k,p),client_root=tw85_client_root))
    require(set(records)==set(pngs)==wanted,"complete pixel coverage")
    layouts={};frames=0
    for key,r,w,h,t,p,e,m,keys in floors:
        f=r["floor"];sha=r["source_sha256"]
        require(keys&late==set(r.get("late_visual_aliases",[])),"per-layout fallback scope")
        for sample in r["sample_frames"]:
            x,y=sample["center"]
            view=server_region(m,x,y) if m is not None else region(f,w,h,t,p,e,sha,x,y)
            pos=placements(view);used={v["image_key"] for v in pos}
            images={k:read_image(pngs[k],records[k]) for k in used}
            frame=render(images,records,pos,False,True,False,[320-(x+y)*32,240-(y-x)*24],(640,480))
            require(frame.size==(640,480) and len(pos)==sample["drawn_positions"] and
                    digest(frame.tobytes())==sample["frame_sha256"],"accepted frame replay")
            if "late_aliases" in sample:
                require(sorted(used&late)==sample["late_aliases"],"sample late scope")
            frames+=1
        layouts[key]=dict(floor=f,geometry=[w,h],source_sha256=sha,
                          source_kind="LS2MAP" if m is not None else "DAT",
                          event_plane_absent=e is None,aliases=sorted(keys))
    require(len(layouts)==174 and frames==457,"replay extent")
    manifest=dict(schema=SCHEMA,source_receipts={k:v[0] for k,v in PINS.items()},
        layouts=layouts,records={str(k):{**{f:r[f] for f in ("width","height","xoff","yoff",
             "indices_sha256","candidate_png_sha256")},"later_PC_fallback":k in late}
             for k,r in sorted(records.items())})
    raw=canonical(manifest);sha=digest(raw)
    require(sha==ACCEPTED_MANIFEST_SHA256,"accepted manifest replay changed")
    created=False
    try:
        with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as pack:
            created=True;pack.writestr("manifest.json",raw)
            for k in sorted(pngs):pack.writestr(f"tiles/{k}.png",pngs[k])
        with First174Assets(output) as pack:
            require(pack.verify_all()==len(wanted),"all indexed PNG readback")
    except BaseException:
        if created:output.unlink(missing_ok=True)
        raise
    return dict(schema="stoneage.map-world.first-174-private-assets-check.r1",
                layout_count=len(layouts),alias_count=len(wanted),later_alias_count=len(late),
                sample_frames_replayed=frames,manifest_sha256=sha,all_indexed_pixels_readback=True,
                production_topology_changed=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("client","server","adrn","real","palette"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    p.add_argument("--output",type=Path)
    a=p.parse_args();args=(a.client,a.server,a.adrn,a.real,a.palette)
    if a.output is not None:
        require(a.tw85_client_root is not None,"private export requires local later client")
        result=export(*args,a.output,tw85_client_root=a.tw85_client_root)
    else:
        with tempfile.TemporaryDirectory(prefix="stoneage-first-174-") as temp:
            result=export(*args,Path(temp)/"assets.zip",tw85_client_root=a.tw85_client_root)
    print(json.dumps(result,sort_keys=True))
