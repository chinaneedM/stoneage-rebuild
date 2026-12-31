"""Original nonterminal selector: controlled draws and pre-commit history.

The fixed descendant suggests 1-based pool offsets, skipping zero and already
used questions. The original binary must demonstrate these independently.
Do not call the real random source or commit the new history, question window,
or actor work field. Keep the earlier original pool receipts unchanged.
"""
from pathlib import Path
import struct

from tools import stoneage_quest_quiz_next_pool as previous
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_question_pool as p
from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import PERSON, STACK, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quiz_usage_probe import merge_file

ARCHIVE = "STONEAGE-QUEST-QUIZ-POOL-REWARD-SUCCESS-20261230.json"
ARCHIVE_BLOB = "2f5ab0d97fe2717e55ae0779a0617a8c54f10169"
MODES = ("fresh", "zero_and_used", "wrapped")


def archived():
    r = n._load(ARCHIVE, ARCHIVE_BLOB)
    q, s = r["next_pool"], r["reward_success"]
    require(r["workflow_conclusion"] == "success" and q["verified"] and s["verified"]
            and q["carrier_sha256"] == s["carrier_sha256"] == EXE_EXPECTED_SHA
            and len(q["rows"]) == 70 and all(x["frontier"] == ["_rand"] for x in q["rows"])
            and len(s["rows"]) == 2 and all(x["returned"] == 1 for x in s["rows"])
            and not any(q[k] for k in ("actual_random_draw", "actual_question_generated",
                                       "actual_network", "save_modified", "original_pointer_retained"))
            and not any(s[k] for k in ("actual_reward", "actual_notification",
                                       "original_item_services_executed", "save_modified")),
            "unqualified accepted pool/reward receipt")
    return r


def plan(eligible, history, mode):
    require(mode in MODES and len(eligible) == len(set(eligible))
            and 0 < len(history) < len(eligible) <= 149
            and len(history) == len(set(history)) and set(history) <= set(eligible),
            "unqualified draw inputs")
    # Numeric-only prediction derived from the fixed descendant. The
    # original selector determines whether this control actually matches.
    target = next(i for i in eligible if i not in history)
    position = eligible.index(target)+1
    header = len(eligible)+1
    rejected = list(dict.fromkeys((history[0], history[-1])))
    if mode == "fresh":
        draws = [position]
    elif mode == "zero_and_used":
        draws = [0] + [eligible.index(i)+1 for i in rejected] + [position]
    else:
        draws = [header+position]
    return dict(mode=mode, expected_index=target, target_position=position,
                pool_header=header, history=list(history), draws=draws)


class _Draw(previous._NextPool):
    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if self.phase == "answer" and self.branches and not self.in_pool:
            sp = cpu.reg_read(self.sp)
            if name == "_memcpy":
                ret, a, b, c = struct.unpack("<4I", cpu.mem_read(sp, 16))
                if ret in self.direct.get(name, ()) and b == answer.SESSION and c == answer.SIZE:
                    require(result.LOWER < a <= STACK-c and self.local_session is None,
                            "different selector local session copy")
                    self.local_session = a
            elif name == "_rand":
                ret, = struct.unpack("<I", cpu.mem_read(sp, 4))
                require(ret in self.direct.get(name, ()) and self.pool_read is not None,
                        "unqualified draw call")
                if self.draw_return_pc is None:
                    self.draw_return_pc = ret
                require(ret == self.draw_return_pc, "unreviewed second random callsite")
                if len(self.draw_values) >= len(self.control["draws"]):
                    self.events.append(["draw_budget_exhausted"])
                    self.frontier = ["_rand"]
                    self.boundary = "before_unreviewed"
                    cpu.emu_stop()
                    return
                value = self.control["draws"][len(self.draw_values)]
                self.draw_values.append(value)
                self.events.append(["draw_stub", value])
                cpu.reg_write(self.ax, value)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
            elif name == "__CHAR_setWorkInt" and self.draw_values:
                ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
                require(ret in self.direct.get(name, ()) and c == PERSON and d == 88
                        and 0 <= e <= answer.HISTORY and self.local_session is not None,
                        "unqualified history field write")
                state = bytes(cpu.mem_read(self.local_session, answer.SIZE))
                expected = bytearray(self.selector_snapshot)
                struct.pack_into("<i", expected, 4, self.position+1)
                struct.pack_into("<i", expected, 16+self.position*4, self.control["expected_index"])
                self.history_write = dict(field=d, value=e,
                    local_count=struct.unpack_from("<i", state, 4)[0],
                    local_index=struct.unpack_from("<i", state, 16+self.position*4)[0],
                    local_snapshot_exact=state == bytes(expected),
                    original_session_unchanged=bytes(cpu.mem_read(answer.SESSION, answer.SIZE)) == self.selector_snapshot)
                return self.reached_history(cpu, sp, ret, d, e)
        return super().visit(cpu, pc, size, user)

    def reached_history(self, cpu, sp, ret, field, value):
        self.frontier = ["__CHAR_setWorkInt", "person", field, value]
        self.events.append(["before_history_write", field, value])
        self.boundary = "before_history_write"
        cpu.emu_stop()

    def measure(self, script, eligible, index, prior, displayed, operand, total, position, correct, mode):
        self.control = plan(eligible, [*prior, index], mode)
        self.draw_values, self.draw_return_pc, self.local_session, self.history_write = [], None, None, None
        row = super().measure(script, eligible, index, prior, displayed, operand, total, position, correct)
        return dict(row, control=self.control, draw_values=self.draw_values, history_write=self.history_write,
                    history_committed=False, actual_question_generated=False)


def matches(row, baseline, control):
    if (baseline["frontier"] != ["_rand"] or row["status"] != "before_history_write"
            or row["control"] != control or row["draw_values"] != control["draws"]
            or row["history_committed"] is not False or row["actual_question_generated"] is not False
            or digest(control["history"]) != baseline["history_sha256"]
            or control["pool_header"] != baseline["pool_read"]["original_return_size"]
            or control["expected_index"] in control["history"]):
        return False
    keys = ("events", "status", "frontier", "control", "draw_values", "history_write", "history_committed")
    if {k: v for k, v in row.items() if k not in keys} != {
            k: v for k, v in baseline.items() if k not in keys}:
        return False
    pos = baseline["position"]+1
    expected = dict(field=88, value=pos, local_count=pos, local_index=control["expected_index"],
                    local_snapshot_exact=True, original_session_unchanged=True)
    if row["history_write"] != expected or row["frontier"] != ["__CHAR_setWorkInt", "person", 88, pos]:
        return False
    prefix = baseline["events"][:-1]
    events = row["events"]
    return (events[:len(prefix)] == prefix and events[-1:] == [["before_history_write", 88, pos]]
            and [e for e in events[len(prefix):-1] if e[0] == "draw_stub"] ==
                [["draw_stub", x] for x in control["draws"]]
            and not any(e[0] in ("before_reward", "before_warp", "clear_stub", "free_stub",
                                 "before_branch", "unmeasured_field", "draw_budget_exhausted")
                        for e in events[len(prefix):]))


def verify(rows, baselines, controls):
    return (len(baselines) == 70 and len(rows) == len(controls) == 70*len(MODES)
            and all(control["mode"] == MODES[i % len(MODES)]
                    and matches(row, baselines[i//len(MODES)], control)
                    for i, (row, control) in enumerate(zip(rows, controls, strict=True))))


def private_check(root, receipt, shuffles, next_pool):
    root = Path(root).resolve()
    baseline = archived()["next_pool"]
    require(next_pool == baseline, "different accepted in-caller pool replay")
    evidence = n._load(n.SCORE_SOURCE, n.SCORE_BLOB)
    require(digest(receipt["pools"]) == evidence["unchanged_arrays_sha256"]["question_pool"]
            and digest(shuffles) == evidence["unchanged_arrays_sha256"]["choice_permutation"],
            "different original pool or permutation")
    configs, _ = entry.sources(root)
    questions = checked(root, "data/question.txt", p.QUESTION)
    source, short = p.projection(questions)
    require(len(source) == 149 and short == [8], "different question population")
    setup = checked(root, "setup.cf", entry.EXPECTED["setup.cf"])
    filename, = [line.partition(b"=")[2].strip() for raw_line in setup.splitlines()
                 if (line := raw_line.split(b"#", 1)[0].strip()).partition(b"=")[0].strip().lower() == b"quizfile"]
    require(filename in (b"data/question.txt", b"./data/question.txt"), "different configured question file")
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Draw(raw, symbols(raw), questions, filename)
    probe.in_pool = False
    require(probe.run_loader(source) == receipt["loader"], "different question loader")
    by_floor = {c["floor"]: c for c in evidence["configurations"]}
    by_path = {r["path"]: r for r in receipt["pools"]}
    choices = {r["source_row"]: r for r in shuffles}
    rows, controls = [], []
    for floor, total, position, correct in n.cases(evidence["configurations"]):
        c = by_floor[floor]
        path = "genout/quz_{}_{}_{}".format(floor, *c["site"])
        arg = merge_file(root/"data/npc"/path)
        original = by_path[path]
        require(configs[path]["source_sha256"] == c["source_sha256"] == original["source_sha256"],
                "different original pool configuration")
        eligible = p.expected_pool(probe.meta, original["masks"])
        require(len(eligible) == c["eligible"] == original["eligible"]
                and digest(eligible) == original["indices_sha256"], "different eligible order")
        index = next(i for i in eligible if probe.meta[i][0] in choices)
        prior = tuple(i for i in eligible if i != index)[:position-1]
        choice = choices[probe.meta[index][0]]
        right = choice["permutation"].index(probe.meta[index][4])+1
        operand = right if correct else (1 if right != 1 else 2)
        for mode in MODES:
            args = arg, eligible, index, prior, choice["returned"], operand, total, position, correct, mode
            expected = plan(eligible, [*prior, index], mode)
            row = probe.measure(*args)
            require(row == probe.measure(*args), "nondeterministic controlled draw")
            rows.append(dict(floor=floor, questions=total, position=position, correct=correct,
                             source_sha256=c["source_sha256"], eligible=len(eligible), **row))
            controls.append(expected)
    verified = verify(rows, baseline["rows"], controls)
    return dict(carrier_sha256=EXE_EXPECTED_SHA, configurations=19, rows=rows, verified=verified,
                original_draw_selection_verified=verified, actual_random_draw=False,
                actual_question_generated=False, actual_history_committed=False,
                actual_network=False, save_modified=False)
