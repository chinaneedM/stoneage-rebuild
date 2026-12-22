"""Exact owner-local simple TownPeople/SignBoard text references.

No original text or names leave memory. No collision, native script execution,
NPC state, transaction, quest or save mutation. Complex source text is held.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from random import SystemRandom
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_npc_world_graph_probe import iter_blocks

MANIFEST_SHA="da2f1a0b49690b6b8d54c1700b93ba10ed36d53356fb4db8b9af57b2aab671e1"
EXPANDED_SHA="59a7f164239ba57aa575148454e8024422b1d6c7f1d6a4714dabe92514fbfa2f"
SIGNBOARD_SHA="cca61e00f9d9289e478671e33fc974d08cbf11b71c00bc32d85a76d89258e8f6"

def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def owner_path(root,ref):
    p=(root/ref).resolve()
    require(p.is_relative_to(root),"source path outside NPC root")
    return p

def simple_text(raw,name):
    try:
        text=raw.decode("cp950","strict").rstrip("\r\n")
        label=name.decode("cp950","strict").strip()
    except UnicodeDecodeError:return "decode_held",None
    if not text or not label:return "empty",None
    if any(s in text for s in (",","\\n","\r","\n")):return "multi_or_control",None
    if any(ord(c)<32 for c in text+label):return "multi_or_control",None
    return "simple_text",(label,text)

def expanded_text(raw,name,role,*,boards=False):
    """Stable descendant TownPeople comma alternatives, not quest branches.

    Restrict to printable single physical line, no escape, dynamic or pipe
    syntax. SignBoard commas are literal, never a random alternative.
    """
    try:
        text=raw.decode("cp950","strict").rstrip("\r\n")
        label=name.decode("cp950","strict").strip()
    except UnicodeDecodeError:return "decode_held",None
    if not text or not label:return "empty",None
    if any(ord(ch)<32 or ord(ch)==127 for ch in text+label):
        return "control_or_physical_line",None
    # Descendant message-window source explicitly unescapes literal \n.
    # Decode CP950 first so a trail byte 0x5c cannot be mistaken for an escape.
    if boards and role=="SignBoard" and "\\n" in text:
        remaining=text.replace("\\n","")
        if (not any(ch in remaining for ch in ("\\","%","|")) and
                "[style " not in text and len(text.encode("cp950"))<=900):
            return "linebreak_qualified",(label,(text.replace("\\n","\n"),))
    if any(ch in text for ch in ("\\","%","|")):return "escaped_or_dynamic",None
    if role=="TownPeople":
        options=tuple(text.split(","))
        if any(not v.strip() or len(v.encode("cp950"))>=4096 for v in options):
            return "empty_or_long_token",None
    elif role=="SignBoard":
        if len(text.encode("cp950"))>900:return "long_board",None
        options=(text,)
    else:raise ValueError("unsupported text reference role")
    return "qualified",(label,options)

def choose_text(row,*,choose=None):
    options=row.get("options")
    if options is None:return row["text"]
    if choose is None:choose=SystemRandom().choice
    selected=choose(options)
    require(selected in options,"preview selection outside original alternatives")
    return selected

def load_texts(npc_dir,visual_rows,*,index=None,expanded=False,boards=False):
    require(not boards or expanded,"linebreak boards require expanded text mode")
    root=Path(npc_dir).resolve()
    if index is None:index=read(next(iter(PINS)))
    source=indexed(index["create_rows"])
    file_rows={x[0]:x for x in index["source_files"]}
    cache={};texts={};counts=Counter();manifest=[]
    for row in visual_rows:
        role=row["role"]
        if role not in ("TownPeople","SignBoard"):continue
        key=tuple(row["key"]);ref,ordinal=key
        s=source[key];counts[role,"rows"]+=1
        require(s[5]==row["floor"] and s[6]==row["graphic"],"visual/source identity")
        if ref not in cache:
            p=owner_path(root,ref);raw=p.read_bytes();f=file_rows[ref]
            require(len(raw)==f[1] and digest(raw)==f[2],"original create file identity")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref]
        require(0<=s[2]<s[3]<=len(raw) and digest(raw[s[2]:s[3]])==s[4],"original create slice identity")
        entries=blocks[ordinal];fields=dict(entries)
        refs=[v for k,v in entries if k==b"enemy"]
        m=re.fullmatch(rb"[^|]+\|file:([^|]+)",refs[0]) if len(refs)==1 else None
        if not m:counts[role,"no_exact_file_ref"]+=1;continue
        try:arg=m[1].decode("ascii")
        except UnicodeDecodeError:counts[role,"non_ascii_path"]+=1;continue
        p=owner_path(root,arg)
        if not p.is_file():
            require(arg not in file_rows,"expected original argument missing")
            counts[role,"missing"]+=1;continue
        f=file_rows[arg];arg_raw=p.read_bytes()
        require(len(arg_raw)==f[1] and digest(arg_raw)==f[2],"original argument identity")
        require([arg,"EXACT_SAME_NPC_SUBTREE_PATH",f[2]] in s[15],"original argument reference identity")
        status,pair=(expanded_text(arg_raw,fields.get(b"name",b""),role,boards=boards) if expanded
                     else simple_text(arg_raw,fields.get(b"name",b"")))
        counts[role,status]+=1
        if pair is None:continue
        base=[ref,ordinal,row["floor"],role,arg,digest(arg_raw)]
        if expanded:
            texts[key]=dict(row,name=pair[0],text=pair[1][0],options=pair[1])
            manifest.append(base+[len(pair[1])])
        else:
            texts[key]=dict(row,name=pair[0],text=pair[1])
            manifest.append(base)
    checksum=digest(json.dumps(sorted(manifest),separators=(",",":"),ensure_ascii=True).encode())
    if expanded:
        expected_count,expected_options,expected_sha=(513,1003,SIGNBOARD_SHA) if boards else (372,862,EXPANDED_SHA)
        require(len(texts)==expected_count and counts["TownPeople","qualified"]==344 and counts["SignBoard","qualified"]==28
                and checksum==expected_sha and sum(len(v["options"]) for v in texts.values())==expected_options,
                "exact original expanded-text reference denominator")
        if boards:
            require(counts["SignBoard","linebreak_qualified"]==141 and counts["SignBoard","escaped_or_dynamic"]==5
                    and sum(v["text"].count("\n") for v in texts.values() if v["role"]=="SignBoard")==460,
                    "original static signboard linebreak coverage")
        checked=0
        for row in texts.values():
            for i,v in enumerate(row["options"]):
                require(choose_text(row,choose=lambda values,i=i:values[i])==v,"source alternative selection")
                checked+=1
        return texts,dict(schema=("stoneage.character-npc.signboard-linebreak-reference.r1" if boards else "stoneage.character-npc.expanded-text-reference.r1"),
                          role_counts={f"{r}/{k}":v for (r,k),v in sorted(counts.items())},
                          text_reference_rows=len(texts),floors=len({x["floor"] for x in texts.values()}),
                          original_alternative_occurrences=checked,manifest_sha256=checksum,
                          decoded_board_linebreaks=sum(v["text"].count("\n") for v in texts.values() if v["role"]=="SignBoard"),
                          original_text_published=False,native_random_generator_verified=False,
                          actual_dialogue_window_verified=False,npc_instances_created=0,quest_unlocked=False)
    require(len(texts)==82 and counts["TownPeople","simple_text"]==54 and counts["SignBoard","simple_text"]==28
            and checksum==MANIFEST_SHA,"exact original simple-text reference denominator")
    return texts,dict(schema="stoneage.character-npc.simple-text-reference.r1",
                      role_counts={f"{r}/{k}":v for (r,k),v in sorted(counts.items())},
                      text_reference_rows=len(texts),floors=len({x["floor"] for x in texts.values()}),
                      distinct_paths=len({x[4] for x in manifest}),manifest_sha256=checksum,
                      original_text_published=False,actual_dialogue_window_verified=False,
                      npc_instances_created=0,quest_unlocked=False)

def reference_tag(key):
    return "npc_original_text_"+digest(json.dumps(list(key),separators=(",",":")).encode())[:32]

def can_read(row,position,visible_keys):
    return (tuple(row["key"]) in visible_keys and row["floor"]==position.floor_id and
            max(abs(row["x"]-position.x),abs(row["y"]-position.y))==1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("spawn","graphics","npc"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument('--expanded',action='store_true')
    p.add_argument('--boards',action='store_true')
    a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),
                 exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    _,result=load_texts(a.npc,rows,expanded=a.expanded,boards=a.boards)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
