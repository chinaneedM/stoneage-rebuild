"""Complete original quiz rounds from confirmed admission to terminal request.

Run the exact first admission then reuse its generated scratch record for
every public answer callback. Test both sides of the source threshold, not
random frequencies. All actor, item, free, warp and network effects remain
isolated; no real player state and no original question text leave the probe.
"""
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_quiz_first_admission as first
from tools import stoneage_quest_quiz_question_window as window
from tools import stoneage_quest_quiz_draw_history as draw
from tools import stoneage_quest_quiz_continuous_answer as continuous
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, PERSON, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quiz_usage_probe import merge_file

MODES=("threshold_met","threshold_missed")
FIRST_KIND={"threshold_met":4,"threshold_missed":2}


def score_target(config,mode):
    require(mode in MODES and 1<=config["threshold"]<=config["questions"]<=answer.HISTORY,
            "unqualified round threshold")
    return config["threshold"]-int(mode=="threshold_missed")


def check_record(state,history,score,displayed):
    if len(state)!=answer.SIZE or not 1<=len(history)<=answer.HISTORY:
        return False
    if (len(history)!=len(set(history)) or not all(type(i) is int and 0<=i<149 for i in history)
            or not 0<=score<=len(history) or not 0<=displayed<=3):
        return False
    owner,count,points,shown,*tail=struct.unpack("<4i100iI",state)
    return (owner==PERSON and count==len(history) and points==score and shown==displayed
            and tail[:-1]==history+[-1]*(answer.HISTORY-count) and tail[-1]==answer.SESSION)


def generated_window(record,kind,index,count,score,previous_displayed,independent,control):
    if not isinstance(record,dict) or kind not in window.WINDOW_TYPES:
        return False
    commit=record["commit"]
    perm=record["shuffle"]
    shown=previous_displayed if kind==4 else 2
    if not (record["index"]==index and record["kind"]==kind
            and record["pool_read"]=={k:independent[k] for k in
                    ("eligible","indices_sha256","fields","original_return_size")}
            and record["draw_values"]==control["draws"]
            and record["history_write"]==dict(field=88,value=count,local_count=count,local_index=index,
                                               local_snapshot_exact=True,original_session_unchanged=True)
            and record["question_copy_verified"] is True and record["format_verified"] is True
            and record["history_count_stub"] is True
            and commit==dict(exact=True,count=count,index=index,displayed=shown,score=score)
            and record["window"]==[1,*window.WINDOW_TYPES[kind],answer.MAIN,0]):
        return False
    if kind==4:
        return perm is None and record["extra_selector_draws"]==[]
    mode={1:2,2:3}[kind]
    return (isinstance(perm,dict) and perm["slot"]==result.SLOT and perm["mode"]==mode
            and perm["draws"]==list(window.SHUFFLE_DRAWS[kind]) and perm["returned"]==shown
            and sorted(perm["permutation"])==list(range(1,mode+1)) and perm["private_output_bytes_match"]
            and record["extra_selector_draws"]==([2] if kind==2 else []))


def verify_round(row,config,baseline,independent):
    mode=row["mode"]
    target=score_target(config,mode)
    total=config["questions"]
    eligible=row["eligible_indices"]
    if not (row["floor"]==config["floor"] and row["source_sha256"]==config["source_sha256"]
            and row["first_index"]==baseline["index"] and row["first_kind"]==baseline["answer_type"]==FIRST_KIND[mode]
            and row["initial_admission_exact"] is True and row["target_score"]==target
            and row["answer_count"]==len(row["steps"])==total
            and len(eligible)==len(set(eligible))==independent["eligible"]
            and digest(eligible)==independent["indices_sha256"] and baseline["index"] in eligible
            and row["score"]==target and row["one_deletion_stub"] is True
            and not any(row[k] for k in ("actual_network_send","actual_ticket_consumed","actual_reward",
                "actual_warp","actual_free","save_modified","question_text_exported"))):
        return False
    history=[baseline["index"]]
    kind=baseline["answer_type"]
    displayed=baseline["synthetic_session_copy"]["displayed"]
    score=0
    for i,step in enumerate(row["steps"],1):
        correct=i<=target
        new_score=score+int(correct)
        if not (step["position"]==i and step["index"]==history[-1] and step["kind"]==kind
                and step["displayed"]==displayed and step["correct"] is correct
                and step["score_before"]==score and step["score_after"]==step["selector_score"]==new_score
                and step["history_sha256"]==digest(history)
                and all(step[k] is True for k in ("input_exact","session_reused","association_retained",
                    "selector_snapshot_exact","output_exact"))
                and step["callback_copies"]==["from_session","to_session"]
                and step["answer_fields"]==[87,88,90] and step["distance_calls"]==1):
            return False
        if i<total:
            control=draw.plan(eligible,history,"fresh")
            next_index=control["expected_index"]
            gen=step["next_window"]
            if not (step["status"]=="before_window_send" and not step["cleared"] and not step["free_requested"]
                    and step["terminal_events"] is None and isinstance(gen,dict)
                    and generated_window(gen,gen["kind"],next_index,i+1,new_score,displayed,independent,control)):
                return False
            history.append(next_index)
            kind,displayed=gen["kind"],gen["commit"]["displayed"]
        else:
            if step["next_window"] is not None:
                return False
            base=dict(control={"expected_index":history[-1]},answer_type=kind,
                      synthetic_session_copy={"count":i,"score":score})
            terminal=dict(second_correct=correct,session_reused=step["session_reused"],
                          input_exact=step["input_exact"],association_retained=step["association_retained"],
                          question_index=step["index"],answer_type=kind,position=i,
                          score_before=score,score_after=new_score,selector_score=step["selector_score"],
                          session_unchanged_except_score=step["output_exact"],
                          callback_copies=step["callback_copies"],answer_fields=step["answer_fields"],
                          distance_calls=step["distance_calls"],actual_network_send=False,
                          question_text_exported=False,events=step["terminal_events"],status=step["status"],
                          cleared=step["cleared"],free_requested=step["free_requested"])
            if not continuous.outcome(terminal,base,config,correct):
                return False
        score=new_score
    return (row["history_sha256"]==digest(history) and len(history)==len(set(history))==total
            and row["status"]==row["steps"][-1]["status"])


class _Round(first._First):
    def visit(self,cpu,pc,size,user):
        if getattr(self,"terminal",False):
            return result._Result.visit(self,cpu,pc,size,user)
        return super().visit(cpu,pc,size,user)

    def _operand(self,index,kind,displayed,perm,correct):
        meta,texts=self.source[index]
        require(meta[3]==kind,"different generated answer type")
        if kind==4:
            exact=texts[1]
            wrong=b"!" if exact!=b"!" else b"?"
            require(exact and exact not in wrong and len(exact)<128 and b"\0" not in exact,
                    "unqualified text answer")
            return answer.OK,exact if correct else wrong
        right=perm["permutation"].index(meta[4])+1
        require(right==displayed,"different generated correct answer")
        return 0,str(right if correct else (1 if right!=1 else 2)).encode()

    def run_round(self,script,config,eligible,baseline,mode):
        from unicorn import UcError
        self.terminal=False
        initial=super().measure_first(script,config,eligible,baseline["index"])
        require(initial==baseline,"different original admitted first window")
        history=[initial["index"]]
        kind=initial["answer_type"]
        displayed=initial["synthetic_session_copy"]["displayed"]
        perm=initial["shuffle"]
        total=config["questions"]
        target=score_target(config,mode)
        score=0
        steps=[]
        for pos in range(1,total+1):
            before=bytes(self.cpu.mem_read(answer.SESSION,answer.SIZE))
            exact=check_record(before,history,score,displayed)
            assoc=(self.work[(PERSON,87)]==result.SLOT and self.work[(PERSON,88)]==pos
                   and self.work[(NPC,83+result.SLOT)]==answer.SESSION and self.work[(NPC,91)]==total)
            require(exact and assoc and self.boundary=="before_window_send" and len(history)==pos,
                    "unqualified same-session answer")
            index=history[-1]
            correct=pos<=target
            select,operand=self._operand(index,kind,displayed,perm,correct)
            scored=bytearray(before)
            struct.pack_into("<i",scored,8,score+int(correct))
            scored=bytes(scored)
            self.terminal=pos==total
            self.phase="answer"
            self.boundary=None
            self.pending,self.results={},{}
            self.select,self.slot,self.position=select,self.work[(PERSON,87)],self.work[(PERSON,88)]
            self.entered,self.released,self.freed=False,False,False
            self.distance_calls,self.npc_reads,self.history_reads=0,0,0
            self.slot_field,self.npc_field,self.history_field=None,None,None
            self.reads_work,self.work_writes,self.copies=[],[],[]
            self.branches,self.events=[],[]
            self.entry_score,self.selector_snapshot,self.frontier=None,None,None
            self.reward_mode,self.reward_inside=None,False
            self.used=set(history)
            self.control=None if self.terminal else draw.plan(eligible,history,"fresh")
            self.in_pool,self.pool_return_pc,self.pool_read=False,None,None
            self.draw_values,self.draw_return_pc,self.local_session,self.history_write=[],None,None,None
            self.history_stub,self.in_shuffle=False,False
            self.question_buffer,self.formatted,self.commit_record,self.window_record=None,None,None,None
            self.shuffle_record,self.extra_draws=None,[]
            self.kind,self.target=None,None
            self.last=answer.WINDOW
            self.write(answer.DATA,operand+b"\0")
            reused=bytes(self.cpu.mem_read(answer.SESSION,answer.SIZE))==before
            require(reused,"generated session overwritten")
            try:
                self.invoke(answer.WINDOW,NPC,PERSON,answer.MAIN,select,answer.DATA)
                status=self.boundary
            except (ValueError,UnicodeError,UcError,native._Boundary):
                status="unmeasured:"+self.last
            after=bytes(self.cpu.mem_read(answer.SESSION,answer.SIZE))
            actual_score=struct.unpack_from("<i",after,8)[0]
            require(sha256(bytes(self.cpu.mem_read(pool.TABLE,self.table_extent))).hexdigest()==self.table_digest,
                    "round changed original question table")
            gen=None
            if self.terminal:
                snapshot_exact=after==scored
                output_exact=after==scored
            else:
                snapshot_exact=self.selector_snapshot==scored
                gen=dict(index=self.target,kind=self.kind,commit=self.commit_record,shuffle=self.shuffle_record,
                         pool_read=self.pool_read,draw_values=self.draw_values,history_write=self.history_write,
                         extra_selector_draws=self.extra_draws,window=self.window_record,
                         question_copy_verified=self.question_buffer is not None,
                         format_verified=self.formatted is not None,history_count_stub=self.history_stub)
                output_exact=(self.commit_record is not None and self.target==self.control["expected_index"]
                              and check_record(after,history+[self.target],score+int(correct),
                                               self.commit_record["displayed"]))
            steps.append(dict(position=pos,index=index,kind=kind,displayed=displayed,correct=correct,
                              score_before=score,score_after=actual_score,selector_score=self.entry_score,
                              history_sha256=digest(history),input_exact=exact,session_reused=reused,
                              association_retained=assoc,selector_snapshot_exact=snapshot_exact,
                              output_exact=output_exact,callback_copies=self.copies,
                              answer_fields=[self.slot_field,self.history_field,self.npc_field],
                              distance_calls=self.distance_calls,cleared=self.released,
                              free_requested=self.freed,status=status,next_window=gen,
                              terminal_events=self.events if self.terminal else None))
            score=actual_score
            if self.terminal:
                break
            if not (status=="before_window_send" and snapshot_exact and output_exact
                    and self.work[(PERSON,88)]==pos+1 and self.commit_record is not None):
                break
            history.append(self.target)
            kind,displayed,perm=self.kind,self.commit_record["displayed"],self.shuffle_record
        self.terminal=False
        return dict(floor=config["floor"],source_sha256=config["source_sha256"],mode=mode,
                    first_kind=baseline["answer_type"],first_index=baseline["index"],
                    initial_admission_exact=True,target_score=target,eligible_indices=list(eligible),
                    answer_count=len(steps),steps=steps,score=score,status=steps[-1]["status"],
                    history_sha256=digest(history),one_deletion_stub=self.removed==[5] and not self.slots,
                    actual_network_send=False,actual_ticket_consumed=False,actual_reward=False,
                    actual_warp=False,actual_free=False,save_modified=False,question_text_exported=False)


def verify(rows,configs,baselines,pools):
    expected=[(c,mode) for c in configs for mode in MODES]
    by_first={(r["floor"],r["answer_type"]):r for r in baselines}
    by_path={r["path"]:r for r in pools}
    if len(rows)!=44 or len(expected)!=44 or len(by_first)!=66 or len(by_path)!=22:
        return False
    for row,(c,mode) in zip(rows,expected,strict=True):
        path="genout/quz_{}_{}_{}".format(c["floor"],*c["site"])
        if row["mode"]!=mode or not verify_round(row,c,by_first[c["floor"],FIRST_KIND[mode]],by_path[path]):
            return False
    return sum(r["answer_count"] for r in rows)==398


FIRST_ARCHIVE="STONEAGE-QUEST-QUIZ-FIRST-ADMISSION-20261231.json"
FIRST_BLOB="f40dec56ed0bf4ca223d28a7d3013351ab08a537"


def accepted_first():
    receipt=n._load(FIRST_ARCHIVE,FIRST_BLOB)
    accepted=receipt["observation"]
    diagnostic=first.diagnostic()
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    require(receipt["workflow_conclusion"]=="success" and accepted["verified"]
            and accepted==dict(diagnostic["observation"],verified=True)
            and first.verify_scope(accepted["rows"],accepted["scope"],evidence["configurations"],
                                   diagnostic["independent_pools"]),
            "different accepted first admission")
    return accepted


def private_check(root,receipt,shuffles,first_admission):
    root=Path(root).resolve()
    accepted=accepted_first()
    require(first_admission==accepted,"different verified first admission replay")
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
    probe=_Round(raw,symbols(raw),questions,filename)
    probe.in_pool=False
    require(probe.run_loader(source)==receipt["loader"],"different question loader")
    probe.choice_receipts={(r["source_row"],tuple(r["draws"])):r for r in shuffles}
    by_path={r["path"]:r for r in receipt["pools"]}
    by_first={(r["floor"],r["answer_type"]):r for r in accepted["rows"]}
    rows=[]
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
        for mode in MODES:
            baseline=by_first[c["floor"],FIRST_KIND[mode]]
            args=arg,config,eligible,baseline,mode
            row=probe.run_round(*args)
            require(row==probe.run_round(*args),"nondeterministic full round")
            rows.append(row)
    return dict(carrier_sha256=EXE_EXPECTED_SHA,configurations=22,rounds=44,answers=sum(r["answer_count"] for r in rows),
                rows=rows,verified=verify(rows,evidence["configurations"],accepted["rows"],receipt["pools"]),
                actual_random_draw=False,actual_allocation=False,actual_session_committed=False,
                actual_network_send=False,actual_ticket_consumed=False,actual_reward=False,
                actual_warp=False,actual_free=False,question_text_exported=False,save_modified=False)
