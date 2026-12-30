"""Original public answer callback; loaded private questions, synthetic session.

The loader is the same verified #1523 native runner. The callback receives
only a synthetic quiz session record and original source answer bytes in
scratch. No real session allocation, display, network, ticket, score
settlement, question generation or warp. No question/answer text is exported.
"""
from pathlib import Path
from hashlib import sha256
import re
import struct

from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_quiz_confirmation as confirmation
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_probe import NPC,PERSON,RAM,STACK,END,EXE_EXPECTED_SHA,digest,symbols

WINDOW=confirmation.WINDOW
SELECT=confirmation.SELECT
MAIN=285
OK=1
CANCEL=2
DATA=RAM+0x1000
SESSION=RAM+0x2000
SIZE=420
SCORE0=2
# Session layout from the fixed descendant; each original readback must
# prove the complete record and exact delta, not just the score word.
HISTORY=100


def session(index,history_position,displayed,score=SCORE0,*,prior=None):
    require(type(index) is int and -1<=index<=149 and
            type(history_position) is int and 1<=history_position<=HISTORY and
            type(displayed) is int and 1<=displayed<=3 and
            type(score) is int and 0<=score<=100,"unqualified session fixture")
    old=[-1]*HISTORY
    if prior is not None:
        require(len(prior)==history_position-1 and len(set(prior))==len(prior)
                and all(type(i) is int and 0<=i<149 for i in prior)
                and 0<=index<149 and index not in prior and score<=len(prior),
                "unqualified synthetic quiz history")
        old[:len(prior)]=prior
    old[history_position-1]=index
    return struct.pack("<4i100iI",PERSON,history_position,score,displayed,*old,SESSION)


def cases(rows):
    """Private input operands; returned observations contain labels only."""
    indices={a:next(i for i,(n,texts) in enumerate(rows)
                    if n[3]==a and (a!=4 or texts[1])) for a in (1,2,4)}
    result=[]
    for a in (1,2):
        index=indices[a]
        displayed=2 if a==1 else 3
        for label,operand,advance,delta in (
                ("correct",str(displayed).encode(),True,1),
                ("wrong",b"1",True,0),("zero",b"0",False,0),
                ("nonnumeric",b"not-a-number",False,0),
                ("numeric_prefix",str(displayed).encode()+b"suffix",True,1)):
            result.append((f"choice{a}_{label}",index,1 if a==1 else 10,
                           displayed,0,operand,advance,delta,False))
    index=indices[4]
    answer=rows[index][1][1]
    require(answer and len(answer)<128 and b"\0" not in answer,
            "unqualified private free-text answer")
    wrong=b"isolated-incorrect-response"
    require(answer not in wrong,"unexpected negative answer control")
    for label,operand,advance,delta in (
            ("exact",answer,True,1),("contains",b"prefix "+answer+b" suffix",True,1),
            ("wrong",wrong,True,0),("empty",b"",True,0)):
        result.append(("text_"+label,index,2,1,OK,operand,advance,delta,False))
    for index,label in ((-1,"negative_index"),(149,"past_last_index")):
        result.append((label,index,1,1,OK,b"isolated",False,0,False))
    result.extend((("history_last",indices[2],100,3,0,b"3",True,1,False),
                   ("cancel_numeric",indices[1],1,2,CANCEL,b"",False,0,True),
                   ("cancel_text",indices[4],2,1,CANCEL,b"",False,0,True)))
    return result


class _Answers(pool._Questions):
    extra_entries=frozenset((WINDOW,))

    def __init__(self,raw,functions,stream,filename):
        from unicorn.x86_const import UC_X86_REG_EDX
        self.dx=UC_X86_REG_EDX
        by={f["symbol"]:f for f in functions}
        window=by[WINDOW]
        require(digest(window["instructions"])==confirmation.WINDOW_HASH
                and digest(by[SELECT]["instructions"])==confirmation.HASH,
                "different original answer callback")
        ins=window["instructions"]
        self.continuations={ins[i+1][0] for i,(_,op) in enumerate(ins[:-1])
                            if op.startswith("call") and op.endswith("<"+SELECT+">")}
        self.tail=any(op.startswith("jmp") and op.endswith("<"+SELECT+">") for _,op in ins)
        require(self.continuations or self.tail,"missing original question continuation")
        self.answer_fingerprints={k:digest(by[k]["instructions"]) for k in (WINDOW,SELECT)}
        super().__init__(raw,functions,stream,filename)

    def visit(self,cpu,pc,size,user):
        if self.phase!="answer":
            return super().visit(cpu,pc,size,user)
        name=self.names.get(pc)
        if name:
            self.last=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        sp=cpu.reg_read(self.sp)
        if name==WINDOW:
            ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
            require(ret==END and sp==STACK and (a,b,c,d,e)==(NPC,PERSON,MAIN,self.select,DATA)
                    and not self.entered,"different public answer entry")
            self.entered=True
        if name==SELECT:
            ret,branch=struct.unpack("<2I",cpu.mem_read(sp,8))
            require((ret in self.continuations or (self.tail and ret==END and sp==STACK))
                    and (cpu.reg_read(self.ax),cpu.reg_read(self.dx),branch)==(NPC,PERSON,2)
                    and self.entered and self.distance_calls==1 and not self.released,
                    "unqualified original next-question entry")
            self.boundary="before_next_question"
            cpu.emu_stop()
            return
        if pc in self.allowed or name in native.STUBS:
            return super().visit(cpu,pc,size,user)
        ret,a,b,c,d,e,f=struct.unpack("<7I",cpu.mem_read(sp,28))
        require(ret in self.allowed,"unexpected answer helper caller")
        if name=="_NPC_Util_CharDistance":
            require((a,b)==(PERSON,NPC) and self.distance_calls==0 and not self.reads_work,
                    "different answer distance check")
            self.distance_calls+=1
            result=1
        elif name=="__CHAR_getWorkInt":
            require(c in (NPC,PERSON) and 0<=d<1024 and self.distance_calls==1,
                    "unexpected answer work read")
            if c==PERSON and self.slot_field is None:
                require(not self.reads_work,"different first session lookup")
                self.slot_field=d
                role="slot"
                result=self.slot
            elif c==NPC:
                require(self.slot_field is not None and self.npc_field in (None,d)
                        and self.npc_reads<2,"different session pointer lookup")
                self.npc_field=d
                self.npc_reads+=1
                role="session"
                result=SESSION
            elif d==self.slot_field:
                role="slot"
                result=self.slot
            else:
                require(self.npc_field is not None and self.history_field in (None,d)
                        and self.history_reads<2,"different history field lookup")
                self.history_field=d
                self.history_reads+=1
                role="history"
                result=self.position
            self.reads_work.append([role,d])
        elif name=="__CHAR_setWorkInt":
            require(self.select==CANCEL and c==NPC and d==self.npc_field
                    and e==0xffffffff and not self.released,"unexpected session work write")
            self.released=True
            self.work_writes.append(["release",d,-1])
            result=1
        elif name=="_free":
            require(self.select==CANCEL and a==SESSION and self.released and not self.freed,
                    "unexpected synthetic release call")
            self.freed=True
            result=0
        elif name=="_memcpy":
            require(c==SIZE and ((a==SESSION and RAM<=b<STACK-SIZE and b>pool.TABLE+pool.CAPACITY)
                    or (b==SESSION and pool.TABLE+pool.CAPACITY<a<STACK-SIZE)),
                    "different original session copy")
            self.copies.append("to_session" if a==SESSION else "from_session")
            self.write(a,bytes(cpu.mem_read(b,c)))
            result=a
        else:
            raise native._Boundary(self.last)
        self.hooks[name]+=1
        cpu.reg_write(self.ax,result&0xffffffff)
        cpu.reg_write(self.sp,sp+4)
        cpu.reg_write(self.ip,ret)

    def sample(self,index,position,displayed,select,operand,slot,*,score=SCORE0,prior=None):
        from unicorn import UcError
        require(type(slot) is int and slot in (0,3,7) and select in (0,OK,CANCEL)
                and len(operand)<512 and b"\0" not in operand,"unqualified answer case")
        self.phase="answer"
        self.boundary=None
        self.pending={}
        self.results={}
        self.select,self.slot,self.position=select,slot,position
        self.entered,self.released,self.freed=False,False,False
        self.distance_calls,self.npc_reads,self.history_reads=0,0,0
        self.slot_field,self.npc_field,self.history_field=None,None,None
        self.reads_work,self.work_writes,self.copies=[],[],[]
        self.last=WINDOW
        before=session(index,position,displayed,score,prior=prior)
        self.write(SESSION,before)
        self.write(DATA,operand+b"\0")
        try:
            self.invoke(WINDOW,NPC,PERSON,MAIN,select,DATA)
            status=self.boundary
        except (ValueError,UnicodeError,UcError,native._Boundary):
            status="unmeasured:"+self.last
        after=bytes(self.cpu.mem_read(SESSION,SIZE))
        score=struct.unpack_from("<i",after,8)[0]
        require(sha256(bytes(self.cpu.mem_read(pool.TABLE,self.table_extent))).hexdigest()==self.table_digest,
                "original answer callback changed question table")
        return dict(status=status,entered=self.entered,session_slot=slot,history_position=position,
                    score_before=struct.unpack_from("<i",before,8)[0],score_after=score,only_score_changed=before[:8]==after[:8]
                    and before[12:]==after[12:],reads=self.reads_work,work_writes=self.work_writes,
                    copies=self.copies,distance_calls=self.distance_calls,released=self.released,
                    freed_stub=self.freed,slot_field=self.slot_field,npc_field=self.npc_field,
                    history_field=self.history_field)


def qualify(rows):
    require(len(rows)==57 and len({(r["case"],r["session_slot"]) for r in rows})==57,
            "incomplete answer controls")
    accepted=[]
    for r in rows:
        want=r["expect"]
        released=want["cancel"]
        accepted.append(r["status"]==("before_next_question" if want["advance"] else "return")
                        and r["entered"] and r["distance_calls"]==1 and r["only_score_changed"]
                        and r["score_after"]==r["score_before"]+want["delta"]
                        and r["released"]==r["freed_stub"]==released
                        and r["slot_field"] is not None and r["npc_field"] is not None
                        and r["history_field"] is not None)
    fields=[(r["slot_field"],r["npc_field"]-r["session_slot"],r["history_field"])
            for r in rows if all(r[k] is not None for k in ("slot_field","npc_field","history_field"))]
    stable=len(fields)==57 and len(set(fields))==1
    return dict(cases=len(rows),exact_controls=sum(accepted),all_original_answers_verified=all(accepted) and stable,
                stable_session_field_roles=stable,
                session_fields=dict(slot=fields[0][0],npc_base=fields[0][1],history=fields[0][2]) if stable else None,
                actual_question_generated=False,actual_session_allocated=False,
                actual_session_freed=False,actual_ticket_consumed=False,
                actual_score_settlement=False,actual_warp=False)


def check_advance(got, slot, position, start, expected):
    delta = got["score_after"] - got["score_before"]
    require(got["status"] == "before_next_question" and got["entered"]
            and got["only_score_changed"] and got["score_before"] == start
            and got["distance_calls"] == 1 and not got["released"] and not got["freed_stub"]
            and got["copies"] == ["from_session", "to_session"] and not got["work_writes"]
            and (got["slot_field"], got["history_field"], got["npc_field"]) == (87, 88, 83 + slot)
            and got["session_slot"] == slot and got["history_position"] == position
            and delta == int(expected), "quiz callback score or side effect mismatch")
    return delta


def check_all_rows(probe, rows, observations):
    """Join measured source ordinals to isolated callback scores.

    The bridge supplies one synthetic history entry and the original
    shuffle's return. No live session, rendered question or text export.
    """
    from tools.stoneage_quest_quiz_choice_permutation import controls

    shuffled = iter(observations)
    results = []
    totals = {"numeric": [0, 0], "text": [0, 0]}
    for index, (meta, texts) in enumerate(rows):
        source, _, _, kind, correct = meta
        slot = (0, 3, 7)[index % 3]
        group = "text" if kind == 4 else "numeric"

        def observe(displayed, operand, expected, label):
            got = probe.sample(index, 1, displayed, OK if kind == 4 else 0, operand, slot)
            delta = check_advance(got, slot, 1, SCORE0, expected)
            totals[group][0] += 1
            totals[group][1] += delta
            results.append((index, source, slot, label, displayed, delta))

        if kind == 4:
            answer = texts[1]
            wrong = b"!" if answer != b"!" else b"?"
            require(answer and len(answer) < 128 and answer not in wrong and b"\0" not in answer,
                    f"unqualified free-text controls at source row {source}")
            observe(1, answer, True, "exact")
            observe(1, b"prefix " + answer + b" suffix", True, "contains")
            observe(1, wrong, False, "wrong")
            observe(1, b"", False, "empty")
            continue

        mode = {1: 2, 2: 3}[kind]
        for draws in controls(mode):
            row = next(shuffled, None)
            require(row and (row["source_row"], row["mode"], row["correct_source_position"],
                             tuple(row["draws"])) == (source, mode, correct, draws)
                    and row["status"] == "return" and row["private_output_bytes_match"]
                    and sorted(row["permutation"]) == list(range(1, mode + 1))
                    and 1 <= row["returned"] <= mode,
                    f"unmatched original shuffle at source row {source}")
            for position, ordinal in enumerate(row["permutation"], 1):
                # Independent oracle: the selected source ordinal, not the
                # returned index that we put in the synthetic session.
                observe(row["returned"], str(position).encode(), ordinal == correct, (draws, position))
    require(next(shuffled, None) is None, "excess original choice observations")
    return dict(loaded_rows=len(rows), numeric_controls=totals["numeric"][0],
                numeric_scored=totals["numeric"][1], text_controls=totals["text"][0],
                text_scored=totals["text"][1], next_question_boundaries=len(results),
                outcomes_sha256=digest(results), synthetic_session=True,
                original_question_generated=False, actual_score_settlement=False,
                question_text_exported=False)


def check_last_answers(probe, rows, observations, pools, thresholds):
    """Measure the final answer and join its score to separate helper results.

    The prior history and count are test inputs, not generated by a live quiz.
    No selector continuation, coordinate request or item service is executed.
    """
    fields = {(entry["path"], entry["kind"]): entry for entry in thresholds}
    paths = {p["path"] for p in pools}
    require(len(paths) == len(pools) == 22 and len(fields) == len(thresholds) == 43
            and {path for path, kind in fields if kind == "border"} == paths
            and {path for path, kind in fields if kind == "warp"} == paths - {"genout/quz_812_28_14"},
            "different last-answer configuration scope")
    by_source = {r["source_row"]: r for r in observations}
    meta = [n for n, _ in rows]
    outcomes = []
    for pool_row in pools:
        path = pool_row["path"]
        count = pool_row["required_questions"]
        indices = pool.expected_pool(meta, pool_row["masks"])
        require(pool_row["status"] == "returned" and digest(indices) == pool_row["indices_sha256"]
                and len(indices) == pool_row["eligible"] and 1 <= count <= len(indices),
                "different original last-answer pool")
        # Last measured permutation of the first eligible numeric question.
        # The prior entries are distinct, eligible and omit that question.
        index = next((i for i in indices if meta[i][0] in by_source), None)
        require(index is not None, "missing eligible numeric control")
        choice = by_source[meta[index][0]]
        prior = tuple(i for i in indices if i != index)[:count-1]
        limit = fields[path, "border"]["thresholds"][0]
        require(1 <= limit <= count <= HISTORY, "unattainable last-answer control")
        correct = choice["permutation"].index(meta[index][4]) + 1
        for answer in (1 if correct != 1 else 2, correct):
            got = probe.sample(index, count, choice["returned"], 0, str(answer).encode(), 7,
                               score=limit-1, prior=prior)
            score = got["score_after"]
            check_advance(got, 7, count, limit-1, answer == correct)
            aligned = {}
            for kind in ("border", "warp"):
                field = fields.get((path, kind))
                if field is None:
                    continue
                matches = [z for z in field["rows"] if z["score"] == score]
                single = kind == "warp" and count in (1, 2)
                expected_index = 1 if score == limit else (-1 if single else 3)
                require(field["thresholds"] == ([limit] if single else [limit, 0])
                        and len(matches) == 1 and matches[0]["status"] == "returned"
                        and matches[0]["result"] == matches[0]["expected"] == expected_index,
                        "missing measured threshold comparison")
                aligned[kind] = matches[0]["result"]
            outcomes.append(dict(path=path, questions=count, score=score, helper_indices=aligned))
    below = [r["helper_indices"].get("warp") for r in outcomes[::2]]
    require((below.count(-1), below.count(3), below.count(None)) == (6, 15, 1),
            "different below-threshold warp scope")
    return dict(controls=len(outcomes), configurations=len(paths), rows=outcomes,
                prior_answers_synthetic=True, thresholds_measured_separately=True,
                actual_settlement=False, actual_warp=False, actual_reward=False)


def private_check(root,receipt,*,shuffles=None,entry=None):
    root=Path(root).resolve()
    require(receipt["summary"]["original_loader_verified"] and receipt["summary"]["original_pool_verified"]
            and receipt["loader"]["exact_text_field_matches"]==596,"unqualified native question evidence")
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"])
    filenames=[line.partition(b"=")[2].strip() for raw in setup.splitlines()
               if (line:=raw.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(len(filenames)==1 and filenames[0] in (b"data/question.txt",b"./data/question.txt"),
            "different configured question file")
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    questions=checked(root,"data/question.txt",pool.QUESTION)
    rows,short=pool.projection(questions)
    require(len(rows)==149 and short==[8],"different original question rows")
    probe=_Answers(raw,symbols(raw),questions,filenames[0])
    loaded=probe.run_loader(rows)
    require(loaded==receipt["loader"],"different original loaded question receipt")
    observations=[]
    for label,index,position,displayed,select,operand,advance,delta,cancel in cases(rows):
        for slot in (0,3,7):
            actual=probe.sample(index,position,displayed,select,operand,slot)
            require(actual==probe.sample(index,position,displayed,select,operand,slot),
                    "nondeterministic original answer callback")
            observations.append(dict(case=label,source_row=rows[index][0][0] if 0<=index<149 else None,
                                     expect=dict(advance=advance,delta=delta,cancel=cancel),**actual))
    result=dict(carrier_sha256=EXE_EXPECTED_SHA,question_sha256=pool.QUESTION[1],
                loaded_meta_sha256=loaded["numeric_meta_sha256"],fingerprints=probe.answer_fingerprints,
                rows=observations,summary=qualify(observations),synthetic_session=True,
                question_text_exported=False,original_files_modified=False,
                production_handler_enabled=False,save_modified=False)
    if shuffles is not None:
        require(entry and entry["carrier_sha256"]==receipt["carrier_sha256"]==EXE_EXPECTED_SHA
                and entry["summary"]["threshold_all_returned"],"unqualified threshold receipt")
        result["coverage"]=check_all_rows(probe,rows,shuffles)
        result["last_answers"]=check_last_answers(probe,rows,shuffles,receipt["pools"],entry["threshold_cases"])
    return result
