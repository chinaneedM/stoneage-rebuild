"""Source-qualified quiz question preparation through the original window call.

The previous draw receipt is re-run exactly. Continue its fresh controls
in private scratch through the original selector and choice shuffle. No
real actor field, session, random service, or network send is executed.
Only numeric parameters and comparison booleans are retained.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_quiz_draw_history as draw
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_question_pool as p
from tools import stoneage_quest_quiz_choice_permutation as shuffle
from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_quiz_confirmation as confirmation
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import PERSON, STACK, END, EXE_EXPECTED_SHA, Probe, digest, symbols
from tools.stoneage_quiz_usage_probe import merge_file

ARCHIVE = "STONEAGE-QUEST-QUIZ-DRAW-HISTORY-20261230.json"
ARCHIVE_BLOB = "80a1907283f9047a9d9447c631f69cb943139493"
WINDOW_TYPES = {1: (2, 2), 2: (2, 2), 4: (1, 1)}
SHUFFLE_DRAWS = {1: (1,), 2: (1, 1)}


def archived():
    r = n._load(ARCHIVE, ARCHIVE_BLOB)
    o = r["observation"]
    prior = draw.archived()["next_pool"]["rows"]
    require(r["workflow_conclusion"] == "success" and o["verified"]
            and o["original_draw_selection_verified"]
            and o["carrier_sha256"] == EXE_EXPECTED_SHA
            and draw.verify(o["rows"], prior, [x["control"] for x in o["rows"]])
            and not any(o[k] for k in ("actual_history_committed", "actual_random_draw",
                                       "actual_question_generated", "actual_network", "save_modified")),
            "unqualified draw receipt")
    return o


def snapshot(before, position, index, displayed):
    require(len(before) == answer.SIZE and 0 <= position < answer.HISTORY
            and 0 <= index < 149 and struct.unpack_from("<i", before, 4)[0] == position
            and (1 <= displayed <= 3 or (displayed == 0 and struct.unpack_from("<i", before, 12)[0] == 0)),
            "unqualified snapshot")
    expected = bytearray(before)
    struct.pack_into("<i", expected, 4, position+1)
    struct.pack_into("<i", expected, 12, displayed)
    struct.pack_into("<i", expected, 16+position*4, index)
    return bytes(expected)


class _Window(draw._Draw):
    extra_entries = result._Result.extra_entries | {shuffle.SHUFFLE}

    def __init__(self, raw, functions, stream, filename):
        helper, = [f for f in functions if f["symbol"] == shuffle.SHUFFLE]
        require(digest(helper["instructions"]) == shuffle.HASH, "different original shuffle")
        ins = helper["instructions"]
        self.shuffle_callers = {name: {ins[i+1][0] for i, (_, op) in enumerate(ins[:-1])
                                      if op.startswith("call") and op.endswith("<"+name+">")}
                                for name in ("_rand", "_strcpy")}
        require(len(self.shuffle_callers["_rand"]) == 10
                and len(self.shuffle_callers["_strcpy"]) == 18, "different shuffle call scope")
        self.source, short = p.projection(stream)
        require(len(self.source) == 149 and short == [8], "different question source")
        super().__init__(raw, functions, stream, filename)

    def _return_stub(self, cpu, sp, ret, value):
        cpu.reg_write(self.ax, value & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def reached_history(self, cpu, sp, ret, field, value):
        require(self.history_write == dict(field=88, value=self.position+1,
                    local_count=self.position+1, local_index=self.control["expected_index"],
                    local_snapshot_exact=True, original_session_unchanged=True)
                and self.draw_values == self.control["draws"]
                and self.work[(PERSON, 88)] == self.position, "different precommit draw")
        self.events.append(["before_history_write", field, value])
        self.events.append(["history_count_stub", field, value])
        self.work[(PERSON, field)] = value
        self.history_stub = True
        self.target = self.control["expected_index"]
        self.kind = self.meta[self.target][3]
        require(self.kind in WINDOW_TYPES, "unqualified selected answer type")
        self._return_stub(cpu, sp, ret, 1)

    def _shuffle_step(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc == self.shuffle_return:
            value = cpu.reg_read(self.ax)
            mode = self.shuffle_expected["mode"]
            observed = [self.shuffle_copied.get(dst) for dst in self.shuffle_outputs[:mode]]
            require(value == self.shuffle_expected["returned"]
                    and observed == self.shuffle_expected["permutation"]
                    and self.shuffle_used == len(self.shuffle_expected["draws"])
                    and all(self.string(dst) == self.source[self.target][1][ordinal]
                            for dst, ordinal in zip(self.shuffle_outputs[:mode], observed))
                    and (mode == 3 or bytes(cpu.mem_read(self.shuffle_outputs[2], 128)) == self.third_before),
                    "different in-caller choice permutation")
            self.shuffle_record = dict(slot=result.SLOT, mode=mode, draws=self.shuffle_expected["draws"],
                returned=value, permutation=observed, private_output_bytes_match=True)
            self.events.append(["shuffle_return", value])
            self.in_shuffle = False
            return self.visit(cpu, pc, size, user)
        if pc in self.allowed:
            return Probe.visit(self, cpu, pc, size, user)
        self.last = name or "unknown"
        sp = cpu.reg_read(self.sp)
        ret, a, b = struct.unpack("<3I", cpu.mem_read(sp, 12))
        require(ret in self.shuffle_callers.get(name, ()), "unqualified nested shuffle service")
        if name == "_rand":
            require(self.shuffle_used < len(self.shuffle_expected["draws"]), "extra shuffle draw")
            value = self.shuffle_expected["draws"][self.shuffle_used]
            self.shuffle_used += 1
        else:
            mode = self.shuffle_expected["mode"]
            base = p.TABLE+self.target*p.STRIDE
            sources = {base+off:i+1 for i, off in enumerate(shuffle.OFFSETS[:mode])}
            require(a in self.shuffle_outputs[:mode] and a not in self.shuffle_copied
                    and b in sources, "different in-caller shuffle operands")
            ordinal = sources[b]
            data = self.string(b)
            require(len(data) < 128 and data == self.source[self.target][1][ordinal],
                    "different original choice bytes")
            self.write(a, data+b"\0")
            self.shuffle_copied[a] = ordinal
            value = a
        self._return_stub(cpu, sp, ret, value)

    def _question_bytes(self):
        require(self.question_buffer is not None, "missing question copy")
        data = self.string(self.question_buffer)
        original = self.source[self.target][1][0]
        require(data.startswith(original) and data[len(original):] in (b"", b"\n", b"\n\n", b"\n\n\n"),
                "different private question text")
        return data

    def _format(self, cpu, sp, ret, a, b):
        require(self.formatted is None and result.LOWER < a <= STACK-4096,
                "unexpected question format destination")
        fmt = self.string(b)
        tokens = re.findall(rb"%(?:%|d|s)", fmt)
        require(0 < len(fmt) < 4096 and b"%" not in re.sub(rb"%(?:%|d|s)", b"", fmt),
                "unsupported private format")
        specs = [v for v in tokens if v != b"%%"]
        want = [b"%d", b"%s"] if self.kind == 4 else [b"%d", b"%d", b"%s"]+[b"%s"]*{1:2,2:3}[self.kind]
        require(specs == want, "different original format operands")
        raw = struct.unpack("<"+"I"*len(specs), cpu.mem_read(sp+12, 4*len(specs)))
        if self.kind == 4:
            require(self.shuffle_record is None and raw[0] == self.position+1
                    and raw[1] == self.question_buffer, "unqualified text question operands")
            args = (raw[0], self._question_bytes())
        else:
            mode = {1:2,2:3}[self.kind]
            require(self.shuffle_record is not None and 0 <= raw[0] <= 32
                    and raw[1] == self.position+1 and raw[2] == self.question_buffer
                    and tuple(raw[3:]) == self.shuffle_outputs[:mode], "different choice format roles")
            args = (raw[0], raw[1], self._question_bytes(),
                    *(self.string(dst) for dst in self.shuffle_outputs[:mode]))
        message = fmt % args
        require(0 < len(message) < 4096 and b"\0" not in message, "private formatted extent")
        self.write(a, message+b"\0")
        self.formatted = (a, message)
        self.events.append(["format_stub", self.kind, self.position+1])
        self._return_stub(cpu, sp, ret, len(message))

    def visit(self, cpu, pc, size, user):
        if getattr(self, "in_shuffle", False):
            return self._shuffle_step(cpu, pc, size, user)
        if self.phase != "answer" or not getattr(self, "history_stub", False):
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        if pc in self.allowed and name != shuffle.SHUFFLE:
            return Probe.visit(self, cpu, pc, size, user)
        self.last = name or "unknown"
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        require(ret in self.direct.get(name, ()) or
                (ret == END and sp == STACK and name in self.tails),
                "unreviewed question-window service")
        if name == "_rand":
            require(self.kind == 2 and ret != self.draw_return_pc and not self.extra_draws
                    and self.shuffle_record is None, "unexpected selector random request")
            self.extra_draws.append(2)
            self.events.append(["selector_random_stub", 2])
            return self._return_stub(cpu, sp, ret, 2)
        if name == shuffle.SHUFFLE:
            require(self.kind in SHUFFLE_DRAWS and self.shuffle_record is None
                    and (a, b, c) == (result.SLOT, self.target, {1:2,2:3}[self.kind])
                    and len({d,e,f}) == 3 and all(result.LOWER < ptr <= STACK-128 for ptr in (d,e,f))
                    and all(abs(x-y) >= 128 for x,y in ((d,e),(d,f),(e,f))),
                    "different nested shuffle entry")
            key = (self.meta[self.target][0], SHUFFLE_DRAWS[self.kind])
            expected = self.choice_receipts[key]
            require(expected["status"] == "return" and expected["mode"] == c
                    and expected["private_output_bytes_match"], "unqualified shuffle receipt")
            self.shuffle_expected, self.shuffle_outputs = expected, (d,e,f)
            self.third_before = bytes(cpu.mem_read(f, 128))
            self.shuffle_copied, self.shuffle_used = {}, 0
            self.shuffle_return, self.in_shuffle = ret, True
            self.events.append(["shuffle_enter", a, b, c])
            return Probe.visit(self, cpu, pc, size, user)
        if name == "_strncpy":
            base = p.TABLE+self.target*p.STRIDE
            require(self.question_buffer is None and b == base+20 and c == 512
                    and result.LOWER < a <= STACK-c, "different question copy roles")
            data = self.string(b)
            require(data == self.source[self.target][1][0] and len(data) < c, "different loaded question")
            self.write(a, data.ljust(c,b"\0"))
            self.question_buffer = a
            self.events.append(["question_copy", self.target])
            return self._return_stub(cpu, sp, ret, a)
        if name == "_strcpy":
            require(self.kind == 1 and self.shuffle_record is None and self.string(b) == b"-1"
                    and result.LOWER < a <= STACK-128, "unqualified two-choice padding")
            self.write(a,b"-1\0")
            self.events.append(["padding_stub"])
            return self._return_stub(cpu, sp, ret, a)
        if name == "_sprintf":
            return self._format(cpu, sp, ret, a, b)
        if name == "_memcpy":
            require((a,b,c) == (answer.SESSION,self.local_session,answer.SIZE)
                    and self.formatted is not None and self.commit_record is None,
                    "different question session copy")
            displayed = (self.shuffle_record["returned"] if self.shuffle_record is not None
                         else struct.unpack_from("<i",self.selector_snapshot,12)[0])
            state = bytes(cpu.mem_read(b,c))
            expected = snapshot(self.selector_snapshot,self.position,self.target,displayed)
            require(state == expected, "different question session snapshot")
            self.write(a,state)
            self.commit_record = dict(exact=True, count=self.position+1,index=self.target,
                                      displayed=displayed, score=self.entry_score)
            self.events.append(["session_copy_stub", self.position+1, self.target, displayed])
            return self._return_stub(cpu, sp, ret, a)
        if name == confirmation.SEND:
            require(self.formatted is not None and self.commit_record is not None
                    and a == 1 and (b,c) == WINDOW_TYPES[self.kind] and d == answer.MAIN and e == 0
                    and f == self.formatted[0] and self.string(f) == self.formatted[1]
                    and self.work[(PERSON,88)] == self.position+1
                    and bytes(cpu.mem_read(answer.SESSION,answer.SIZE)) ==
                        snapshot(self.selector_snapshot,self.position,self.target,self.commit_record["displayed"]),
                    "different question window parameters or session")
            self.window_record = [a,b,c,d,e]
            self.frontier = [name, *self.window_record]
            self.events.append(["before_window_send", *self.window_record])
            self.boundary = "before_window_send"
            cpu.emu_stop()
            return
        if name in ("_strlen", "__CHAR_getWorkInt", "_getfdFromCharaIndex"):
            return result._Result.visit(self, cpu, pc, size, user)
        self.events.append(["before_unreviewed", self.last])
        self.frontier = [self.last]
        self.boundary = "before_unreviewed"
        cpu.emu_stop()

    def measure(self, script, eligible, index, prior, displayed, operand, total, position, correct, mode):
        self.history_stub, self.in_shuffle = False, False
        self.question_buffer, self.formatted, self.commit_record, self.window_record = None, None, None, None
        self.shuffle_record, self.extra_draws = None, []
        self.kind, self.target = None, None
        row = super().measure(script, eligible, index, prior, displayed, operand, total, position, correct, mode)
        return dict(row, answer_type=self.kind, shuffle=self.shuffle_record,
                    extra_selector_draws=self.extra_draws, question_copy_verified=self.question_buffer is not None,
                    format_verified=self.formatted is not None, synthetic_history_write=self.history_stub,
                    synthetic_session_copy=self.commit_record, window=self.window_record,
                    actual_network_send=False, question_text_exported=False)


def matches(row, baseline):
    extra = ("answer_type", "shuffle", "extra_selector_draws", "question_copy_verified",
             "format_verified", "synthetic_history_write", "synthetic_session_copy", "window",
             "actual_network_send", "question_text_exported")
    ignored = ("status", "events", "frontier", "only_score_changed", *extra)
    if {k:v for k,v in row.items() if k not in ignored} != {k:v for k,v in baseline.items() if k not in ignored}:
        return False
    kind = row["answer_type"]
    if kind not in WINDOW_TYPES:
        return False
    expected_window = [1,*WINDOW_TYPES[kind],answer.MAIN,0]
    pos = baseline["position"]+1
    index = baseline["control"]["expected_index"]
    session = row["synthetic_session_copy"]
    if not (row["status"] == "before_window_send" and row["window"] == expected_window
            and row["frontier"] == [confirmation.SEND,*expected_window]
            and row["only_score_changed"] is False and row["synthetic_history_write"] is True
            and row["question_copy_verified"] is True and row["format_verified"] is True
            and row["actual_network_send"] is False and row["question_text_exported"] is False
            and isinstance(session,dict) and session == dict(exact=True,count=pos,index=index,
                        displayed=session.get("displayed"),score=baseline["score_after"])
            and type(session["displayed"]) is int and 1 <= session["displayed"] <= 3):
        return False
    perm = row["shuffle"]
    if kind == 4:
        if perm is not None or row["extra_selector_draws"] != []:
            return False
    else:
        mode = {1:2,2:3}[kind]
        if not (isinstance(perm,dict) and perm["slot"] == result.SLOT and perm["mode"] == mode
                and perm["draws"] == list(SHUFFLE_DRAWS[kind]) and perm["returned"] == session["displayed"]
                and sorted(perm["permutation"]) == list(range(1,mode+1)) and perm["private_output_bytes_match"]
                and row["extra_selector_draws"] == ([2] if kind == 2 else [])):
            return False
    events = row["events"]
    prefix = baseline["events"]+[["history_count_stub",88,pos]]
    return (events[:len(prefix)] == prefix and events[-1:] == [["before_window_send",*expected_window]]
            and ["question_copy",index] in events and ["format_stub",kind,pos] in events
            and ["session_copy_stub",pos,index,session["displayed"]] in events
            and not any(e[0] in ("before_reward","before_warp","clear_stub","free_stub",
                                  "before_branch","unmeasured_field","before_unreviewed")
                        for e in events[len(prefix):]))


def verify(rows, baselines):
    return len(rows) == len(baselines) == 70 and all(matches(r,b) for r,b in zip(rows,baselines,strict=True))


def private_check(root, receipt, shuffles, draw_history):
    root = Path(root).resolve()
    old = archived()
    require(draw_history == old, "different accepted draw replay")
    evidence = n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    require(digest(receipt["pools"]) == evidence["unchanged_arrays_sha256"]["question_pool"]
            and digest(shuffles) == evidence["unchanged_arrays_sha256"]["choice_permutation"],
            "different original pool or permutation")
    configs,_ = entry.sources(root)
    questions = checked(root,"data/question.txt",p.QUESTION)
    source,short = p.projection(questions)
    require(len(source)==149 and short==[8],"different question population")
    setup = checked(root,"setup.cf",entry.EXPECTED["setup.cf"])
    filename, = [line.partition(b"=")[2].strip() for raw_line in setup.splitlines()
                 if (line:=raw_line.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(filename in (b"data/question.txt",b"./data/question.txt"),"different question file")
    raw = checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    probe = _Window(raw,symbols(raw),questions,filename)
    probe.in_pool = False
    require(probe.run_loader(source)==receipt["loader"],"different question loader")
    probe.choice_receipts = {(r["source_row"],tuple(r["draws"])):r for r in shuffles}
    by_floor = {c["floor"]:c for c in evidence["configurations"]}
    by_path = {r["path"]:r for r in receipt["pools"]}
    choices = {r["source_row"]:r for r in shuffles}
    baselines = [r for r in old["rows"] if r["control"]["mode"]=="fresh"]
    rows = []
    for floor,total,position,correct in n.cases(evidence["configurations"]):
        c=by_floor[floor]
        path="genout/quz_{}_{}_{}".format(floor,*c["site"])
        arg=merge_file(root/"data/npc"/path)
        original=by_path[path]
        require(configs[path]["source_sha256"]==c["source_sha256"]==original["source_sha256"],
                "different original configuration")
        eligible=p.expected_pool(probe.meta,original["masks"])
        require(len(eligible)==c["eligible"]==original["eligible"]
                and digest(eligible)==original["indices_sha256"],"different eligible order")
        index=next(i for i in eligible if probe.meta[i][0] in choices)
        prior=tuple(i for i in eligible if i!=index)[:position-1]
        choice=choices[probe.meta[index][0]]
        right=choice["permutation"].index(probe.meta[index][4])+1
        operand=right if correct else (1 if right!=1 else 2)
        args=arg,eligible,index,prior,choice["returned"],operand,total,position,correct,"fresh"
        row=probe.measure(*args)
        require(row==probe.measure(*args),"nondeterministic original window preparation")
        rows.append(dict(floor=floor,questions=total,position=position,correct=correct,
                         source_sha256=c["source_sha256"],eligible=len(eligible),**row))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,configurations=19,rows=rows,
                verified=verify(rows,baselines),actual_random_draw=False,actual_network_send=False,
                actual_question_generated=False,actual_session_committed=False,
                question_text_exported=False,save_modified=False)
