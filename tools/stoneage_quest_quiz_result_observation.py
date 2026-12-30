"""PC preservation study: observe the ten-question result boundary only.

Reuse the measured final-answer inputs. The original callback supplies the
selector arguments. Player data, connection, text services, session storage
and release are synthetic. Stop *before* a move or other unreviewed effect.
"""
import re
import struct
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_confirmation as confirmation
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import (END, NPC, PERSON, STACK, EXE_EXPECTED_SHA,
                                                  Probe, digest, symbols)
from tools.stoneage_quiz_usage_probe import field, merge_file, KEYS as CONFIG_FIELDS

FLOORS = (809, 829, 849)
SLOT = 7
WARP = "__CHAR_warpToSpecificPoint"
KEYS = {k.lower(): k for k in CONFIG_FIELDS}
INIT = "_NPC_QuizInit"
INIT_HASH = "23de89be5dcd7028ca270b48fea93cc8f449f2dede4f93cac077cc2d5d1f57b4"
LOWER = pool.TABLE + pool.CAPACITY


class _Result(answer._Answers):
    extra_entries = frozenset((answer.WINDOW, answer.SELECT, INIT))

    def __init__(self, raw, functions, questions, filename):
        selector, = [f for f in functions if f["symbol"] == answer.SELECT]
        init, = [f for f in functions if f["symbol"] == INIT]
        require(digest(init["instructions"]) == INIT_HASH, "different quiz initializer")
        ins = selector["instructions"]
        self.direct = {}
        for i, (_, op) in enumerate(ins[:-1]):
            match = re.search(r"<([^>]+)>$", op)
            if match and op.startswith("call"):
                self.direct.setdefault(match[1], set()).add(ins[i+1][0])
        self.tails = {m[1] for _, op in ins if op.startswith("jmp") and
                      (m := re.search(r"<([^>]+)>$", op))}
        super().__init__(raw, functions, questions, filename)

    def initialize(self, script):
        from unicorn import UcError
        self.phase = "pool"
        self.script = script
        self.pending, self.results = {}, {}
        self.fields, self.initial, self.initial_reads = [], {}, []
        self.boundary = None
        self.last = INIT
        returned = None
        try:
            self.invoke(INIT, NPC)
            status = self.boundary
            returned = self.cpu.reg_read(self.ax)
        except (ValueError, UnicodeError, UcError, native._Boundary):
            status = "unmeasured:" + self.last
        require(sha256(bytes(self.cpu.mem_read(pool.TABLE, self.table_extent))).hexdigest() == self.table_digest,
                "initializer changed table")
        return dict(status=status, returned=returned, fields=self.fields, reads=self.initial_reads,
                    writes=[[k, n] for k, n in self.initial.items()])

    def init_service(self, cpu, name):
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "unexpected initialization caller")
        if name == "__CHAR_setWorkInt":
            require(c == NPC and 0 <= d < 1024 and d not in self.initial
                    and (e == 0xffffffff or e <= 150), "unexpected initial NPC work write")
            self.initial[d] = -1 if e == 0xffffffff else e
            result = 1
        elif name == "__CHAR_getWorkInt":
            require(c == NPC and 0 <= d < 1024, "unexpected initial NPC work read")
            self.initial_reads.append(d)
            require(d in self.initial, "uninitialized NPC work read")
            result = self.initial[d]
        else:
            key = KEYS.get(self.string(b).lower())
            require(key is not None and self.string(a) == self.script and 0 < d <= 32768,
                    "unexpected initializer field")
            value = field(self.script, key)
            self.fields.append([key.decode("ascii"), value is not None])
            result = 0
            if value is not None:
                require(len(value) < d and LOWER < c <= STACK-len(value)-1, "initializer buffer")
                self.write(c, value+b"\0")
                result = c
        self.hooks[name] += 1
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def visit(self, cpu, pc, size, user):
        if self.phase == "pool":
            name = self.names.get(pc)
            if name in ("__CHAR_getWorkInt", "__CHAR_setWorkInt", "_NPC_Util_GetStrFromStrWithDelim"):
                self.last = name
                return self.init_service(cpu, name)
        if self.phase != "answer":
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        if name != answer.SELECT and not self.branches:
            return super().visit(cpu, pc, size, user)
        if name:
            self.last = name if re.fullmatch(r"[A-Za-z0-9_@$?.]+", name) else "unknown"
        sp = cpu.reg_read(self.sp)
        if name == answer.SELECT:
            ret, branch = struct.unpack("<2I", cpu.mem_read(sp, 8))
            direct = self.direct.get(name, ()) if self.branches else self.continuations
            tail = name in self.tails if self.branches else self.tail
            if self.branches == [2] and branch == 4:
                require((ret in direct or (tail and ret == END and sp == STACK))
                        and (cpu.reg_read(self.ax), cpu.reg_read(self.dx)) == (NPC, PERSON),
                        "different branch 4 selector caller")
                self.events.append(["before_branch", 4])
                self.boundary = "before_branch4"
                cpu.emu_stop()
                return
            if branch not in (2, 3) and 0 <= branch < 16:
                self.events.append(["unmeasured_branch", branch])
            require((ret in direct or (tail and ret == END and sp == STACK))
                    and (cpu.reg_read(self.ax), cpu.reg_read(self.dx)) == (NPC, PERSON)
                    and self.entered and self.distance_calls == 1 and not self.released
                    and len(self.branches) < 2 and branch == (3 if self.branches else 2),
                    "unqualified result selector")
            if not self.branches:
                require((self.slot_field, self.history_field, self.npc_field) == (87, 88, 83+SLOT)
                        and self.copies == ["from_session", "to_session"]
                        and not self.work_writes and not self.freed,
                        "different fields or session write before result selector")
                self.entry_score, = struct.unpack("<i", cpu.mem_read(answer.SESSION+8, 4))
            self.branches.append(branch)
            self.events.append(["branch", branch])
        if pc in self.allowed:
            return Probe.visit(self, cpu, pc, size, user)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
        if name in native.STUBS:
            if name == "___chkstk":
                length = cpu.reg_read(self.ax)
                require(length == 36760 and sp-length > LOWER, "different selector scratch frame")
            return native._Parser.visit(self, cpu, pc, size, user)
        require(ret in self.direct.get(name, ()) or (ret == END and sp == STACK and name in self.tails),
                "unreviewed result helper caller")
        result = 0
        if name == "_getfdFromCharaIndex":
            require(a == PERSON, "unexpected result connection")
            result = 1
        elif name == "_NPC_Util_GetArgStr":
            require(a == NPC and len(self.script) < c and LOWER < b <= STACK-len(self.script)-1,
                    "different result parameter buffer")
            self.write(b, self.script + b"\0")
            result = b
        elif name == "_NPC_Util_GetStrFromStrWithDelim":
            key = KEYS.get(self.string(b).lower())
            require(self.string(a) == self.script and key is not None and 0 < d <= 32768,
                    "unreviewed result field")
            value = field(self.script, key)
            self.events.append(["field", key.decode("ascii"), value is not None])
            if value is not None:
                require(len(value) < d and LOWER < c <= STACK-len(value)-1, "result field extent")
                self.write(c, value + b"\0")
                result = c
        elif name == "__CHAR_getWorkInt":
            if (c, d) not in self.work and c in (PERSON, NPC) and 0 <= d < 1024:
                self.events.append(["unmeasured_field", "person" if c == PERSON else "npc", d])
            require((c, d) in self.work and not (c == NPC and d == 83+SLOT and self.freed),
                    "unqualified result work read")
            result = self.work[c, d]
            if (c, d) == (PERSON, 63):
                self.events.append(["work63", result])
            if (c, d) == (NPC, 91):
                self.events.append(["work91", result])
        elif name == "_memcpy":
            require(b == answer.SESSION and c == answer.SIZE and LOWER < a <= STACK-c
                    and not self.freed, "unexpected result session copy")
            self.write(a, bytes(cpu.mem_read(b, c)))
            result = a
        elif name == "_strncpy":
            require(0 < c <= 32768 and LOWER < a <= STACK-c, "different result text buffer")
            self.write(a, self.string(b)[:c].ljust(c, b"\0"))
            result = a
        elif name == "_sprintf":
            # No original message leaves the probe. Keep formatting inert.
            require(LOWER < a <= STACK-9 and 0 < len(self.string(b)) < 4096, "result message extent")
            self.write(a, b"isolated\0")
            result = 8
            self.events.append(["format_stub"])
        elif name == "_CHAR_talkToCli":
            require(a == PERSON, "different result message recipient")
            self.events.append(["talk_stub"])
        elif name == confirmation.SEND:
            require(a == 1 and 0 < len(self.string(f)) < 4096, "unexpected result window")
            self.events.append(["window_stub", d])
        elif name == "__CHAR_setWorkInt":
            require((c, d, e) == (NPC, 83+SLOT, 0xffffffff) and not self.released,
                    "unreviewed result association change")
            self.events.append(["clear_stub", d])
            self.work[c, d] = -1
            self.released = True
            result = 1
        elif name == "_free":
            require(a == answer.SESSION and not self.freed, "unqualified result release")
            self.events.append(["free_stub"])
            self.freed = True
        elif name == WARP:
            require(c == PERSON and all(0 <= n <= 65535 for n in (d, e, f)), "invalid coordinate request")
            self.events.append(["before_warp", d, e, f])
            self.boundary = "before_warp"
            cpu.emu_stop()
            return
        else:
            raise native._Boundary(self.last)
        self.hooks[name] += 1
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def observe(self, script, index, prior, choice, value, work63, count):
        self.script = script
        self.branches, self.events = [], []
        self.entry_score = None
        self.work = {(PERSON, 63): work63, (PERSON, 87): SLOT, (PERSON, 88): 10, (PERSON, 89): 0,
                     (NPC, 70): 0, (NPC, 83+SLOT): answer.SESSION, (NPC, 91): count}
        row = self.sample(index, 10, choice, 0, str(value).encode(), SLOT, score=9, prior=prior)
        return dict(status=row["status"], events=self.events, score=row["score_after"],
                    score_before=row["score_before"], selector_score=self.entry_score,
                    answer_fields=[row["slot_field"], row["history_field"], row["npc_field"]],
                    session_unchanged_except_score=row["only_score_changed"],
                    callback_copies=row["copies"], distance_calls=row["distance_calls"],
                    cleared=row["released"], free_requested=row["freed_stub"])


def qualify(rows):
    require([(r["floor"], r["expected_score"]) for r in rows] ==
            [(floor, score) for floor in FLOORS for score in (9, 10)], "missing result controls")
    exact = []
    for row in rows:
        point = [row["floor"], 18, 15] if row["expected_score"] == 10 else [row["floor"]-8, 27, 21]
        events = row["events"]
        tags = [x[0] for x in events]
        branches = [x[1] for x in events if x[0] == "branch"]
        fields = [e[1:] for e in events if e[0] == "field"]
        effects = [e for e in events if e[0] in ("clear_stub", "free_stub", "before_warp")]
        sequence = (tags[:1] == ["branch"] and tags[-1:] == ["before_warp"]
                    and set(tags) <= {"branch", "work63", "work91", "field", "format_stub", "talk_stub",
                                      "window_stub", "clear_stub", "free_stub", "before_warp"}
                    and branches in ([2], [2, 3]) and [e for e in events if e[0] == "work63"] == [["work63", 0]]
                    and ["work91", 10] in events and fields.count(["Warp", True]) == 1
                    and effects == [["clear_stub", 83+SLOT], ["free_stub"], ["before_warp", *point]]
                    and events.index(["field", "Warp", True]) < events.index(["clear_stub", 83+SLOT]))
        exact.append(row["status"] == "before_warp" and row["score_before"] == 9
                     and row["answer_fields"] == [87, 88, 83+SLOT]
                     and row["selector_score"] == row["score"] == row["expected_score"]
                     and row["distance_calls"] == 1 and row["session_unchanged_except_score"]
                     and row["callback_copies"] == ["from_session", "to_session"]
                     and row["cleared"] and row["free_requested"] and sequence)
    return dict(cases=len(rows), exact_requests=sum(exact), all_requests_observed=all(exact),
                synthetic_session=True, synthetic_message_and_release=True,
                actual_warp=False, actual_free=False, actual_reward=False, save_modified=False)


def initialized(row, count):
    return (row["status"] == "return" and row["returned"] == 1
            and ["Quiznum", True] in row["fields"]
            and sorted(row["writes"]) == [[k, -1] for k in range(83, 91)] + [[91, count]])


def contrast_verified(rows):
    return ([(x["floor"], x["expected_score"]) for x in rows] ==
            [(floor, score) for floor in FLOORS for score in (9, 10)]
            and all(x["work63"] == 1 and x["status"] == "before_branch4" and not x["cleared"]
                    and not x["free_requested"] and x["selector_score"] == x["score"] == x["expected_score"]
                    and x["events"] == [["branch", 2], ["work63", 1], ["before_branch", 4]] for x in rows))


def private_check(root, receipt, shuffles, answers):
    require(answers["last_answers"]["controls"] == 44 and answers["coverage"]["loaded_rows"] == 149
            and answers["carrier_sha256"] == receipt["carrier_sha256"] == EXE_EXPECTED_SHA,
            "unqualified final-answer controls")
    root = Path(root).resolve()
    configs, _ = entry.sources(root)
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    questions = checked(root, "data/question.txt", pool.QUESTION)
    source, short = pool.projection(questions)
    require(short == [8] and len(source) == 149, "unexpected quiz population")
    setup = checked(root, "setup.cf", entry.EXPECTED["setup.cf"])
    filename, = [line.partition(b"=")[2].strip() for raw_line in setup.splitlines()
                 if (line := raw_line.split(b"#", 1)[0].strip()).partition(b"=")[0].strip().lower() == b"quizfile"]
    require(filename in (b"data/question.txt", b"./data/question.txt"), "unexpected quiz setting")
    probe = _Result(raw, symbols(raw), questions, filename)
    require(probe.run_loader(source) == receipt["loader"], "unexpected result loader")
    inits = {}
    for path, config in sorted(configs.items()):
        script = merge_file(root/"data/npc"/path)
        observed = probe.initialize(script)
        inits[path] = dict(questions=config["questions"], **observed)
    all_initialized = len(inits) == 22 and all(initialized(r, r["questions"]) for r in inits.values())
    by_source = {r["source_row"]: r for r in shuffles}
    rows, contrasts = [], []
    for floor in FLOORS:
        path = f"genout/quz_{floor}_18_19"
        arg = merge_file(root/"data/npc"/path)
        p, = [x for x in receipt["pools"] if x["path"] == path]
        require(configs[path]["source_sha256"] == p["source_sha256"] and p["required_questions"] == 10
                and field(arg, b"GetItem") is None and field(arg, b"Warp") ==
                f"10,{floor}.18.15,0,{floor-8}.27.21".encode(), "different ten-question source")
        indices = pool.expected_pool(probe.meta, p["masks"])
        require(len(indices) == 59 and digest(indices) == p["indices_sha256"], "changed ten-question pool")
        index = next(i for i in indices if probe.meta[i][0] in by_source)
        prior = tuple(i for i in indices if i != index)[:9]
        choice = by_source[probe.meta[index][0]]
        correct = choice["permutation"].index(probe.meta[index][4])+1
        for value, score in ((1 if correct != 1 else 2, 9), (correct, 10)):
            for work63, target in ((0, rows), (1, contrasts)):
                # If initialization stops, keep the source count as a labelled
                # diagnostic input. It cannot pass the initializer gate.
                count = dict(inits[path]["writes"]).get(91, p["required_questions"])
                require(count == 10, "unexpected ten-question control")
                args = (arg, index, prior, choice["returned"], value, work63, count)
                row = probe.observe(*args)
                require(row == probe.observe(*args), "different repeated result observation")
                target.append(dict(floor=floor, expected_score=score, work63=work63,
                                   source_sha256=p["source_sha256"], **row))
    return dict(carrier_sha256=EXE_EXPECTED_SHA, rows=rows, work63_one_controls=contrasts, summary=qualify(rows),
                initializer_sha256=INIT_HASH, initializations=inits, all_initialized=all_initialized,
                work63_one_verified=contrast_verified(contrasts),
                original_files_modified=False, production_handler_enabled=False, text_exported=False)
