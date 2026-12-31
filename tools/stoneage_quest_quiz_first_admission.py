"""Join the original confirmation, admission helpers and first question.

The same isolated CPU runs the source-qualified public confirmation,
EntryItemCheck, PlayerCheck, EntryItemDel, and first selector branch.
Real allocation, roster cleanup, inventory deletion, messages, random
source and network are deliberately replaced by bounded scratch services.
A seven-occupied synthetic roster selects the previously verified slot 7.
No original texts or player data are emitted.
"""
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_quiz_question_window as window
from tools import stoneage_quest_quiz_continuous_answer as continuous
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_confirmation as confirm
from tools import stoneage_quest_quiz_session_allocator as alloc
from tools import stoneage_quest_quiz_entry_threshold as threshold
from tools import stoneage_quest_quiz_entry_deletion as deletion
from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, PERSON, RAM, STACK, END, EXE_EXPECTED_SHA, Probe, digest, symbols
from tools.stoneage_quiz_usage_probe import merge_file, field

KINDS = (1,2,4)
HELPERS = (confirm.ENTRY,confirm.ALLOC,confirm.DELETE)
ALLOC_WRITES = [["person",88,0],["person",87,0],["person",89,0],
                ["person",87,result.SLOT],["npc",83+result.SLOT,"scratch_session"]]


def initial_record(state):
    return (len(state)==answer.SIZE and
            struct.unpack("<4i100iI",state)==(PERSON,0,0,0,*([-1]*100),answer.SESSION))


def first_control(eligible,index):
    require(len(eligible)==len(set(eligible)) and index in eligible and len(eligible)<=149,
            "unqualified first pool")
    pos=eligible.index(index)+1
    return dict(mode="fresh_first",expected_index=index,target_position=pos,
                pool_header=len(eligible)+1,history=[],draws=[pos])


def callsites(function):
    ins=function["instructions"]
    out={}
    for i,(_,op) in enumerate(ins[:-1]):
        match=re.search(r"<([^>]+)>$",op)
        if match and op.startswith("call"):
            out.setdefault(match[1],set()).add(ins[i+1][0])
    return out


class _First(window._Window):
    extra_entries=window._Window.extra_entries | frozenset(HELPERS)

    def __init__(self,raw,functions,stream,filename):
        by={f["symbol"]:f for f in functions}
        self.helper_calls={name:callsites(by[name]) for name in HELPERS}
        self.public_calls=callsites(by[answer.WINDOW])
        self.helper_hashes={name:digest(by[name]["instructions"]) for name in HELPERS}
        require(self.helper_hashes[confirm.ALLOC]=="3e6d3a6d698aa5f383cbebb2101289c13a404ef79d5ee2f45c988fde0bd8c6fd",
                "different original allocator")
        self.admitting=False
        super().__init__(raw,functions,stream,filename)

    def _helper_returned(self,cpu):
        helper=self.active_helper
        value=cpu.reg_read(self.ax)
        require(value==1,"unexpected admission helper return")
        if helper==confirm.ENTRY:
            self.admission.append(["predicate_return",value])
        elif helper==confirm.ALLOC:
            self.initial_exact=initial_record(bytes(cpu.mem_read(answer.SESSION,answer.SIZE)))
            require(self.initial_exact and self.alloc_writes==ALLOC_WRITES
                    and self.alloc_scan==list(range(result.SLOT+1))
                    and self.alloc_calls==1 and self.cleanup_calls==1 and self.alloc_copy==1,
                    "different in-caller allocator result")
            self.admission.append(["allocation_return",value])
        else:
            require(self.removed==[5] and not self.slots and self.deletion_log_calls==1,
                    "different in-caller entry deletion")
            self.admission.append(["deletion_return",value])
        self.active_helper,self.helper_return=None,None

    def _allocator_service(self,cpu,name,sp,ret,a,b,c,d,e):
        require(ret in self.helper_calls[confirm.ALLOC].get(name,()),
                "unqualified in-caller allocator service")
        value=0
        if name==alloc.CLEANUP:
            require((a,b)==(NPC,PERSON) and self.cleanup_calls==0 and not self.alloc_scan,
                    "different cleanup request")
            self.cleanup_calls+=1
        elif name=="__CHAR_getWorkInt":
            require(c==NPC and d==83+len(self.alloc_scan) and len(self.alloc_scan)<=result.SLOT
                    and self.cleanup_calls==1 and not self.alloc_calls,
                    "different roster scan")
            self.alloc_scan.append(d-83)
            value=self.work[(NPC,d)]
        elif name=="_calloc":
            require((a,b)==(1,answer.SIZE) and not self.alloc_calls
                    and self.alloc_scan==list(range(result.SLOT+1)),"different allocation")
            self.alloc_calls+=1
            self.write(answer.SESSION,bytes(answer.SIZE))
            value=answer.SESSION
        elif name=="_memset":
            require((a,b,c)==(answer.SESSION,0,answer.SIZE) and self.alloc_calls==1,
                    "different allocator memset")
            self.write(a,bytes(c))
            value=a
        elif name=="_memcpy":
            require(a==answer.SESSION and c==answer.SIZE and result.LOWER < b <= STACK-c
                    and self.alloc_calls==1 and not self.alloc_copy,"different initial copy")
            self.alloc_copy+=1
            self.write(a,bytes(cpu.mem_read(b,c)))
            value=a
        elif name=="__CHAR_setWorkInt":
            role="person" if c==PERSON else "npc" if c==NPC else "unknown"
            observed=[role,d,"scratch_session" if c==NPC and e==answer.SESSION else e]
            require(self.alloc_calls==1 and len(self.alloc_writes)<len(ALLOC_WRITES)
                    and observed==ALLOC_WRITES[len(self.alloc_writes)],"different initial association")
            self.alloc_writes.append(observed)
            self.work[(c,d)]=e
            value=1
        elif name=="___chkstk":
            length=cpu.reg_read(self.ax)
            require(0<length<65536 and sp-length>result.LOWER,"different allocation frame")
            return self._return_stub(cpu,sp-length,ret,0)
        else:
            raise native._Boundary(name or "unknown")
        return self._return_stub(cpu,sp,ret,value)

    def _deletion_service(self,cpu,name,sp,ret,a,b,c,d,e):
        require(ret in self.helper_calls[confirm.DELETE].get(name,()),
                "unqualified in-caller deletion service")
        value=0
        if name=="__CHAR_DelItem":
            require(c==PERSON and d==5 and self.slots=={5:1005}
                    and self.items[1005][0]==self.item and not self.removed,
                    "unexpected deletion request")
            self.removed.append(d)
            del self.slots[d]
            value=1
        elif name=="_CHAR_getInt":
            require(a==PERSON and b in (4,5,6),"unexpected actor log field")
            value={4:self.floor,5:18,6:20}[b]
        elif name in ("__CHAR_getChar","_CHAR_getChar","_ITEM_getChar","__ITEM_getChar"):
            index,key=(c,d) if name.startswith("__") else (a,b)
            require(0<=key<1024 and
                    (index==PERSON if "CHAR" in name else index==1005),
                    "unexpected deletion log string field")
            value=answer.DATA
        elif name=="_LogItem":
            require(self.deletion_log_calls==0,"repeated deletion log")
            self.deletion_log_calls+=1
        else:
            raise native._Boundary(name or "unknown")
        return self._return_stub(cpu,sp,ret,value)

    def visit(self,cpu,pc,size,user):
        if not self.admitting:
            return super().visit(cpu,pc,size,user)
        name=self.names.get(pc)
        if name:
            self.last=name
        if self.active_helper is not None and pc==self.helper_return:
            self._helper_returned(cpu)
        sp=cpu.reg_read(self.sp)
        if self.active_helper is not None:
            if pc in self.allowed or name in native.STUBS and self.active_helper!=confirm.ALLOC:
                return native._Parser.visit(self,cpu,pc,size,user)
            ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
            if self.active_helper==confirm.ENTRY or name in confirm.INVENTORY:
                return threshold._Quiz.visit(self,cpu,pc,size,user)
            if self.active_helper==confirm.ALLOC:
                return self._allocator_service(cpu,name,sp,ret,a,b,c,d,e)
            return self._deletion_service(cpu,name,sp,ret,a,b,c,d,e)
        if name==answer.WINDOW:
            ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
            require(ret==END and sp==STACK and (a,b,c,d,e)==
                    (NPC,PERSON,confirm.START_SEQ,4,answer.DATA) and not self.entered,
                    "different public confirmation")
            self.entered=True
            return Probe.visit(self,cpu,pc,size,user)
        if name==answer.SELECT:
            ret,branch=struct.unpack("<2I",cpu.mem_read(sp,8))
            require(self.entered and self.distance_calls==1
                    and (cpu.reg_read(self.ax),cpu.reg_read(self.dx))==(NPC,PERSON),
                    "different original confirmation selector roles")
            if not self.admission:
                require(branch==1 and (ret in self.public_calls.get(name,()) or
                        (ret==END and sp==STACK and self.tail)),"different confirmation branch")
                self.admission.append(["branch",1])
                return Probe.visit(self,cpu,pc,size,user)
            require(branch==2 and (ret in self.direct.get(name,()) or
                    (ret==END and sp==STACK and name in self.tails))
                    and self.admission==[["branch",1],["predicate_entry",self.item],
                        ["predicate_return",1],["allocation_entry"],["allocation_return",1],
                        ["deletion_entry",self.item],["deletion_return",1]]
                    and self.work[(PERSON,87)]==result.SLOT and self.work[(PERSON,88)]==0
                    and self.work[(NPC,83+result.SLOT)]==answer.SESSION and self.removed==[5],
                    "different admission continuation")
            self.selector_snapshot=bytes(cpu.mem_read(answer.SESSION,answer.SIZE))
            require(initial_record(self.selector_snapshot),"allocated session not retained")
            self.admission.append(["branch",2])
            self.admitting=False
            self.phase="answer"
            self.branches,self.events=[2],[["branch",2]]
            self.entry_score=0
            return Probe.visit(self,cpu,pc,size,user)
        if name in HELPERS:
            ret,a,b=struct.unpack("<3I",cpu.mem_read(sp,12))
            require(ret in self.direct.get(name,()),"different original admission callsite")
            if name==confirm.ENTRY:
                require(a==PERSON and self.string(b)==self.operand
                        and self.admission==[["branch",1]],"different entry predicate")
                self.admission.append(["predicate_entry",self.item])
            elif name==confirm.ALLOC:
                require((a,b)==(NPC,PERSON) and self.admission[-1:]==[["predicate_return",1]],
                        "allocation without predicate")
                self.admission.append(["allocation_entry"])
            else:
                require(a==PERSON and self.string(b)==self.operand
                        and self.admission[-1:]==[["allocation_return",1]],
                        "deletion without allocation")
                self.admission.append(["deletion_entry",self.item])
            self.active_helper,self.helper_return=name,ret
            return Probe.visit(self,cpu,pc,size,user)
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
        require(ret in self.direct.get(name,()) or ret in self.public_calls.get(name,()),
                "unreviewed admission caller")
        value=0
        if name=="_NPC_Util_CharDistance":
            require((a,b)==(PERSON,NPC) and self.distance_calls==0 and not self.admission,
                    "different admission distance")
            self.distance_calls+=1
            value=1
        elif name=="_getfdFromCharaIndex":
            require(a==PERSON,"different admission connection")
            value=1
        elif name=="_NPC_Util_GetArgStr":
            require(a==NPC and len(self.script)<c and result.LOWER < b <= STACK-len(self.script)-1,
                    "different admission script buffer")
            self.write(b,self.script+b"\0")
            value=b
        elif name=="_NPC_Util_GetStrFromStrWithDelim":
            key=self.string(b)
            require(self.string(a)==self.script and key in confirm.KEYS and 0<d<=32768,
                    "unreviewed admission field")
            data=field(self.script,key)
            self.admission_fields.append([key.decode("ascii"),data is not None])
            if data is not None:
                require(len(data)<d and result.LOWER < c <= STACK-len(data)-1,"admission field extent")
                self.write(c,data+b"\0")
                value=c
        elif name=="__CHAR_getWorkInt":
            require((c,d) in self.work,"unqualified admission work read")
            value=self.work[c,d]
        else:
            raise native._Boundary(name or "unknown")
        return self._return_stub(cpu,sp,ret,value)

    def measure_first(self,script,config,eligible,index):
        from unicorn import UcError
        self.admitting=False
        self.in_pool,self.in_shuffle,self.history_stub,self.reward_inside=False,False,False,False
        init=self.initialize(script)
        require(result.initialized(init,config["questions"]),"different original quiz initialization")
        self.script,self.floor=script,config["floor"]
        self.item=config["item"]
        self.operand=f"{self.item}*1".encode()
        require(field(script,b"EntryItem")==self.operand,"different admission operand")
        self.work={(NPC,k):v for k,v in self.initial.items()}
        self.work[(NPC,70)]=0
        self.work[(PERSON,63)]=0
        for slot in range(result.SLOT):
            ptr=RAM+0x3000+slot*512
            require(ptr+answer.SIZE<pool.TABLE,"occupied scratch handle overlaps table")
            self.work[(NPC,83+slot)]=ptr
        self.slots,self.items={5:1005},{1005:(self.item,0)}
        self.slot_reads,self.item_reads,self.removed=[],[],[]
        self.deletion_log_calls=0
        self.admission,self.admission_fields=[],[]
        self.active_helper,self.helper_return=None,None
        self.alloc_writes,self.alloc_scan=[],[]
        self.alloc_calls,self.cleanup_calls,self.alloc_copy=0,0,0
        self.initial_exact=False
        self.phase="admission"
        self.admitting=True
        self.boundary=None
        self.pending,self.results={},{}
        self.entered,self.released,self.freed=False,False,False
        self.distance_calls=0
        self.slot,self.position=result.SLOT,0
        self.branches,self.events=[],[]
        self.entry_score,self.selector_snapshot,self.frontier=None,None,None
        self.reward_mode,self.reward_inside=None,False
        self.eligible,self.ordered_eligible,self.used=set(eligible),list(eligible),set()
        self.control=first_control(eligible,index)
        self.in_pool,self.pool_return_pc,self.pool_read=False,None,None
        self.draw_values,self.draw_return_pc,self.local_session,self.history_write=[],None,None,None
        self.history_stub,self.in_shuffle=False,False
        self.question_buffer,self.formatted,self.commit_record,self.window_record=None,None,None,None
        self.shuffle_record,self.extra_draws=None,[]
        self.kind,self.target=None,None
        self.write(answer.DATA,b"isolated\0")
        self.write(answer.SESSION,b"\xa5"*answer.SIZE)
        self.last=answer.WINDOW
        try:
            self.invoke(answer.WINDOW,NPC,PERSON,confirm.START_SEQ,4,answer.DATA)
            status=self.boundary
        except (ValueError,UnicodeError,UcError,native._Boundary):
            status="unmeasured:"+self.last
        require(sha256(bytes(self.cpu.mem_read(pool.TABLE,self.table_extent))).hexdigest()==self.table_digest,
                "first admission changed original question table")
        return dict(floor=self.floor,item=self.item,answer_type=self.kind,expected_answer_type=self.meta[index][3],
                    eligible=len(eligible),index=index,status=status,initialization=init,
                    admission=self.admission,admission_fields=self.admission_fields,
                    allocator_scan=self.alloc_scan,allocator_writes=self.alloc_writes,
                    allocator_copy=self.alloc_copy,initial_exact=self.initial_exact,
                    removed_slots=self.removed,deletion_log_calls=self.deletion_log_calls,
                    distance_calls=self.distance_calls,control=self.control,draw_values=self.draw_values,
                    events=self.events,pool_read=self.pool_read,history_write=self.history_write,
                    shuffle=self.shuffle_record,extra_selector_draws=self.extra_draws,
                    question_copy_verified=self.question_buffer is not None,format_verified=self.formatted is not None,
                    synthetic_history_write=self.history_stub,synthetic_session_copy=self.commit_record,
                    window=self.window_record,actual_network_send=False,question_text_exported=False,
                    actual_ticket_consumed=False,actual_allocation=False)


def matches(row,config,independent,kind,index):
    item=config["item"]
    if not (row["floor"]==config["floor"] and row["item"]==item and row["answer_type"]==kind
            and row["expected_answer_type"]==kind and row["index"]==index and row["status"]=="before_window_send"
            and result.initialized(row["initialization"],config["questions"])
            and row["admission"]==[["branch",1],["predicate_entry",item],["predicate_return",1],
                                  ["allocation_entry"],["allocation_return",1],
                                  ["deletion_entry",item],["deletion_return",1],["branch",2]]
            and row["admission_fields"]==[["EntryItem",True],["EntryStone",False],
                                          ["EntryItem",True],["EntryStone",False]]
            and row["allocator_scan"]==list(range(8)) and row["allocator_writes"]==ALLOC_WRITES
            and row["allocator_copy"]==1 and row["initial_exact"]
            and row["removed_slots"]==[5] and row["deletion_log_calls"]==1 and row["distance_calls"]==1
            and row["eligible"]==independent["eligible"]
            and row["pool_read"]=={k:independent[k] for k in ("eligible","indices_sha256","fields","original_return_size")}
            and row["history_write"]==dict(field=88,value=1,local_count=1,local_index=index,
                                           local_snapshot_exact=True,original_session_unchanged=True)
            and row["control"]["history"]==[] and row["control"]["expected_index"]==index
            and row["draw_values"]==row["control"]["draws"] and row["synthetic_history_write"]
            and row["question_copy_verified"] and row["format_verified"]
            and not any(row[k] for k in ("actual_network_send","question_text_exported",
                                          "actual_ticket_consumed","actual_allocation"))):
        return False
    expected_window=[1,*window.WINDOW_TYPES[kind],answer.MAIN,0]
    perm=row["shuffle"]
    displayed=0 if kind==4 else 2
    if kind==4:
        if perm is not None or row["extra_selector_draws"]!=[]:
            return False
    else:
        mode={1:2,2:3}[kind]
        if not (isinstance(perm,dict) and perm["slot"]==result.SLOT and perm["mode"]==mode
                and perm["draws"]==list(window.SHUFFLE_DRAWS[kind]) and perm["returned"]==displayed
                and sorted(perm["permutation"])==list(range(1,mode+1)) and perm["private_output_bytes_match"]
                and row["extra_selector_draws"]==([2] if kind==2 else [])):
            return False
    events=row["events"]
    return (row["synthetic_session_copy"]==dict(exact=True,count=1,index=index,displayed=displayed,score=0)
            and row["window"]==expected_window
            and ["before_history_write",88,1] in events and ["question_copy",index] in events
            and ["session_copy_stub",1,index,displayed] in events
            and events[-1:]==[["before_window_send",*expected_window]]
            and not any(e[0] in ("before_reward","before_warp","clear_stub","free_stub","before_unreviewed") for e in events))


CONTINUOUS_ARCHIVE="STONEAGE-QUEST-QUIZ-CONTINUOUS-ANSWER-20261231.json"
CONTINUOUS_BLOB="d4912520e1668b2ef8b718905510ca1aaacccd7a"


def accepted_continuous():
    r=n._load(CONTINUOUS_ARCHIVE,CONTINUOUS_BLOB)
    o=r["observation"]
    configs=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)["configurations"]
    require(r["workflow_conclusion"]=="success" and o["verified"]
            and o["carrier_sha256"]==EXE_EXPECTED_SHA
            and continuous.verify(o["rows"],continuous.archived()["rows"],configs)
            and not any(o[k] for k in ("actual_random_draw","actual_session_committed","actual_network_send",
                                      "actual_reward","actual_warp","actual_free","question_text_exported","save_modified")),
            "unqualified continuous answer receipt")
    return o


DIAGNOSTIC_ARCHIVE="STONEAGE-QUEST-QUIZ-FIRST-ADMISSION-DIAGNOSTIC-20261231.json"
DIAGNOSTIC_BLOB="250dcc7ad4602bb5f614fbf7289db29b33677593"


def diagnostic():
    r=n._load(DIAGNOSTIC_ARCHIVE,DIAGNOSTIC_BLOB)
    o=r["observation"]
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    require(r["workflow_conclusion"]=="failure" and o["verified"] is False
            and o["carrier_sha256"]==EXE_EXPECTED_SHA
            and digest(r["independent_pools"])==evidence["unchanged_arrays_sha256"]["question_pool"]
            and verify_scope(o["rows"],o["scope"],evidence["configurations"],r["independent_pools"])
            and not any(o[k] for k in ("actual_random_draw","actual_network_send",
                "actual_ticket_consumed","actual_allocation","actual_session_committed",
                "save_modified","question_text_exported")),
            "different archived first admission diagnostic")
    return r


def verify_scope(rows,scope,configs,pools):
    by_path={r["path"]:r for r in pools}
    expected=[(c,kind) for c in configs for kind in KINDS]
    if len(configs)!=22 or len(by_path)!=22 or len(rows)!=len(scope) or len(rows)!=66:
        return False
    for row,key,(config,kind) in zip(rows,scope,expected,strict=True):
        if len(key)!=3 or key[:2]!=[config["floor"],kind]:
            return False
        path="genout/quz_{}_{}_{}".format(config["floor"],*config["site"])
        if path not in by_path or not matches(row,dict(config,item=config["entry_item"]),
                                            by_path[path],kind,key[2]):
            return False
    return True


def private_check(root,receipt,shuffles,quiz_continuous):
    root=Path(root).resolve()
    require(quiz_continuous==accepted_continuous(),"different accepted continuous replay")
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    require(digest(receipt["pools"])==evidence["unchanged_arrays_sha256"]["question_pool"]
            and digest(shuffles)==evidence["unchanged_arrays_sha256"]["choice_permutation"],
            "different original pool or permutation")
    configs,_=entry.sources(root)
    questions=checked(root,"data/question.txt",pool.QUESTION)
    source,short=pool.projection(questions)
    require(len(source)==149 and short==[8],"different question population")
    setup=checked(root,"setup.cf",entry.EXPECTED["setup.cf"])
    filename,=[line.partition(b"=")[2].strip() for raw_line in setup.splitlines()
              if (line:=raw_line.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(filename in (b"data/question.txt",b"./data/question.txt"),"different question file")
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    probe=_First(raw,symbols(raw),questions,filename)
    probe.in_pool=False
    require(probe.run_loader(source)==receipt["loader"],"different question loader")
    probe.choice_receipts={(r["source_row"],tuple(r["draws"])):r for r in shuffles}
    by_path={r["path"]:r for r in receipt["pools"]}
    rows,passed,scope=[],[],[]
    for c in evidence["configurations"]:
        path="genout/quz_{}_{}_{}".format(c["floor"],*c["site"])
        arg=merge_file(root/"data/npc"/path)
        original=by_path[path]
        require(configs[path]["source_sha256"]==c["source_sha256"]==original["source_sha256"],
                "different original configuration")
        config=dict(c,item=configs[path]["item"])
        eligible=pool.expected_pool(probe.meta,original["masks"])
        require(len(eligible)==c["eligible"]==original["eligible"]
                and digest(eligible)==original["indices_sha256"],"different eligible order")
        for kind in KINDS:
            candidates=[i for i in eligible if probe.meta[i][3]==kind]
            if not candidates:
                continue
            index=candidates[0]
            scope.append([c["floor"],kind,index])
            args=arg,config,eligible,index
            row=probe.measure_first(*args)
            require(row==probe.measure_first(*args),"nondeterministic first admission")
            passed.append(matches(row,config,original,kind,index))
            rows.append(row)
    o=dict(carrier_sha256=EXE_EXPECTED_SHA,configurations=22,scope=scope,rows=rows,
                verified=False,
                actual_random_draw=False,actual_network_send=False,actual_ticket_consumed=False,
                actual_allocation=False,actual_session_committed=False,save_modified=False,
                question_text_exported=False,allocator_slot=result.SLOT,
                helper_instruction_sha256=probe.helper_hashes)
    previous=diagnostic()
    o["verified"]=(all(passed) and verify_scope(rows,scope,evidence["configurations"],receipt["pools"])
                   and o==previous["observation"] and receipt["pools"]==previous["independent_pools"])
    return o
