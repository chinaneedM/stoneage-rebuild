"""Bounded offline facing test of four pinned PC routines.

Never load a server process. Read synthetic actor fields only, suppress work
writes, stop at the first boundary after the facing checks. Coordinates in
the test come from the independent walk receipt. No player state is changed.
"""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1] / "research/recovered"
WALK = ROOT / "STONEAGE-MAP-WORLD-ACCESS-EVIDENCE-CI-20261220.json"
CHAR = ROOT / "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
TALK = "_NPC_WarpManTalked"
ISSUE = "_NPC_ExChangeManTalked"
BOTH = "_NPC_Util_isFaceToFace"
ONE = "_NPC_Util_isFaceToChara"
COORD = "_CHAR_getCoordinationDir"
PINS = {
    TALK: (4875904, 427, "c95a46051a155fa3ca07a6f28a160c663e51d47a8dad906fb7451f8f1e89a02b"),
    ISSUE: (4924304, 87, "1963c6f6464d755107081cb040fbd31eae02dc50fe075e294420d6d07603865e"),
    BOTH: (4774000, 152, "f1c1057c17c766c2c7dcda0a52620bee9828ecb16a7c8f1e6eb0c62431790474"),
    ONE: (4774528, 104, "c0c1f4a3c2a6bdd19bf166b242539310f059cdf8bcf8aacf80d79a09d881ecdb"),
}
# Offsets of the post-check continuation and the refusal epilogue, from #980.
STOPS = {TALK: (154, 85), ISSUE: (93, 44)}
NPC, PERSON = 17, 29


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, digest):
    raw = path.read_bytes()
    require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == digest, "receipt identity drift")
    return json.loads(raw)


def positions():
    walk = pinned(WALK, "db6a36018fa76bbc7dcdcd2a26527c9c5d924381")["gate_walk"]
    rows = pinned(CHAR, "a088b61a3212f7049e7793f587123ffb29bebad7")["create_rows"]
    result = []
    for gate in walk["gates"]:
        f, x, y = gate["point"]
        source, = (r for r in rows if (r[0], r[1]) == (gate["create"], gate["create_ordinal"]))
        require(source[5] == f and source[7] == [x, y, x, y] and source[10] in range(8)
                and [gate["script"], "EXACT_SAME_NPC_SUBTREE_PATH", gate["script_sha256"]] in source[15],
                "gate source mismatch")
        for row in walk["rows"]:
            if row["origin"][0] != f:
                continue
            approach = row["closest"] if "closest" in row else row["approach"]
            cell = approach.get("standing_cell", approach.get("adjacent"))
            require(cell[0] == f and approach["independent_replay_verified"] is True
                    and approach["independent_disk_reopen_verified"] is True, "unverified approach")
            result.append((row["origin"], (f, x, y, source[10]), tuple(cell)))
    require(len(result) == len({tuple(r[0]) for r in result}) == 7, "arrival coverage")
    return result


def traces(functions):
    selected = {}
    for name, expected in PINS.items():
        fn, = (v for v in functions if v["symbol"] == name)
        ins = fn["instructions"]
        digest = sha256(json.dumps(ins, separators=(",", ":")).encode()).hexdigest()
        require((fn["va"], len(ins), digest) == expected and len(dict(ins)) == len(ins),
                "function fingerprint mismatch " + name)
        selected[name] = fn
    return selected


def matrix(sample):
    """Exhaust both role directions for three distances. Report discrepancies."""
    from tools.stoneage_map_world_chatroom_approach import front_cell

    results = {}
    for caller in STOPS:
        summary = []
        for distance in (1, 2, 3):
            counts = Counter()
            deviations = []
            for bearing in range(8):
                # The shared ray helper intentionally rejects distances over two.
                # Scale the one-cell vector only for these diagnostic test points.
                dx, dy = front_cell(dict(xy=(0, 0), direction=bearing), 1)
                x, y = 30 + dx * distance, 20 + dy * distance
                for npc_dir in range(8):
                    for person_dir in range(8):
                        actual = sample(caller, (811, 30, 20, npc_dir), (811, x, y, person_dir))
                        counts[actual] += 1
                        # The reference ray is a hypothesis, not used to drive the compiled test.
                        toward = (person_dir - bearing) % 8 == 4
                        ref = "mutual" if toward and npc_dir == bearing and distance <= 2 else (
                            "single" if toward and distance == 1 else "refused")
                        if actual != ref:
                            deviations.append([bearing, npc_dir, person_dir, ref, actual])
            summary.append(dict(distance=distance, counts=dict(counts), cases=sum(counts.values()),
                                disagreement_count=len(deviations), first_disagreements=deviations[:4]))
        results[caller] = summary
    return results


def inspect(exe):
    from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE, Uc
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
    from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
    from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly
    from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA

    data = exe.read_bytes()
    require(len(data) == 1897867 and sha256(data).hexdigest() == EXE_EXPECTED_SHA, "wrong PC input")
    listing = subprocess.check_output(["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(exe)],
                                      text=True, errors="replace", timeout=60)
    functions = parse_disassembly(listing)
    code = traces(functions)
    names = {f["va"]: f["symbol"] for f in functions}
    allowed = {a for f in code.values() for a, _ in f["instructions"]}
    helper_counts = {}
    # The original caller reserves its large frame via the compiler's stack
    # probe. Let that exact helper run on the isolated stack, with no shortcut.
    for symbol in (COORD, "_CHAR_getDXDY", "_CHAR_getDX", "_CHAR_getDY", "___chkstk"):
        found = [f for f in functions if f["symbol"] == symbol]
        require(len(found) <= 1, "ambiguous geometry function")
        if found:
            ins = found[0]["instructions"]
            allowed.update(a for a, _ in ins)
            helper_counts[symbol] = len(ins)
    require({COORD, "___chkstk"} <= helper_counts.keys(), "missing direction or stack helper")
    # objdump splits the compiler loop and its tail at local labels.
    chk, = (f["va"] for f in functions if f["symbol"] == "___chkstk")
    for f in functions:
        if f["symbol"] in {"probe", "done", "last"} and chk < f["va"] < chk + 128:
            require(all(chk < a < chk + 128 and not op.startswith("call")
                        for a, op in f["instructions"]), "stack probe label bounds")
            allowed.update(a for a, _ in f["instructions"])
    base, pieces = sections(data)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    size = max(rva + n for _, rva, n, _, _ in pieces)
    cpu.mem_map(base, (size + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    for _, rva, n, ptr, _ in pieces:
        if n:
            cpu.mem_write(base + rva, data[ptr:ptr+n])
    scratch = 0x20000000
    stack = scratch + 0x10000
    cpu.mem_map(scratch, 0x11000, UC_PROT_READ | UC_PROT_WRITE)
    context = cpu.context_save()
    state = {}
    reads, calls, writes = Counter(), Counter(), Counter()

    def visit(uc, pc, size, user):
        if pc in state["stops"]:
            state["outcome"] = ("refused" if pc == state["stops"][1] else
                                "single" if state["single"] else "mutual")
            uc.emu_stop()
            return
        name = names.get(pc)
        sp = uc.reg_read(UC_X86_REG_ESP)
        if name in ("_CHAR_getInt", "__CHAR_setWorkInt"):
            ret, who, field = struct.unpack("<III", uc.mem_read(sp, 12))
            if name == "_CHAR_getInt":
                require(who in state["actors"] and field in state["actors"][who],
                        f"unmodeled actor field {field}")
                result = state["actors"][who][field]
                reads[("person" if who == PERSON else "npc") + "_" + str(field)] += 1
            else:
                writes["suppressed_work_writes"] += 1
                result = 1
            uc.reg_write(UC_X86_REG_EAX, result)
            uc.reg_write(UC_X86_REG_ESP, sp + 4)
            uc.reg_write(UC_X86_REG_EIP, ret)
            return
        require(pc in allowed, "outside facing scope " + str(name or "unknown"))
        if name in (BOTH, ONE):
            args = struct.unpack("<III", uc.mem_read(sp + 4, 12))
            require(args == ((NPC, PERSON, 2) if name == BOTH else (PERSON, NPC, 1)),
                    "caller argument order changed")
            state["single"] = name == ONE
        if name in helper_counts or name in (BOTH, ONE):
            calls[name] += 1

    cpu.hook_add(UC_HOOK_CODE, visit)

    def fields(pos, kind):
        f, x, y, d = pos
        return {4: f, 5: x, 6: y, 7: d, 54: kind}

    def sample(caller, site, other, kind=1):
        entry = PINS[caller][0]
        state.clear()
        state.update(stops=tuple(entry + q for q in STOPS[caller]), single=False,
                     actors={NPC: fields(site, 2), PERSON: fields(other, kind)})
        cpu.context_restore(context)
        cpu.mem_write(stack - 16384, bytes(16384))
        cpu.mem_write(stack, struct.pack("<IIIII", 0, NPC, PERSON, 0, 0))
        cpu.reg_write(UC_X86_REG_ESP, stack)
        cpu.emu_start(entry, 0, count=1800)
        require("outcome" in state, "missing facing boundary")
        return state["outcome"]

    observed = []
    for origin, site, cell in positions():
        outcomes = [sample(TALK, site, (*cell, d)) for d in range(8)]
        observed.append(dict(origin=origin, gate=list(site), standing_cell=list(cell), by_direction=outcomes))
    controls = {}
    for symbol in STOPS:
        site = (811, 30, 20, 4)
        controls[symbol] = dict(other_floor=sample(symbol, site, (851, 30, 21, 0)),
                                same_cell=sample(symbol, site, (811, 30, 20, 0)),
                                different_kind=sample(symbol, site, (811, 30, 21, 0), 2))
    grid = matrix(sample)
    return dict(schema="stoneage.map-world.facing-probe.r1", observed=observed, controls=controls,
                grid=grid, helper_counts=helper_counts, calls=dict(calls), reads=dict(reads),
                stubs=dict(writes), exe_sha256=EXE_EXPECTED_SHA, full_trace_pins_checked=len(PINS),
                emulator_only=True, real_actor_state=False, native_process_started=False,
                dialogue_dispatched=False, ticket_issued=False, conditional_transfers=0,
                new_active_edges=0, raw_assets_published=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    print(json.dumps(inspect(parser.parse_args().exe), sort_keys=True))
