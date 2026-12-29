"""Original guard encounter and confirmation boundaries, never a battle run.

Run only pinned original control flow and pure parser helpers. Supply explicit
synthetic character/work, empty battle list and inert text preparation. Stop
before the network window or BattleIn call. No source text is exported.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_station_three_five_native as native
from tools import stoneage_quest_three_five_init as init
from tools import stoneage_quest_request_crossing as crossing
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, PERSON, RAM, SIZE, STACK, END, Probe, digest, symbols
from tools.stoneage_transport_usage_probe import merge_file

ENCOUNT = "_NPC_NPCEnemy_Encount"
WINDOW = "_NPC_NPCEnemyWindowTalked"
BATTLE = "_NPC_NPCEnemy_BattleIn"
SEND = "_lssproto_WN_send"
HASHES = {
    ENCOUNT: "b46149502f15f57c247967cdadd999426da5c661efe81fb8d63855fdba301549",
    WINDOW: "e0f8a62305bd5abed6f825c3a5023647a8babc41a22c111554d8cc89a4a5f6b3",
}
IMAGE = 100401
KEYS = frozenset(("deniedmsg", "item", "noitem", "B_evend", "B_evnow", "alreadymsg",
                  *(f"askbattlemsg{i}" for i in range(1, 7))))
SELECTS = (0, 1, 2, 3, 4, 8, 12, 16, 32, 64, 128)


def without_prompt(arg):
    tokens = arg.split(b"|")
    candidates = [s for s in tokens if s.startswith(b"askbattlemsg1:")]
    require(len(candidates) == 1 and len(candidates[0]) > len(b"askbattlemsg1:"),
            "original prompt operand missing")
    return b"|".join(s for s in tokens if s != candidates[0])


class _Encounter(native._Parser):
    def __init__(self, raw, funcs):
        self.native_functions = (native.PURE | {init.STRING, ENCOUNT, WINDOW}) & {
            f["symbol"] for f in funcs}
        require({ENCOUNT, WINDOW, init.STRING} <= self.native_functions,
                "original encounter functions unavailable")
        for name, expected in HASHES.items():
            original, = [f for f in funcs if f["symbol"] == name]
            require(digest(original["instructions"]) == expected, "different encounter function")
        Probe.__init__(self, raw, funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self._write_boundary)
        self.frame_sizes = {}
        self.window_tail_jump = False
        for f in funcs:
            if f["symbol"] not in self.native_functions:
                continue
            ins = f["instructions"]
            if f["symbol"] == WINDOW:
                self.window_tail_jump = any(op.startswith("jmp") and op.endswith("<"+BATTLE+">") for _,op in ins)
            for i, (_, op) in enumerate(ins):
                if i and i+1 < len(ins) and op.startswith("call") and op.endswith("<___chkstk>"):
                    m = re.fullmatch(r"mov\s+eax,\s*0x([0-9a-fA-F]+)", ins[i-1][1])
                    if m:
                        self.frame_sizes[ins[i+1][0]] = int(m[1], 16)

    def _write_boundary(self, cpu, access, address, size, value, user):
        require(RAM <= address and address + size <= RAM+SIZE,
                "encounter write outside scratch")

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name:
            self.last = name if re.fullmatch(r"[A-Za-z0-9_@$?.]+", name) else "unknown_symbol"
        if pc in self.allowed and name == init.STRING:
            _, _, key_ptr = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp), 12))
            key = self.string(key_ptr).decode("ascii", "strict")
            require(key in KEYS, "unreviewed guard key")
            self.key_reads.append(key)
        if name == "___chkstk" and pc not in self.allowed:
            sp = cpu.reg_read(self.sp)
            ret, = struct.unpack("<I", cpu.mem_read(sp, 4))
            length = cpu.reg_read(self.ax)
            self.stack_frames.append(length)
            require(ret in self.allowed and 0 < length
                    and (length < 65536 or self.frame_sizes.get(ret) == length)
                    and sp-length > RAM+4096, "unreviewed encounter frame")
            self.hooks[name] += 1
            cpu.reg_write(self.ax, 0)
            cpu.reg_write(self.sp, sp-length+4)
            cpu.reg_write(self.ip, ret)
            return
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self, cpu, pc, size, user)
        if name in ("___getreent", "_fwrite", "_fprintf"):
            return Probe.visit(self, cpu, pc, size, user)
        ret, a, b, c, d, e, f = struct.unpack("<7I", cpu.mem_read(cpu.reg_read(self.sp), 28))
        tail = (name == BATTLE and self.active_entry == WINDOW and self.window_tail_jump
                and ret == END and cpu.reg_read(self.sp) == STACK)
        if name == BATTLE:
            self.battle_boundary_shape = dict(native_return=ret in self.allowed,
                                              pinned_window_tail_jump=self.window_tail_jump,
                                              top_level_return=ret == END,
                                              original_stack=cpu.reg_read(self.sp) == STACK,
                                              expected_pair=(a,b)==(NPC,PERSON))
        require(ret in self.allowed or tail, "unexpected encounter caller")
        if name == "_getBattlenum":
            result = 0
        elif name == "_CHAR_getInt":
            require(a == NPC and b == 1, "unreviewed image read")
            self.image_reads += 1
            result = self.image
        elif name == "__CHAR_getWorkInt":
            require(c in (NPC, PERSON) and d < 1024, "unreviewed encounter work read")
            self.work_reads.append([c, d])
            result = self.work.get((c, d), 0)
        elif name == "_NPC_Util_GetArgStr":
            require(a == NPC and len(self.script) < c, "argument extent")
            self.write(b, self.script + b"\0")
            result = b
        elif name == "_CHAR_talkToCliAndParty":
            require((a, b) == (PERSON, NPC) and bool(self.string(c)), "unexpected denial message")
            self.denials += 1
            result = 0
        elif name == "_snprintf":
            fmt = self.string(c)
            require(0 < b <= 256 and (fmt == b"askbattlemsg1"
                    or (fmt == b"askbattlemsg%d" and 2 <= d <= 6)),
                    "unreviewed prompt format")
            data = fmt if fmt == b"askbattlemsg1" else fmt % d
            require(len(data) < b, "prompt key extent")
            self.write(a, data + b"\0")
            result = len(data)
        elif name == "_getfdFromCharaIndex":
            require(a == PERSON, "unexpected synthetic connection")
            result = 1
        elif name == "_makeEscapeString":
            # The actual parser has supplied a nonempty prompt. Encoding is
            # deliberately replaced with an inert token; no text is sent.
            require(0 < len(self.string(a)) < 4096 and 16 <= c <= 4096,
                    "unexpected prompt text extent")
            self.write(b, b"isolated\0")
            result = b
        elif name == SEND:
            require(a == 1 and self.string(f) == b"isolated", "unexpected window arguments")
            self.window_args = [a, b, c, d, e]
            self.boundary = "before_window_send"
            cpu.emu_stop()
            return
        elif name == BATTLE:
            require((a, b) == (NPC, PERSON), "unexpected BattleIn arguments")
            self.battle_entry = True
            self.boundary = "before_battle_entry"
            cpu.emu_stop()
            return
        else:
            # In particular no inventory, event flag, real battle, packet,
            # or live NPC operation is allowed to run or be guessed.
            raise native._Boundary(self.last)
        self.hooks[name] += 1
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip, ret)

    def measure(self, arg, work, image, entry, inputs):
        from unicorn import UcError
        require(entry in HASHES and image in (0, IMAGE), "unreviewed encounter fixture")
        self.reset(arg, {})
        self.work = {(NPC,k):v for k,v in work.items()}
        self.image, self.last = image, entry
        self.active_entry = entry
        self.battle_boundary_shape = None
        self.key_reads, self.work_reads, self.stack_frames = [], [], []
        self.denials, self.image_reads = 0, 0
        self.window_args, self.battle_entry = None, False
        self.results = {init.STRING: []}
        status, returned = "returned", None
        try:
            self.invoke(entry, *inputs)
            status = self.boundary
            if status == "return" and entry == ENCOUNT:
                returned = self.cpu.reg_read(self.ax)
        except native._Boundary as exc:
            status = "unmeasured_external_boundary:" + str(exc)
        except UcError:
            status = "unmeasured_cpu_boundary:" + self.last
        except (ValueError, UnicodeError):
            status = "unmeasured_contract_boundary:" + self.last
        reads = [[key, bool(value)] for key,value in zip(
            self.key_reads, self.results[init.STRING])]
        return dict(status=status, result=returned, parser_reads=reads,
                    stack_frames=self.stack_frames, work_reads=self.work_reads,
                    image_reads=self.image_reads, denial_notifications=self.denials,
                    window_args=self.window_args, battle_entry_boundary=self.battle_entry,
                    battle_boundary_shape=self.battle_boundary_shape)


def summarize(rows, replies):
    by = {r["case"]: r for r in rows}
    require(len(by) == len(rows) and set(by) == {
        "visible_walk", "visible_talk", "hidden_walk", "hidden_talk",
        "talk_only_walk", "talk_only_talk", "walk_only_walk", "walk_only_talk",
        "no_prompt_walk"}, "incomplete encounter matrix")
    def prompt(label):
        r = by[label]
        return (r["status"] == "before_window_send" and r["window_args"] is not None
                and ["askbattlemsg1", True] in r["parser_reads"] and not r["battle_entry_boundary"])
    def denied(label):
        r = by[label]
        return r["status"] == "return" and r["result"] == 0 and r["window_args"] is None and not r["battle_entry_boundary"]
    original_prompt = prompt("visible_walk") and prompt("visible_talk")
    hidden_denied = denied("hidden_walk") and denied("hidden_talk")
    trigger_controls = (denied("talk_only_walk") and prompt("talk_only_talk")
                        and prompt("walk_only_walk") and denied("walk_only_talk"))
    no_prompt = by["no_prompt_walk"]["status"] == "before_battle_entry" and by["no_prompt_walk"]["battle_entry_boundary"]
    accepted = [r["select"] for r in replies if r["matching_sequence"]
                and r["status"] == "before_battle_entry" and r["battle_entry_boundary"]]
    mismatched = [r for r in replies if not r["matching_sequence"]]
    expected_reply_count = len(SELECTS)*2
    replies_complete = (len(replies) == expected_reply_count
                        and all(r["status"] in ("return", "before_battle_entry") for r in replies)
                        and len(accepted) == 1 and len(mismatched) == len(SELECTS)
                        and all(r["status"] == "return" and not r["battle_entry_boundary"] for r in mismatched)
                        and all((r["status"] == "before_battle_entry") == r["battle_entry_boundary"] for r in replies))
    return dict(original_visible_both_prompt_boundaries=original_prompt,
                hidden_both_return_zero=hidden_denied, trigger_controls_verified=trigger_controls,
                no_prompt_direct_entry_boundary=no_prompt,
                reply_matrix_complete=replies_complete,
                battle_entry_selection=accepted[0] if replies_complete else None,
                actual_network_send=False, actual_battle_run=False, live_guard_clearance_verified=False)


def private_check(root):
    root = Path(root).resolve()
    crossing.private_check(root)
    raw = checked(root, "gmsv.exe", (1897867, native.EXE_EXPECTED_SHA))
    arg = merge_file(root / "data/npc" / crossing.ARG)
    ids, = [s.removeprefix(b"enemyno:") for s in arg.split(b"|") if s.startswith(b"enemyno:")]
    funcs = symbols(raw)
    seed = init._Init(raw, funcs, [int(x) for x in ids.split(b",")]).measure_init(arg)
    require(seed["status"] == "returned" and seed["result"] == 1, "original init predecessor unmeasured")
    work = dict(seed["work_writes"])
    require(work.get(83) == 2 and work.get(84) == 0 and work.get(88) == 0,
            "different source-bound guard work")
    probe = _Encounter(raw, funcs)
    controls = (("visible_walk", 2, IMAGE, 0, arg), ("visible_talk", 2, IMAGE, 1, arg),
                ("hidden_walk", 2, 0, 0, arg), ("hidden_talk", 2, 0, 1, arg),
                ("talk_only_walk", 1, IMAGE, 0, arg), ("talk_only_talk", 1, IMAGE, 1, arg),
                ("walk_only_walk", 0, IMAGE, 0, arg), ("walk_only_talk", 0, IMAGE, 1, arg),
                ("no_prompt_walk", 2, IMAGE, 0, without_prompt(arg)))
    rows = []
    for label, entype, image, mode, data in controls:
        values = dict(work)
        values[83] = entype
        result = probe.measure(data, values, image, ENCOUNT, (NPC, PERSON, mode))
        require(result == probe.measure(data, values, image, ENCOUNT, (NPC, PERSON, mode)),
                "nondeterministic encounter observation")
        rows.append(dict(case=label, entype=entype, image_visible=bool(image), mode=mode, **result))
    replies = []
    window = rows[0]["window_args"]
    if rows[0]["status"] == "before_window_send" and window is not None:
        seq = window[3]
        for matching in (True, False):
            for select in SELECTS:
                inputs = (NPC, PERSON, seq if matching else seq+1, select, 0)
                result = probe.measure(arg, work, IMAGE, WINDOW, inputs)
                require(result == probe.measure(arg, work, IMAGE, WINDOW, inputs),
                        "nondeterministic reply observation")
                replies.append(dict(matching_sequence=matching, select=select, **result))
    return dict(carrier_sha256=native.EXE_EXPECTED_SHA, function_hashes=HASHES,
                encounter_rows=rows, reply_rows=replies, comparison=summarize(rows, replies),
                synthetic_empty_battle_list=True, synthetic_character_work=True,
                synthetic_connection_and_encoding=True,
                network_send=False, battle_run=False, production_handler_enabled=False,
                movement_run=False, save_modified=False, source_text_exported=False)
