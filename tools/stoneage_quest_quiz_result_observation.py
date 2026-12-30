"""PC preservation study: observe the first effect or return at all 22 quiz sites.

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
from tools.stoneage_quest_exchange_sites import _load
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
        helper, = [f for f in functions if f["symbol"] == "_NPC_QuizAddItem"]
        code = helper["instructions"]
        self.reward_pcs = {pc for pc, _ in code}
        self.reward_calls = {}
        for i, (_, op) in enumerate(code[:-1]):
            match = re.search(r"<([^>]+)>$", op)
            if op.startswith("call") and match:
                self.reward_calls.setdefault(match[1], set()).add(code[i+1][0])
        self.reward_hash = digest(code)
        self.reward_mode, self.reward_inside = None, False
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

    def reward_step(self, cpu, pc):
        # The native reward function alone may run. All external effects stop
        # before their first instruction. Only two bounded pure C stubs are
        # allowed; no item allocator, inventory, network or save service.
        name = self.names.get(pc)
        if pc == self.reward_ret:
            self.events.append(["reward_native_return"])
            self.boundary = "reward_native_return"
            cpu.emu_stop()
            return
        if pc in self.reward_pcs:
            return
        sp = cpu.reg_read(self.sp)
        ret, arg = struct.unpack("<2I", cpu.mem_read(sp, 8))
        self.last = name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+", name) else "unknown"
        require(ret in self.reward_calls.get(name, ()), "unqualified reward external call")
        if name == "_atoi":
            require(self.string(arg) == self.reward_literal, "unexpected reward numeric input")
            value = int(self.reward_literal)
            self.events.append(["reward_atoi_stub", value])
        elif name == "___chkstk":
            length = cpu.reg_read(self.ax)
            require(0 < length < 65536 and sp-length > LOWER, "reward frame extent")
            sp -= length
            self.events.append(["reward_stack_stub", length])
            value = 0
        else:
            self.events.append(["reward_external_boundary", self.last])
            self.boundary = "before_reward_external"
            cpu.emu_stop()
            return
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def visit(self, cpu, pc, size, user):
        if self.phase == "answer" and self.reward_inside:
            return self.reward_step(cpu, pc)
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
        elif name == "_NPC_QuizAddItem":
            # Default mode preserves the archived entry boundary. Separate
            # modes may run the helper to its first external call, or inject
            # a labelled synthetic return without executing any item service.
            raw = field(self.script, b"GetItem")
            require(raw in (b"1,2754", b"100,2759"), "unknown reward source")
            literal = raw.partition(b",")[2]
            roles = (a, b, c, cpu.reg_read(self.ax), cpu.reg_read(self.dx))
            actor = [i for i, p in enumerate(roles) if p == PERSON]
            item = [i for i, p in enumerate(roles) if LOWER < p <= STACK-len(literal)-1 and
                    bytes(cpu.mem_read(p, len(literal)+1)) == literal+b"\0"]
            self.events.append(["reward_candidates", actor, item])
            require(actor and item, "unqualified reward candidates")
            self.events.append(["before_reward", int(literal)])
            if self.reward_mode == "native_boundary":
                require(not self.reward_inside and actor == [0] and item == [1],
                        "different native reward entry")
                self.reward_ret, self.reward_literal = ret, literal
                self.reward_inside = True
                return
            if type(self.reward_mode) is int and self.reward_mode in (0, 1):
                require(sum(e[0] == "before_reward" for e in self.events) == 1,
                        "repeated synthetic reward")
                result = self.reward_mode
                self.events.append(["reward_return_stub", result])
            else:
                self.boundary = "before_reward"
                cpu.emu_stop()
                return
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

    def observe(self, script, index, prior, choice, value, work63, count, start, reward_mode=None):
        require(reward_mode is None or reward_mode == "native_boundary"
                or (type(reward_mode) is int and reward_mode in (0, 1)), "unknown reward mode")
        self.reward_mode, self.reward_inside = reward_mode, False
        self.script = script
        self.branches, self.events = [], []
        self.entry_score = None
        self.work = {(PERSON, 63): work63, (PERSON, 87): SLOT, (PERSON, 88): count, (PERSON, 89): 0,
                     (NPC, 70): 0, (NPC, 83+SLOT): answer.SESSION, (NPC, 91): count}
        row = self.sample(index, count, choice, 0, str(value).encode(), SLOT, score=start, prior=prior)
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
            and row["reads"] == [91] and row["fields"] == [
                [k, True] for k in ("StartMsg", "Quiznum", "Type", "Answer", "Level")]
            and row["writes"] == [[91, count]] + [[k, -1] for k in range(83, 91)])


def callback_match(row, initial, score):
    return (row["score_before"] == initial and row["selector_score"] == row["score"] == score
            and row["distance_calls"] == 1 and row["answer_fields"] == [87, 88, 83+SLOT]
            and row["session_unchanged_except_score"] and row["callback_copies"] == ["from_session", "to_session"])


def contrast_verified(rows):
    return ([(x["floor"], x["expected_score"]) for x in rows] ==
            [(floor, score) for floor in FLOORS for score in (9, 10)]
            and all(x["work63"] == 1 and x["status"] == "before_branch4" and not x["cleared"]
                    and not x["free_requested"] and callback_match(x, 9, x["expected_score"])
                    and x["events"] == [["branch", 2], ["work63", 1], ["before_branch", 4]] for x in rows))


def expected_boundary(config, score):
    reward = config["reward_literal"]
    if reward and score >= reward[0]:
        return ["before_reward", reward[1]]
    for limit, *point in config["warp_literal_groups"]:
        if score >= limit:
            return ["before_warp", *point]
    return ["return"]


def terminal_match(row, config, score):
    expected = expected_boundary(config, score)
    count = config["questions"]
    events = row["events"]
    prefix = [["branch", 2], ["work63", 0], ["work91", count],
              ["field", "GetItem", config["reward_literal"] is not None]]
    if not (row["floor"] == config["floor"] and row["source_sha256"] == config["source_sha256"]
            and row["work63"] == 0 and row["expected_score"] == score
            and score in (config["threshold"]-1, config["threshold"])
            and row["status"] == expected[0] and callback_match(row, config["threshold"]-1, score)
            and events[:4] == prefix):
        return False
    if expected[0] == "before_reward":
        # Matches identify candidates at helper entry, not the calling
        # convention, execution of the helper, or an inventory transaction.
        return (not row["cleared"] and not row["free_requested"]
                and events[4:] == [["reward_candidates", [0], [1]], expected])
    suffix = [["field", "Border", True], ["talk_stub"],
              ["field", "Warp", config["warp_indices"] is not None], ["work91", count],
              ["clear_stub", 83+SLOT], ["free_stub"]]
    if expected[0] == "before_warp":
        suffix.append(expected)
    return row["cleared"] and row["free_requested"] and events == prefix + suffix


def verify_sites(rows, configs):
    keys = [(c, s) for c in configs for s in (c["threshold"]-1, c["threshold"])]
    return (len(keys) == len(rows) == 44 and len({c["floor"] for c in configs}) == 22
            and all(terminal_match(row, config, score) for row, (config, score) in zip(rows, keys)))


def reward_followup_match(row, baseline, config):
    """Only accept isolated effects with exact prior entry and explicit mode."""
    score = config["threshold"]
    if not (terminal_match(baseline, config, score) and baseline["status"] == "before_reward"
            and row["floor"] == baseline["floor"] and row["source_sha256"] == baseline["source_sha256"]
            and row["work63"] == 0 and row["expected_score"] == score
            and callback_match(row, score-1, score)):
        return False
    prefix = baseline["events"]
    if row["events"][:len(prefix)] != prefix:
        return False
    suffix = row["events"][len(prefix):]
    mode = row["reward_mode"]
    if mode == "native_boundary":
        if row["cleared"] or row["free_requested"] or not suffix:
            return False
        for event in suffix[:-1]:
            if not (len(event) == 2 and
                    ((event[0] == "reward_atoi_stub" and event[1] == config["reward_literal"][1])
                     or (event[0] == "reward_stack_stub" and type(event[1]) is int and 0 < event[1] < 65536))):
                return False
        last = suffix[-1]
        return ((row["status"] == "reward_native_return" and last == ["reward_native_return"])
                or (row["status"] == "before_reward_external" and len(last) == 2
                    and last[0] == "reward_external_boundary" and isinstance(last[1], str)
                    and last[1] not in ("unknown", "_atoi", "___chkstk")
                    and re.fullmatch(r"[A-Za-z0-9_@$?.]+", last[1]) is not None))
    if type(mode) is not int or mode not in (0, 1) or suffix[:1] != [["reward_return_stub", mode]]:
        return False
    # The value is deliberately synthetic, not an assumed success code.
    suffix = suffix[1:]
    if not suffix:
        return row["status"] == "return" and not row["cleared"] and not row["free_requested"]
    expected = expected_boundary(dict(config, reward_literal=None), score)
    normal = [["field", "Border", True], ["talk_stub"],
              ["field", "Warp", config["warp_indices"] is not None],
              ["work91", config["questions"]], ["clear_stub", 83+SLOT], ["free_stub"]]
    if expected[0] == "before_warp":
        normal.append(expected)
    return (row["status"] == expected[0] and row["cleared"] and row["free_requested"]
            and suffix == normal)


def verify_reward_followups(rows, baselines, configs):
    reward_configs = [c for c in configs if c["reward_literal"] is not None]
    source = {r["floor"]: r for r in baselines if r["status"] == "before_reward"}
    expected = [(c, mode) for c in reward_configs for mode in ("native_boundary", 0, 1)]
    return (len(reward_configs) == len(source) == 4 and len(rows) == len(expected) == 12
            and all(r["reward_mode"] == mode and reward_followup_match(r, source[c["floor"]], c)
                    for r, (c, mode) in zip(rows, expected)))


def archived_rows():
    """Expand the fixed numeric observations without private test inputs."""
    receipt = _load("STONEAGE-QUEST-QUIZ-RESULT-OBSERVATION-20261230.json",
                    "34c03a521034d43f64f35f98fa664ed2151f9d30")
    evidence = _load(receipt["score_source"], receipt["score_source_git_blob"])
    configs = evidence["configurations"]
    by_floor = {c["floor"]: c for c in configs}
    require(receipt["carrier_sha256"] == evidence["carrier_sha256"] == EXE_EXPECTED_SHA
            and receipt["initializer_sha256"] == INIT_HASH, "different result source")
    rows = []
    for floor, score, status, pattern, released, operands in receipt["observations"]:
        config = by_floor[floor]
        events = []
        for event in receipt["event_patterns"][pattern]:
            if event[0] == "work91":
                event = [*event, config["questions"]]
            elif event[0] in ("before_warp", "before_reward"):
                event = [*event, *operands]
            events.append(event)
        rows.append(dict(**receipt["common"], floor=floor, score=score, expected_score=score,
                         selector_score=score, score_before=config["threshold"]-1, status=status,
                         cleared=released, free_requested=released, source_sha256=config["source_sha256"],
                         events=events))
    require(digest(rows) == receipt["all_sites_sha256"] and verify_sites(rows, configs),
            "unreproducible result observations")
    return receipt, rows


def compare_archive(observation):
    receipt, rows = archived_rows()
    return (observation["all_sites"] == rows and digest(observation["all_sites"]) == receipt["all_sites_sha256"]
            and all(digest(observation[k]) == v for k, v in receipt["unchanged_sha256"].items()))


def compare_reward_archive(observation):
    archive = _load("STONEAGE-QUEST-QUIZ-REWARD-FOLLOWUP-20261230.json",
                    "517208f4b459dfe0998f95da19de5a0b0ea69234")
    rows = observation["reward_followups"]
    return (archive["carrier_sha256"] == observation["carrier_sha256"] == EXE_EXPECTED_SHA
            and archive["reward_helper_sha256"] == observation["reward_helper_sha256"]
            and rows == archive["rows"] and digest(rows) == archive["rows_sha256"]
            and digest(observation["all_sites"]) == archive["prior_all_sites_sha256"]
            and observation["reward_followups_verified"]
            and not any(archive[k] or observation[k] for k in
                        ("actual_reward_helper_external_executed", "actual_inventory_changed")))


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
    evidence = _load("STONEAGE-QUEST-QUIZ-SCORE-COVERAGE-20261230.json",
                     "b68c032903221b41a93f37ddada66ba913ad672d")
    require(answers["coverage"] == evidence["coverage"] and
            digest(answers["last_answers"]["rows"]) == evidence["final_answer_rows_sha256"]
            and digest(receipt["pools"]) == evidence["unchanged_arrays_sha256"]["question_pool"]
            and digest(shuffles) == evidence["unchanged_arrays_sha256"]["choice_permutation"],
            "different verified answer inputs")
    require(all_initialized, "unverified original initialization")
    rows, contrasts, all_sites, reward_followups = [], [], [], []
    for config in evidence["configurations"]:
        floor = config["floor"]
        path = "genout/quz_{}_{}_{}".format(floor, *config["site"])
        arg = merge_file(root/"data/npc"/path)
        p, = [x for x in receipt["pools"] if x["path"] == path]
        count = dict(inits[path]["writes"])[91]
        limit = config["threshold"]
        require(configs[path]["source_sha256"] == p["source_sha256"] == config["source_sha256"]
                and count == p["required_questions"] == config["questions"] and 1 <= limit <= count,
                "different final-answer source")
        reward = config["reward_literal"]
        require(field(arg, b"GetItem") == (f"{reward[0]},{reward[1]}".encode() if reward else None),
                "unreviewed original reward operand")
        indices = pool.expected_pool(probe.meta, p["masks"])
        require(len(indices) == p["eligible"] == config["eligible"] and digest(indices) == p["indices_sha256"],
                "changed final-answer pool")
        index = next(i for i in indices if probe.meta[i][0] in by_source)
        prior = tuple(i for i in indices if i != index)[:count-1]
        choice = by_source[probe.meta[index][0]]
        correct = choice["permutation"].index(probe.meta[index][4])+1
        for value, score in ((1 if correct != 1 else 2, limit-1), (correct, limit)):
            for work63 in ((0, 1) if floor in FLOORS else (0,)):
                args = (arg, index, prior, choice["returned"], value, work63, count, limit-1)
                row = probe.observe(*args)
                require(row == probe.observe(*args), "different repeated result observation")
                data = dict(floor=floor, expected_score=score, work63=work63,
                            source_sha256=p["source_sha256"], **row)
                if work63:
                    contrasts.append(data)
                else:
                    if floor in FLOORS:
                        rows.append(data)
                    all_sites.append(data)
                    if row["status"] == "before_reward":
                        for mode in ("native_boundary", 0, 1):
                            follow = probe.observe(*args, reward_mode=mode)
                            require(follow == probe.observe(*args, reward_mode=mode),
                                    "different repeated reward followup")
                            reward_followups.append(dict(floor=floor, expected_score=score, work63=0,
                                                         source_sha256=p["source_sha256"],
                                                         reward_mode=mode, **follow))
    complete = verify_sites(all_sites, evidence["configurations"])
    return dict(carrier_sha256=EXE_EXPECTED_SHA, rows=rows, work63_one_controls=contrasts, summary=qualify(rows),
                all_sites=all_sites, all_sites_verified=complete,
                initializer_sha256=INIT_HASH, initializations=inits, all_initialized=all_initialized,
                work63_one_verified=contrast_verified(contrasts),
                reward_followups=reward_followups, reward_helper_sha256=probe.reward_hash,
                reward_followups_verified=verify_reward_followups(reward_followups, all_sites, evidence["configurations"]),
                actual_reward_helper_external_executed=False, actual_inventory_changed=False,
                original_files_modified=False, production_handler_enabled=False, text_exported=False)
