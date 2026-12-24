"""Qualify every original random-region coordinate on the unified map stack.

Original rand import identity is read from the PE32 table. Local movement
qualification is deliberately separate from the native MAP_walkAbleFromPoint
call. No spawn, no RNG execution, no modification of live occupancy or saves.
"""
from collections import Counter
from hashlib import sha256
import json,struct
from pathlib import Path
from tools.stoneage_character_npc_generation_time_gate_replay import source,EXE_BYTES,EXE_EXPECTED_SHA,sections
from tools.stoneage_character_npc_template_registration import va_bytes
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_character_npc_visual_layer import exact,GRAPHICS_BYTES,GRAPHICS_SHA

IAT=0x2032334
RAND=0x55b030
DIRECTIONS=((1,0),(-1,0),(0,1),(0,-1))

def digest(raw):return sha256(raw).hexdigest()

def import_binding(raw):
    base,pieces=sections(raw)
    pe,=struct.unpack_from("<I",raw,0x3c)
    require(raw[pe:pe+4]==b"PE\0\0","exact PE signature")
    opt=pe+24
    require(struct.unpack_from("<H",raw,opt)[0]==0x10b and struct.unpack_from("<I",raw,opt+28)[0]==base,"original PE32 image base")
    import_rva,size=struct.unpack_from("<II",raw,opt+104)
    require(import_rva and 20<=size<=0x100000,"bounded import directory")
    def read(rva,n):
        b=va_bytes(raw,base,pieces,base+rva,n)
        require(b is not None and len(b)==n,"original import bytes")
        return b
    def cstr(rva):
        out=bytearray()
        for i in range(256):
            b=read(rva+i,1)
            if b==b"\0":return out.decode("ascii","strict")
            out.extend(b)
        raise ValueError("unbounded import string")
    matches=[]
    for i in range(min(size//20+1,4096)):
        desc=read(import_rva+i*20,20)
        if not any(desc):break
        lookup,_,_,name,first=struct.unpack("<5I",desc)
        require(name and first,"complete import descriptor")
        slot=IAT-base-first
        if slot<0 or slot%4:continue
        table=lookup or first
        # Count actual thunk extent, not just an arithmetic slot match.
        for n in range(16384):
            v,=struct.unpack("<I",read(table+4*n,4))
            if not v:break
            if n*4!=slot:continue
            require(not v&0x80000000,"named rand import")
            hint,=struct.unpack("<H",read(v,2))
            matches.append(dict(dll=cstr(name),symbol=cstr(v+2),hint=hint,iat_va=IAT))
            break
        else:raise ValueError("unbounded thunk table")
    require(len(matches)==1 and matches[0]["symbol"].lower()=="rand","exact original rand IAT binding")
    thunk=va_bytes(raw,base,pieces,RAND,6)
    require(thunk==b"\xff\x25"+struct.pack("<I",IAT),"same original import jump")
    return matches[0]

def classify(p,topology,registry,router,reserved):
    if not topology.is_valid_position(p):return "OUTSIDE_TOPOLOGY"
    if p in reserved:return "RESERVED"
    if topology.active_warp_at(p) is not None:return "ACTIVE_WARP"
    if registry.query(p).objects:return "OCCUPIED"
    for dx,dy in DIRECTIONS:
        if min(p.x+dx,p.y+dy)<0:continue
        q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
        if not topology.is_valid_position(q) or q in reserved or topology.active_warp_at(q) is not None or registry.query(q).objects:continue
        if router.routed_step_verdict(origin=q,destination=p).decision.allowed and router.routed_step_verdict(origin=p,destination=q).decision.allowed:
            return "LOCAL_RECIPROCAL_ENTRY"
    return "NO_LOCAL_RECIPROCAL_ENTRY"

def graphic_status(pack,graphic,direction):
    base=exact(pack.archive.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA)
    lanes=[("BASE",base["rows"])]
    if pack.generation_graphics is not None:lanes.append(("GENERATION",pack.generation_graphics["pairs"]))
    if pack.template_graphics is not None:
        # No assumed template report schema. Check only explicit pair records.
        lanes.append(("TEMPLATE",pack.template_graphics.get("pairs",[])))
    out=[]
    for lane,rows in lanes:
        for r in rows:
            if (r.get("graphic"),r.get("direction"))!=(graphic,direction):continue
            m=r.get("material")
            if m is None:
                out.append(dict(lane=lane,status=r.get("status"),material=False));continue
            ids=[m["index"]] if m.get("kind")=="STATIC_ADRN" else [x["index"] for x in m.get("frames",[])]
            valid=bool(ids) and all(str(i) in pack.images for i in ids)
            if valid:
                for i in set(ids):pack.image(i)
            out.append(dict(lane=lane,status=r.get("status"),material=True,private_images_read=valid,frame_count=len(ids)))
    return out

def audit(facade,pack,npc):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    require((receipt["run_id"],receipt["job_id"])==(51294306735,158453096231),"exact generation receipt")
    r=source(npc,receipt["result"]);floor=r["floor"];x1,y1,x2,y2=r["birth_rect"]
    exe=Path(npc).resolve().parent.parent/"gmsv.exe";raw=exe.read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    binding=import_binding(raw)
    dlls=[]
    for p in exe.parent.iterdir():
        if p.is_file() and p.name.lower()==binding["dll"].lower():
            dlls.append(dict(bytes=p.stat().st_size,sha256=digest(p.read_bytes())))
    stack=facade.coordinator.stack;topology=facade.coordinator.topology
    registry=facade.coordinator.occupancy_registry;before=dict(registry.objects)
    require(len(topology.maps)==1067 and len(before)==4312,"exact unified map/registry extent")
    router=stack.collision_router;route=router.route_for_floor(floor)
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
    counts=Counter();rows=[];samples={}
    for y in range(y1,y2+1):
        for x in range(x1,x2+1):
            p=MapPosition(floor,x,y);status=classify(p,topology,registry,router,reserved)
            counts[status]+=1;rows.append([x,y,status]);samples.setdefault(status,[])
            if len(samples[status])<3:samples[status].append([x,y])
    require(len(rows)==sum(counts.values())==6216 and len({tuple(z[:2]) for z in rows})==6216,"all region cells classified")
    require(registry.objects==before,"no mutation of live registry")
    graphics=graphic_status(pack,r["graphic"],r["direction"])
    return dict(schema="stoneage.character-npc.random-region-map-gate.r1",source_key=r["key"],
                floor=floor,region=r["birth_rect"],rand_import=binding,local_provider_files=dlls,
                actual_rand_domain_verified=False,classified_cells=len(rows),dispositions=dict(counts),
                classification_sha256=digest(json.dumps(rows,separators=(",",":")).encode()),samples=samples,
                map_provider=route.provider_kind,map_evidence=route.evidence_class,
                local_candidate_cells=counts["LOCAL_RECIPROCAL_ENTRY"],graphic_pairs=graphics,
                native_map_gate_verified=False,global_player_routes_verified=False,
                random_placement_executed=False,new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False)
