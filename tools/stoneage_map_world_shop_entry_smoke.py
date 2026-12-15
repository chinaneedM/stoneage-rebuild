"""Actual recovered25 first-shop route and read-only original stock projection.

The source files stay owner-local. Report only numeric route and acceptance
witnesses, never names, original text, map planes, or save contents.
"""
from dataclasses import dataclass
from hashlib import sha256
from heapq import heappop, heappush
from itertools import count
from pathlib import Path
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_scene14_room_shop import MEMBERS, IDS, derive
from tools.stoneage_preserved_item_shop_r44 import INDEX, parse_items
from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE, SERVER_LS2MAP_TWO_PLANE

STEPS=((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
SHOP=MapPosition(1001,17,13)
# Exact source creation dir=6; fixed descendant CHAR_getDXDY: west=(-1,0).
SHOP_DIR=6
DIRECTION=((0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1))
ENTRY={MapPosition(1000,63,98):MapPosition(1001,10,15),
       MapPosition(1000,63,99):MapPosition(1001,10,15),
       MapPosition(1000,63,100):MapPosition(1001,10,16)}
EXIT={MapPosition(1001,10,15):MapPosition(1000,63,99),
      MapPosition(1001,10,16):MapPosition(1000,63,100)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


@dataclass(frozen=True)
class SourceStockRow:
    item_id:int
    name:str
    raw_cost:int
    image_alias:int
    source_row_sha256:str


def load_first_shop_stock(npc_dir, client_dat_dir):
    """Reuse exact SCENE14 source contract; return private in-memory rows."""
    root=Path(npc_dir).resolve()
    dat=Path(client_dat_dir).resolve()
    matches=[p for p in dat.rglob("*") if p.is_file() and p.name.lower()=="1001.dat"]
    require(len(matches)==1,"shop client DAT not unique")
    paths={"npc/genout/shop_m.create":root/"genout/shop_m.create",
           "npc/genout/npcgen.template":root/"genout/npcgen.template",
           "npc/genout/ss_1001_17_13":root/"genout/ss_1001_17_13",
           "itemset.txt":root.parent/"itemset.txt",
           "client-map/1001.dat":matches[0]}
    members={}
    for name,path in paths.items():
        size,digest=MEMBERS[name]
        with path.open("rb") as f:
            raw=f.read(size+1)
        require((len(raw),sha256(raw).hexdigest())==(size,digest),
                "shop source member identity: "+name)
        members[name]=raw
    source=derive(members)
    require(source["npc"]["direction"]==SHOP_DIR,"shop source direction mismatch")
    require(source["listed_item_ids"]==IDS and source["listed_defined_count"]==17,
            "original stock order")
    rows,total=parse_items(members["itemset.txt"])
    require(total==13252,"original item table extent")
    stock=[]
    for item_id in IDS:
        _,_,body,fields=rows[item_id]
        name=fields[INDEX["name"]].decode("cp950",errors="strict")
        require(bool(name),"original item name missing")
        stock.append(SourceStockRow(item_id,name,int(fields[INDEX["cost"]]),
                       int(fields[INDEX["imagenumber"]]),sha256(body).hexdigest()))
    return tuple(stock)


def distance(p,q):
    return max(abs(p.x-q.x),abs(p.y-q.y))


def shop_talk_position(p, npc=SHOP, npc_direction=SHOP_DIR):
    """Position witness only; two-cell talk also requires player facing NPC.

    Gavin/iriselia ordinary mutually-facing path; Bismarck also has a
    conditional relaxed branch. Do not confuse window radius 3 with opening.
    """
    if p.floor_id!=npc.floor_id or type(npc_direction) is not int or not 0<=npc_direction<8:
        return None
    d=distance(p,npc)
    if d==1:
        return "ADJACENT"
    dx,dy=DIRECTION[npc_direction]
    if d==2 and (p.x,p.y)==(npc.x+2*dx,npc.y+2*dy):
        return "TWO_CELL_FACE_TO_FACE_POSITION"
    return None


def route(facade, start, *, near=None, warps=None, limit=12000):
    """Bounded A* over canonical one-cell commands, no guessed passability.

    Only accepted ordinary steps stay in the frontier. Unrelated Warp edges
    are never followed. The selected path is independently replayed below.
    """
    require((near is None)!=(warps is None),"choose one route target")
    origin=start.player_position
    goals=(near,) if near is not None else tuple(warps)
    require(bool(goals) and all(q.floor_id==origin.floor_id for q in goals),
            "route goal floor")
    topo=facade.coordinator.topology
    if warps is not None:
        for q,target in warps.items():
            edge=topo.active_warp_at(q)
            require(edge is not None and edge.destination==target and edge.time_token is None,
                    "shop Warp source contract drift")
    def h(p):
        d=min(distance(p,q) for q in goals)
        return max(0,d-2) if near is not None else d
    serial=count()
    heap=[(h(origin),h(origin),next(serial),0,start,())]
    best={origin:0}
    expanded=0
    while heap and expanded<limit:
        _,_,_,cost,session,path=heappop(heap)
        p=session.player_position
        if cost!=best.get(p):
            continue
        expanded+=1
        if near is not None and shop_talk_position(p,near) is not None:
            return session,path,expanded
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if not topo.is_valid_position(q):
                continue
            goal_warp=warps is not None and q in warps
            if not goal_warp and best.get(q,limit+1)<=cost+1:
                continue
            walk=facade.move_one_cell(session,destination=q)
            res=walk.resolution
            if not res.moved:
                require(walk.session.player_position==p,"blocked shop route position drift")
                continue
            if res.warp_triggered:
                if goal_warp:
                    require(res.entered_position==q and walk.session.player_position==warps[q]
                            and res.encounter_suppressed,"shop canonical Warp mismatch")
                    return walk.session,path+(q,),expanded
                continue
            require(walk.session.player_position==q,"shop ordinary route position drift")
            if best.get(q,limit+1)<=cost+1:
                continue
            best[q]=cost+1
            heappush(heap,(cost+1+h(q),h(q),next(serial),cost+1,walk.session,path+(q,)))
    closest=min(distance(q,near) for q in best) if near is not None else None
    raise ValueError("shop route not found within bounded search: "+str(expanded)+
                     "; closest="+str(closest))


def replay(facade,start,path,expected,*,warps=None):
    """Replay only the chosen route, not the speculative search branches."""
    session=start
    for i,q in enumerate(path):
        walk=facade.move_one_cell(session,destination=q)
        res=walk.resolution
        require(res.moved,"chosen shop path blocked on replay")
        last=i==len(path)-1
        if warps is not None and last:
            require(q in warps and res.warp_triggered and res.entered_position==q
                    and walk.session.player_position==warps[q],"shop replay Warp mismatch")
        else:
            require(not res.warp_triggered and walk.session.player_position==q,
                    "unexpected Warp on chosen shop route")
        session=walk.session
    require(session==expected and session.player_state==start.player_state,
            "shop route replay or player state mismatch")
    return session


def verify_shop_entry(facade, reopened, arrival, npc_dir, client_dat_dir,
                      maps, server_visual, *, viewport=None):
    require(arrival.player_position.floor_id==1000,"shop route wrong origin")
    stock=load_first_shop_stock(npc_dir,client_dat_dir)
    require(tuple(row.item_id for row in stock)==tuple(IDS),"read-only stock identity")
    def inspect(session):
        region=facade.read_viewport(session)
        p=region.payload
        pos=session.player_position
        definition=facade.coordinator.topology.maps[pos.floor_id]
        require(p.floor_id==pos.floor_id and definition.provenance is not None
                and p.payload_sha256==definition.provenance.payload_sha256,
                "shop route canonical map provenance")
        if p.source_kind==SERVER_LS2MAP_TWO_PLANE:
            require(server_visual.verify_region(p),"shop server rectangle source")
        else:
            row=maps.get(str(p.floor_id))
            require(p.source_kind==CLIENT_DAT_THREE_PLANE and row is not None
                    and row["source_sha256"]==p.payload_sha256
                    and row["geometry"]==[p.map_width,p.map_height],
                    "shop runtime DAT lacks exact MAP09 crosswalk")
        if viewport is not None:
            image,receipt=viewport.frame(region,pos)
            require(image.size==(960,640) and
                    (receipt.get("exact_runtime_DAT_planes_verified") or
                     receipt.get("exact_runtime_LS2MAP_planes_verified")),
                    "shop private viewport not admitted")
        return p.source_kind
    entered,a,n1=route(facade,arrival,warps=ENTRY)
    entered=replay(facade,arrival,a,entered,warps=ENTRY)
    entered_kind=inspect(entered)
    near,b,n2=route(facade,entered,near=SHOP)
    near=replay(facade,entered,b,near)
    interaction=shop_talk_position(near.player_position)
    require(interaction is not None,"shop approach position contract")
    inspect(near)
    key="shop-entry-smoke"
    facade.save_game(key,near)
    revision=facade.save_revision(key)
    restored=reopened.continue_game(key)
    require(restored==near and reopened.save_revision(key)==revision,
            "shop room disk reopen mismatch")
    returned,c,n3=route(facade,near,warps=EXIT)
    returned=replay(facade,near,c,returned,warps=EXIT)
    returned_kind=inspect(returned)
    require(returned.player_position.floor_id==1000 and
            facade.save_revision(key)==revision,"shop return changed saved state")
    def cell(p):return [p.floor_id,p.x,p.y]
    return dict(entry_path=[cell(q) for q in a],approach_path=[cell(q) for q in b],
                return_path=[cell(q) for q in c],expanded=[n1,n2,n3],
                shop_approach=cell(near.player_position),returned=cell(returned.player_position),
                approach_distance=distance(near.player_position,SHOP),
                approach_position_rule=interaction,shop_npc_direction=SHOP_DIR,
                required_player_direction=2 if interaction=="TWO_CELL_FACE_TO_FACE_POSITION" else None,
                player_facing_applied=False,original_talk_executed=False,
                room_payload_kind=entered_kind,return_payload_kind=returned_kind,
                stock_ids=[row.item_id for row in stock],stock_count=len(stock),
                actual_original_stock_read=True,independent_disk_reopen=True,
                private_viewports_verified=viewport is not None,
                shop_window_verified=False,transaction_verified=False)
