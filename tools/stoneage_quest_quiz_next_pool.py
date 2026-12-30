"""Run the exact original pool helper inside the measured nonterminal caller.

The question table and field responses are the same qualified source as
the independent pool replay. Observe the real returned numeric array
immediately, without retaining or repairing its pointer. Stop at the next
service; no random draw, display, history change or player state is performed.
"""
from pathlib import Path
import struct

from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_question_pool as p
from tools import stoneage_quest_quiz_answer_callback as answer
from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, RAM, STACK, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quiz_usage_probe import merge_file


class _NextPool(n._Next):
    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if self.in_pool:
            if pc != self.pool_return_pc:
                # The same verified independent pool implementation, not
                # the result probe's NPC initializer service routing.
                return p._Questions.visit(self, cpu, pc, size, user)
            ptr = cpu.reg_read(self.ax)
            require(RAM <= ptr <= STACK-4 and ptr % 4 == 0, "unqualified in-caller pool pointer")
            count, = struct.unpack("<I", cpu.mem_read(ptr, 4))
            require(count == len(self.ordered_eligible)+1 and ptr+4*count <= STACK,
                    "different in-caller pool extent")
            actual = list(struct.unpack("<"+"I"*(count-1), cpu.mem_read(ptr+4, 4*(count-1))))
            require(actual == self.ordered_eligible and len(actual) == len(set(actual)),
                    "different in-caller pool contents")
            self.pool_read = dict(eligible=len(actual), indices_sha256=digest(actual),
                                  original_return_size=count, fields=self.fields[:])
            self.events.append(["pool_return", len(actual), digest(actual)])
            self.in_pool = False
            self.phase = "answer"
        if self.phase == "answer" and self.branches and name == p.POOL:
            sp = cpu.reg_read(self.sp)
            ret, actor = struct.unpack("<2I", cpu.mem_read(sp, 8))
            require(ret in self.direct.get(name, ()) and actor == NPC
                    and self.pool_read is None and not self.in_pool,
                    "different original caller pool request")
            self.events.append(["pool_enter", "npc"])
            self.pool_return_pc = ret
            self.fields = []
            self.in_pool = True
            self.phase = "pool"
            return p._Questions.visit(self, cpu, pc, size, user)
        return super().visit(cpu, pc, size, user)

    def measure(self, script, eligible, index, prior, displayed, operand, total, position, correct):
        self.in_pool, self.pool_return_pc, self.pool_read = False, None, None
        self.ordered_eligible = list(eligible)
        got = super().measure(script, eligible, index, prior, displayed, operand, total, position, correct)
        return dict(got, pool_read=self.pool_read, original_random_draw=False)


def matches(row, baseline, independent):
    if (baseline["frontier"] != [p.POOL, "npc"] or baseline["status"] != "before_next_service"
            or row["status"] != "before_next_service" or not n.frontier_valid(row["frontier"])
            or row["frontier"][0] == p.POOL or row["original_random_draw"] is not False):
        return False
    unchanged = {k: v for k, v in row.items()
                 if k not in ("events", "status", "frontier", "pool_read", "original_random_draw")}
    if unchanged != {k: v for k, v in baseline.items() if k not in ("events", "status", "frontier")}:
        return False
    read = row["pool_read"]
    expected = {k: independent[k] for k in ("eligible", "indices_sha256", "original_return_size", "fields")}
    if independent["status"] != "returned" or read != expected:
        return False
    before = baseline["events"][:-1] + [["pool_enter", "npc"],
              ["pool_return", read["eligible"], read["indices_sha256"]]]
    events = row["events"]
    return (events[:len(before)] == before and events[-1:] == [["next_frontier", *row["frontier"]]]
            and not any(e[0] in ("before_reward", "before_warp", "clear_stub", "free_stub",
                                 "before_branch", "unmeasured_field", "pool_enter", "pool_return")
                        for e in events[len(before):]))


def verify(rows, baselines, independent, configs):
    if len(rows) != 70 or len(baselines) != len(rows):
        return False
    by_floor = {r["floor"]: r for r in configs}
    by_path = {r["path"]: r for r in independent}
    for row, prior in zip(rows, baselines, strict=True):
        c = by_floor.get(prior["floor"])
        if c is None:
            return False
        path = "genout/quz_{}_{}_{}".format(c["floor"], *c["site"])
        if path not in by_path or not matches(row, prior, by_path[path]):
            return False
    return True


def private_check(root, receipt, shuffles, next_question):
    root = Path(root).resolve()
    accepted = n.accepted_observation()
    require(next_question == accepted and next_question["verified"], "different accepted nonterminal replay")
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
    probe = _NextPool(raw, symbols(raw), questions, filename)
    probe.in_pool = False
    require(probe.run_loader(source) == receipt["loader"], "different question loader")
    by_floor = {c["floor"]: c for c in evidence["configurations"]}
    by_path = {r["path"]: r for r in receipt["pools"]}
    choices = {r["source_row"]: r for r in shuffles}
    rows = []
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
        args = arg, eligible, index, prior, choice["returned"], operand, total, position, correct
        row = probe.measure(*args)
        require(row == probe.measure(*args), "nondeterministic in-caller pool observation")
        rows.append(dict(floor=floor, questions=total, position=position, correct=correct,
                         source_sha256=c["source_sha256"], eligible=len(eligible), **row))
    return dict(carrier_sha256=EXE_EXPECTED_SHA, rows=rows, configurations=19,
                verified=verify(rows, accepted["rows"], receipt["pools"], evidence["configurations"]),
                actual_random_draw=False, actual_question_generated=False, actual_network=False,
                save_modified=False, original_pointer_retained=False)
