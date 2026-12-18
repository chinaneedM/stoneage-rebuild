"""Bounded same-carrier chatroom source and compiled call-site evidence.

No original executable execution, no dialogue or inventory mutation.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tools.stoneage_map_world_chatroom_approach import chatroom_source_rows, require
from tools.stoneage_map_world_priority_warpman import key_fields
from tools.stoneage_transport_usage_probe import merge_file
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES, DIRECT, BRANCH
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

SYMBOLS = ("_NPC_ExChangeManTalked", "_NPC_TypeCheck", "_NPC_AcceptMain",
           "_NPC_AcceptDel", "_NPC_ItemFullCheck", "_NPC_EventAddItem",
           "_NPC_Util_isFaceToFace", "_NPC_Util_isFaceToChara",
           "_NPC_WarpManTalked", "_NPC_WarpMan_selectWindow",
           "_NPC_WarpManWindowTalked", "_NPC_WarpManPassCheck")
FOCUS = re.compile(r"FaceToFace|FaceToChara|CoordinationDir|TypeCheck|EventCheck|Accept|ItemFullCheck|EventAddItem|EventDelItem|DelGold|WarpMan|warpToSpecificPoint|CHAR_getInt|GetStrFromStr|strchr|strstr", re.I)


def scalar(fields,key):
    values=fields.get(key,[])
    require(len(values)==1,"chatroom scalar drift: "+key.decode("ascii"))
    return values[0]


def ids(value):
    require(re.fullmatch(rb"[0-9]+(?:,[0-9]+)*",value) is not None,"chatroom item list syntax")
    result=[int(x) for x in value.split(b",")]
    require(len(result)==len(set(result)),"chatroom duplicated item IDs")
    return result


def source_contract(issuer, outbound, inbound, ticket, target, back):
    # EventEnd separates the source sections; do not flatten repeated keys.
    blocks=[key_fields(x.strip(b"|\r\n")) for x in issuer.split(b"EventEnd") if x.strip(b"|\r\n")]
    require(len(blocks)==2,"chatroom event block count")
    first,second=blocks
    require(scalar(first,b"type")==b"ACCEPT" and scalar(second,b"type")==b"MESSAGE"
            and scalar(first,b"eventno")==scalar(second,b"eventno")==b"-1"
            and scalar(first,b"event")==b"LV>0"
            and scalar(second,b"event")==f"ITEM={ticket}".encode()
            and scalar(first,b"getitem")==str(ticket).encode(),"chatroom issue event shape")
    issue_del=ids(scalar(first,b"delitem"))
    require(ticket not in issue_del and len(issue_del)==9,"chatroom issuer deletion scope")
    gates=[]
    for data,expected in ((outbound,target),(inbound,back)):
        fields=key_fields(data)
        free=scalar(fields,b"free")
        require(free in (f"ITEM={ticket}".encode(),f"ITEM={ticket}*1".encode()),
                "chatroom gate ticket")
        require(scalar(fields,b"money")==b"-1" and scalar(fields,b"warp")==",".join(map(str,expected)).encode(),
                "chatroom gate money or target drift")
        gates.append(dict(free=free.decode("ascii"),money=-1,warp=list(expected),
                          floor_field_ids=ids(scalar(fields,b"floor")) if b"floor" in fields else [],
                          delete_ids=ids(scalar(fields,b"delitem"))))
    require(gates[0]["floor_field_ids"]==[111,112,113,114,115,116] and not gates[1]["floor_field_ids"],
            "chatroom Floor field drift")
    require(set(gates[0]["delete_ids"])==set(issue_del)
            and set(gates[1]["delete_ids"])==set(issue_del)|{ticket,2609}
            and len(gates[1]["delete_ids"])==11,"chatroom gate deletion scope")
    return dict(ticket=ticket,issue_condition="LV>0",issue_delete_ids=issue_del,
                issue_existing_ticket_condition=f"ITEM={ticket}",outbound=gates[0],inbound=gates[1],
                selected_event_verified=False,actual_item_grant_verified=False,
                negative_money_semantics_verified=False)


def source_rows(npc_dir):
    out=[]
    for row in chatroom_source_rows(npc_dir):
        data=[merge_file(npc_dir/row[k]["script"]) for k in ("issuer","gate","return_gate")]
        out.append(dict(floor=row["floor"],**source_contract(*data,row["ticket"],row["target"],row["return_target"])))
    return out


def compiled_screen(functions):
    result={}
    for symbol in SYMBOLS:
        found=[f for f in functions if f["symbol"]==symbol]
        require(len(found)<=1,"ambiguous chatroom symbol: "+symbol)
        if not found:
            result[symbol]=dict(status="SYMBOL_NOT_FOUND")
            continue
        fn=found[0];ins=fn["instructions"]
        require(ins and ins[0][0]==fn["va"] and len(dict(ins))==len(ins),"chatroom instruction identity")
        calls=[]
        for i,(va,line) in enumerate(ins):
            call=DIRECT.fullmatch(line)
            if not call or not FOCUS.search(call[2]):continue
            window=ins[max(0,i-7):i+9]
            branches=[dict(va=a,target=int(m[1],16),mnemonic=t.split()[0])
                      for a,t in window if (m:=BRANCH.fullmatch(t))]
            calls.append(dict(va=va,target=call[2],window=window,branches=branches))
        result[symbol]=dict(status="DECODED_CANDIDATES",entry=fn["va"],instruction_count=len(ins),
                            trace_sha256=sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
                            focused_call_count=len(calls),focused_calls=calls[:32])
    return result


def run(npc_dir,exe):
    raw=exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"original exe identity")
    rows=source_rows(npc_dir)
    decoded=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                    text=True,errors="replace",timeout=60)
    return dict(schema="stoneage.map-world.chatroom-native-screen.r1",source_rows=rows,
                exe_sha256=EXE_EXPECTED_SHA,compiled=compiled_screen(parse_disassembly(decoded)),
                native_execution=False,talk_semantics_verified=False,negative_money_semantics_verified=False,
                ticket_issued=False,dialogue_dispatched=False,new_active_edges=0,raw_assets_published=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--npc-dir",type=Path,required=True)
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.npc_dir,a.exe),sort_keys=True))


if __name__=="__main__":main()
