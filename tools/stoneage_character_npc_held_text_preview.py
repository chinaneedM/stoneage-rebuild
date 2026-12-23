"""Owner-local literal previews of six nonempty held original text files.

No delimiter selection, substitution, escape interpretation, dialogue invention,
native callback, or original source publication.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_held_text_shapes import run,shapes
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks

def digest(raw):return sha256(raw).hexdigest()

def preview_payload(raw,role,shape):
    require(role in ("TownPeople","SignBoard") and shapes(raw,role)==shape
            and shape["decode"]=="CP950_STRICT" and not shape["empty_text"]
            and shape["control_count"]==0,"nonempty exact printable held source")
    # Preserve original delimiters, escaped sequences and placeholders literally.
    # The heading prevents this from being mistaken for an executed dialogue.
    return "原文件只读预览（非原版对白执行）\n未执行随机选句、转义或动态替换。\n\n"+raw.decode("cp950","strict").rstrip("\r\n")

def prepare(npc,visual_rows,admitted,texts):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-HELD-TEXT-SHAPES-CI-20261223.json","d2218cb1789c94f3c2db43df36351c8bc9db8b5a")
    require(proof["run_id"]==51289376805 and proof["job_id"]==158436401248,"accepted original held text receipt")
    actual=run(npc)
    require(actual==proof["result"],"exact original held source replay")
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    visual={tuple(r["key"]):r for r in visual_rows}
    root=Path(npc).resolve();out={};holds=Counter()
    for r in actual["rows"]:
        key=tuple(r["key"])
        require(key in admitted and key in visual and key not in texts,"exact unbound visible source")
        if r["source_kind"]!="EXACT_FILE":
            holds[r["source_kind"]]+=1;continue
        if r["shape"]["empty_text"]:
            holds["EMPTY_FILE"]+=1;continue
        ref,ordinal=key;s=src[key];v=visual[key]
        require((v["floor"],v["graphic"],v["role"])==(s[5],s[6],r["role"]),"exact visual/source identity")
        p=owner_path(root,ref);raw=p.read_bytes();pin=files[ref]
        require((len(raw),digest(raw))==(pin[1],pin[2]) and digest(raw[s[2]:s[3]])==s[4],"exact create block")
        entries=list(iter_blocks(p))[ordinal];args=[val for k,val in entries if k==b"enemy"]
        arg=r["argument_ref"];sha=r["argument_sha256"]
        require(len(args)==1 and args[0].partition(b"|")[2]==b"file:"+arg.encode("ascii")
                and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",sha]],"exact original argument link")
        data=owner_path(root,arg).read_bytes();pin=files[arg]
        require((len(data),digest(data))==(pin[1],pin[2]) and pin[2]==sha,"exact original text bytes")
        try:label=dict(entries).get(b"name",b"").decode("cp950","strict").strip()
        except UnicodeDecodeError:label=""
        payload=preview_payload(data,r["role"],r["shape"])
        out[key]=dict(v,name=(label or "（原名为空或编码待证）")+" · 原文件只读预览",
                      text=payload,options=(payload,),held_source_preview=True)
    require(len(out)==6 and holds=={"MISSING_FILE":15,"NO_ARGUMENT":5,"EMPTY_FILE":1},"exact held preview partition")
    require(Counter(v["role"] for v in out.values())=={"TownPeople":1,"SignBoard":5},"exact source preview roles")
    return out,dict(readonly_previews=6,ordinary_dialogue_additions=0,remaining_text_holds=21,
                    hold_counts=dict(holds),native_selection_executed=False,dynamic_substitution_executed=False,
                    raw_source_published=False,quest_unlocked=False)
