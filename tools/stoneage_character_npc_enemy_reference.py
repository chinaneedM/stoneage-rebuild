"""Original NPCEnemy roster references; no battle, reward or quest dispatch.

Keep each preserved instance/template pair separate. Original numeric slots
are candidates, not a selected formation, interpreted stats or actual loot.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path

from tools.stoneage_character_npc_world_census import ROOT,read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_shop_reference import ACTIVITY_BYTES,ACTIVITY_SHA
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_enemy_instance_probe import parse_enemy_row,clean_lines,setup_value
from tools.stoneage_enemybase_probe import parse_file as parse_base
from tools.stoneage_recovered25_enemybase_runtime import consensus_enemybase_name
from tools.stoneage_preserved_item_shop_r44 import EXPECTED

CATALOGUE="STONEAGE-CHARACTER-NPC-MODULE-09-ORIGINAL-NPCENEMY-ROSTER-BRIDGE-R1.json"
CATALOGUE_BLOB="3d827b98d00c3caa6e779f34a36d28bd70945b75"

def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def catalogue():
    raw=(ROOT/CATALOGUE).read_bytes()
    require(len(raw)==172568 and sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==CATALOGUE_BLOB,"frozen roster bridge identity")
    c=json.loads(raw)
    require(len(c["create_refs"])==279 and len(c["argument_files"])==260 and
            len(c["source_enemy_number_to_paired_template_and_spr"])==230,"frozen source extent")
    return c

def checked(path,pin):
    raw=Path(path).read_bytes()
    require((len(raw),digest(raw))==pin,"original source identity: "+Path(path).name)
    return raw

def unique_row(rows,number):
    found=rows.get(number,())
    require(len(found)==1,"missing or ambiguous original table identity")
    return found[0]

def tables(data,setup,c):
    data=Path(data)
    checked(setup,EXPECTED["setup.cf"])
    active=(setup_value(setup,"enemyfile"),setup_value(setup,"enemybasefile"))
    pairs=[]
    for ename,bname in (("enemy.txt","enemybase.txt"),("enemy2.txt","enemybase2.txt")):
        for name in (ename,bname):
            p=c["original_table_byte_custody"][name]
            checked(data/name,(p["raw_size"],p["sha256"]))
        instance=defaultdict(list)
        n=0
        for line in clean_lines(data/ename):
            row,width,schema=parse_enemy_row(line)
            require(row is not None and str(width) in c["original_table_byte_custody"][ename]["field_width_histogram"],"original enemy row width")
            instance[row["ID"]].append(row);n+=1
        require(n==c["original_table_byte_custody"][ename]["rows"],"enemy table row count")
        base=defaultdict(list)
        rows,widths,malformed,raw_rows,_=parse_base(data/bname)
        require(not malformed and len(rows)==len(raw_rows)==c["original_table_byte_custody"][bname]["rows"],"original template row extent")
        for row,raw in zip(rows,raw_rows):
            base[row["TEMPNO"]].append((row,consensus_enemybase_name(raw[0])))
        pairs.append((ename,bname,instance,base))
    return active,pairs

def verify_roster(bridge,pairs):
    number,temp,graphic,petflag,*_=bridge
    out=[]
    for ename,bname,instance,base in pairs:
        e=unique_row(instance,number)
        t,name=unique_row(base,temp)
        require(e["TEMPNO"]==temp and t["IMGNUMBER"]==graphic and t["PETFLG"]==petflag,
                "paired original enemy/template identity drift")
        out.append(dict(instance_table=ename,template_table=bname,name=name,
                        raw_levels=(e["LV_MIN"],e["LV_MAX"]),raw_creation_limits=(e["CREATE_MIN"],e["CREATE_MAX"])))
    return dict(enemy_id=number,template_id=temp,graphic=graphic,template_petflag=petflag,pairs=out)

def load_enemies(npc,setup,data,activity,visual_rows,*,admitted_keys,extra_functions=None):
    npc=Path(npc).resolve()
    a=exact(Path(activity).read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    c=catalogue();active,pairs=tables(data,setup,c)
    original=indexed(c["create_refs"]);args={x[0]:x for x in c["argument_files"]}
    bridges={x[0]:x for x in c["source_enemy_number_to_paired_template_and_spr"]}
    require(len(args)==260 and len(bridges)==230,"unique original argument and enemy identities")
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={x[0]:x for x in index["source_files"]}
    visuals={tuple(x["key"]):x for x in visual_rows}
    functions=[x for x in a["function_rows"] if x[3]=="NPCEnemy"]
    if extra_functions is not None:
        require(len(extra_functions) in (20,27) and all(len(x)==10 and x[3]=="NPCEnemy" for x in extra_functions)
                and len({tuple(x[:2]) for x in extra_functions})==len(extra_functions)
                and not {tuple(x[:2]) for x in extra_functions}&{tuple(x[:2]) for x in functions},"disjoint exact additive function scope")
        functions=list(extra_functions)
    require(len(functions)==(248 if extra_functions is None else len(extra_functions)) and {tuple(x[:2]) for x in functions}<=set(admitted_keys),"NPCEnemy admitted denominator")
    out={};cache={};verified_args=set();rosters={};counts=Counter();templates=set();graphics=set()
    for ref,ordinal,floor,role,area,status,arg,argsha,tref,ti in functions:
        key=(ref,ordinal);v=visuals[key];src=source[key]
        require(status=="EXACT_FILE" and v["role"]==role and v["floor"]==floor and src[5]==floor and src[6]==v["graphic"],
                "original visual/argument identity")
        if ref not in cache:
            p=owner_path(npc,ref);pin=files[ref];raw=checked(p,(pin[1],pin[2]))
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref]
        require(digest(raw[src[2]:src[3]])==src[4],"original create block")
        fields=dict(blocks[ordinal]);refs=[value for k,value in blocks[ordinal] if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),"original argument assignment")
        require([arg,"EXACT_SAME_NPC_SUBTREE_PATH",argsha] in src[15],"original argument crosswalk")
        name_raw=fields.get(b"name",b"")
        name=consensus_enemybase_name(name_raw)
        if not name_raw.strip():counts["empty_original_names"]+=1
        elif name is None:counts["unresolved_original_name_encoding"]+=1
        else:name=name.strip()
        name_status="EMPTY" if not name_raw.strip() else "ENCODING_HELD" if name is None else "CONSENSUS"
        if arg not in verified_args:
            pin=files[arg];require(pin[2]==argsha,"original file hash crosswalk")
            checked(owner_path(npc,arg),(pin[1],pin[2]));verified_args.add(arg)
        old=original.get(key)
        if old is None:
            counts["unindexed_create"]+=1
            out[key]=dict(v,name=name,name_status=name_status,indexed=False,active=active)
            continue
        require(old[2]==src[4] and old[3]==floor and old[4]==tref and old[5]==ti and old[7]==arg and old[8]==argsha,
                "archived original source correspondence")
        archived=args[arg]
        require(archived[1]==argsha and archived[2]==files[arg][1],"archived argument identity")
        main,companion,item=archived[3:6]
        for number in set(main+companion):
            require(type(number) is int and number in bridges,"unresolved original roster number")
            if number not in rosters:
                row=verify_roster(bridges[number],pairs);rosters[number]=row
                templates.add(row["template_id"]);graphics.add(row["graphic"])
        counts["indexed_create"]+=1
        counts["main_slot_occurrences"]+=len(main)
        counts["companion_slot_occurrences"]+=len(companion)
        counts["raw_item_slot_occurrences"]+=len(item)
        counts["gym_raw_present"]+=archived[6] is not None
        counts["newnpcenemy_marker"]+=bool(archived[13])
        out[key]=dict(v,name=name,name_status=name_status,indexed=True,active=active,main=[rosters[n] for n in main],
                      companion=[rosters[n] for n in companion],raw_items=list(item),
                      raw_fields=dict(zip(("gym","dieact","entype","onebattle","warpfl","warpx","warpy"),archived[6:13])),
                      newnpcenemy=bool(archived[13]))
    require(len(out)==len(functions) and counts["indexed_create"]+counts["unindexed_create"]==len(functions),"complete source partition")
    if extra_functions is not None:
        require(counts["indexed_create"]==len(out),"all additional original roster sources indexed")
    return out,dict(schema="stoneage.character-npc.enemy-reference.r1",source_rows=len(out),
                    source_floors=len({v["floor"] for v in out.values()}),source_counts=dict(counts),
                    distinct_verified_arguments=len(verified_args),distinct_enemy_ids=len(rosters),
                    distinct_template_ids=len(templates),distinct_template_graphics=len(graphics),
                    original_table_pairs_checked=2,active_table_setup_values=list(active),
                    actual_formation_selected=False,combat_enabled=False,rewards_enabled=False,
                    quest_unlocked=False,user_save_modified=False,raw_assets_published=False)

def enemy_text(row):
    lines=["原始敌方配置参考（非当前可挑战阵容或战斗数值）",""]
    if not row["indexed"]:
        lines.append("原件身份已核对；历史源块索引缺失，不推测阵容。")
    else:
        lines.append("原设置表路径："+ " / ".join(v or "未明确设置" for v in row["active"]))
        lines.append("原始控制字段："+ "；".join(f"{k}={v if v is not None else '未记录'}" for k,v in row["raw_fields"].items()))
        for field,title in (("main","主敌人源槽"),("companion","伴随敌人源槽")):
            lines.extend(["",title])
            for i,record in enumerate(row[field],1):
                lines.append(f'{i}. 敌人编号 {record["enemy_id"]} / 模板 {record["template_id"]} / 图号 {record["graphic"]}')
                for pair in record["pairs"]:
                    lo,hi=pair["raw_levels"];a,b=pair["raw_creation_limits"]
                    lines.append(f'   {pair["instance_table"]} / {pair["template_table"]}: {pair["name"] or "原名待证"}；等级原字段 {lo}, {hi}；数量原字段 {a}, {b}')
        if row["raw_items"]:lines.append("原始 item 字段数字："+"、".join(map(str,row["raw_items"])))
    lines.extend(["","保留两套原表差异；不选择出战敌人、不计算伤害、不发放奖励或改变事件状态。"])
    return "\n".join(lines)

def show_enemy(root,row):
    import tkinter as tk
    from tkinter import ttk
    win=tk.Toplevel(root);win.title((row["name"] or ("（原名编码待证）" if row.get("name_status")=="ENCODING_HELD" else "（原名为空）"))+" · 原始敌方参考");win.transient(root)
    frame=ttk.Frame(win,padding=8);frame.pack(fill="both",expand=True)
    widget=tk.Text(frame,width=74,height=20,wrap="word")
    scroll=ttk.Scrollbar(frame,orient="vertical",command=widget.yview);widget.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");widget.pack(side="left",fill="both",expand=True)
    widget.insert("1.0",enemy_text(row));widget.configure(state="disabled")
    ttk.Button(win,text="确定",command=win.destroy).pack(pady=6)
    return win,widget

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","setup","data","activity","spawn","graphics"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tk-smoke",action="store_true");a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    cat=exact(a.activity.read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    enemies,result=load_enemies(a.npc,a.setup,a.data,a.activity,rows,admitted_keys={tuple(x[:2]) for x in cat["function_rows"]})
    if a.tk_smoke:
        import tkinter as tk
        root=tk.Tk();root.withdraw();n=0
        try:
            for row in enemies.values():
                win,widget=show_enemy(root,row)
                require(widget.get("1.0","end-1c")==enemy_text(row) and widget.cget("state")=="disabled","actual read-only enemy window")
                win.destroy();n+=1
            require(n==248,"actual enemy window extent")
        finally:root.destroy()
        result["actual_tk_enemy_windows"]=n
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
