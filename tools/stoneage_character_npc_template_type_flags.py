"""Source template type and original default-character table crosswalk.

The appearance graphic is not the default type. Preserve both; no collision
admission until the type resolution and native flag meaning are verified.
"""
import argparse,json,re,struct,subprocess
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_default_flag_data import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,va_bytes,witness,window
from tools.stoneage_character_npc_spawn_qualification import inventory
from tools.stoneage_npc_world_graph_probe import iter_blocks,magic_kind
from tools.stoneage_character_npc_template_frontier import template_shape

TABLE=0x570a60
DEFAULT_POINTER=0x570da4
FLAG_OFFSET=0x4bc

def digest(raw):return sha256(raw).hexdigest()

def flags_at(raw,base,pieces,address):
    value=va_bytes(raw,base,pieces,address+FLAG_OFFSET,3)
    require(value is not None,"original flag bytes available")
    return value.hex()

def table_rows(raw,base,pieces):
    blob=va_bytes(raw,base,pieces,TABLE,53*16)
    require(blob is not None,"original 53 record table")
    out=[]
    for i,(graphic,pointer,other,imgtype) in enumerate(struct.iter_unpack("<4I",blob)):
        out.append(dict(index=i,type_numeric=graphic,default_pointer=pointer,image_type=imgtype,
                        flag_bytes=flags_at(raw,base,pieces,pointer)))
    fallback=va_bytes(raw,base,pieces,DEFAULT_POINTER,4)
    require(fallback is not None,"original fallback pointer")
    p=struct.unpack("<I",fallback)[0]
    return out,dict(default_pointer=p,flag_bytes=flags_at(raw,base,pieces,p))

def candidate_type(token):
    if token is None:return "MISSING",None
    if re.fullmatch(rb"[0-9]{1,10}",token):return "DECIMAL",int(token)
    return "SYMBOLIC_OR_COMPLEX",None

def run(npc,exe,report):
    old=exact(Path(report).read_bytes(),16034,"a1cae8860eaa71ddd6bf2dbca8ac240c8d852797dbc8513988cf0da5b5963b8f")
    require(old["original_getter"]["instruction_count"]==125 and len(old["flag_accessors"])==2,"accepted original getter")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw)
    table,fallback=table_rows(raw,base,pieces)
    mask=va_bytes(raw,base,pieces,0x569b24,8)
    require(mask is not None and len(set(mask))==8 and all(x and not x&(x-1) for x in mask),"original flag masks")
    def bit(value,n):
        b=bytes.fromhex(value)
        return bool(b[n//8]&mask[n%8])
    for row in table:
        row["bit3"]=bit(row["flag_bytes"],3)
    fallback["bit3"]=bit(fallback["flag_bytes"],3)
    ix=read(next(iter(PINS)));files={r[0]:r for r in ix["source_files"]}
    actual,kinds=inventory(Path(npc).resolve(),ix)
    require(len(actual)==2205 and kinds=={"create":187,"template":49},"exact original source inventory")
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-FRONTIER-CI-20261223.json","caf1b8744c803b6f92081ddaee3753595f51fd94")["result"]
    want=receipt["templates"];out=defaultdict(list)
    for ref,p in sorted(actual.items()):
        if magic_kind(p)!="template":continue
        for i,entries in enumerate(iter_blocks(p)):
            fields=dict(entries)
            token=fields.get(b"templatename",b"").lower().decode("ascii","replace")
            if token not in want:continue
            v=dict(key=[ref,i],file_sha256=files[ref][2],**template_shape(entries))
            require(v in want[token]["variants"],"exact accepted original template")
            kind,value=candidate_type(fields.get(b"type"))
            matches=[t for t in table if t["type_numeric"]==value] if value is not None else []
            out[token].append(dict(key=[ref,i],source_type_kind=kind,source_type_numeric=value,
                                   source_type_sha256=digest(fields[b"type"]) if b"type" in fields else None,
                                   source_type_token=fields[b"type"].decode("ascii","strict") if b"type" in fields and re.fullmatch(rb"[A-Za-z0-9_]{1,64}",fields[b"type"]) else None,
                                   table_matches=matches,missing_type_fallback_not_assumed=True))
    require(all(len(out[k])==len(v["variants"]) for k,v in want.items()),"complete four-template variants")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs}
    loop=byname["_NPC_generateLoop"];seq=loop["instructions"]
    calls=[dict(va=va,instructions=window(seq,i,15,24)) for i,(va,op) in enumerate(seq) if "call" in op and "_CHAR_getDefaultChar" in op]
    require(len(calls)<=8,"bounded exact default calls")
    # Observe original flag-3 calls, without relying on descendant enum names.
    flag_sites=[]
    for f in funcs:
        if not re.search(r"MAP|NPC_searchCreatePoint|CHAR_.*(?:ove|alk|ollision)",f["symbol"],re.I):continue
        seq=f["instructions"]
        for i,(va,op) in enumerate(seq):
            if "call" not in op or "__CHAR_getFlg" not in op:continue
            nearby=window(seq,i,8,5)
            if any(re.search(r"\[esp\+0xc\],0x3$|push\s+0x3$",s) for _,s in nearby):
                flag_sites.append(dict(symbol=f["symbol"],va=va,instructions=nearby))
    require(len(flag_sites)<=100,"bounded map flag evidence")
    return dict(schema="stoneage.character-npc.template-type-flags.r1",table_rows=table,fallback=fallback,mask_bytes=mask.hex(),
                templates=dict(out),template_variant_count=sum(map(len,out.values())),source_rows=116,
                original_generation_default_calls=calls,original_flag3_map_sites=flag_sites,
                native_overability_verified=False,native_type_resolution_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.exe,a.report);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("table_rows","original_flag3_map_sites")},
                      "table_record_count":len(r["table_rows"]),"flag_byte_counts":dict(Counter(x["flag_bytes"] for x in r["table_rows"])),
                      "flag3_map_site_count":len(r["original_flag3_map_sites"]),
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
