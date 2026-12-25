"""Opt-in source-qualified courier reference on existing unified NPC visuals.

No quest flag, item, gold, experience, pet or save mutation. The accepted
four reused seed references are distinct from four source-cell overlaps.
A source reference window is not native quest execution.
"""
import hashlib
import json
from pathlib import Path

INDEX="STONEAGE-QUEST-STORY-ENTRY-COURIER-BINDINGS-20261225.json"
PINS={
    "STONEAGE-QUEST-STORY-ENTRY-COURIER-BINDINGS-20261225.json": "fa0b2a87d597f26a670c985f17d2bf8eadba856f",
    "STONEAGE-QUEST06-FOUR-VILLAGE-MAMMOTH-COURIER-SOURCE-R1.json": "4590822c125c070a443fd710ce87a2c3a0854d72",
    "STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json": "65ea22a70bad6d12b6f57e3d27950962f8ec6076",
    "STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json": "e4d8d14162cb7f267d5a8520cb50fa66ef696bc4",
    "STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json": "c8128e0e80fc9fd571d8c73fa942d82c90c710bb",
}

def require(ok,why):
    if not ok:
        raise ValueError(why)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_pinned(root,name):
    raw=(Path(root)/name).read_bytes()
    oid=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(oid==PINS[name],"courier evidence blob mismatch: "+name)
    return json.loads(raw)

def contract(index_path):
    index_path=Path(index_path)
    require(index_path.name==INDEX,"exact courier index filename required")
    root=index_path.parent
    idx=read_pinned(root,INDEX)
    base=read_pinned(root,"STONEAGE-QUEST06-FOUR-VILLAGE-MAMMOTH-COURIER-SOURCE-R1.json")
    gen=read_pinned(root,"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json")["result"]
    visual=read_pinned(root,"STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json")["result"]
    interaction=read_pinned(root,"STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json")["result"]
    require(idx["status"]=="SOURCE_METADATA_REFERENCE_ONLY" and not any(idx["negative_boundaries"].values()),"courier scope")
    def keyed(rows):
        result={tuple(x["key"]):x for x in rows}
        require(len(result)==len(rows),"duplicate accepted source key")
        return result
    generation=keyed(gen["source_rows"]); placement=keyed(visual["rows"]); arg=keyed(interaction["rows"])
    scripts={x["script"]:x for x in idx["scripts"]}
    create_files={x["original_CREATE_source_file"]:x["original_CREATE_whole_file_sha256"] for x in base["source_CREATEs"]}
    ready={};held={}
    for row in idx["npc_source_crosswalk"]["rows"]:
        k=(row["create_path"],row["ordinal"])
        g=generation[k];v=placement[k];x,y=row["quest_source_borncenter"]
        require(k not in ready and k not in held and g["block_sha256"]==row["block_sha256"] and
                g["floor"]==v["floor"]==row["floor"] and g["graphic"]==row["graphic"] and
                g["birth_rect"]==[x,y,x,y] and v["point"]==[x,y] and g["role"]==v["role"]=="WarpMan",
                "courier placement source mismatch")
        if v["status"]=="SOURCE_CELL_OVERLAP":
            held[k]=row["floor"];continue
        require(v["status"]=="REUSED_EXISTING_SEED","unsupported courier disposition")
        a=arg[k];s=scripts[row["script"]]
        require(a["argument_kind"]=="EXACT_FILE" and a["argument_ref"]==row["script"] and
                a["argument_sha256"]==row["script_sha256"]==s["sha256"] and
                a["block_sha256"]==row["block_sha256"] and a["disposition"]=="CP950_STRICT" and
                a["callback_execution_verified"] is False,"courier argument source mismatch")
        ready[k]=dict(key=k,floor=row["floor"],x=x,y=y,graphic=row["graphic"],role="WarpMan",
                      script=row["script"],script_sha256=row["script_sha256"],
                      create_sha256=create_files[k[0]],stages=s["source_stage_literals"])
    require(len(ready)==len(held)==4 and not set(ready)&set(held),"courier extent")
    return ready,held

def match_visuals(rows,ready):
    live={}
    for row in rows:
        k=tuple(row["key"])
        if k not in ready:continue
        want=ready[k]
        require(k not in live and all(row[f]==want[f] for f in ("floor","x","y","graphic","role")),
                "courier visual identity mismatch")
        live[k]=want
    require(set(live)==set(ready),"four exact existing courier seed visuals required")
    return live

def existing_readonly_warp(pack,k,row):
    """Allow only the identical existing indexed, non-executable seven-section reference.

    Keep the old row intact. The opt-in quest tag has exclusive click routing.
    """
    require(not any(k in getattr(pack,field,{}) for field in ("texts","shops","exchanges","services","enemies")),
            "existing non-warp interaction collision")
    existing=getattr(pack,"warps",{}).get(k)
    if existing is None:return False
    require(all(existing.get(f)==row[f] for f in ("floor","x","y","graphic","role")) and
            existing.get("indexed") is True and
            not any(f in existing for f in ("paid_return_site","level_route","multiplier_route","wallet117_reference","held_simple_literal")),
            "existing warp is not identical read-only source")
    sections=existing.get("sections",())
    require([s["marker"] for s in sections]==["NOFREE"]+["TALKEVENT"+str(i) for i in range(1,7)] and
            all(not s["targets"] and s["source_has_money"] is False for s in sections),
            "existing warp has executable or mismatched source segments")
    for s in sections[4:]:
        expected={"FREE","AddGold","AddExps"}|({"DelItem"} if s["marker"]!="TALKEVENT6" else set())
        require(set(s["fields"])==expected,"existing warp reward field drift")
    return True

def bind(pack,npc_dir,index_path):
    ready,held=contract(index_path)
    live=match_visuals(pack.rows,ready)
    root=Path(npc_dir).resolve()
    def private_file(ref,sha):
        path=(root/ref).resolve()
        require(path.is_relative_to(root) and path.is_file(),"courier private source missing")
        raw=path.read_bytes()
        require(digest(raw)==sha,"courier private source SHA mismatch")
        return raw
    reused_readonly=0
    for k,row in live.items():
        private_file(k[0],row["create_sha256"])
        private_file(row["script"],row["script_sha256"]).decode("cp950","strict")
        reused_readonly+=int(existing_readonly_warp(pack,k,row))
    pack.quest_references=live
    return {"reference_count":len(live),"held_overlap_count":len(held),"reused_readonly_warp_count":reused_readonly,"quest_execution_enabled":False}

def tag(key):
    return "npc_quest_courier_"+hashlib.sha256(json.dumps(list(key),separators=(",",":")).encode()).hexdigest()[:32]

def eligible(pack,key,position,visible):
    # Same adjacent-cell rule as the NPC text reference, without importing
    # its image/GUI stack into the source-metadata gate.
    key=tuple(key)
    row=getattr(pack,"quest_references",{}).get(key)
    if row is None or key not in visible or not pack.source_present(key):return None
    if row["floor"]!=position.floor_id or max(abs(row["x"]-position.x),abs(row["y"]-position.y))!=1:return None
    return row

def reference_text(row):
    lines=["新人委托 · 原始条件参考（仅查看，不能接取或交付）",
           "原始脚本："+row["script"]]
    for s in row["stages"]:
        lo,hi=s["source_level_literal_range"]
        need=("物品 ID "+str(s["source_required_ITEM"]) if "source_required_ITEM" in s
              else "宠物条件 "+s["source_required_PET_literal"])
        lines.append(f"等级 {lo}–{hi}：{need}；源石币 {s['AddGold_literal']}，源经验 {s['AddExps_literal']}")
    lines.extend(("30级条件、分支优先级、宠物条件及消耗语义仍待验证。",
                  "未改变物品、石币、经验、任务旗标或存档。"))
    return "\n".join(lines)
