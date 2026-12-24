"""Decode the random-region NPC's previously unrequested original graphic.

Reuse the frozen strict same-carrier decoder. A missing pair in the current
visual pack is not evidence of absence from the original carrier.
No pixels exported, no placement, no new NPC.
"""
import argparse,json,struct,subprocess
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_generation_time_gate_replay import source,EXE_BYTES,EXE_EXPECTED_SHA
from tools.stoneage_character_npc_random_region_map_gate import import_binding
from tools.stoneage_character_npc_graphic_qualification import decode_pairs,require
from tools.stoneage_character_npc_world_census import ROOT
from tools.stoneage_map_world_gate_facing_replay import pinned

DLL_BYTES=1295582
DLL_SHA="c0e27ae6a7b7106da5db889980a17fe55ea515ebfb3d4c03ce1e26d51bf9c73e"

def digest(raw):return sha256(raw).hexdigest()

def export_identity(raw,name):
    pe,=struct.unpack_from("<I",raw,0x3c)
    require(raw[pe:pe+4]==b"PE\0\0","PE signature")
    nsec,=struct.unpack_from("<H",raw,pe+6)
    optlen,=struct.unpack_from("<H",raw,pe+20);opt=pe+24
    require(struct.unpack_from("<H",raw,opt)[0]==0x10b and 0<nsec<=96,"PE32 section scope")
    base,=struct.unpack_from("<I",raw,opt+28)
    sections=[]
    for i in range(nsec):
        off=opt+optlen+40*i
        vsize,rva,size,ptr=struct.unpack_from("<4I",raw,off+8)
        require(ptr+size<=len(raw),"PE raw section extent")
        sections.append((rva,size,ptr))
    def get(rva,n):
        match=[raw[ptr+rva-start:ptr+rva-start+n] for start,size,ptr in sections if start<=rva and rva+n<=start+size]
        require(len(match)==1,"unique export bytes")
        return match[0]
    def cstr(rva):
        out=bytearray()
        for i in range(256):
            b=get(rva+i,1)
            if b==b"\0":return out.decode("ascii","strict")
            out.extend(b)
        raise ValueError("unbounded export name")
    rva,size=struct.unpack_from("<II",raw,opt+96)
    require(rva and size>=40,"export directory")
    _,_,_,_,dll,ordinal_base,nfunc,nnames,funcs,names,ords=struct.unpack("<IIHH7I",get(rva,40))
    require(0<nnames<=nfunc<=20000,"bounded export extent")
    found=[]
    for i in range(nnames):
        p,=struct.unpack("<I",get(names+4*i,4))
        if cstr(p)!=name:continue
        index,=struct.unpack("<H",get(ords+2*i,2));require(index<nfunc,"export index")
        target,=struct.unpack("<I",get(funcs+4*index,4))
        forwarder=cstr(target) if rva<=target<rva+size else None
        entry_sha=None if forwarder else digest(get(target,16))
        found.append(dict(symbol=name,dll=cstr(dll),ordinal=ordinal_base+index,name_index=i,rva=target,va=base+target,
                          forwarded_to=forwarder,entry_sha256=entry_sha))
    require(len(found)==1,"exact named export")
    return found[0]

def run(npc,adrn,real,palette,spr_index,spr):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    require((receipt["run_id"],receipt["job_id"])==(51294306735,158453096231),"exact generation receipt")
    row=source(npc,receipt["result"]);key=(row["graphic"],row["direction"])
    require(key==(16033,4),"exact random region graphic")
    mats,status,images,groups,aliases=decode_pairs([row],adrn,real,palette,spr_index,spr)
    require(set(status)=={key} and set(mats)<=set(status),"exact graphic extent")
    exe=Path(npc).resolve().parent.parent/"gmsv.exe";raw=exe.read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original server")
    binding=import_binding(raw)
    require(binding["dll"].lower()=="cygwin1.dll" and binding["symbol"]=="rand","accepted exact import binding")
    candidates=[p for p in exe.parent.iterdir() if p.is_file() and p.name.lower()=="cygwin1.dll"]
    require(len(candidates)==1,"one preserved imported DLL")
    dll=candidates[0].read_bytes();require((len(dll),digest(dll))==(DLL_BYTES,DLL_SHA),"accepted exact provider")
    exported=export_identity(dll,"rand")
    # Keep only the exact first bounded instruction window; no DLL execution.
    trace=[]
    if exported["forwarded_to"] is None:
        start=exported["va"]
        dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",
                                     "--start-address="+hex(start),"--stop-address="+hex(start+96),str(candidates[0])],
                                     text=True,errors="replace",timeout=30)
        trace=[line.strip() for line in dis.splitlines() if ":" in line and line.lstrip()[:1] in "0123456789abcdef"][:32]
        require(bool(trace),"bounded original provider instruction window")
    material=mats.get(key)
    return dict(schema="stoneage.character-npc.random-region-graphic.r1",source_key=row["key"],graphic=key[0],direction=key[1],
                graphic_status=status[key],material=material,images=images,sprite_groups=groups,
                rand_import=binding,rand_export=exported,rand_entry_trace=trace,actual_rand_domain_verified=False,
                raw_assets_published=False,new_runtime_admissions=0,random_placement_executed=False,
                quest_unlocked=False,combat_enabled=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","adrn","real","palette","spr-index","spr","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("images","sprite_groups")},
                      "strict_image_records":len(r["images"]),"report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
