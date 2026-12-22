"""Static regional frontier census; never an actual movement result."""
from collections import defaultdict,deque
from hashlib import sha1
from pathlib import Path
import json,re

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
GEOMETRY=ROOT/"STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt"
COVERAGE=ROOT/"STONEAGE-MAP-WORLD-DIRECTED-COVERAGE-R7.json"
PINS={GEOMETRY:"41d900714e2b302e4563ed7399fa7b20d7ad9a7b",COVERAGE:"cbfa9bb0ab1ee34349dbcea2da0ec579b0a112b6"}
SEEDS=(6000,5100,500,5000,300,21301,21001,21201,11201)
ROW=re.compile(r"^MATERIALIZABLE_WARP\|source=(\d+),\d+,\d+\|placement=\d+\|destination=(\d+),\d+,\d+\|conditional_time=([01])$")


def read_pinned(path):
    raw=path.read_bytes()
    digest=sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if digest!=PINS[path]:raise ValueError("source blob drift")
    return raw.decode("utf-8")


def closure(adj,seed,allowed):
    seen={seed};queue=deque([seed])
    while queue:
        for target in adj.get(queue.popleft(),()):
            if target in allowed and target not in seen:
                seen.add(target);queue.append(target)
    return seen


def census(geometry,coverage,seeds=SEEDS):
    graph=coverage["graph"]
    known=set(graph["reachable_floor_ids"]);remaining=set(graph["unreachable_floor_ids"])
    if known&remaining:raise ValueError("overlapping baseline sets")
    all_floors=known|remaining
    adj=defaultdict(set);weak=defaultdict(set)
    for line in geometry.splitlines():
        if not line.startswith("MATERIALIZABLE_WARP|"):continue
        match=ROW.fullmatch(line)
        if not match:raise ValueError("geometry row shape drift")
        a,b,t=map(int,match.groups())
        if a not in all_floors or b not in all_floors:raise ValueError("outside canonical scope")
        if t:continue
        adj[a].add(b)
        if a in remaining and b in remaining:
            weak[a].add(b);weak[b].add(a)
    unseen=set(remaining);groups=[]
    while unseen:
        part=closure(weak,min(unseen),remaining)
        groups.append(sorted(part));unseen-=part
    groups.sort(key=lambda p:(-len(p),p[0]))
    rows=[]
    for seed in seeds:
        if seed not in remaining:raise ValueError("seed not in baseline complement")
        full=closure(adj,seed,all_floors)-known
        induced=closure(adj,seed,remaining)
        rows.append(dict(seed=seed,raw_full_count=len(full),raw_induced_count=len(induced),
                         raw_induced_floor_ids=sorted(induced),weak_group_size=len(next(p for p in groups if seed in p))))
    return dict(schema="stoneage.map-world.region-frontier.r1",canonical_count=len(all_floors),
                baseline_graph_count=len(known),baseline_complement_count=len(remaining),
                weak_groups=groups,weak_group_count=len(groups),seeds=rows,
                qualification="RAW_UNTIMED_GEOMETRY_STATIC_ONLY",actual_movement_verified=False,
                new_active_edges=0,newly_verified_floor_ids=[])


def main():
    result=census(read_pinned(GEOMETRY),json.loads(read_pinned(COVERAGE)))
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":main()
