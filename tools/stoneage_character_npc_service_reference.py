"""Remaining original NPC service parameters, as owner-local read-only references.

A source field is not a verified callback, dialogue, service price or permission.
Unknown syntax and original undecodable names stay unresolved.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_shop_reference import ACTIVITY_BYTES,ACTIVITY_SHA
from tools.stoneage_character_npc_text_reference import owner_path,reference_tag
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_recovered25_enemybase_runtime import consensus_enemybase_name

ROLES={"Action":8,"Bankman":8,"Charm":4,"Dengon":34,"FMPKCallMan":5,"FMPKMan":9,"FMWarpMan":9,
       "Familyman":16,"FmDengon":16,"FmHealer":4,"FmLetter":4,"Healer":4,"Mic":4,"PetShop":15,
       "PetSkillShop":21,"PoolItemShop":5,"SavePoint":21,"Scheduleman":5,"TimeMan":32,"WindowHealer":24,"Windowman":17}
# Count actual role totals below, not an inferred service implementation.
EXPECTED_ARG_COUNTS={
    "Action":{"EXACT_FILE":8},"Bankman":{"INLINE_OR_COMPLEX":8},"Charm":{"NO_ARGUMENT":4},
    "Dengon":{"NO_ARGUMENT":34},"FMPKCallMan":{"EXACT_FILE":5},"FMPKMan":{"EXACT_FILE":9},
    "FMWarpMan":{"EXACT_FILE":9},"Familyman":{"INLINE_OR_COMPLEX":16},"FmDengon":{"NO_ARGUMENT":16},
    "FmHealer":{"INLINE_OR_COMPLEX":4},"FmLetter":{"INLINE_OR_COMPLEX":4},"Healer":{"INLINE_OR_COMPLEX":4},
    "Mic":{"EXACT_FILE":4},"PetShop":{"EXACT_FILE":15},"PetSkillShop":{"EXACT_FILE":21},
    "PoolItemShop":{"EXACT_FILE":5},"SavePoint":{"EXACT_FILE":21},"Scheduleman":{"EXACT_FILE":5},
    "TimeMan":{"EXACT_FILE":32},"WindowHealer":{"INLINE_OR_COMPLEX":24},"Windowman":{"INLINE_OR_COMPLEX":17}}
MODELS={"Healer":"既有治疗参考模型","WindowHealer":"既有收费治疗参考模型","SavePoint":"既有存档点参考模型",
        "TimeMan":"既有时间人物参考模型","Windowman":"既有窗口控制参考模型"}

def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def parameter_summary(raw):
    # Decode before interpreting delimiters: a CP950 trail byte can equal '|'.
    # Only complete ASCII field keys and exact decimal tokens are recognized.
    try:text=raw.decode("cp950","strict")
    except UnicodeDecodeError:return [],0,"ENCODING_HELD"
    fields=[];opaque=0
    for part in re.split(r"[\r\n|]+",text):
        part=part.strip()
        if not part or part.startswith("#"):continue
        m=re.fullmatch(r"([A-Za-z][A-Za-z0-9_]{0,63})\s*:\s*(.*)",part)
        if not m:
            opaque+=1;continue
        key,value=m.groups()
        numeric=value if re.fullmatch(r"[+-]?[0-9]+(?:\s*,\s*[+-]?[0-9]+)*",value) and len(value)<=256 else None
        fields.append((key,numeric))
    return fields,opaque,"CP950_STRICT"

def load_services(npc,activity,visual_rows,*,admitted_keys):
    npc=Path(npc).resolve()
    cat=exact(Path(activity).read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={x[0]:x for x in index["source_files"]}
    visuals={tuple(x["key"]):x for x in visual_rows}
    selected=[x for x in cat["function_rows"] if x[3] in ROLES]
    require(len(selected)==265 and Counter(x[3] for x in selected)==ROLES
            and {tuple(x[:2]) for x in selected}<=set(admitted_keys),"remaining admitted service partition")
    out={};cache={};args={};counts=Counter();role_counts={role:Counter() for role in ROLES};parse_counts=Counter()
    field_counts=Counter();model_refs=Counter()
    for ref,ordinal,floor,role,area,status,arg,argsha,tref,ti in selected:
        key=(ref,ordinal);v=visuals[key];s=source[key]
        require(v["role"]==role and v["floor"]==floor and s[5]==floor and s[6]==v["graphic"],"service visual source")
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"original service create file")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref]
        require(digest(raw[s[2]:s[3]])==s[4],"original service source block")
        fields=dict(blocks[ordinal]);refs=[value for k,value in blocks[ordinal] if k==b"enemy"]
        require(len(refs)==1,"unique original template argument")
        payload=refs[0].partition(b"|")[2]
        if status=="EXACT_FILE":
            require(payload==b"file:"+arg.encode("ascii") and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",argsha] in s[15],
                    "original exact service file assignment")
            if arg not in args:
                data=owner_path(npc,arg).read_bytes();pin=files[arg]
                require((len(data),digest(data))==(pin[1],pin[2]) and pin[2]==argsha,"original service parameter identity")
                args[arg]=(data,argsha)
            data,sh=args[arg];require(sh==argsha,"shared parameter identity")
        elif status=="NO_ARGUMENT":
            require(not payload and arg is None and argsha is None,"original empty argument")
            data=b""
        elif status=="INLINE_OR_COMPLEX":
            require(payload and (not payload.startswith(b"file:") or b"|" in payload) and arg is None and argsha is None,
                    "original inline/complex argument shape")
            data=payload
        else:raise ValueError("unexpected service argument source class")
        name_raw=fields.get(b"name",b"")
        name=consensus_enemybase_name(name_raw)
        name_status="EMPTY" if not name_raw.strip() else "ENCODING_HELD" if name is None else "CONSENSUS"
        parsed,opaque,parse_status=parameter_summary(data)
        counts[status]+=1;role_counts[role][status]+=1;parse_counts[parse_status]+=1
        field_counts.update(k for k,_ in parsed)
        if role in MODELS:model_refs[role]+=1
        config=None
        if role=="WindowHealer":
            from tools.stoneage_character_npc_recovery_runtime import parse_window_config
            require(status=="INLINE_OR_COMPLEX","original recovery inline parameter")
            config=parse_window_config(data)
            require(config is not None,"original recovery parameter shape")
        record=None;disposition=None
        if role=="SavePoint":
            from tools.stoneage_character_npc_recordpoint_runtime import parse_config
            require(status=="EXACT_FILE","original record point parameter file")
            record,disposition=parse_config(data)
        skillshop=None
        if role=="PetSkillShop":
            from tools.stoneage_character_npc_petskill_learning import parse_skillshop
            require(status=="EXACT_FILE","original skill shop parameter file")
            skillshop=parse_skillshop(data)
        petshop=None
        if role=="PetShop":
            from tools.stoneage_character_npc_pet_sale import source_config
            require(status=="EXACT_FILE","original pet shop parameter file")
            petshop=source_config(s[4],argsha,floor,v["graphic"])
        out[key]=dict(v,name=name,name_status=name_status,argument_status=status,fields=parsed,
                      opaque_tokens=opaque,parse_status=parse_status,model=MODELS.get(role),mp_recovery_config=config,
                      record_config=record,record_disposition=disposition,skillshop_config=skillshop,petshop_config=petshop)
    require(len(out)==265 and all(role_counts[k]==v for k,v in EXPECTED_ARG_COUNTS.items()),"original service role/source partition")
    return out,dict(schema="stoneage.character-npc.service-reference.r1",source_rows=len(out),
                    source_floors=len({x["floor"] for x in out.values()}),role_counts=ROLES,
                    source_counts=dict(counts),distinct_exact_files=len(args),parse_counts=dict(parse_counts),
                    original_recognized_field_occurrences=sum(field_counts.values()),
                    original_opaque_token_occurrences=sum(x["opaque_tokens"] for x in out.values()),
                    model_reference_rows=dict(model_refs),actual_service_execution=False,
                    user_save_modified=False,quest_unlocked=False,raw_assets_published=False)

def service_tag(key):return "npc_service_"+reference_tag(key)

def service_text(row):
    lines=["原始功能参数参考（不执行服务或任务）","",f'原始功能标识：{row["role"]}',
           f'参数来源：{row["argument_status"]}']
    if row["model"]:lines.append("工程已有机制："+row["model"]+"（尚未绑定执行）")
    if row["parse_status"]=="ENCODING_HELD":lines.append("原始参数编码待证，不代填。")
    for k,value in row["fields"]:
        lines.append(k+"："+(value if value is not None else "原字段存在；语义未解析"))
    if row["opaque_tokens"]:lines.append(f'未解读的原始片段：{row["opaque_tokens"]}；保留不猜测。')
    lines.extend(["","原始数字字段不是实际费用或执行结果。","不改变生命、宠物、石币、物品、位置、事件状态或存档。"])
    return "\n".join(lines)

def show_service(root,row,*,recover_mp=None,register_point=None,learn_skill=None,sell_pet=None,board_pet=None):
    import tkinter as tk
    from tkinter import ttk
    label=row["name"] or ("（原名编码待证）" if row["name_status"]=="ENCODING_HELD" else "（原名为空）")
    win=tk.Toplevel(root);win.title(label+" · 原始功能参考");win.transient(root)
    frame=ttk.Frame(win,padding=8);frame.pack(fill="both",expand=True)
    widget=tk.Text(frame,width=68,height=18,wrap="word")
    scroll=ttk.Scrollbar(frame,orient="vertical",command=widget.yview);widget.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");widget.pack(side="left",fill="both",expand=True)
    widget.insert("1.0",service_text(row));widget.configure(state="disabled")
    if recover_mp is not None and row.get("mp_recovery_config") is not None:
        ttk.Button(win,text="气力恢复（单机参考）",command=recover_mp).pack(pady=4)
    if register_point is not None and row.get("record_disposition")=="qualified":
        ttk.Button(win,text="登记记录点（单机参考）",command=register_point).pack(pady=4)
    if learn_skill is not None and row.get("skillshop_offers"):
        ttk.Button(win,text="学习技能（单机参考）",command=learn_skill).pack(pady=4)
    if sell_pet is not None and row.get("pet_sale_sources"):
        ttk.Button(win,text="出售宠物（单机参考）",command=sell_pet).pack(pady=4)
    if board_pet is not None and row.get("pet_boarding_sources"):
        ttk.Button(win,text="寄存／领回（版本参考）",command=board_pet).pack(pady=4)
    ttk.Button(win,text="确定",command=win.destroy).pack(pady=6)
    return win,widget

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","activity","spawn","graphics"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tk-smoke",action="store_true");a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    cat=exact(a.activity.read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    services,result=load_services(a.npc,a.activity,rows,admitted_keys={tuple(x[:2]) for x in cat["function_rows"]})
    if a.tk_smoke:
        import tkinter as tk
        root=tk.Tk();root.withdraw();n=0
        try:
            for row in services.values():
                win,w=show_service(root,row)
                require(w.get("1.0","end-1c")==service_text(row) and w.cget("state")=="disabled","actual read-only service window")
                win.destroy();n+=1
            require(n==265,"actual service window extent")
        finally:root.destroy()
        result["actual_tk_service_windows"]=n
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
