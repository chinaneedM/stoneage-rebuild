"""Original NPCEnemy init with isolated character, enemy and map stubs.

No process entry, file I/O inside the CPU, live NPC, battle, death callback,
movement, revival or production admission. Numeric effects only.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_station_three_five_native as native
from tools import stoneage_quest_request_crossing as crossing
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC, RAM, SIZE, Probe, digest, symbols
from tools.stoneage_transport_usage_probe import merge_file

INIT = "_NPC_NPCEnemyInit"
STRING = "_NPC_Util_GetStrFromStrWithDelim"
INIT_HASH = "966ed4e80db5c66f333636b06107cb34c92dba75449610ccb25bffa3d7c67df6"
OBSERVED_KEYS = frozenset(("sktype", "enemyno", "steal", "item", "gym", "dieact",
                           "warpfl", "warpx", "warpy", "entype", "onebattle", "time"))


def variants(arg):
    tokens = arg.split(b"|")
    for key in (b"dieact:0", b"entype:2", b"time=60"):
        require(tokens.count(key) == 1, "different original initialization operand")
    def change(old, new):
        return b"|".join(new if s == old else s for s in tokens if s != old or new is not None)
    return (("original", arg), ("dieact_1", change(b"dieact:0", b"dieact:1")),
            ("timer_61", change(b"time=60", b"time=61")),
            ("timer_absent", change(b"time=60", None)),
            ("entype_1", change(b"entype:2", b"entype:1")))


class _Init(native._Parser):
    def __init__(self, raw, funcs, enemy_ids):
        self.native_functions = (native.PURE | {INIT, STRING}) & {f["symbol"] for f in funcs}
        require({INIT, native.ENTRY, STRING} <= self.native_functions, "missing original init helpers")
        original, = [f for f in funcs if f["symbol"] == INIT]
        require(digest(original["instructions"]) == INIT_HASH, "different original init body")
        Probe.__init__(self, raw, funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.check_write)
        self.enemy_ids = tuple(enemy_ids)
        require(len(set(enemy_ids)) == len(enemy_ids) == 2, "different original enemy id shape")

    def check_write(self, cpu, access, address, size, value, user):
        require(RAM <= address and address + size <= RAM + SIZE, "init write outside scratch")

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name:
            self.last_symbol = name if re.fullmatch(r"[A-Za-z0-9_@$?.]+", name) else "unknown_symbol"
        if pc in self.allowed and name in (native.ENTRY, STRING):
            _, _, key = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp), 12))
            key = self.string(key).decode("ascii", "strict")
            require(key in OBSERVED_KEYS, "unmeasured initialization key")
            self.key_reads.append([name == native.ENTRY, key])
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self, cpu, pc, size, user)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(self.sp), 24))
        require(ret in self.allowed, "unexpected init return")
        if name == "_NPC_Util_GetArgStr":
            require(a == NPC and len(self.script) < c, "init argument extent")
            self.write(b, self.script + b"\0")
            result = b
        elif name == "_ENEMY_getEnemyArrayFromId":
            require(a in self.enemy_ids, "unexpected enemy id lookup")
            self.lookups.append(a)
            result = 1 + self.enemy_ids.index(a)
        elif name == "_ENEMY_CHECKINDEX":
            require(a in (1, 2), "unexpected enemy index ABI")
            self.checked_indices.append(a)
            result = 1
        elif name == "_CHAR_getInt":
            require(a == NPC and b < 1024, "unexpected character read")
            self.character_reads.append(b)
            # Fixed synthetic base image, not a live CHAR memory access.
            result = 100401
        elif name == "__CHAR_setInt":
            require(c == NPC and d < 1024, "unexpected character write")
            self.character_writes.append([d, e])
            result = 1
        elif name in ("__CHAR_getWorkInt", "__CHAR_setWorkInt"):
            require(c == NPC and d < 1024, "unexpected work field")
            if name == "__CHAR_setWorkInt":
                self.work_writes.append([d, e])
                self.work[c, d] = e
                result = 1
            else:
                result = self.work.get((c, d), 0)
        elif name == "_MAP_IsValidCoordinate":
            require((a, b, c) == (100, 472, 293), "unexpected coordinate check")
            self.coordinate_checks.append([a,b,c])
            result = 1
        else:
            raise native._Boundary(name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+", name)
                                   else "unknown_address")
        self.hooks[name] += 1
        cpu.reg_write(self.ax, result & 0xffffffff)
        cpu.reg_write(self.sp, cpu.reg_read(self.sp) + 4)
        cpu.reg_write(self.ip, ret)

    def measure_init(self, arg):
        from unicorn import UcError
        self.reset(arg, {})
        self.key_reads, self.lookups, self.checked_indices = [], [], []
        self.character_reads, self.character_writes, self.work_writes = [], [], []
        self.coordinate_checks, self.last_symbol = [], INIT
        status = "returned"
        try:
            self.invoke(INIT, NPC)
            require(self.boundary == "return", "init did not return")
            result = self.cpu.reg_read(self.ax)
        except native._Boundary as exc:
            status, result = "unmeasured_external_boundary:" + str(exc), None
        except UcError:
            status, result = "unmeasured_cpu_boundary:" + self.last_symbol, None
        except (ValueError, UnicodeError):
            status, result = "unmeasured_contract_boundary:" + self.last_symbol, None
        return dict(status=status, result=result, keys=self.key_reads, work_writes=self.work_writes,
                    character_reads=self.character_reads, character_writes=self.character_writes,
                    enemy_lookups=len(self.lookups), enemy_checks=len(self.checked_indices),
                    coordinate_checks=self.coordinate_checks)


def compare(rows):
    """Distinguish actual init observation from controls without assigning opaque field names."""
    require(tuple(rows) == ("original", "dieact_1", "timer_61", "timer_absent", "entype_1"),
            "incomplete init controls")
    base = rows["original"]
    def changes(label):
        a, b = dict(base["work_writes"]), dict(rows[label]["work_writes"])
        return [[k, a.get(k), b.get(k)] for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    completed = all(v["status"] == "returned" and v["result"] == 1 for v in rows.values())
    return dict(all_controls_returned=completed,
                original_coordinate_validation_called=bool(base["coordinate_checks"]),
                dieact_control_coordinate_validation_called=bool(rows["dieact_1"]["coordinate_checks"]),
                field_differences={label: changes(label) for label in rows if label != "original"} if completed else {},
                original_initialization_with_stubs=base["status"] == "returned" and base["result"] == 1,
                live_npc_initialized=False, native_guard_clearance_verified=False)


def private_check(root):
    root = Path(root).resolve()
    crossing.private_check(root)
    raw = checked(root, "gmsv.exe", (1897867, native.EXE_EXPECTED_SHA))
    arg = merge_file(root / "data/npc" / crossing.ARG)
    fields = [s.removeprefix(b"enemyno:") for s in arg.split(b"|") if s.startswith(b"enemyno:")]
    require(len(fields) == 1, "missing enemy list")
    ids = [int(n) for n in fields[0].split(b",")]
    probe = _Init(raw, symbols(raw), ids)
    rows = {label: probe.measure_init(data) for label,data in variants(arg)}
    require(rows == {label: probe.measure_init(data) for label,data in variants(arg)},
            "nondeterministic init observation")
    return dict(carrier_sha256=native.EXE_EXPECTED_SHA, init_sha256=INIT_HASH,
                observations=rows, comparison=compare(rows), synthetic_enemy_index_validation=True,
                synthetic_character_work=True, synthetic_map_validation=True,
                original_files_modified=False, battle_run=False, movement_run=False, save_modified=False)
