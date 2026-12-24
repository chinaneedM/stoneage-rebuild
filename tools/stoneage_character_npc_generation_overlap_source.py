"""Compare original source definitions at five unresolved generation cells.

Preserve conflicting alternatives; identical placement is not loader precedence.
No source text, native execution, duplicate entity, or new transport route.
"""
import argparse,json
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_missing_graphic_catalog import RECEIPTS
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks,DIRECT_FUNC_KEYS
from tools.stoneage_character_npc_template_frontier import template_shape

def digest(raw):return sha256(raw).hexdigest()

def by_field(entries):
    out=defaultdict(list)
    for k,v in entries:out[k].append(v)
    return dict(out)

def compare(a,b):
    left,right=by_field(a),by_field(b)
    return dict(exact_ordered_fields_equal=a==b,
                field_values_equal=left==right,
                different_fields=sorted(k.decode("ascii","replace") for k in left.keys()|right.keys() if left.get(k)!=right.get(k)),
                repeated_fields=sorted(k.decode("ascii","replace") for k in left.keys()|right.keys() if max(len(left.get(k,[])),len(right.get(k,[])))>1))

def classify(a,b):
    if a["role"]!=b["role"]:return "DIFFERENT_ROLE"
    if a["template_token"]!=b["template_token"]:return "DIFFERENT_TEMPLATE_TOKEN"
    if not a["arguments"] or not b["arguments"]:return "ARGUMENT_UNRESOLVED"
    if any(x["status"]!="EXACT_FILE" for x in a["arguments"]+b["arguments"]):return "ARGUMENT_UNRESOLVED"
    if [x["sha256"] for x in a["arguments"]]!=[x["sha256"] for x in b["arguments"]]:return "DIFFERENT_PARAMETER_BYTES"
    if a["parsed_fields_sha256"]==b["parsed_fields_sha256"]:return "IDENTICAL_PARSED_DEFINITION"
    return "SAME_PARAMETER_DIFFERENT_CREATE_FIELDS"

def run(npc):
    reports={}
    for name,(pin,rid,jid) in RECEIPTS.items():
        r=pinned(ROOT/("STONEAGE-CHARACTER-NPC-"+name+"-CI-20261223.json"),pin)
        require((r["run_id"],r["job_id"])==(rid,jid),"exact source receipt")
        reports[name]=r["result"]
    source={tuple(r["key"]):r for r in reports["GENERATION-SOURCE"]["source_rows"]}
    holds=[r for n in ("GENERATION-REUSE","GENERATION-NEW-VISUAL") for r in reports[n]["rows"] if r["status"]=="SOURCE_CELL_OVERLAP"]
    require(len(holds)==9 and len({tuple(r["key"]) for r in holds})==9,"exact generation overlap denominator")
    fixed=pinned(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json","858984adefb2f066a4adb958f1c6dfd89cb89df5")
    require((fixed["run_id"],fixed["job_id"])==(51282385859,158412972584),"exact fixed gap receipt")
    peers=[r for r in fixed["result"]["rows"] if r["key"]==["extra/event/marju.create",7]]
    require(len(peers)==1 and peers[0]["reason"]=="EXISTING_CELL_OVERLAP","exact floor122 fixed peer")
    groups=defaultdict(list)
    for r in holds:
        s=source[tuple(r["key"])]
        require((r["floor"],r["point"],r["role"])==(s["floor"],s["birth_rect"][:2],s["role"]),"exact generation source placement")
        groups[(r["floor"],*r["point"])].append(dict(r,block_sha256=s["block_sha256"],graphic=s["graphic"],direction=s["direction"]))
    for r in peers:groups[(r["floor"],*r["point"])].append(r)
    require(set(groups)=={(122,162,12),(1014,14,20),(2014,16,16),(3014,16,16),(4014,19,16)}
            and all(len(v)==2 for v in groups.values()),"exact five two-source cells")
    root=Path(npc).resolve();ix=read(next(iter(PINS)));rows=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    cache={}
    def original(ref):
        if ref not in cache:
            p=owner_path(root,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"exact original file identity")
            cache[ref]=(p,raw)
        return cache[ref]
    def detail(r):
        key=tuple(r["key"]);s=rows[key];p,raw=original(key[0])
        require(digest(raw[s[2]:s[3]])==s[4]==r["block_sha256"] and (s[5],s[6],s[10])==(r["floor"],r["graphic"],r["direction"]),"exact create block and geometry")
        entries=list(iter_blocks(p))[key[1]]
        args=[]
        for k,v in entries:
            if k!=b"enemy":continue
            token,sep,arg=v.partition(b"|")
            if sep and arg.startswith(b"file:") and b"|" not in arg:
                ref=arg[5:].decode("ascii")
                matches=[x for x in s[15] if x[0]==ref]
                require(len(matches)==1,"indexed original argument")
                _,status,sh=matches[0]
                if status=="EXACT_SAME_NPC_SUBTREE_PATH":
                    _,data=original(ref);require(digest(data)==sh,"original argument digest")
                    args.append(dict(status="EXACT_FILE",sha256=sh,bytes=len(data)))
                else:
                    require(not owner_path(root,ref).exists(),"unindexed argument must remain absent")
                    args.append(dict(status="MISSING_FILE",sha256=None))
            else:args.append(dict(status="INLINE_OR_COMPLEX" if arg else "EMPTY",sha256=digest(arg)))
        variants=[]
        for t in s[13]:
            tp,_=original(t[0]);shape=template_shape(list(iter_blocks(tp))[t[1]])
            variants.append(dict(key=t,**shape))
        return entries,dict(key=list(key),role=r["role"],graphic=r["graphic"],direction=r["direction"],
                     block_sha256=s[4],template_token=s[11],template_variants=variants,arguments=args,
                     parsed_fields_sha256=template_shape(entries)["parsed_fields_sha256"],
                     direct_callbacks=sorted(k.decode("ascii") for k,v in entries if k in DIRECT_FUNC_KEYS and v))
    out=[]
    for cell,group in sorted(groups.items()):
        a,b=sorted(group,key=lambda r:r["key"])
        ae,ar=detail(a);be,br=detail(b)
        out.append(dict(cell=list(cell),sources=[ar,br],comparison=compare(ae,be),disposition=classify(ar,br)))
    return dict(schema="stoneage.character-npc.generation-overlap-source.r1",generation_rows=9,fixed_peer_rows=1,
                overlap_cells=5,rows=out,disposition_counts=dict(Counter(r["disposition"] for r in out)),
                native_precedence_verified=False,merged_source_identities=0,new_runtime_admissions=0,
                native_callbacks_enabled=False,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--npc",type=Path,required=True)
    print(json.dumps(run(p.parse_args().npc),sort_keys=True))
