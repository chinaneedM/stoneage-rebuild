"""Qualify excluded floor 40 against the existing recovered25 source contracts.

A static client collision candidate is not an admitted runtime map or a
native server movement verdict. This probe never changes topology or saves.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import struct

from tools.stoneage_client_hitmap_core import build_client_hit_map
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_gate_approaches import active_point
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_regional_transport_frontier import ROOT, WARP, pinned_json
from tools.stoneage_map_world_gap_assets import GapAssets
from tools.stoneage_recovered25_client_collision_provider import (
    _profile_from_recovered25_adrn, SEMANTIC_PROFILE,
)
from tools.stoneage_versioned_world_geometry_probe import (
    _parse_create_geometry, _template_functionsets, collect_server_map_ids,
)
from tools.stoneage_transport_usage_probe import iter_blocks

DAT_SHA = "3c62e11cba026ab27b212d7450ebdc9b73859bb7f3037657b2a6b70a8d3ec874"
INGRESS = {(31401,94,27,1,9), (31501,34,2,11,18),
           (31301,10,103,12,1), (6000,32,68,6,3)}
GATE = (10,9)
SCRIPT = "king/event69_9"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def collision_signatures(raw, keys):
    """Do not silently select the last conflicting collision attribute."""
    hits = defaultdict(set)
    counts = Counter()
    require(len(raw) % 80 == 0, "ADRN record alignment")
    for offset in range(0,len(raw),80):
        row = raw[offset:offset+80]
        alias = struct.unpack_from("<I", row,76)[0]
        if alias in keys:
            hits[alias].add((row[28],row[29],*struct.unpack_from("<Hh",row,30)))
            counts[alias] += 1
    return hits, counts


def local_frontier(hit, events, start, gate=GATE):
    """Bounded 8-way geometry screen only, blocking all indexed event cells."""
    def available(x,y):
        return (0 <= x < hit.width and 0 <= y < hit.height and
                (x,y) != gate and not hit.blocked_at(x,y) and
                (events[y*hit.width+x] & 0xfff) == 0)
    if not available(*start):
        return dict(start=list(start), start_plain_walkable=False, cells=0,
                    reaches_gate_neighbor=False)
    seen = {start}
    stack = [start]
    while stack:
        x,y = stack.pop()
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                q = x+dx,y+dy
                if q not in seen and available(*q):
                    seen.add(q)
                    stack.append(q)
    return dict(start=list(start), start_plain_walkable=True, cells=len(seen),
                reaches_gate_neighbor=any(max(abs(x-gate[0]),abs(y-gate[1]))==1
                                          for x,y in seen))


def audit(dat, adrn, npc, server, gap):
    raw = dat.read_bytes()
    require(len(raw)==2408 and sha256(raw).hexdigest()==DAT_SHA, "floor 40 DAT identity")
    w,h,t,p,e = parse_dat(dat)
    require((w,h)==(20,20) and len(t)==len(p)==len(e)==400, "floor 40 geometry")
    planes = struct.unpack_from("<1200H",raw,8)
    require(tuple(t)+tuple(p)+tuple(e)==planes, "independent DAT read mismatch")
    excluded = json.loads(pinned(ROOT/"STONEAGE-MAP09-264-EXCLUDED-SOURCE-GAPS-R1.json",
                                "bbfe6bfa894dc8ca234ea47992d699c619731135"))
    require(excluded["excluded_maps"]["40.dat"]["source_sha256"]==DAT_SHA
            and (list(t)+list(p)).count(15999)==7, "excluded alias receipt drift")
    base = json.loads(pinned(ROOT/"STONEAGE-MAP09-691-SOURCE-READY-SCENES-R1.json", "137580e7c25aadf3d679b6ebfb5080b79912cc4f"))
    reader = GapAssets(gap)
    try:
        require(15999 in reader.records, "equivalent image not available")
        reader.load(15999)
        visual_keys = {v for v in list(t)+list(p) if v>99}
        missing_visual = sorted(visual_keys - set(map(int,base["qualified_image_aliases"])) - set(reader.records))
    finally:
        reader.close()
    profile = _profile_from_recovered25_adrn(adrn)
    keys = {v for v in list(t)+list(p) if v>99 or 60<=v<=79}
    sigs,counts = collision_signatures(adrn.read_bytes(), keys)
    absent = sorted(keys - set(sigs))
    conflicts = sorted(k for k in keys if len(sigs.get(k,()))>1)
    hit = None
    if not absent and not conflicts:
        hit = build_client_hit_map(width=w,height=h,tile=t,parts=p,event=e,profile=profile)
    ids,_ = collect_server_map_ids(server)
    # Header membership does not establish full payload or layer identity.
    _,warps = _parse_create_geometry(npc, {40}|{v[0] for v in INGRESS})
    inbound = {(r.source_floor,r.source_rect[0],r.source_rect[1],r.destination_x,r.destination_y)
               for r in warps if r.destination_floor==40 and r.source_floor!=40
               and r.source_is_single_cell and not r.conditional_time}
    require(INGRESS<=inbound, "four quarantined ingress records not reproduced")
    rows = char_index()
    rec, = (r for r in rows["create_rows"] if r[5]==40 and any(x[0]==SCRIPT for x in r[15]))
    ref, = (r for r in pinned_json(WARP)["source_create_references"]
            if r["original_source_script_path"]==SCRIPT and r["floor_id"]==40)
    create = npc / rec[0]
    c = create.read_bytes()
    s = (npc/SCRIPT).read_bytes()
    require(sha256(c).hexdigest()==ref["source_create_sha256"] and
            sha256(c[rec[2]:rec[3]]).hexdigest()==rec[4] and
            sha256(s).hexdigest()==ref["original_source_script_sha256"], "floor 40 gate source drift")
    point = active_point(iter_blocks(create),_template_functionsets(npc),rec,SCRIPT,b"warpman")
    require(point is not None and (point.floor_id,point.x,point.y)==(40,*GATE), "gate placement drift")
    segs = [r for r in pinned_json(WARP)["source_control_segments"] if r["script_path"]==SCRIPT
            and r["source_warp_coordinate_triples"]]
    require(len(segs)==2 and all(r["source_warp_coordinate_triples"]==[[30621,25,22]]
                                 for r in segs), "gate branch target drift")
    return dict(schema="stoneage.map-world.floor40-qualification.r1",
                dat_sha256=DAT_SHA, geometry=[w,h], cells=w*h,
                event_low_counts=dict(Counter(v&0xfff for v in e)),
                plane_sha256=[sha256(raw[8+i*800:8+(i+1)*800]).hexdigest() for i in range(3)],
                visual_aliases=len(visual_keys), missing_visual_aliases=missing_visual,
                equivalent_alias_15999_readback=True,
                collision_aliases=len(keys), unresolved_collision_aliases=absent,
                conflicting_collision_aliases=conflicts,
                duplicate_collision_aliases=sorted(k for k in counts if counts[k]>1),
                client_collision_candidate=hit is not None, collision_semantics=SEMANTIC_PROFILE,
                hit_counts=dict(Counter(hit.cells)) if hit else None,
                hit_sha256=sha256(bytes(hit.cells)).hexdigest() if hit else None,
                landing_geometry=[local_frontier(hit,e,(x,y)) for x,y in sorted({v[3:] for v in INGRESS})] if hit else [],
                raw_inbound=sorted(inbound), gate_position=[40,*GATE],
                indexed_gate_target=[30621,25,22], indexed_gate_branch_count=2,
                matching_server_header_id=40 in ids, native_collision_verified=False,
                active_topology_changed=False, new_arrival_ids=[], raw_assets_published=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("dat","adrn","npc","server","gap"):
        parser.add_argument("--"+name,type=Path,required=True)
    a=parser.parse_args()
    print(json.dumps(audit(a.dat,a.adrn,a.npc,a.server,a.gap),sort_keys=True))
