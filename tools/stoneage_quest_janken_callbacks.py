"""Original public Janken confirmation and hand callbacks on a scratch CPU.

Execute the exact caller, native selector, entry helpers, judge and target
parser, never the game process. Window send, deletion, random, warp and
action services are bounded stand-ins. A tie and second hand keep the same
synthetic inventory, not a newly constructed admission. No private text or
real effects are exported. Descendant rules are explicit test hypotheses.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_janken_native as j
from tools import stoneage_quest_quiz_entry_threshold as quiz
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC,PERSON,RAM,SIZE,STACK,END,EXE_EXPECTED_SHA,Probe,symbols
from tools.stoneage_quest_exchange_sites import _load

ARCHIVE="STONEAGE-QUEST-JANKEN-HELPERS-20261231.json"
ARCHIVE_BLOB="d3f513a583151f40c9c81365e93bcf73a08a3ae4"
SELECT="_NPC_Janken_selectWindow"
WINDOW="_NPC_JankenWindowTalked"
JUDGE="_NPC_JnakenJudge"
SEND="_lssproto_WN_send"
START,MAIN,END_WINDOW=210,211,212
YES,NO=4,8
HANDS=(3,5,7)
DRAWS=(0,1,2)
SELECT_WINDOW=[1,2,0,MAIN,0]
NOTICE_WINDOW=[1,0,1,END_WINDOW,0]
DATA=RAM+36032
SYMBOLS=j.ENTRIES|{SELECT,WINDOW,JUDGE}


def accepted():
    r=_load(ARCHIVE,ARCHIVE_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7
            and o["verified"] and o["carrier_sha256"]==EXE_EXPECTED_SHA
            and j.qualify(o["inventory_controls"],o["destination_controls"],o["configurations"])
            and SYMBOLS<={v["symbol"] for v in o["native_functions"]}
            and not any(o[k] for k in ("original_callback_executed","actual_ticket_consumed",
                "actual_warp","actual_random_draw","actual_network","production_handler_enabled",
                "save_modified","private_text_exported")),"different original Janken helper receipt")
    return o


def admission_cases():
    return tuple((label,bag,fault,YES,1) for label,bag,fault in j.cases())+(
        ("decline",{5:j.TICKET},False,NO,1),("distant",{5:j.TICKET},False,YES,2))


def outcome(selection,draw):
    require(selection in HANDS and draw in DRAWS,"different controlled hand")
    hand=HANDS.index(selection)
    return "tie" if hand==draw else "win" if (hand,draw) in ((2,0),(0,1),(1,2)) else "lose"


def matches_admission(row,baseline,case):
    label,bag,fault,select,distance=case
    old=[list(v) for v in sorted(bag.items())]
    if not (row["status"]=="returned" and row["distance_calls"]==1 and
            row["draw_values"]==[] and row["warps"]==[] and row["watch"]==[]
            and row["action_writes"]==[] and row["before"]==old):
        return False
    if select!=YES or distance!=1:
        return (row["selectors"]==[] and row["fields"]==[] and row["windows"]==[]
                and row["helper_returns"]==[] and row["slot_reads"]==row["item_reads"]==[]
                and row["source_reads"]==0 and row["requests"]==row["removed"]==[]
                and row["log_calls"]==0 and row["after"]==old and row["events"]==[])
    if baseline is None or baseline["case"]!=label or baseline["bag"]!=old or baseline["fault"] is not fault:
        return False
    pred,dele=baseline["predicate"],baseline["deletion"]
    bad=not pred["result"]
    # Fixed-descendant hypothesis: failed predicate sends NoItem but falls
    # through to deletion and the selection window. Original result must
    # be measured and retained if it differs, not silently normalised.
    expected=[["selector",1],["field","EntryItem",True],["check_enter"],
              ["check_return",pred["result"]]]
    if bad:
        expected += [["selector",3],["field","NoItem",True],["window",END_WINDOW]]
    expected += [["delete_enter"],["delete_return",dele["result"]],["window",MAIN]]
    return (row["selectors"]==([1,3] if bad else [1])
            and row["fields"]==([["EntryItem",True],["NoItem",True]] if bad else [["EntryItem",True]])
            and row["source_reads"]==(2 if bad else 1)
            and row["windows"]==([NOTICE_WINDOW,SELECT_WINDOW] if bad else [SELECT_WINDOW])
            and row["helper_returns"]==[[j.CHECK,pred["result"]],[j.DELETE,dele["result"]]]
            and row["slot_reads"]==pred["slot_reads"]+dele["slot_reads"]
            and row["item_reads"]==pred["item_reads"]+dele["item_reads"]
            and row["requests"]==dele["requests"] and row["removed"]==dele["removed"]
            and row["log_calls"]==dele["log_calls"] and row["after"]==dele["after"]
            and row["events"]==expected)


def matches_hand(row,config,selection,draw,bag):
    verdict=outcome(selection,draw)
    if not (row["status"]=="returned" and row["distance_calls"]==1 and row["before"]==row["after"]==bag
            and row["slot_reads"]==row["item_reads"]==row["requests"]==row["removed"]==[]
            and row["log_calls"]==0 and row["draw_values"]==[draw]):
        return False
    if verdict=="tie":
        return (row["selectors"]==[2] and row["fields"]==[] and row["windows"]==[SELECT_WINDOW]
                and row["source_reads"]==1 and row["helper_returns"]==row["warps"]==
                    row["watch"]==row["action_writes"]==[]
                and row["events"]==[["judge",selection],["draw",draw],["selector",2],["window",MAIN]])
    prefix="Win" if verdict=="win" else "Lose"
    target=config[verdict]
    action=13 if verdict=="win" else 15
    return (row["selectors"]==[] and row["fields"]==[[prefix+"Item",False],[prefix+"Warp",True]]
            and row["source_reads"]==2 and row["windows"]==[NOTICE_WINDOW]
            and row["helper_returns"]==[[j.WARP,target]]
            and row["warps"]==[target] and row["watch"]==[[1,action]]
            and len(row["action_writes"])==1 and row["action_writes"][0][0]==PERSON
            and row["action_writes"][0][2]==action
            and row["events"]==[["judge",selection],["draw",draw],
                    ["field",prefix+"Item",False],["warp_enter",0 if verdict=="win" else 1],
                    ["field",prefix+"Warp",True],["warp_return",target],
                    ["warp_stub",*target],["watch_stub",action],["action_stub",action],
                    ["window",END_WINDOW]])


class _Callbacks(j._Helpers):
    def __init__(self,raw,funcs,receipt):
        by={f["symbol"]:f for f in funcs}
        require(j.screen(funcs)==receipt["native_functions"],"different original Janken call inventory")
        self.native_functions=(SYMBOLS|native.PURE)&set(by)
        require(SYMBOLS<=self.native_functions,"missing original public Janken callback")
        self.direct={};self.tails=set();self.return_sites=set()
        for name in self.native_functions:
            ins=by[name]["instructions"]
            for i,(_,op) in enumerate(ins[:-1]):
                hit=re.search(r"<([^>]+)>$",op)
                if not hit:continue
                if op.startswith("call"):
                    self.direct.setdefault(hit[1],set()).add(ins[i+1][0])
                    self.return_sites.add(ins[i+1][0])
                elif op.startswith("jmp"):self.tails.add(hit[1])
        Probe.__init__(self,raw,funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        from unicorn.x86_const import UC_X86_REG_EDX
        self.dx=UC_X86_REG_EDX
        def check(cpu,access,address,size,value,user):
            require(RAM<=address and address+size<=RAM+SIZE,"Janken callback write outside scratch")
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,check)

    def _caller(self,name,ret,sp):
        return (ret in self.direct.get(name,()) or
                (name in self.tails and (ret in self.return_sites or (ret==END and sp==STACK))))

    def _bag(self):
        return [list(v) for v in sorted((i,self.items[h][0]) for i,h in self.slots.items())]

    def visit(self,cpu,pc,size,user):
        if pc in self.returns:
            name,detail=self.returns.pop(pc)
            if name==j.WARP:
                value=[struct.unpack("<i",cpu.mem_read(p,4))[0] for p in detail]
                self.events.append(["warp_return",value])
            else:
                value=cpu.reg_read(self.ax)
                self.events.append(["check_return" if name==j.CHECK else "delete_return",value])
            self.helper_returns.append([name,value])
        name=self.names.get(pc)
        if name:
            self.last=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        sp=cpu.reg_read(self.sp)
        if name==WINDOW:
            ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
            require(ret==END and sp==STACK and (a,b,c,d,e)==(NPC,PERSON,self.seq,self.select,DATA)
                    and not self.entered,"different original public Janken input")
            self.entered=True
        elif name==SELECT:
            ret,branch=struct.unpack("<2I",cpu.mem_read(sp,8))
            require(self._caller(name,ret,sp) and self.distance_calls==1 and self.entered
                    and (cpu.reg_read(self.ax),cpu.reg_read(self.dx))==(NPC,PERSON)
                    and branch in (1,2,3) and len(self.selectors)<2,"different private selector convention")
            self.selectors.append(branch);self.events.append(["selector",branch])
        elif name in (j.CHECK,j.DELETE):
            ret,a,b=struct.unpack("<3I",cpu.mem_read(sp,12))
            require(self._caller(name,ret,sp) and self.seq==START and a==PERSON
                    and self.string(b)==j.OPERAND and ret not in self.returns,
                    "different in-caller ticket helper")
            self.returns[ret]=(name,None)
            self.events.append(["check_enter" if name==j.CHECK else "delete_enter"])
        elif name==JUDGE:
            ret,a,b,c=struct.unpack("<4I",cpu.mem_read(sp,16))
            require(self._caller(name,ret,sp) and self.seq==MAIN and (a,b,c)==(NPC,PERSON,self.hand)
                    and self.distance_calls==1,"different public-to-judge caller")
            self.events.append(["judge",c])
        elif name==j.WARP:
            ret,a,b,c,d,e,f=struct.unpack("<7I",cpu.mem_read(sp,28))
            require(self._caller(name,ret,sp) and self.seq==MAIN and (a,b)==(NPC,PERSON)
                    and f in (0,1) and len({c,d,e})==3
                    and all(RAM+40000<p<=STACK-4 for p in (c,d,e))
                    and ret not in self.returns,"different original in-caller target extraction")
            self.returns[ret]=(name,(c,d,e))
            self.events.append(["warp_enter",f])
        if pc in self.allowed or name in native.STUBS or name in (
                "__CHAR_getItemIndex","__ITEM_CHECKINDEX","__ITEM_getInt"):
            return quiz._Quiz.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e,f=struct.unpack("<7I",cpu.mem_read(sp,28))
        require(self._caller(name,ret,sp),"unqualified external Janken caller")
        value=0
        if name=="_NPC_Util_CharDistance":
            require((a,b)==(PERSON,NPC) and self.distance_calls==0 and self.entered,
                    "different original distance check")
            self.distance_calls+=1;value=self.distance
        elif name=="_getfdFromCharaIndex":
            require(a==PERSON,"different isolated connection");value=1
        elif name=="_NPC_Util_GetArgStr":
            require(a==NPC and len(self.script)<c and 0<c<=32768,"different original source argument")
            self.write(b,self.script+b"\0");self.source_reads+=1;value=b
        elif name=="_NPC_Util_GetStrFromStrWithDelim":
            key=self.string(b)
            require(self.string(a)==self.script and key in j.KEYS|{b"WinItem",b"LoseItem"}
                    and 0<d<=32768,"different source field")
            data=self.fields_source.get(key)
            self.fields.append([key.decode("ascii"),data is not None])
            self.events.append(["field",key.decode("ascii"),data is not None])
            if data is not None:
                require(len(data)<d,"different field buffer")
                self.write(c,data+b"\0");value=c
        elif name=="__CHAR_DelItem":
            require(self.seq==START and c==PERSON and d in self.slots
                    and self.items[self.slots[d]][0]==j.TICKET and not self.deletion_requests,
                    "unexpected ticket service")
            self.deletion_requests.append(d)
            if not self.fault:
                self.removed.append(d);del self.slots[d];value=1
        elif name=="_CHAR_getInt":
            require(self.seq==START and a==PERSON and b in (4,5,6),"different deletion actor log")
            value={4:self.config["floor"],5:self.config["position"][1],6:self.config["position"][2]+1}[b]
        elif name in ("__CHAR_getChar","_CHAR_getChar","__ITEM_getChar","_ITEM_getChar"):
            index,key=(c,d) if name.startswith("__") else (a,b)
            require(0<=key<1024 and (index in (NPC,PERSON) if "CHAR" in name else index in self.items),
                    "different private log/format operand")
            value=j.TEXT
        elif name=="_LogItem":
            require(self.seq==START and self.log_calls==0,"repeated isolated item log")
            self.log_calls+=1
        elif name=="__CHAR_getWorkInt":
            require(c in (NPC,PERSON) and 0<=d<1024,"unqualified object index read")
            self.work_reads.append([c,d])
            value=0 if c==NPC else 1
        elif name=="_memcpy":
            require(0<c<=4096 and RAM+40000<a<=STACK-c
                    and (self.base<=b<=self.base+self.size-c or RAM<=b<=STACK-c),
                    "different bounded original text copy")
            self.write(a,bytes(cpu.mem_read(b,c)));value=a
        elif name=="_snprintf":
            require(self.seq==MAIN and 8<b<=4096 and RAM+40000<a<=STACK-b
                    and 0<len(self.string(c))<4096,"different isolated result format")
            self.write(a,b"isolated\0");value=8
        elif name=="_rand":
            require(self.seq==MAIN and self.draw in DRAWS and not self.draw_values,
                    "different controlled hand random")
            self.draw_values.append(self.draw);self.events.append(["draw",self.draw]);value=self.draw
        elif name=="__CHAR_warpToSpecificPoint":
            want=self.config[outcome(self.hand,self.draw)]
            require(self.seq==MAIN and c==PERSON and [d,e,f]==want and not self.warps
                    and self.helper_returns==[[j.WARP,want]],"different original warp request")
            self.warps.append([d,e,f]);self.events.append(["warp_stub",d,e,f])
            value=1
        elif name=="_CHAR_sendWatchEvent":
            require(self.seq==MAIN and a==1 and b in (13,15) and (c,d,e)==(0,0,1)
                    and len(self.warps)==1 and not self.watch,"different original watch action")
            self.watch.append([a,b]);self.events.append(["watch_stub",b])
        elif name=="__CHAR_setWorkInt":
            require(self.seq==MAIN and c==PERSON and 0<=d<1024 and self.watch==[[1,e]]
                    and not self.action_writes,"different original result action")
            self.action_writes.append([c,d,e]);self.events.append(["action_stub",e]);value=1
        elif name==SEND:
            require(a==1 and e==0 and 0<len(self.string(f))<4096 and d in (MAIN,END_WINDOW),
                    "different bounded original window")
            if self.seq==START and d==END_WINDOW:
                require(self.string(f)==self.fields_source[b"NoItem"],"different NoItem text")
            self.windows.append([a,b,c,d,e]);self.events.append(["window",d])
            require(len(self.windows)<=2,"unexpected repeated original window")
        elif name in ("___getreent","_fprintf","_fwrite"):
            # No text is printed. Only the fixed original call sites are
            # allowed to reach these inert diagnostics.
            return Probe.visit(self,cpu,pc,size,user)
        else:
            raise native._Boundary(self.last)
        cpu.reg_write(self.ax,value&0xffffffff)
        cpu.reg_write(self.sp,sp+4)
        cpu.reg_write(self.ip,ret)

    def step(self,seq,select,hand,draw,distance=1):
        self.seq,self.select,self.hand,self.draw,self.distance=seq,select,hand,draw,distance
        self.boundary=None;self.pending={};self.results={}
        self.returns={};self.helper_returns=[]
        self.slot_reads=[];self.item_reads=[];self.deletion_requests=[];self.removed=[]
        self.log_calls,self.source_reads,self.distance_calls=0,0,0
        self.selectors=[];self.fields=[];self.windows=[];self.events=[]
        self.draw_values=[];self.warps=[];self.watch=[];self.action_writes=[];self.work_reads=[]
        self.entered=False;self.last=WINDOW
        before=self._bag()
        self.write(DATA,str(hand).encode()+b"\0")
        status=self.execute(WINDOW,NPC,PERSON,seq,select,DATA)
        require(not self.added and not self.requested and not self.work,
                "original callback changed unsupported state")
        if status=="returned":require(self.entered and not self.returns,"unbalanced native helper returns")
        return dict(status=status,before=before,after=self._bag(),distance_calls=self.distance_calls,
                    selectors=self.selectors,fields=self.fields,source_reads=self.source_reads,
                    windows=self.windows,events=self.events,helper_returns=self.helper_returns,
                    slot_reads=self.slot_reads,item_reads=self.item_reads,requests=self.deletion_requests,
                    removed=self.removed,log_calls=self.log_calls,draw_values=self.draw_values,
                    warps=self.warps,watch=self.watch,action_writes=self.action_writes,work_reads=self.work_reads)

    def admission(self,spec,case):
        config,script,fields=spec
        _,bag,fault,select,distance=case
        self.begin(WINDOW,bag,script,fault)
        self.config,self.fields_source=config,fields
        return self.step(START,select,0,None,distance)

    def round(self,spec,selection,draw):
        case=next(c for c in admission_cases() if c[0]=="duplicate")
        start=self.admission(spec,case)
        if start["status"]!="returned" or start["windows"]!=[SELECT_WINDOW]:
            return dict(admission=start,first_tie=None,second_hand=None)
        first=self.step(MAIN,0,selection,HANDS.index(selection))
        if first["status"]!="returned" or first["windows"]!=[SELECT_WINDOW]:
            return dict(admission=start,first_tie=first,second_hand=None)
        second=self.step(MAIN,0,selection,draw)
        return dict(admission=start,first_tie=first,second_hand=second)


def verify(rows,rounds,predecessor):
    cfg=predecessor["configurations"]
    by_case={r["case"]:r for r in predecessor["inventory_controls"]}
    controls=admission_cases()
    if len(rows)!=9*len(controls) or len(rounds)!=81:return False
    by_admission={}
    for row,(config,case) in zip(rows,[(c,k) for c in cfg for k in controls],strict=True):
        label=case[0]
        if not (row["floor"]==config["floor"] and row["case"]==label and
                matches_admission(row["observation"],by_case.get(label),case)):return False
        by_admission[(config["floor"],label)]=row["observation"]
    bag=by_case["duplicate"]["deletion"]["after"]
    for row,(c,sel,draw) in zip(rounds,[(c,s,d) for c in cfg for s in HANDS for d in DRAWS],strict=True):
        if not (row["floor"]==c["floor"] and row["selection"]==sel and row["draw"]==draw
                and row["admission"]==by_admission[(c["floor"],"duplicate")]
                and row["first_tie"] is not None and row["second_hand"] is not None
                and matches_hand(row["first_tie"],c,sel,HANDS.index(sel),bag)
                and matches_hand(row["second_hand"],c,sel,draw,bag)):return False
    # Object-index and action-field numbers must be consistent across
    # independently controlled calls, not assumed from a later header.
    reads=[v[1] for r in rows for v in r["observation"]["work_reads"]]
    reads.extend(v[1] for r in rounds for k in ("first_tie","second_hand") for v in r[k]["work_reads"])
    writes=[v[1] for r in rounds for v in r["second_hand"]["action_writes"]]
    return bool(reads and writes) and len(set(reads))==len(set(writes))==1


def private_check(root,helpers):
    old=accepted()
    require(helpers==old,"different accepted helper replay")
    root=Path(root).resolve()
    specs=j.sources(root)
    require([s[0] for s in specs]==old["configurations"],"different original Janken configuration replay")
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    funcs=symbols(raw)
    probe=_Callbacks(raw,funcs,old)
    rows,rounds=[],[]
    for spec in specs:
        floor=spec[0]["floor"]
        for case in admission_cases():
            row=probe.admission(spec,case)
            require(row==probe.admission(spec,case),"nondeterministic admission")
            rows.append(dict(floor=floor,case=case[0],observation=row))
        for selection in HANDS:
            for draw in DRAWS:
                row=probe.round(spec,selection,draw)
                require(row==probe.round(spec,selection,draw),"nondeterministic continued hand")
                rounds.append(dict(floor=floor,selection=selection,draw=draw,**row))
    return dict(verified=verify(rows,rounds,old),carrier_sha256=EXE_EXPECTED_SHA,
                configurations=9,admissions=rows,rounds=rounds,
                original_public_callbacks_executed=True,synthetic_inventory=True,
                actual_ticket_consumed=False,actual_random_draw=False,actual_network=False,
                actual_warp=False,production_handler_enabled=False,save_modified=False,
                private_text_exported=False)
