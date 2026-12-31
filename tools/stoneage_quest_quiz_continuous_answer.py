"""Join two original answer callbacks via one unrewritten scratch session.

First reproduce the accepted question-window preparation. Then invoke the
public callback against the exact 420 bytes left by that original selector.
The second callback runs until a new pool request or terminal effect. All
external actor, message, session and item services remain isolated.
"""
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_quiz_question_window as window
from tools import stoneage_quest_quiz_draw_history as draw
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

ARCHIVE = "STONEAGE-QUEST-QUIZ-QUESTION-WINDOW-20261231.json"
ARCHIVE_BLOB = "bc3a595afb00ec48d139dffdd3d9635a5b4a0a58"
OUTCOMES = (False, True)


def archived():
    r = n._load(ARCHIVE, ARCHIVE_BLOB)
    o = r["observation"]
    baseline = [x for x in window.archived()["rows"] if x["control"]["mode"] == "fresh"]
    require(r["workflow_conclusion"] == "success" and o["verified"]
            and o["carrier_sha256"] == EXE_EXPECTED_SHA
            and window.verify(o["rows"], baseline)
            and {k:sum(x["answer_type"]==k for x in o["rows"]) for k in (1,2,4)} == {1:6,2:34,4:30}
            and not any(o[k] for k in ("actual_random_draw", "actual_network_send",
                                       "actual_session_committed", "actual_question_generated",
                                       "question_text_exported", "save_modified")),
            "unqualified accepted question-window receipt")
    return o


def check_input(state, baseline):
    """Verify existing bytes, without constructing replacement session bytes."""
    if len(state) != answer.SIZE:
        return False
    owner, count, score, displayed, *tail = struct.unpack("<4i100iI", state)
    history = baseline["control"]["history"]+[baseline["control"]["expected_index"]]
    commit = baseline["synthetic_session_copy"]
    return (owner == PERSON and count == len(history) == commit["count"]
            and score == commit["score"] and displayed == commit["displayed"]
            and tail[:-1] == history+[-1]*(answer.HISTORY-count)
            and tail[-1] == answer.SESSION and len(set(history)) == count)


def outcome(row, baseline, config, correct):
    if not (row["second_correct"] is correct and row["session_reused"] is True
            and row["input_exact"] is True and row["association_retained"] is True
            and row["question_index"] == baseline["control"]["expected_index"]
            and row["answer_type"] == baseline["answer_type"]
            and row["position"] == baseline["synthetic_session_copy"]["count"]
            and row["score_before"] == baseline["synthetic_session_copy"]["score"]
            and row["score_after"] == row["selector_score"] == row["score_before"]+int(correct)
            and row["session_unchanged_except_score"] is True
            and row["callback_copies"] == ["from_session","to_session"]
            and row["answer_fields"] == [87,88,83+result.SLOT] and row["distance_calls"] == 1
            and row["actual_network_send"] is False and row["question_text_exported"] is False):
        return False
    events = row["events"]
    pos, total = row["position"], config["questions"]
    prefix = [["branch",2],["work63",0],["work91",total]]
    if pos < total:
        return (row["status"] == "before_pool" and events == prefix+[["before_pool","npc"]]
                and not row["cleared"] and not row["free_requested"])
    if pos != total:
        return False
    expected = result.expected_boundary(config,row["score_after"])
    if row["status"] != expected[0]:
        return False
    prefix.append(["field","GetItem",config["reward_literal"] is not None])
    if expected[0] == "before_reward":
        return (events == prefix+[["reward_candidates",[0],[1]],expected]
                and not row["cleared"] and not row["free_requested"])
    suffix = [["field","Border",True],["talk_stub"],
              ["field","Warp",config["warp_indices"] is not None],["work91",total],
              ["clear_stub",83+result.SLOT],["free_stub"]]
    if expected[0] == "before_warp":
        suffix.append(expected)
    return row["cleared"] and row["free_requested"] and events == prefix+suffix


class _Continuous(window._Window):
    def visit(self,cpu,pc,size,user):
        if not getattr(self,"second",False):
            return super().visit(cpu,pc,size,user)
        name = self.names.get(pc)
        if self.phase == "answer" and self.branches and name == pool.POOL:
            ret,actor = struct.unpack("<2I",cpu.mem_read(cpu.reg_read(self.sp),8))
            require(ret in self.direct.get(name,()) and actor == NPC,
                    "different second pool caller")
            self.events.append(["before_pool","npc"])
            self.boundary = "before_pool"
            cpu.emu_stop()
            return
        # Bypass only the generation-specific wrappers. Run the same original
        # public answer and selector instruction paths with their proven stubs.
        return result._Result.visit(self,cpu,pc,size,user)

    def measure_second(self,args,baseline,correct):
        from unicorn import UcError
        self.second = False
        generated = super().measure(*args)
        required = {k:v for k,v in baseline.items()
                    if k not in ("floor","questions","source_sha256","eligible","position","correct")}
        require(generated == required,"different original first window")
        before = bytes(self.cpu.mem_read(answer.SESSION,answer.SIZE))
        exact = check_input(before,baseline)
        pos = baseline["synthetic_session_copy"]["count"]
        assoc = (self.work[(PERSON,87)] == result.SLOT
                 and self.work[(PERSON,88)] == pos
                 and self.work[(NPC,83+result.SLOT)] == answer.SESSION
                 and self.work[(NPC,91)] == baseline["questions"])
        require(exact and assoc and self.boundary == "before_window_send",
                "unqualified generated session")
        index = baseline["control"]["expected_index"]
        meta,texts = self.source[index]
        kind = meta[3]
        require(kind == baseline["answer_type"],"different generated answer type")
        if kind == 4:
            expected = texts[1]
            wrong = b"!" if expected != b"!" else b"?"
            require(expected and expected not in wrong and len(expected)<128 and b"\0" not in expected,
                    "unqualified generated text control")
            select = answer.OK
            operand = expected if correct else wrong
        else:
            perm = baseline["shuffle"]["permutation"]
            right = perm.index(meta[4])+1
            require(right == baseline["synthetic_session_copy"]["displayed"],
                    "different generated correct option")
            select = 0
            operand = str(right if correct else (1 if right!=1 else 2)).encode()
        # No session write or reset occurs between the original generation and
        # the second public callback. Only the incoming answer payload changes.
        self.second = True
        self.phase = "answer"
        self.boundary = None
        self.pending,self.results = {},{}
        self.select,self.slot,self.position = select,self.work[(PERSON,87)],self.work[(PERSON,88)]
        self.entered,self.released,self.freed = False,False,False
        self.distance_calls,self.npc_reads,self.history_reads = 0,0,0
        self.slot_field,self.npc_field,self.history_field = None,None,None
        self.reads_work,self.work_writes,self.copies = [],[],[]
        self.branches,self.events = [],[]
        self.entry_score = None
        self.reward_mode,self.reward_inside = None,False
        self.last = answer.WINDOW
        self.write(answer.DATA,operand+b"\0")
        reused = bytes(self.cpu.mem_read(answer.SESSION,answer.SIZE)) == before
        require(reused,"generated session overwritten")
        try:
            self.invoke(answer.WINDOW,NPC,PERSON,answer.MAIN,select,answer.DATA)
            status = self.boundary
        except (ValueError,UnicodeError,UcError,native._Boundary):
            status = "unmeasured:"+self.last
        after = bytes(self.cpu.mem_read(answer.SESSION,answer.SIZE))
        score0 = struct.unpack_from("<i",before,8)[0]
        score1 = struct.unpack_from("<i",after,8)[0]
        require(sha256(bytes(self.cpu.mem_read(pool.TABLE,self.table_extent))).hexdigest()==self.table_digest,
                "second answer changed original table")
        return dict(second_correct=correct,session_reused=reused,input_exact=exact,
                    association_retained=assoc,question_index=index,answer_type=kind,position=pos,
                    status=status,events=self.events,score_before=score0,score_after=score1,
                    selector_score=self.entry_score,
                    session_unchanged_except_score=before[:8]==after[:8] and before[12:]==after[12:],
                    callback_copies=self.copies,answer_fields=[self.slot_field,self.history_field,self.npc_field],
                    distance_calls=self.distance_calls,cleared=self.released,free_requested=self.freed,
                    actual_network_send=False,question_text_exported=False)


def verify(rows,baselines,configs):
    if len(rows)!=140 or len(baselines)!=70:
        return False
    by_floor={c["floor"]:c for c in configs}
    return all(row["baseline_index"]==i//2 and row["floor"]==baselines[i//2]["floor"]
               and outcome(row,baselines[i//2],by_floor[row["floor"]],OUTCOMES[i%2])
               for i,row in enumerate(rows))


def private_check(root,receipt,shuffles,quiz_window):
    root=Path(root).resolve()
    accepted=archived()
    require(quiz_window==accepted,"different accepted window replay")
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
    probe=_Continuous(raw,symbols(raw),questions,filename)
    probe.in_pool=False
    require(probe.run_loader(source)==receipt["loader"],"different question loader")
    probe.choice_receipts={(r["source_row"],tuple(r["draws"])):r for r in shuffles}
    by_floor={c["floor"]:c for c in evidence["configurations"]}
    by_path={r["path"]:r for r in receipt["pools"]}
    choices={r["source_row"]:r for r in shuffles}
    rows=[]
    for i,baseline in enumerate(accepted["rows"]):
        floor,total,position,correct=(baseline[k] for k in ("floor","questions","position","correct"))
        c=by_floor[floor]
        path="genout/quz_{}_{}_{}".format(floor,*c["site"])
        arg=merge_file(root/"data/npc"/path)
        original=by_path[path]
        require(configs[path]["source_sha256"]==c["source_sha256"]==original["source_sha256"],
                "different original configuration")
        eligible=pool.expected_pool(probe.meta,original["masks"])
        require(len(eligible)==c["eligible"]==original["eligible"]
                and digest(eligible)==original["indices_sha256"],"different eligible order")
        index=next(j for j in eligible if probe.meta[j][0] in choices)
        prior=tuple(j for j in eligible if j!=index)[:position-1]
        choice=choices[probe.meta[index][0]]
        right=choice["permutation"].index(probe.meta[index][4])+1
        operand=right if correct else (1 if right!=1 else 2)
        args=(arg,eligible,index,prior,choice["returned"],operand,total,position,correct,"fresh")
        for second_correct in OUTCOMES:
            row=probe.measure_second(args,baseline,second_correct)
            require(row==probe.measure_second(args,baseline,second_correct),"nondeterministic joined answer")
            rows.append(dict(baseline_index=i,floor=floor,**row))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,configurations=19,rows=rows,
                verified=verify(rows,accepted["rows"],evidence["configurations"]),
                actual_random_draw=False,actual_session_committed=False,actual_network_send=False,
                actual_reward=False,actual_warp=False,actual_free=False,
                question_text_exported=False,save_modified=False)
