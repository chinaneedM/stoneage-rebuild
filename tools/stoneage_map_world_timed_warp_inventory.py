"""Crosswalk all materializable timed classic Warps to exact recovered source blocks.

No clock interpretation, runtime activation or travel is performed.
"""
import argparse
from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_versioned_world_geometry_probe import (
    _rect_from_fields, _template_functionsets,
)
from tools.stoneage_npc_world_graph_probe import iter_blocks, magic_kind
from tools.stoneage_warp_transition_model import parse_legacy_warp_arg

GEOMETRY=Path("research/recovered/STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt")
LINE=re.compile(r"^MATERIALIZABLE_WARP\|source=(\d+),(\d+),(\d+)\|placement=(\d+)\|destination=(\d+),(\d+),(\d+)\|conditional_time=([01])$")
PINS=(
    ((500,147,304),(5530,23,59)),
    ((400,97,119),(41,11,8)),((400,98,119),(41,11,8)),
    ((400,97,120),(41,11,8)),((400,96,119),(41,11,8)),
    ((400,87,101),(42,11,8)),
    ((1000,63,117),(1011,10,15)),((1000,63,118),(1014,10,16)),
    ((2000,103,80),(2011,15,21)),((2000,102,80),(2014,16,21)),
    ((3000,105,66),(3011,15,21)),((3000,106,66),(3014,16,21)),
    ((4000,55,93),(4011,15,21)),((4000,56,93),(4014,16,21)),
)
BIRTH=(1006,2006,3006,4006)


def require(ok,message):
    if not ok:raise ValueError(message)


def geometry_rows(raw):
    rows=[]
    for line in raw.splitlines():
        if not line.startswith("MATERIALIZABLE_WARP|"):continue
        m=LINE.fullmatch(line)
        require(m is not None,"materializable geometry row malformed")
        a,b,c,placement,d,e,f,t=map(int,m.groups())
        rows.append(dict(source=(a,b,c),target=(d,e,f),placement=placement,timed=bool(t)))
    require(len(rows)==2826,"materializable geometry row count drift")
    require(Counter((r["source"],r["target"]) for r in rows if r["timed"])==Counter(PINS),
            "materializable timed geometry identity drift")
    return rows


def timed_matches(block,functions,pins):
    fields={k:v for k,v in block if k!=b"enemy"}
    try:floor=int(fields.get(b"floorid",b"0"))
    except ValueError:return []
    options=[(s,t) for s,t in pins if s[0]==floor]
    if not options:return []
    rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
    if rect is None:return []
    x1,y1,x2,y2=rect
    result=[]
    for k,v in block:
        if k!=b"enemy":continue
        template,sep,arg=v.partition(b"|")
        if not sep or functions.get(template.strip().lower())!=b"warp":continue
        parsed=parse_legacy_warp_arg(arg.decode("utf-8","replace"))
        if parsed is None or not parsed["time_token"]:continue
        for s,t in options:
            if t==parsed["destination"] and x1<=s[1]<=x2 and y1<=s[2]<=y2:
                result.append(dict(source=s,target=t,source_rect=rect,
                                   token=parsed["time_token"],argument_sha256=sha256(arg).hexdigest()))
    return result


def closure(adjacency,origins):
    seen=set(origins);todo=deque(sorted(seen))
    while todo:
        for v in sorted(adjacency.get(todo.popleft(),())):
            if v not in seen:seen.add(v);todo.append(v)
    return seen


def graph_context(rows,source_floor):
    # Raw ordinary geometry only, not active-runtime arbitration or movement.
    adjacency=defaultdict(set);reverse=defaultdict(set)
    for row in rows:
        if row["timed"]:continue
        a,b=row["source"][0],row["target"][0]
        adjacency[a].add(b);reverse[b].add(a)
    birth=closure(adjacency,BIRTH)
    feeders=closure(reverse,(source_floor,))
    return dict(raw_geometry_birth_reachable=source_floor in birth,
                raw_ordinary_ancestor_floors=sorted(feeders),
                raw_ordinary_direct_predecessors=sorted(reverse[source_floor]-{source_floor}),
                raw_ordinary_birth_intersection=sorted(birth&feeders))


def inventory(npc_dir,raw):
    geometry=geometry_rows(raw)
    funcs=_template_functionsets(npc_dir)
    evidence=defaultdict(list)
    for path in sorted(npc_dir.rglob("*")):
        if not path.is_file() or magic_kind(path)!="create":continue
        for ordinal,block in enumerate(iter_blocks(path)):
            for row in timed_matches(block,funcs,PINS):
                key=row["source"],row["target"]
                evidence[key].append(dict(row,create_path=path.relative_to(npc_dir).as_posix(),
                                          create_ordinal=ordinal,create_sha256=sha256(path.read_bytes()).hexdigest()))
    rows=[]
    for g in geometry:
        if not g["timed"]:continue
        matches=evidence[(g["source"],g["target"])]
        require(len(matches)==1,"timed geometry original CREATE not unique: "+str(g))
        row=matches[0]
        returns=[r for r in geometry if not r["timed"] and r["source"]==g["target"]]
        rows.append(dict(row,geometry_placement=g["placement"],
                         ordinary_return_candidates=[dict(target=r["target"],placement=r["placement"])
                                                     for r in returns]))
    return dict(schema="stoneage.map-world.full-timed-warp-inventory.r1",
                qualification="ORIGINAL_CREATE_GEOMETRY_CROSSWALK_NOT_ACTIVATION",
                row_count=len(rows),distinct_target_floors=sorted({r["target"][0] for r in rows}),
                time_tokens=dict(Counter(r["token"] for r in rows)),rows=rows,
                independent_nonvillage_sources={str(f):graph_context(geometry,f) for f in (400,500)},
                original_time_semantics_verified=False,actual_movement_verified=False,
                new_active_edges=0,newly_verified_floor_ids=[])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--npc-dir",type=Path,required=True)
    args=ap.parse_args()
    print(json.dumps(inventory(args.npc_dir,GEOMETRY.read_text(encoding="utf-8")),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
