"""Event 6 source reward and original pet-service return with explicit stubs.

No real pet creation, roster write, stats generation, battle, player file,
network or production admission. The callback is interrupted at the service;
a second CPU runs the original service with a source-bound numeric argument.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_request_first_followup_boundaries as prior
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_collection_sources as tables
from tools import stoneage_quest_request_flag_encounters as base
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require,NPC as NPC_REPORT,read,frozen_catalogue
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_probe import NPC,PERSON,RAM,SIZE,Probe,digest,symbols
from tools.stoneage_quest_request_probe import Start,talk

ENTRY=service.PET
BODY_HASH="7774626147735ce2027fe0861bb16999670656ba2a97a11e344deb91548a9833"
BINDING={"enemy_id":44,"variant_line":32,"variant_sha256":"dc4dc0802da9b0eefedc5070b2a35af0a40b778b660782e69791046e39bc3a5e","template_id":63,"template_line":63,"template_sha256":"c4e96276ae26af1167c257d66210c2950c81bab89bb63295d911ba151fb711f4"}
ABSENT=0xffffffff
PET_HANDLE=700
EMPTY=(ABSENT,)*5
OCCUPIED=(601,602,ABSENT,ABSENT,ABSENT)
FULL=(601,602,603,604,605)
TEXT=RAM+4096


def operand(script):
    sections=script.split(b"EventEnd")
    require(sections and sections[0],"missing event 6 accept section")
    matches=[m[1] for token in sections[0].split(b"|")
             if (m:=re.fullmatch(rb"GetPet[:=]\s*([0-9]+(?:,[0-9]+)*)\s*",token))]
    require(len(matches)==1,"unreviewed reward operand")
    values=tuple(int(v) for v in matches[0].split(b","))
    require(0<len(values)<=10 and all(0<n<100000 for n in values),
            "unreviewed reward identifiers")
    return matches[0],values


def source_rows(active,templates,ids):
    """Resolve ENEMY_ID -> active variant row -> template row, not pet species by name."""
    rows=[]
    for number in dict.fromkeys(ids):
        match=[(i,r,line) for i,line in enumerate(active.splitlines(),1)
               if len(r:=line.split(b","))>=6 and r[3]==str(number).encode()]
        require(len(match)==1 and match[0][1][4].isdigit(),"ambiguous configured enemy id")
        line,fields,raw=match[0]
        template=int(fields[4])
        hit=[(i,row) for i,row in enumerate(templates.splitlines(),1)
             if len(f:=row.split(b","))==56 and f[6]==str(template).encode()]
        require(len(hit)==1,"ambiguous configured template")
        rows.append(dict(enemy_id=number,variant_line=line,variant_sha256=sha256(raw).hexdigest(),
                         template_id=template,template_line=hit[0][0],
                         template_sha256=sha256(hit[0][1]).hexdigest()))
    return rows


class _Capture(prior._IssueProbe):
    def reset(self,*args):
        super().reset(*args)
        self.pet_calls=[]

    def visit(self,cpu,pc,size,user):
        if self.names.get(pc)==ENTRY:
            ret,a,b,c,d=struct.unpack("<5I",cpu.mem_read(cpu.reg_read(self.sp),20))
            require(ret in self.allowed and (a,b)==(NPC,PERSON) and d in (0,1),
                    "different pet-service caller")
            arg=self.string(c)
            require(re.fullmatch(rb"[0-9]+(?:,[0-9]+)*",arg) is not None,
                    "non-numeric reward argument")
            self.pet_calls.append([list(map(int,arg.split(b","))),d])
        # Preserve the already qualified unsupported-call behavior.
        return super().visit(cpu,pc,size,user)


def capture(root):
    pins={p:(size,sha) for p,size,sha,*_ in read(NPC_REPORT)["source_files"]}
    checked(root,"data/npc/jaruga/event/event06n.create",pins["jaruga/event/event06n.create"])
    probe,scripts,bag,work=prior.prior._finish(
        root,(prior.PATHS[61],prior.PATHS[62]),prior.prior.first.load_report(),_Capture,{1,6})
    probe.roster=()
    take,bag,work=talk(probe,scripts[prior.PATHS[61]],bag,work,decline=True)
    issue,bag,work=talk(probe,scripts[prior.PATHS[62]],bag,work,decline=True)
    require(probe.state(bag)==prior.FULL,"unmatched prior delivery input")
    script=scripts[prior.PATHS[61]]
    arg,ids=operand(script)
    block,=[b for b in frozen_catalogue()["source_event_blocks"] if
            b["script_path"]==prior.PATHS[61] and b["script_block_ordinal"]==0]
    require(block["raw_type"]=="ACCEPT" and block["event_number"]==6
            and block["source_operations"]["GetPet"]==1,"unbound reward section")
    scans=prior._boundary(probe,script,bag,work)
    require(len(probe.pet_calls)==1 and probe.pet_calls[0][0]==list(ids)
            and scans[-1][3]==ENTRY,"different observed reward argument")
    return arg,ids,probe.pet_calls[0][1],dict(script=prior.PATHS[61],ordinal=0,event=6,
        source_sha256=block["source_file_sha"],reward_argument=list(ids),service_mode=probe.pet_calls[0][1],
        callback_stop=ENTRY,pre_service=prior.FULL)


class _Grant(native._Parser):
    def __init__(self,raw,funcs):
        self.native_functions=(native.PURE|{ENTRY}) & {f["symbol"] for f in funcs}
        require(ENTRY in self.native_functions,"missing pet reward service")
        entry,=[f for f in funcs if f["symbol"]==ENTRY]
        self.body_hash=digest(entry["instructions"])
        require(self.body_hash==BODY_HASH,"different original pet-service body")
        self.direct_targets=sorted({m[1] for _,op in entry["instructions"]
                                    if op.startswith(("call","jmp")) and
                                    (m:=re.search(r"<([^>]+)>$",op))})
        Probe.__init__(self,raw,funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,self._check_write)

    def _check_write(self,cpu,access,address,size,value,user):
        require(RAM<=address and address+size<=RAM+SIZE,"service wrote outside scratch")

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        self.last=name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self,cpu,pc,size,user)
        if name in ("___getreent","_fprintf","_fwrite"):
            return Probe.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(cpu.reg_read(self.sp),24))
        require(ret in self.allowed,"unexpected reward-service caller")
        if name=="_CHAR_getCharPet":
            require(a==PERSON and b<5,"unexpected roster lookup")
            self.roster_reads.append(b)
            result=self.roster[b]
        elif name=="_ENEMY_getEnemyNum":
            result=len(self.enemy_ids)
        elif name in ("_ENEMY_getInt","__ENEMY_getInt"):
            index,field=(a,b) if name=="_ENEMY_getInt" else (c,d)
            require(index<len(self.enemy_ids) and field==0,"unreviewed enemy read")
            self.enemy_reads.append([index,field,self.enemy_ids[index]])
            result=self.enemy_ids[index]
        elif name=="_ENEMY_createPetFromEnemyIndex":
            require(a==PERSON and b<len(self.enemy_ids),"unknown factory request")
            self.factory_requests.append(self.enemy_ids[b])
            require(len(self.factory_requests)==1,"repeated factory request")
            if self.fault=="create_failure":
                result=ABSENT
            else:
                result=PET_HANDLE
                if self.fault!="no_insert":
                    self.roster[self.roster.index(ABSENT)]=PET_HANDLE
        elif name=="_rand":
            self.random_reads+=1
            require(self.random_reads<=2,"unreviewed random call count")
            result=self.random_value
        elif name in ("_CHAR_CHECKINDEX","__CHAR_CHECKINDEX"):
            index=a if name=="_CHAR_CHECKINDEX" else c
            self.index_checks.append(index if index!=ABSENT else -1)
            result=int(index in self.roster and index!=ABSENT or index==PET_HANDLE and self.fault!="create_failure")
        elif name=="_CHAR_getInt":
            require((a==PERSON and b in (4,5,6,8)) or
                    (a in self.roster and a!=ABSENT or a==PET_HANDLE) and b==8,
                    "unreviewed character field")
            self.character_reads.append([a,b])
            result={4:20401,5:12,6:14,8:1}[b]
        elif name=="_CHAR_setMaxExpFromLevel":
            require(a in self.roster or a==PET_HANDLE,"unexpected experience request")
            require(a!=ABSENT and b==1,"unreviewed level")
            self.experience_requests.append([a,b])
            result=1
        elif name in ("_CHAR_complianceParameter","__CHAR_complianceParameter"):
            require(a in self.roster and a!=ABSENT or c in self.roster and c!=ABSENT,
                    "unexpected parameter request")
            self.compliance_requests+=1
            result=1
        elif name in ("_CHAR_getChar","__CHAR_getChar"):
            index,field=(a,b) if name=="_CHAR_getChar" else (c,d)
            require(index==PERSON or index in self.roster and index!=ABSENT or index==PET_HANDLE,
                    "unexpected character text read")
            require(field<1024,"unreviewed text field")
            self.text_reads.append([index,field])
            result=TEXT
        elif name in ("_snprintf","_sprintf"):
            cap,fmt,value=(b,self.string(c),d) if name=="_snprintf" else (64,self.string(b),c)
            require(0<cap<=1024,"unexpected formatting extent")
            if fmt in (b"K%d",b"W%d"):
                require(value<5,"unreviewed roster notification slot")
                data=fmt%value
            else:
                require(re.findall(rb"%[A-Za-z]",fmt)==[b"%s"] and self.string(value)==b"isolated",
                        "unreviewed diagnostic format")
                data=b"isolated"
            require(len(data)<cap,"notification extent")
            self.write(a,data+b"\0")
            result=len(data)
        elif name in ("_CHAR_sendStatusString","__CHAR_sendStatusString"):
            # Explicitly qualify either known C wrapper shape by actor and
            # bounded K/W slot token. Never emit an actual status packet.
            matches=[]
            for actor,pointer,layout in ((a,b,"direct"),(c,d,"file_line")):
                if actor==PERSON and RAM<=pointer<RAM+SIZE:
                    token=self.string(pointer)
                    if re.fullmatch(rb"[KW][0-4]",token):
                        matches.append((layout,token))
            require(len(matches)==1,"unexpected roster status ABI")
            layout,token=matches[0]
            self.status_layouts.append(layout)
            self.status_notifications.append(token.decode())
            result=0
        elif name=="_CHAR_talkToCli":
            require(a==PERSON,"unexpected talk notification")
            self.talk_notifications+=1
            result=0
        elif name=="_LogPet":
            self.log_notifications+=1
            result=0
        elif name=="__CHAR_setInt":
            require(c in self.roster and c!=ABSENT and d<1024 and e==1,"unreviewed pet field write")
            self.character_writes.append([c,d,e])
            result=1
        else:
            raise native._Boundary(self.last)
        self.hooks[name]+=1
        cpu.reg_write(self.ax,result&0xffffffff)
        cpu.reg_write(self.sp,cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip,ret)

    def measure(self,arg,mode,roster,enemy_ids,fault,random_value):
        from unicorn import UcError
        require(len(roster)==5 and mode in (0,1) and
                fault in ("none","create_failure","no_insert"),"unreviewed case")
        self.reset(b"",{})
        self.roster=list(roster)
        self.enemy_ids=tuple(enemy_ids)
        self.fault,self.random_value=fault,random_value
        self.roster_reads,self.enemy_reads,self.factory_requests=[],[],[]
        self.index_checks,self.character_reads,self.character_writes=[],[],[]
        self.experience_requests,self.text_reads,self.status_notifications=[],[],[]
        self.status_layouts=[]
        self.random_reads=self.compliance_requests=self.talk_notifications=self.log_notifications=0
        self.last=ENTRY
        self.write(RAM+1024,arg+b"\0")
        self.write(TEXT,b"isolated\0")
        result=None
        try:
            self.invoke(ENTRY,NPC,PERSON,RAM+1024,mode)
            require(self.boundary=="return","incomplete service return")
            status,result="returned",self.cpu.reg_read(self.ax)
        except native._Boundary as exc:
            status="unmeasured_external_boundary:"+str(exc)
        except UcError:
            status="unmeasured_cpu_boundary:"+self.last
        except (ValueError,UnicodeError):
            status="unmeasured_contract_boundary:"+self.last
        return dict(status=status,result=result,roster=[-1 if n==ABSENT else n for n in self.roster],
                    roster_reads=self.roster_reads,enemy_reads=self.enemy_reads,
                    factory_requests=self.factory_requests,index_checks=self.index_checks,
                    character_reads=self.character_reads,character_writes=self.character_writes,
                    experience_requests=self.experience_requests,text_reads=self.text_reads,
                    status_notifications=self.status_notifications,status_layouts=self.status_layouts,
                    talk_notifications=self.talk_notifications,
                    log_notifications=self.log_notifications,compliance_requests=self.compliance_requests,
                    random_reads=self.random_reads)


def case_matrix(ids,mode):
    require(ids and mode in (0,1),"missing observed operand")
    # All enemy-array slots are synthetic even when their numeric IDs have
    # been bound to verified configured source rows.
    available=tuple(dict.fromkeys(ids))
    cases=[("empty_success",mode,EMPTY,available,"none",0),
           ("occupied_success",mode,OCCUPIED,available,"none",0),
           ("full",mode,FULL,available,"none",0),
           ("missing_id",mode,EMPTY,(),"none",0),
           ("missing_id_nonempty",mode,EMPTY,(45,),"none",0),
           ("factory_failure_empty",mode,EMPTY,available,"create_failure",0),
           ("factory_failure_occupied",mode,OCCUPIED,available,"create_failure",0),
           ("no_insert_empty",mode,EMPTY,available,"no_insert",0),
           ("no_insert_occupied",mode,OCCUPIED,available,"no_insert",0),
           ("mode_control",1-mode,EMPTY,available,"none",0)]
    if len(ids)>1:
        cases.append(("random_control",mode,EMPTY,available,"none",len(ids)-1))
    return cases


def qualified_grant(row,prior_roster,mode):
    """Check the actual synthetic slot delta, never just the return code."""
    expected=[-1 if n==ABSENT else n for n in prior_roster]
    if -1 not in expected or mode not in (0,1):
        return False
    slot=expected.index(-1)
    expected[slot]=PET_HANDLE
    return (row.get("status")=="returned" and type(row.get("result")) is int and row["result"]==1
            and row.get("roster")==expected and row.get("factory_requests")==[44]
            and row.get("experience_requests")==[[PET_HANDLE,1]]
            and row.get("status_notifications")==[f"K{slot}",f"W{slot}"]
            and row.get("character_writes")==([[PET_HANDLE,67,1]] if mode==0 else []))


def summarize(rows):
    rejects={label:rows[label]["status"]=="returned" and rows[label]["result"]==0
             for label in ("full","missing_id","missing_id_nonempty","factory_failure_empty",
                           "factory_failure_occupied","no_insert_empty")}
    no_insert=rows["no_insert_occupied"]
    false_success=(no_insert["status"]=="returned" and no_insert["result"]==1
                   and no_insert["roster"]==[601,602,-1,-1,-1]
                   and no_insert.get("status_notifications")==["K0","W0"]
                   and not qualified_grant(no_insert,OCCUPIED,1))
    return dict(all_cases_returned=all(v["status"]=="returned" for v in rows.values()),
                synthetic_empty_success=qualified_grant(rows["empty_success"],EMPTY,1),
                synthetic_occupied_success=qualified_grant(rows["occupied_success"],OCCUPIED,1),
                mode_zero_field67_control=qualified_grant(rows["mode_control"],EMPTY,0),
                no_insert_occupied_false_success_observed=false_success,negative_returns=rejects,
                real_pet_created=False,native_roster_inserted=False,actual_quest_completed=False)


def compare_caller(rows):
    require(set(rows)=={f"{v}_{mode}" for v in (0,1) for mode in ("fresh","carried")},
            "missing caller control")
    expected={0:prior.FULL,1:[prior.FULL[0],[],[1,6],1,20]}
    effects={0:[],1:[["clear",6],["finish",6]]}
    complete=all(r["status"]=="return" and r.get("before")==prior.FULL
                 and r.get("post")==expected[r["injected_service_return"]]
                 and r.get("effects")==effects[r["injected_service_return"]]
                 and r.get("removed")==[] and r.get("service_calls")==[[[44],1]]
                 and r.get("returns",{}).get("AcceptDel")==[r["injected_service_return"]]
                 for r in rows.values())
    return dict(all_returns_and_effects_measured=complete,
                reward_items_retained_on_success=complete,success_marks_end6=complete,
                failure_preserves_active6=complete,actual_pet_created=False,
                actual_quest_completed=False,production_admission=False)


class _Reply(_Capture):
    """Inject only a numeric service result, and continue the original caller."""
    service_result=None

    def visit(self,cpu,pc,size,user):
        if self.names.get(pc)!=ENTRY:
            return super().visit(cpu,pc,size,user)
        ret,a,b,c,d=struct.unpack("<5I",cpu.mem_read(cpu.reg_read(self.sp),20))
        require(ret in self.allowed and (a,b,d)==(NPC,PERSON,1)
                and self.string(c)==b"44" and self.service_result in (0,1)
                and not self.pet_calls,"unreviewed injected service return")
        self.pet_calls.append([[44],d])
        self.hooks[ENTRY]+=1
        cpu.reg_write(self.ax,self.service_result)
        cpu.reg_write(self.sp,cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip,ret)


def caller_controls(root):
    probe,scripts,bag,work=prior.prior._finish(root,(prior.PATHS[61],prior.PATHS[62]),
        prior.prior.first.load_report(),_Reply,{1,6})
    probe.roster=()
    _,bag,work=talk(probe,scripts[prior.PATHS[61]],bag,work,decline=True)
    _,bag,work=talk(probe,scripts[prior.PATHS[62]],bag,work,decline=True)
    require(probe.state(bag)==prior.FULL,"caller predecessor")
    script=scripts[prior.PATHS[61]]
    controls={}
    for value in (0,1):
        for fresh in (False,True):
            probe.start(Start((2427,2414,2414),(6,),(1,),1,20))
            probe.service_result=value
            at,carry=dict(bag),{} if fresh else deepcopy(work)
            opening,at,carry=probe.stage(script,at,carry)
            require(opening["header"]==service.OFFER and not opening["ops"],"changed caller opening")
            denied,_,_=probe.stage(script,dict(at),deepcopy(carry),service.OFFER,8)
            require(not denied["ops"] and denied["header"] is None,"changed caller decline")
            middle,at,carry=probe.stage(script,at,carry,service.OFFER,4)
            require(middle["header"]==service.FINAL and not middle["ops"] and probe.state(at)==prior.FULL,
                    "changed caller confirmation")
            result=dict(injected_service_return=value,initial_work="fresh" if fresh else "carried",
                        before=prior.FULL)
            try:
                end,after,_=probe.stage(script,at,carry,service.FINAL,1)
                require(probe.pet_calls==[[[44],1]],"missing injected service call")
                result.update(status=end["stop"],header=end["header"],returns=end["returns"],
                              effects=end["ops"],removed=end["cleared"],post=probe.state(after))
            except ValueError:
                boundary=probe.names.get(probe.cpu.reg_read(probe.ip))
                result.update(status="unmeasured_caller_boundary",
                              boundary=boundary if boundary and re.fullmatch(r"[A-Za-z0-9_@$?.]+",boundary) else "unknown",
                              effects=probe.ops,removed=probe.removed)
            result["service_calls"]=probe.pet_calls
            controls[str(value)+("_fresh" if fresh else "_carried")]=result
    return controls


def private_check(root):
    root=Path(root).resolve()
    arg,ids,mode,call=capture(root)
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"])
    for key,name in ((b"enemyfile",b"enemy.txt"),(b"enemybasefile",b"enemybase.txt")):
        require([s for s in setup.splitlines() if s.startswith(key+b"=")]==
                [key+b"=./data/"+name],"different configured reward table")
    active=checked(root,"data/enemy.txt",tables.TABLES["enemy.txt"])
    templates=checked(root,"data/enemybase.txt",base.BASE)
    bindings=source_rows(active,templates,ids)
    require(ids==(44,) and mode==1 and bindings==[BINDING],"changed original reward binding")
    raw=checked(root,"gmsv.exe",(1897867,native.EXE_EXPECTED_SHA))
    probe=_Grant(raw,symbols(raw))
    cases=case_matrix(ids,mode)
    observations={label:probe.measure(arg,*params) for label,*params in cases}
    require(observations=={label:probe.measure(arg,*params) for label,*params in cases},
            "nondeterministic pet-service observation")
    caller=caller_controls(root)
    return dict(carrier_sha256=native.EXE_EXPECTED_SHA,service_body_sha256=probe.body_hash,
                direct_targets=probe.direct_targets,callback=call,source_bindings=bindings,
                observations=observations,comparison=summarize(observations),
                injected_caller_returns=caller,caller_comparison=compare_caller(caller),
                synthetic_factory=True,synthetic_roster=True,synthetic_enemy_array=True,
                actual_pet_created=False,battle_run=False,network_send=False,save_modified=False,
                production_handler_enabled=False)
