"""Original nonterminal answer-to-next-question service boundary.

Reuse the exact loaded question table, prior independent permutation and
answer receipts, and original public answer callback / selector. The current
history and actor state are synthetic. Stop at the first actual next-service
request; neither generate a question nor execute an external game service.
"""
from pathlib import Path
import struct

from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_quiz_choice_permutation as shuffle
from tools import stoneage_quest_quiz_confirmation as confirmation
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, PERSON, STACK, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quiz_usage_probe import merge_file

SCORE_SOURCE = "STONEAGE-QUEST-QUIZ-SCORE-COVERAGE-20261230.json"
SCORE_BLOB = "b68c032903221b41a93f37ddada66ba913ad672d"
NEXT_NAMES = (pool.POOL, "_rand", "__CHAR_getChar", shuffle.SHUFFLE, "__CHAR_setWorkInt")
FORBIDDEN = ("_NPC_QuizAddItem", result.WARP, "_free", confirmation.SEND)


def cases(configs):
    require(len(configs) == len({r["floor"] for r in configs}) == 22
            and all(1 <= r["questions"] <= answer.HISTORY for r in configs),
            "different original configuration coverage")
    return [(c["floor"], c["questions"], position, correct)
            for c in configs if c["questions"] > 1
            for position in sorted({1, c["questions"]-1}) for correct in (False, True)]


def answered_snapshot(index, position, displayed, prior, correct):
    """Keep the input-history contract; update only the score after the answer."""
    require(type(correct) is bool, "unqualified answer expectation")
    state = bytearray(answer.session(index, position, displayed, 0, prior=prior))
    struct.pack_into("<i", state, 8, int(correct))
    return bytes(state)


class _Next(result._Result):
    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if self.phase == "answer":
            if name == answer.SELECT and not self.branches:
                self.selector_snapshot = bytes(cpu.mem_read(answer.SESSION, answer.SIZE))
            elif self.branches and name in (*NEXT_NAMES, *FORBIDDEN):
                sp = cpu.reg_read(self.sp)
                ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(sp, 28))
                require(ret in self.direct.get(name, ()), "unexpected next-service call site")
                self.last = name
                status = "before_next_service"
                if name == pool.POOL:
                    require(a == NPC, "unexpected question pool actor")
                    frontier = [name, "npc"]
                elif name == "_rand":
                    frontier = [name]
                elif name == "__CHAR_getChar":
                    require(c in (NPC, PERSON) and 0 <= d < 1024,
                            "unqualified character field request")
                    frontier = [name, "npc" if c == NPC else "person", d]
                elif name == shuffle.SHUFFLE:
                    require(a == 0 and b in self.eligible and b not in self.used
                            and c == {1: 2, 2: 3}.get(self.meta[b][3])
                            and all(result.LOWER < p <= STACK-128 for p in (d, e, f)),
                            "unqualified next choice permutation request")
                    frontier = [name, b, c]
                elif name == "__CHAR_setWorkInt":
                    # Preserve the observed field/value; do not supply an
                    # unmeasured mutation or infer its gameplay meaning.
                    require(c in (PERSON, NPC) and 0 <= d < 1024,
                            "unexpected next work field")
                    value = e if e < 0x80000000 else e-0x100000000
                    frontier = [name, "person" if c == PERSON else "npc", d, value]
                    if c != PERSON or d not in (88, 89) or not 0 <= value <= answer.HISTORY:
                        status = "before_unreviewed"
                else:
                    frontier = [name]
                    status = "before_unreviewed"
                self.frontier = frontier
                self.events.append(["next_frontier", *frontier])
                self.boundary = status
                cpu.emu_stop()
                return
        return super().visit(cpu, pc, size, user)

    def measure(self, script, eligible, index, prior, displayed, operand, total, position, correct):
        require(1 <= position < total <= answer.HISTORY and len(prior) == position-1
                and len(set(prior)) == len(prior) and index not in prior
                and set((*prior, index)) <= set(eligible), "unqualified nonterminal history")
        self.reward_mode, self.reward_inside = None, False
        self.script, self.eligible, self.used = script, set(eligible), set((*prior, index))
        self.branches, self.events = [], []
        self.entry_score, self.selector_snapshot, self.frontier = None, None, None
        self.work = {(PERSON, 63): 0, (PERSON, 87): result.SLOT, (PERSON, 88): position,
                     (PERSON, 89): 0, (NPC, 70): 0, (NPC, 83+result.SLOT): answer.SESSION,
                     (NPC, 91): total}
        row = self.sample(index, position, displayed, 0, str(operand).encode(), result.SLOT,
                          score=0, prior=prior)
        expected = answered_snapshot(index, position, displayed, prior, correct)
        return dict(status=row["status"], frontier=self.frontier, events=self.events,
                    score_before=row["score_before"], score_after=row["score_after"],
                    selector_score=self.entry_score, selector_snapshot_exact=self.selector_snapshot == expected,
                    answer_fields=[row["slot_field"], row["history_field"], row["npc_field"]],
                    copies=row["copies"], distance_calls=row["distance_calls"],
                    only_score_changed=row["only_score_changed"], cleared=row["released"],
                    free_requested=row["freed_stub"], history_sha256=digest([*prior, index]),
                    history_count=position, actual_question_generated=False)


def frontier_valid(f):
    if not isinstance(f, list) or not f:
        return False
    if f[0] == pool.POOL:
        return f == [pool.POOL, "npc"]
    if f[0] == "_rand":
        return len(f) == 1
    if f[0] == "__CHAR_getChar":
        return (len(f) == 3 and f[1] in ("npc", "person") and
                type(f[2]) is int and 0 <= f[2] < 1024)
    if f[0] == shuffle.SHUFFLE:
        return len(f) == 3 and type(f[1]) is int and 0 <= f[1] < 149 and f[2] in (2, 3)
    if f[0] == "__CHAR_setWorkInt":
        return (len(f) == 4 and f[1] == "person" and f[2] in (88, 89)
                and type(f[3]) is int and 0 <= f[3] <= answer.HISTORY)
    return False


def verify(rows, configs):
    expected = cases(configs)
    by_floor = {r["floor"]: r for r in configs}
    if len(expected) != 70 or len(rows) != len(expected):
        return False
    for row, key in zip(rows, expected, strict=True):
        floor, total, position, correct = key
        c = by_floor[floor]
        f, events = row["frontier"], row["events"]
        if not ((row["floor"], row["questions"], row["position"], row["correct"]) == key
                and row["source_sha256"] == c["source_sha256"]
                and row["eligible"] == c["eligible"] and row["history_count"] == position
                and row["status"] == "before_next_service" and frontier_valid(f)
                and row["selector_snapshot_exact"] and row["only_score_changed"]
                and row["score_before"] == 0 and row["score_after"] == row["selector_score"] == int(correct)
                and row["answer_fields"] == [87, 88, 83+result.SLOT]
                and row["copies"] == ["from_session", "to_session"] and row["distance_calls"] == 1
                and not (row["cleared"] or row["free_requested"] or row["actual_question_generated"])
                and events[:1] == [["branch", 2]] and ["work63", 0] in events
                and ["work91", total] in events and events[-1:] == [["next_frontier", *f]]
                and not any(e[0] in ("before_reward", "before_warp", "clear_stub", "free_stub",
                                     "before_branch", "unmeasured_field") for e in events)):
            return False
    return True


def accepted_observation():
    archived = _load("STONEAGE-QUEST-QUIZ-NEXT-QUESTION-20261230.json",
                     "9834275c082b4a1013c536877573afc02082c1c0")
    observation = archived["observation"]
    require(archived["workflow_conclusion"] == "success" and observation["verified"]
            and observation["carrier_sha256"] == EXE_EXPECTED_SHA
            and digest(observation["rows"]) == archived["rows_sha256"]
            and all(r["frontier"] == [pool.POOL, "npc"] for r in observation["rows"])
            and verify(observation["rows"], _load(SCORE_SOURCE, SCORE_BLOB)["configurations"])
            and not any(observation[k] for k in ("original_question_generated", "actual_random_draw",
                                                "actual_network", "actual_session", "save_modified",
                                                "question_text_exported")),
            "unqualified accepted nonterminal receipt")
    return observation


def private_check(root, receipt, shuffles, terminal):
    root = Path(root).resolve()
    evidence = _load(SCORE_SOURCE, SCORE_BLOB)
    require(terminal["all_sites_verified"] and result.compare_archive(terminal)
            and terminal["carrier_sha256"] == receipt["carrier_sha256"] == EXE_EXPECTED_SHA
            and digest(receipt["pools"]) == evidence["unchanged_arrays_sha256"]["question_pool"]
            and digest(shuffles) == evidence["unchanged_arrays_sha256"]["choice_permutation"],
            "unqualified original nonterminal inputs")
    configs, _ = entry.sources(root)
    questions = checked(root, "data/question.txt", pool.QUESTION)
    source, short = pool.projection(questions)
    require(len(source) == 149 and short == [8], "different original question population")
    setup = checked(root, "setup.cf", entry.EXPECTED["setup.cf"])
    filename, = [line.partition(b"=")[2].strip() for raw_line in setup.splitlines()
                 if (line := raw_line.split(b"#", 1)[0].strip()).partition(b"=")[0].strip().lower() == b"quizfile"]
    require(filename in (b"data/question.txt", b"./data/question.txt"), "different configured question file")
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Next(raw, symbols(raw), questions, filename)
    require(probe.run_loader(source) == receipt["loader"], "different question loader receipt")
    config_by_floor = {c["floor"]: c for c in evidence["configurations"]}
    pool_by_path = {p["path"]: p for p in receipt["pools"]}
    shuffle_by_source = {r["source_row"]: r for r in shuffles}
    rows = []
    for floor, total, position, correct in cases(evidence["configurations"]):
        c = config_by_floor[floor]
        path = "genout/quz_{}_{}_{}".format(floor, *c["site"])
        script = merge_file(root/"data/npc"/path)
        p = pool_by_path[path]
        require(configs[path]["source_sha256"] == c["source_sha256"] == p["source_sha256"]
                and p["required_questions"] == total
                and result.initialized(terminal["initializations"][path], total),
                "different nonterminal configuration")
        eligible = pool.expected_pool(probe.meta, p["masks"])
        require(len(eligible) == p["eligible"] == c["eligible"] and digest(eligible) == p["indices_sha256"],
                "different native eligible pool")
        index = next(i for i in eligible if probe.meta[i][0] in shuffle_by_source)
        prior = tuple(i for i in eligible if i != index)[:position-1]
        choice = shuffle_by_source[probe.meta[index][0]]
        right = choice["permutation"].index(probe.meta[index][4])+1
        operand = right if correct else (1 if right != 1 else 2)
        args = script, eligible, index, prior, choice["returned"], operand, total, position, correct
        row = probe.measure(*args)
        require(row == probe.measure(*args), "different repeated next-service observation")
        rows.append(dict(floor=floor, questions=total, position=position, correct=correct,
                         source_sha256=c["source_sha256"], eligible=len(eligible), **row))
    return dict(carrier_sha256=EXE_EXPECTED_SHA, configurations=19, rows=rows,
                verified=verify(rows, evidence["configurations"]), original_question_generated=False,
                actual_random_draw=False, actual_network=False, actual_session=False,
                save_modified=False, question_text_exported=False)
