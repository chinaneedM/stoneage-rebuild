"""Original compiled default character data and direction transfer evidence.

Keep exact instruction and data evidence, not a guessed native collision result.
"""
import argparse,json,re,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_creation_field_trace import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,va_bytes,witness,window

def digest(raw):return sha256(raw).hexdigest()

def displacements(op):
    return {int(s,16) for s in re.findall(r"\[[^\]]*?\+0x([0-9a-fA-F]+)\]",op)}

def data_targets(seq,raw,base,pieces):
    out={}
    for va,op in seq:
        for v in re.findall(r"\b0x([0-9a-fA-F]+)\b",op):
            address=int(v,16)
            for name,rva,size,ptr,flags in pieces:
                if flags&0x20000000 or not 0<=address-base-rva<size:continue
                length=min(256,size-(address-base-rva));b=va_bytes(raw,base,pieces,address,length)
                if b is not None:
                    out[address]=dict(va=address,section=name,source_instruction=va,
                                      byte_count=len(b),sha256=digest(b),data_hex=b.hex())
    require(len(out)<=40,"bounded native data target scope")
    return list(out.values())

def run(exe,report):
    prior=exact(Path(report).read_bytes(),10460,"e1622ef32274c0b2292da442bfbf7c057faf64059d63ac8f36dd0e353e832b7f")
    require(prior["direction_source_rows"]==8 and len(prior["direction_loader_sites"])==1 and
            len(prior["flag_accessors"])==2,"accepted original field scope")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw)
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                           text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs}
    getter=byname["_CHAR_getDefaultChar"]
    require(witness(getter)["trace_sha256"]==prior["default_character"]["trace_sha256"],"exact previous getter")
    accesses={}
    for name,old in prior["flag_accessors"].items():
        f=byname[name];require(witness(f)["trace_sha256"]==old["trace_sha256"],"same original accessor")
        accesses[name]=f["instructions"]
    loop=byname["_NPC_generateLoop"];seq=loop["instructions"]
    # The create loader writes direction at ebp-0x4b4; time 8 bytes later.
    # Their storage relation is evidence for a candidate +0x24 field,
    # not proof until actual structure accesses are checked.
    sites=[]
    for i,(va,op) in enumerate(seq):
        if displacements(op)&{0x24,0x2c} or re.search(r"call.*CHAR_getDefaultChar|call.*CHAR_initCharOneArray",op):
            sites.append(dict(va=va,window=window(seq,i,7,10)))
    require(len(sites)<=80,"bounded generation field candidates")
    return dict(schema="stoneage.character-npc.default-flag-data.r1",
                original_getter=dict(witness(getter),instructions=getter["instructions"],
                                     data_targets=data_targets(getter["instructions"],raw,base,pieces)),
                flag_accessors=accesses,generation_loop=dict(witness(loop),field_sites=sites),
                direction_loader_site=prior["direction_loader_sites"][0],
                native_direction_behavior_verified=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("original_getter","flag_accessors","generation_loop","direction_loader_site")},
                      "original_getter":{k:v for k,v in r["original_getter"].items() if k!="data_targets"},
                      "data_targets":r["original_getter"]["data_targets"],
                      "flag_accessors":r["flag_accessors"],
                      "generation_field_site_count":len(r["generation_loop"]["field_sites"]),
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
