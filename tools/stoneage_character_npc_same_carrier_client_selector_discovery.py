"""Locate original mixed25 client selector candidates, never assume TW1 offsets.

The workflow verifies the complete preservation archive hash. Enumerate
bounded PE executables from the exact same client subtree as the SPR files;
export identities, literal offsets and executable-section fingerprints only.
An earlier TW1 selector's fallback is a cross-version hypothesis, not proof.
"""
import argparse,json,struct,re
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_preserved_pet_spr_r40 import EXPECTED

def digest(b):return sha256(b).hexdigest()

def pe_sections(raw):
    require(len(raw)>=64 and raw[:2]==b"MZ","PE DOS header")
    off=struct.unpack_from("<I",raw,60)[0]
    require(off+24<=len(raw) and raw[off:off+4]==b"PE\x00\x00","PE signature")
    machine,n=struct.unpack_from("<HH",raw,off+4);opt=struct.unpack_from("<H",raw,off+20)[0]
    require(1<=n<=96 and off+24+opt+n*40<=len(raw),"bounded PE section table")
    out=[]
    for i in range(n):
        p=off+24+opt+i*40;name=raw[p:p+8].rstrip(b"\x00").decode("ascii","replace")
        vs,va,size,ptr=struct.unpack_from("<IIII",raw,p+8);flags=struct.unpack_from("<I",raw,p+36)[0]
        require(size==0 or ptr+size<=len(raw),"PE raw bounds")
        out.append(dict(name=name,rva=va,virtual_bytes=vs,raw_bytes=size,raw_offset=ptr,executable=bool(flags&0x20000000),sha256=digest(raw[ptr:ptr+size])))
    return machine,out

def hits(raw,needle):
    found=[];off=raw.lower().find(needle)
    while off>=0:
        found.append(off)
        require(len(found)<=256,"bounded client literal occurrences")
        off=raw.lower().find(needle,off+1)
    return found

def run(client):
    client=Path(client).resolve()
    require(client.name.lower()=="stoneage2.5","exact client subtree")
    for name,(n,sha) in EXPECTED.items():
        paths=[p for p in client.rglob("*") if p.is_file() and p.name.lower()==name]
        require(len(paths)==1,"exact SPR file location")
        b=paths[0].read_bytes();require((len(b),digest(b))==(n,sha),"exact same carrier SPR")
    paths=sorted(p for p in client.rglob("*") if p.is_file() and p.suffix.lower() in (".exe",".dll"))
    require(1<=len(paths)<=128,"bounded same client PE census")
    rows=[]
    for p in paths:
        require(p.stat().st_size<=64*1024*1024,"bounded PE member bytes")
        raw=p.read_bytes()
        if raw[:2]!=b"MZ":continue
        try:machine,sections=pe_sections(raw)
        except ValueError:
            rows.append(dict(path=p.relative_to(client).as_posix(),bytes=len(raw),sha256=digest(raw),status="NONSTANDARD_OR_HELD_PE"));continue
        literals={k:hits(raw,k.encode("ascii")) for k in ("spradrn","spr_%d","spr_4.bin","adrn_%d","real_%d")}
        rows.append(dict(path=p.relative_to(client).as_posix(),bytes=len(raw),sha256=digest(raw),machine=machine,
                         executable_sections=[s for s in sections if s["executable"]],literal_offsets=literals,
                         status="SPR_LOADER_CANDIDATE" if literals["spradrn"] and (literals["spr_%d"] or literals["spr_4.bin"]) else "PE_IDENTITY_ONLY"))
    return dict(schema="stoneage.character-npc.same-carrier-client-selector-discovery.r1",pe_members=len(paths),rows=rows,
                selector_candidates=sum(r["status"]=="SPR_LOADER_CANDIDATE" for r in rows),
                native_selector_executed=False,tw10_fallback_promoted=False,native_final_direction_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--client",type=Path,required=True);a=p.parse_args()
    print(json.dumps(run(a.client),sort_keys=True))
