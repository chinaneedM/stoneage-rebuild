"""Original guard death and revival callbacks with isolated state only.

No actual battle, live character, map admission, transport, network,
production handler, original-file write or user-save mutation. A supplied
victory callback is a controlled input, not proof of a won battle.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_station_three_five_native as native
from tools import stoneage_quest_three_five_init as init
from tools import stoneage_quest_request_crossing as crossing
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, RAM, SIZE, STACK, END, Probe, digest, symbols
from tools.stoneage_transport_usage_probe import merge_file

DYING = "_NPC_NPCEnemy_Dying"
LOOP = "_NPC_NPCEnemyLoop"
HASHES = {
    DYING: "a0725ed64d938435a9784ff7ee54b3f1b59dd24ba908dbfe8bc91ef72bd325e5",
    LOOP: "69a344f893b170e2479cf5e997ad33b6e4f978df84dcce1df57445ac0ccba316",
}
CLOCK = 0x6bf390
START = 1700000000
CHAR_REGION, CHAR_SIZE = RAM + 0x4000, 0x8000
IMAGE = 100401
KEYS = frozenset(("endmsg", "end msg", "steal", "item", "dieact", "herobattlefield",
                  "NEWNPCENEMY", "gym", "NEWTIME", "NEWACTION"))
LOG_STUBS = frozenset(("___getreent", "_fprintf", "_fwrite"))


def offsets(timer):
    require(type(timer) is int and timer in (60, 120), "unverified timer")
    return (0, timer - 1, timer, timer + 1)


class _Lifecycle(native._Parser):
    def __init__(self, raw, funcs):
        self.native_functions = (native.PURE | {init.STRING, DYING, LOOP}) & {
            f["symbol"] for f in funcs}
        require({DYING, LOOP, init.STRING, native.ENTRY} <= self.native_functions,
                "missing original callback")
        for name, expected in HASHES.items():
            original, = [f for f in funcs if f["symbol"] == name]
            require(digest(original["instructions"]) == expected, "different original callback")
        Probe.__init__(self, raw, funcs)
        # Pin each stack probe to the immediate frame size in the already
        # authenticated original instruction stream. Large callback frames
        # are permitted only above the dedicated low character scratch.
        self.frame_sizes = {}
        self.dying_frame_returns = set()
        self.loop_tail_jump = False
        for f in funcs:
            if f["symbol"] not in self.native_functions:
                continue
            ins = f["instructions"]
            if f["symbol"] == LOOP:
                self.loop_tail_jump = any(op.startswith("jmp") and op.endswith("<_CHAR_constructFunctable>") for _,op in ins)
            for i, (_, op) in enumerate(ins):
                if i and i + 1 < len(ins) and op.startswith("call") and op.endswith("<___chkstk>"):
                    if f["symbol"] == DYING:
                        self.dying_frame_returns.add(ins[i+1][0])
                    m = re.fullmatch(r"mov\s+eax,\s*0x([0-9a-fA-F]+)", ins[i-1][1])
                    if m:
                        self.frame_sizes[ins[i+1][0]] = int(m[1], 16)
        from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self._write_boundary)
        self.cpu.hook_add(UC_HOOK_MEM_READ, self._clock_read,
                          begin=CLOCK, end=CLOCK + 7)

    def _write_boundary(self, cpu, access, address, size, value, user):
        require(RAM <= address and address + size <= RAM + SIZE,
                "callback write outside scratch")

    def _clock_read(self, cpu, access, address, size, value, user):
        self.clock_reads.append([address-CLOCK, size])

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name:
            self.last = name if re.fullmatch(r"[A-Za-z0-9_@$?.]+", name) else "unknown_symbol"
        if pc in self.allowed and name in (native.ENTRY, init.STRING):
            _, _, key_ptr = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp), 12))
            key = self.string(key_ptr).decode("ascii", "strict")
            require(key in KEYS, "unreviewed callback key")
            self.keys.append(key)
        if name == "___chkstk" and pc not in self.allowed:
            sp = cpu.reg_read(self.sp)
            ret, = struct.unpack("<I", cpu.mem_read(sp, 4))
            length = cpu.reg_read(self.ax)
            self.stack_frames.append(length)
            require(ret in self.allowed and 0 < length
                    and (length < 65536 or self.frame_sizes.get(ret) == length
                         or (ret in self.dying_frame_returns and length == 67948))
                    and sp-length > CHAR_REGION+CHAR_SIZE+4096,
                    "callback frame exceeds reviewed scratch")
            self.hooks[name] += 1
            cpu.reg_write(self.ax, 0)
            cpu.reg_write(self.sp, sp-length+4)
            cpu.reg_write(self.ip, ret)
            return
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self, cpu, pc, size, user)
        if name in LOG_STUBS:
            # Same inert, bounded diagnostic log substitutes as the prior probe.
            return Probe.visit(self, cpu, pc, size, user)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(self.sp), 24))
        tail = (name == "_CHAR_constructFunctable" and self.active_entry == LOOP
                and self.loop_tail_jump and ret == END and cpu.reg_read(self.sp) == STACK
                and a == NPC)
        if name == "_CHAR_constructFunctable":
            self.table_boundary_shapes.append(dict(native_return=ret in self.allowed,
                                                   pinned_loop_tail_jump=self.loop_tail_jump,
                                                   top_level_return=ret==END,
                                                   original_stack=cpu.reg_read(self.sp)==STACK,
                                                   expected_npc=a==NPC))
        require(ret in self.allowed or tail, "unexpected callback caller")
        if name == "_NPC_Util_GetArgStr":
            require(a == NPC and len(self.script) < c, "argument extent")
            self.write(b, self.script + b"\0")
            result = b
        elif name == "__CHAR_CHECKINDEX":
            require(c == NPC, "unreviewed character index")
            result = 1
        elif name == "_CHAR_getInt":
            require(a == NPC and b in self.char, "unreviewed character read")
            self.character_reads.append(b)
            result = self.char[b]
        elif name == "__CHAR_setInt":
            require(c == NPC and d < 1024, "unexpected character write")
            self.character_writes.append([d, e])
            self.char[d] = e
            result = 1
        elif name in ("__CHAR_getWorkInt", "__CHAR_setWorkInt"):
            require(c == NPC and d < 1024, "unexpected work field")
            if name == "__CHAR_getWorkInt":
                self.work_reads.append(d)
                result = self.work.get((NPC, d), 0)
            else:
                self.work_writes.append([d, e])
                self.work[NPC, d] = e
                result = 1
        elif name == "_CHAR_getCharPointer":
            require(a == NPC, "unexpected callback character pointer")
            result = CHAR_REGION
        elif name == "_CHAR_constructFunctable":
            require(a == NPC, "unexpected callback table reconstruction")
            self.reconstructions += 1
            result = 1
        elif name == "_CHAR_sendCToArroundCharacter":
            require(a == 0, "unreviewed synthetic object notification")
            self.notifications.append("object")
            result = 0
        elif name == "_MAP_sendAroundMapdata":
            require((a, b, c) == (100, 472, 297), "unreviewed map notification")
            self.notifications.append("map")
            result = 0
        else:
            # Never emulate a battle service, warp, item loss or unknown helper.
            raise native._Boundary(self.last)
        self.hooks[name] += 1
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, cpu.reg_read(self.sp) + 4)
        cpu.reg_write(self.ip, ret)

    def measure(self, entry, arg, char, work, region, now):
        from unicorn import UcError
        require(entry in HASHES and type(now) is int and START <= now <= START+121
                and len(region) == CHAR_SIZE, "callback fixture extent")
        self.reset(arg, {})
        self.char = dict(char)
        self.work = {(NPC, k): v for k, v in work.items()}
        self.character_reads, self.character_writes = [], []
        self.work_reads, self.work_writes = [], []
        self.clock_reads, self.keys, self.notifications = [], [], []
        self.reconstructions, self.last = 0, entry
        self.active_entry = entry
        self.table_boundary_shapes = []
        self.stack_frames = []
        self.write(CHAR_REGION, region)
        self.cpu.mem_write(CLOCK, struct.pack("<I", now))
        status, result = "returned", None
        try:
            self.invoke(entry, 0, NPC) if entry == DYING else self.invoke(entry, NPC)
            require(self.boundary == "return", "callback did not return")
            if entry == DYING:
                result = self.cpu.reg_read(self.ax)
        except native._Boundary as exc:
            status = "unmeasured_external_boundary:" + str(exc)
        except UcError:
            status = "unmeasured_cpu_boundary:" + self.last
        except (ValueError, UnicodeError):
            status = "unmeasured_contract_boundary:" + self.last
        memory = bytes(self.cpu.mem_read(CHAR_REGION, CHAR_SIZE))
        post_char = dict(self.char)
        post_work = {k: v for (_, k), v in self.work.items()}
        report = dict(status=status, result=result, clock_reads=self.clock_reads,
                      stack_frames=self.stack_frames, keys=self.keys, character_reads=self.character_reads,
                      character_writes=self.character_writes, work_reads=self.work_reads,
                      work_writes=self.work_writes, notifications=self.notifications,
                      table_reconstructions=self.reconstructions, table_boundary_shapes=self.table_boundary_shapes,
                      loop_marker_present=b"NPCEnemyLoop\0" in memory,
                      image=post_char[1], event=post_work.get(76))
        return report, post_char, post_work, memory


def summarize(timer, death, rows):
    require([r["offset"] for r in rows] == list(offsets(timer)) or not rows,
            "different revival inputs")
    hidden = (death["status"] == "returned" and death["result"] == 1
              and death["image"] == 0 and type(death["event"]) is int and death["event"] != 2
              and death["loop_marker_present"] and bool(death["clock_reads"])
              and [1, 0] in death["character_writes"]
              and any(v == START for _, v in death["work_writes"]))
    measured = hidden and len(rows) == len(offsets(timer)) and all(
        r["status"] == "returned" and r["clock_reads"] for r in rows)
    # Establish the strict boundary only when each observed state matches,
    # not just when a callback returns or when a helper was entered.
    expected = [(0, death.get("event"), True)] * 3 + [(IMAGE, 2, False)]
    observed = [(r["image"], r["event"], r["loop_marker_present"]) for r in rows]
    strict = measured and observed == expected
    return dict(victory_callback_hidden_with_stubs=hidden,
                all_revival_controls_returned=measured,
                strict_revival_boundary_observed=strict,
                original_battle_won=False, live_clearance_verified=False)


def private_check(root):
    root = Path(root).resolve()
    crossing.private_check(root)
    raw = checked(root, "gmsv.exe", (1897867, native.EXE_EXPECTED_SHA))
    arg = merge_file(root / "data/npc" / crossing.ARG)
    fields = [s.removeprefix(b"enemyno:") for s in arg.split(b"|") if s.startswith(b"enemyno:")]
    require(len(fields) == 1, "missing enemy list")
    ids = [int(n) for n in fields[0].split(b",")]
    funcs = symbols(raw)
    init_probe = init._Init(raw, funcs, ids)
    probe = _Lifecycle(raw, funcs)
    results = {}
    variants = dict(init.variants(arg))
    for label, timer in (("original", 60), ("timer_absent", 120)):
        data = variants[label]
        seed = init_probe.measure_init(data)
        require(seed["status"] == "returned" and seed["result"] == 1, "init predecessor unmeasured")
        work = dict(seed["work_writes"])
        require(work.get(84) == 0 and work.get(76) == 2 and work.get(92) == timer
                and work.get(90) == IMAGE and not any(k in work for k in (85,86,87)),
                "different source-bound initial state")
        char = {1: IMAGE, 4: 100, 5: 472, 6: 297, 54: 20}
        death, char_after, work_after, region = probe.measure(
            DYING, data, char, work, bytes(CHAR_SIZE), START)
        repeat = probe.measure(DYING, data, char, work, bytes(CHAR_SIZE), START)
        require((death, char_after, work_after, region) == repeat, "nondeterministic death observation")
        rows = []
        if death["status"] == "returned" and death["result"] == 1:
            for offset in offsets(timer):
                row, *post = probe.measure(LOOP, data, char_after, work_after, region, START+offset)
                require((row, *post) == probe.measure(
                    LOOP, data, char_after, work_after, region, START+offset),
                    "nondeterministic revival observation")
                rows.append(dict(offset=offset, **row))
        results[label] = dict(timer=timer, death=death, revival=rows,
                              comparison=summarize(timer, death, rows))
    return dict(carrier_sha256=native.EXE_EXPECTED_SHA, function_hashes=HASHES,
                observations=results, controlled_clock=True,
                synthetic_character_work=True, notification_stubs=True,
                actual_battle_run=False, movement_run=False, guard_clearance_verified=False,
                production_handler_enabled=False, original_files_modified=False, save_modified=False)
