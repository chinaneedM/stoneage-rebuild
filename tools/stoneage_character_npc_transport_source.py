"""Twelve original transport configurations and one random-region source.
Read exact original parameters and template associations, never execute travel
or choose a random birth point.
"""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks,DIRECT_FUNC_KEYS
from tools.stoneage_character_npc_template_interaction_sources import inspect_argument
from tools.stoneage_character_npc_generation_source import scalar_shape

def digest(raw):return sha256(raw).hexdigest()

def region_extent(rect):
    x,y,x2,y2=rect
    require(x<=x2 and y<=y2,"ordered original rectangle")
    return (x2-x+1)*(y2-y+1)

def run(npc,registration):
    register=exact(Path(registration).read_bytes(),45470,"200ecfc77a27ed12e34ca7cb1175b27f45bc60c7e3502ad1d7d7ac8b2b4f7858")
    require(all(register["exact_shape_matches"].get(k)==1 for k in ("Bus","Airplane")),"exact original transit registration")
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    rows=[r for r in proof["result"]["source_rows"] if r["role"] in ("Bus","Airplane") or r["time_status"]=="ZERO"]
    require(len(rows)==13 and Counter(r["role"] for r in rows)=={"Bus":7,"Airplane":5,"ExChangeMan":1},"exact residual source scope")
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();cache={};out=[]
    def original(ref):
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();f=files[ref]
            require((len(raw),digest(raw))==(f[1],f[2]),"exact original file")
            cache[ref]=p,raw
        return cache[ref]
    for r in rows:
        key=tuple(r["key"]);ref,ordinal=key;s=src[key]
        p,raw=original(ref)
        require(digest(raw[s[2]:s[3]])==s[4]==r["block_sha256"],"exact original create")
        entries=list(iter_blocks(p))[ordinal];refs=[v for k,v in entries if k==b"enemy"]
        require(len(refs)==1 and len(s[15])==len(s[13])==1,"exact original template/parameter assignment")
        token,sep,payload=refs[0].partition(b"|")
        require(token.strip().lower().decode("ascii")==s[11].lower(),"original template token")
        arg,kind,sha=s[15][0]
        require(kind=="EXACT_SAME_NPC_SUBTREE_PATH" and payload==b"file:"+arg.encode("ascii"),"original parameter identity")
        _,data=original(arg);require(digest(data)==sha,"original argument hash")
        tref,ti=s[13][0];tp,_=original(tref);fields=dict(list(iter_blocks(tp))[ti])
        require(fields.get(b"templatename",b"").lower()==token.strip().lower() and
                fields.get(b"functionset",b"").lower()==r["role"].lower().encode("ascii")
                and not any(fields.get(k) for k in DIRECT_FUNC_KEYS),"exact role template")
        time,value=scalar_shape(entries,b"time")
        require(time==r["time_status"] and value==r["time_value"],"exact generation time")
        require(s[5]==r["floor"] and s[6]==r["graphic"] and s[10]==r["direction"] and r["population_cap"]==1,"exact original geometry")
        extent=region_extent(r["birth_rect"])
        require((extent==1 and time=="MISSING") if r["role"]!="ExChangeMan" else
                (extent==6216 and time=="ZERO"),"separate fixed transport and random region")
        out.append(dict(key=list(key),role=r["role"],floor=r["floor"],graphic=r["graphic"],direction=r["direction"],
                        birth_rect=r["birth_rect"],region_extent=extent,time_status=time,block_sha256=s[4],
                        template_ref=tref,template_ordinal=ti,argument_ref=arg,argument_sha256=sha,
                        argument_bytes=len(data),**inspect_argument(data)))
    require(len({r["argument_ref"] for r in out})==13,"distinct original parameters")
    return dict(schema="stoneage.character-npc.transport-source.r1",source_rows=13,role_counts=dict(Counter(r["role"] for r in out)),
                parse_counts=dict(Counter(r["parse_status"] for r in out)),rows=out,
                fixed_transport_rows=12,random_region_rows=1,native_transport_execution_verified=False,
                native_random_generation_verified=False,new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","registration"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.registration),sort_keys=True))
