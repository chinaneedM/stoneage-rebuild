"""Check issuer block order independently of the live dialogue dependency.

Stop each isolated original talk call before its first connection lookup.
Check the subsequent comparison order statically. Exercise only independent
text readers, message checks and predicates, never the caller past its stop.
The first true condition is not a selected window or a grant.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_courier_action_frontier as frontier
from tools import stoneage_quest_request_gate_handoff as handoff
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, RAM, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize

listener, overlap = handoff.listener, handoff.overlap
TALK, MESSAGE = overlap.TALK, overlap.MESSAGE
BLOCK, FIELD = "_getStringFromIndexWithDelim_body", "_NPC_Util_GetStrFromStrWithDelim"
CALLER = frontier.PINS[TALK]
INPUT = "1f4932a72b9830b55c42522038b7a6855855b52a8ce6932b7d7d2490207afb01"
TRACE = "7615041318aa16af85a647a3dac7a4c96a0d6068f4f236168dc1af55b04778c9"
OBS = "b5bf99e833205f834ed1c5743dd47db3a440146c26ea591e2b57976cd45080cf"


def _flow(functions):
    body, = [r["instructions"] for r in functions if r["symbol"] == TALK]
    require(digest(body) == CALLER, "different caller")
    calls = {77: listener.CONNECTION, 84: "_NPC_Util_GetArgStr", 105: FIELD, 129: BLOCK,
             135: "_strstr", 144: MESSAGE, 158: FIELD, 166: handoff.PASS, 173: "_strstr",
             185: "__CHAR_setWorkInt", 192: FIELD}
    for i, symbol in calls.items():
        require(body[i][1].startswith("call") and body[i][1].endswith("<"+symbol+">"), "call order")
    for i, branch, target in ((131, "je", 255), (137, "je", 149), (146, "jg", 23), (148, "je", 151),
                              (150, "jmp", 117), (160, "je", 410), (168, "je", 176), (175, "je", 149),
                              (194, "je", 23), (238, "jmp", 23)):
        require(body[i][1].split()[:2] == [branch, format(body[target][0], "x")], "different scan branch")
    # The original counter starts at one. A hit passes counter-1 to work
    # field 87. The first post-hit exits lead to the epilogue, not the loop.
    token = b"".join(struct.pack("<I", int(body[i][1].split(",")[1], 16)) for i in (108, 109, 110))
    require(token.rstrip(b"\0") == b"TALKEVENT"
            and body[75][1].endswith("edi,0x1") and body[126][1].endswith("],edi")
            and body[149][1].split() == ["inc", "edi"] and body[167][1].split() == ["dec", "eax"]
            and body[177][1].endswith("edx,[edi-0x1]") and body[180][1].endswith("edi,0x57")
            and [i for i in range(176, 239) if body[i][1].startswith("j")] == [194, 238],
            "different section numbering or post-hit flow")
    return body[77][0]


def _before_lookup(raw, functions, address, owner, name, merged):
    from unicorn import UC_HOOK_CODE
    probe = listener._Listener(raw, functions)
    # Independent direct contact at the source point. No other listener is
    # present and no list ordering is supplied.
    floor, (x, y), face = owner[5], owner[7][:2], owner[10]
    dx, dy = handoff.timed.home.walk.DIRECTIONS[face]
    stride = listener.STRIDE
    records = bytearray(3*stride)
    token = b"file:"+name.encode()
    require(len(token) < 64, "issuer argument length")
    for i in (0, 2):
        offset = stride*i
        struct.pack_into("<I", records, offset, 1)
        struct.pack_into("<I", records, offset+4+4*54, 28 if i else 1)
        pose = (floor, x, y, face) if i else (floor, x+dx, y+dy, (face+4) % 8)
        struct.pack_into("<4I", records, offset+20, *pose)
    struct.pack_into("<I", records, 2*stride+0x1f74+4*86, 1)
    start = 2*stride+0x27c
    records[start:start+len(token)] = token

    def stop(cpu, pc, size, user):
        require(pc == address and probe.boundary is None and cpu.mem_read(cpu.reg_read(probe.sp), 4) == bytes(4),
                "different connection boundary")
        probe.boundary = "before_connection_call"
        cpu.emu_stop()

    probe.cpu.hook_add(UC_HOOK_CODE, stop, begin=address, end=address)
    snapshot = (bytes(records), 2, 0, listener.order.MODES["facing"], 0, 0xffffffff)
    result = probe.inspect(snapshot, {2: (token, merged)})
    require(result == [2, 1, [], [96], "before_connection_call"] and probe.cpu.reg_read(probe.ip) == address
            and not probe.hooks[listener.CONNECTION] and not any(probe.calls[n] for n in (MESSAGE, BLOCK, FIELD)),
            "issuer progressed beyond dependency")
    return result


class _Fields(Probe):
    native_functions = frozenset((BLOCK, FIELD, MESSAGE, "_strcpysafe"))

    def visit(self, cpu, pc, size, user):
        require(pc in self.allowed or self.names.get(pc) in {"_strstr", "_strcpy", "_memset", "_strlen",
                                                            "_strcmp", "___chkstk", "_strchr"},
                "unexpected reader or message dependency")
        super().visit(cpu, pc, size, user)

    def call(self, name, *args):
        self.boundary = None
        self.invoke(name, *args)
        require(self.boundary == "return", "reader did not return")
        return self.cpu.reg_read(self.ax)

    def inspect(self, merged, conditions):
        self.reset(b"", {})
        src, block, out, key = (RAM+i for i in (0x1000, 0x5000, 0x9000, 0xa000))
        self.write(src, merged+b"\0")
        self.write(RAM+256, b"OVER\0")
        self.write(RAM+512, listener.order.MODES["facing"]+b"\0")
        self.write(key, b"NEWTIME\0")
        require(self.call(FIELD, src, key, out, 0x400) == 0, "time-dependent issuer")
        self.write(key, b"FREE\0")
        sections = merged.split(b"OVER")
        require(len(sections) == 9 and sections[-1] == b"" and len(conditions) == 8, "issuer extent")
        tests = []
        for n in range(1, 11):
            found = self.call(BLOCK, src, RAM+256, n, block, 0x3000, 0, 0)
            require(found == int(n <= 9), "section boundary")
            if not found:
                break
            data = self.string(block)
            require(data == sections[n-1] and (b"TALKEVENT" in data) == (2 <= n <= 8), "event marker")
            if n in (1, 9):
                continue
            require(data.count(b"TALKEVENT") == 1 and b"TALKEVENT"+str(n-1).encode() in data
                    and self.call(MESSAGE, NPC, PERSON, block, RAM+512) == 0, "message branch")
            require(self.call(FIELD, block, key, out, 0x400) == out
                    and self.string(out) == conditions[n-1] and b"ALLFREE" not in self.string(out),
                    "unresolved condition")
            tests.append((n-1, self.string(out)))
        return tests


def _measure(root, sources):
    arguments = handoff._arguments(root, sources)
    drafts = {}
    handoff.birth._check(handoff.birth._measure(root, lambda i, data: drafts.update({i+1: data})))
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    address = _flow(functions)
    reader, check = _Fields(raw, functions), handoff._Conditions(raw, functions)
    observations, rows = [], []
    for f, keys in sources[2].items():
        owner = sources[0][keys[2]]
        name = owner[15][0][0]
        merged = handoff.timed.merge_file(root/"data/npc"/name)
        observations.append(_before_lookup(raw, functions, address, owner, name, merged))
        tests = reader.inspect(merged, arguments[f][2])
        require([n for n, _ in tests] == list(range(1, 8)), "different issuer order")
        for b in (3, 4):
            for case, bag in zip(handoff.CASES, handoff._bags(b), strict=True):
                # Every check has its own scratch and is independent of talk.
                receipts = [check.inspect(drafts[b], condition, bag) for _, condition in tests]
                observations.append(receipts)
                hits = [n for (n, _), receipt in zip(tests, receipts, strict=True) if receipt[0]]
                rows.append([f, b, case, hits, hits[0] if hits else None])
    return digest(observations), sorted(rows)


def _reference(previous):
    require(previous["observations_sha256"] == handoff.OBS and previous["selected"] is None
            and not any(previous["limits"].values()), "different issuer scope")
    return sorted([f, b, case, hits, hits[0] if hits else None]
                  for b, f, case, _, _, hits in previous["matches"])


def _check(trace, rows, expected):
    require(trace == TRACE and digest(rows) == OBS and serialize(rows) == serialize(expected),
            "changed issuer order or condition trace")


def report(root=None):
    prior = handoff.report()
    require(digest([prior, CALLER, EXE_EXPECTED_SHA]) == INPUT, "changed issuer inputs")
    expected = _reference(prior)
    trace, rows = (TRACE, expected) if root is None else _measure(Path(root).resolve(), handoff._sources())
    _check(trace, rows, expected)
    return dict(schema="stoneage.quest.request-gate-issue-order.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, issuer_trace_sha256=TRACE, previous_sha256=handoff.OBS,
                caller_sha256=CALLER, issuers=[r["issuer"] for r in prior["rooms"]],
                direct_talk_stops=2, boundary="before_connection_call", caller_condition_checks=0,
                reader_block_numbers=list(range(2, 9)), comparison_order=list(range(1, 8)),
                independent_message_checks=14, independent_predicates=7*len(rows),
                columns=["floor", "birth", "fixture", "true_sections", "first_true_if_scanned"],
                rows=rows, multiple=sum(len(r[3]) > 1 for r in rows), unmatched=sum(not r[3] for r in rows),
                selected=None, limits=dict(connection_lookup=False, assumed_connection_result=False,
                                           live_scan=False, window_selected=False, message_sent=False,
                                           issued=False, rewarded=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
