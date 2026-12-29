"""Read-only original PC guard executable screen and isolated numeric parser.

No NPC init, encounter, battle, movement, clock or revival callback is run.
Only derived addresses, hashes and numeric parser results leave the runner.
"""
from collections import Counter
from pathlib import Path
import re

from tools import stoneage_quest_request_crossing as crossing
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, SIZE, Probe, digest, symbols
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals
from tools.stoneage_transport_usage_probe import merge_file

ENTRY = "_NPC_Util_GetNumFromStrWithDelim"
KEYS = (b"entype", b"dieact", b"time", b"warpfl", b"warpx", b"warpy",
        b"onebattle", b"gym", b"askbattlemsg1")
PURE = frozenset((ENTRY, "_getStringFromIndexWithDelim_body",
    "_getStringFromIndexWithDelim", "_strcpysafe", "_textToInt",
    "_findNumberString", "_numstrIsKanji", "_decimalstrToInt", "_kanjistrToInt"))
STUBS = frozenset(("___chkstk", "_memset", "_strlen", "_strcpy",
                   "_strstr", "_strchr", "_strcmp", "_atoi"))
EXTRA = frozenset(("_CHAR_walk", "_CHAR_walk_move", "_EVENT_main",
                   "_NPC_Util_GetStrFromStrWithDelim"))


def screen(functions, literals):
    """Select original symbols and direct references, never export instructions."""
    selected = [f for f in functions if ("npcenemy" in f["symbol"].lower()
                or f["symbol"] in PURE | EXTRA)]
    require(len({f["symbol"] for f in selected}) == len(selected),
            "ambiguous original guard symbol")
    rows = []
    for f in selected:
        instructions = f["instructions"]
        require(instructions, "empty original function")
        calls = Counter()
        refs = Counter()
        for _, op in instructions:
            hit = re.search(r"<([^>]+)>$", op)
            if hit and op.startswith(("call", "jmp")):
                calls[hit[1]] += 1
            values = {int(v, 16) for v in re.findall(r"\b0x([0-9a-fA-F]+)\b", op)}
            for key, addresses in literals.items():
                if values.intersection(v["va"] for v in addresses):
                    refs[key] += 1
        rows.append(dict(symbol=f["symbol"], va=f["va"], instructions_count=len(instructions),
                         instruction_sha256=digest(instructions),
                         direct_targets=dict(sorted(calls.items())),
                         literal_references=dict(sorted(refs.items()))))
    return dict(functions=sorted(rows, key=lambda f: f["va"]),
                enemy_functions=sum("npcenemy" in f["symbol"].lower() for f in selected),
                numeric_entry_present=ENTRY in {f["symbol"] for f in selected},
                literal_counts={k: len(v) for k, v in literals.items()},
                dynamic_path_verified=False)


class _Boundary(Exception):
    pass


class _Parser(Probe):
    """Only pure parser symbols and bounded string stubs may execute."""

    def __init__(self, raw, funcs):
        self.native_functions = PURE & {f["symbol"] for f in funcs}
        require(ENTRY in self.native_functions, "missing original numeric parser")
        super().__init__(raw, funcs)
        from unicorn import UC_HOOK_MEM_WRITE

        def check_write(cpu, access, address, size, value, user):
            require(RAM <= address and address + size <= RAM + SIZE,
                    "parser write outside private scratch")
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, check_write)

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc not in self.allowed and name not in STUBS:
            raise _Boundary(name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+", name)
                            else "unknown_address")
        if name == "_atoi" and pc not in self.allowed:
            # A bounded standard-C stub, not a claim about game's token search.
            import struct
            ret, ptr = struct.unpack("<2I", cpu.mem_read(cpu.reg_read(self.sp), 8))
            require(ret in self.allowed, "unexpected atoi return")
            match = re.match(rb"\s*([+-]?[0-9]+)", self.string(ptr))
            self.hooks[name] += 1
            cpu.reg_write(self.ax, (int(match[1]) if match else 0) & 0xffffffff)
            cpu.reg_write(self.sp, cpu.reg_read(self.sp) + 4)
            cpu.reg_write(self.ip, ret)
            return
        super().visit(cpu, pc, size, user)

    def measure(self, data, key):
        require(0 < len(key) < 64 and len(data) < 32768 and b"\0" not in data,
                "numeric fixture extent")
        self.reset(b"", {})
        self.write(RAM + 1024, data + b"\0")
        self.write(RAM + 35000, key + b"\0")
        self.invoke(ENTRY, RAM + 1024, RAM + 35000)
        require(self.boundary == "return", "numeric helper did not return")
        value = self.cpu.reg_read(self.ax)
        return value if value < 0x80000000 else value - 0x100000000


def parser_observation(raw, funcs, arg):
    from unicorn import UcError
    if not any(f["symbol"] == ENTRY for f in funcs):
        return dict(status="missing_entry", completed=False)
    cases = (("equals", b"time=60", b"time"),
             ("colon", b"time:60", b"time"),
             ("missing", b"x:1", b"time"),
             ("prefixed", b"#warpfl:100", b"warpfl"),
             ("plain", b"warpfl:100", b"warpfl"))
    try:
        probe = _Parser(raw, funcs)
        values = {label: probe.measure(data, key) for label, data, key in cases}
        observed = {key.decode(): probe.measure(arg, key) for key in KEYS[:-1]}
        # Independent repeat of all numeric outputs, no private text in report.
        require(values == {label: probe.measure(data, key) for label, data, key in cases}
                and observed == {key.decode(): probe.measure(arg, key) for key in KEYS[:-1]},
                "nondeterministic original numeric helper")
        return dict(status="returned", completed=True, controls=values, original_fields=observed,
                    native_functions=sorted(probe.native_functions), standard_string_stubs=True,
                    full_npc_init_verified=False)
    except _Boundary as exc:
        return dict(status="unmeasured_external_boundary", completed=False,
                    boundary=str(exc), full_npc_init_verified=False)
    except UcError:
        return dict(status="unmeasured_cpu_boundary", completed=False, full_npc_init_verified=False)


def private_check(root):
    root = Path(root).resolve()
    source = crossing.private_check(root)
    require(source["source"] == [100, 472, 297] and source["destination"] is None
            and not any(source["limits"].values()), "different guard source")
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    arg = merge_file(root / "data/npc" / crossing.ARG)
    require(arg.split(b"|").count(b"time=60") == 1, "different merged timer operand")
    funcs = symbols(raw)
    image, parts = sections(raw)
    return dict(carrier_sha256=EXE_EXPECTED_SHA, guard_source_verified=True,
                native_screen=screen(funcs, locate_literals(raw, image, parts, KEYS)),
                numeric_parser=parser_observation(raw, funcs, arg),
                npc_initialized=False, movement_run=False, battle_run=False,
                native_guard_clearance_verified=False, save_modified=False)
