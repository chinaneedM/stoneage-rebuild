"""Check a PC clock helper in isolation. No live Warp or system clock is used."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

from tools import stoneage_quest_request_timed as timed
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CLOCK-20261225.json"
BLOB = "fd28cff97d70b716a589b24b81948045977719fd"
LABELS = ("N", "M", "A")
START = 1700000000
DAY = 5400
UNITS = 1024


def _probe(raw, clock):
    """Use the project's pinned clock routines and just two controlled callbacks.

    All time inputs go into a disposable emulator's memory. The working
    field is provided by the caller, never read from a player or live NPC.
    """
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP

    base, rows = clock.sections(raw)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    extent = max(rva + size for _, rva, size, _, _ in rows)
    cpu.mem_map(base, (extent + 4095) & ~4095)
    for _, rva, size, ptr, _ in rows:
        if size:
            cpu.mem_write(base + rva, raw[ptr:ptr + size])
    scratch = 0x20000000
    cpu.mem_map(scratch, 0x10000)
    data, stack, sentinel = scratch + 0x1000, scratch + 0x8000, scratch + 0xf000
    entry = clock.TRACE_PINS["NPC_TimeWarpCheck"][0]
    actor, field = 2, -1
    text = b""
    seen = []

    def callback(emu, pc, size, user):
        if (entry <= pc < entry + 0xd0 or clock.CONVERT <= pc < clock.PHASE + 0x60):
            return
        sp = emu.reg_read(UC_X86_REG_ESP)
        ret, a, b, c, d = struct.unpack("<5I", emu.mem_read(sp, 20))
        require(entry <= ret < entry + 0xd0, "unexpected clock caller")
        if pc == 0x55b130:  # bounded one-letter search
            require(a == data and b in clock.TOKEN_ADDRESSES and
                    bytes(emu.mem_read(a, len(text) + 1)) == text + b"\0", "token inputs")
            ix = clock.TOKEN_ADDRESSES.index(b)
            seen.append(ix)
            at = text.find(LABELS[ix].encode())
            result = 0 if at < 0 else a + at
        elif pc == 0x42ddc0:  # controlled read of NPC field 76
            require((c, d) == (actor, 76), "unexpected clock field")
            seen.append(76)
            result = field & 0xffffffff
        else:
            raise ValueError("unexpected clock call")
        emu.reg_write(UC_X86_REG_EAX, result)
        emu.reg_write(UC_X86_REG_ESP, sp + 4)
        emu.reg_write(UC_X86_REG_EIP, ret)

    cpu.hook_add(UC_HOOK_CODE, callback)

    def run(second, arg, stored, mode):
        nonlocal field, text
        field, text = stored, arg.encode("ascii")
        seen.clear()
        cpu.mem_write(data, text + b"\0")
        cpu.mem_write(0x6bf390, struct.pack("<I", second))
        cpu.mem_write(stack, struct.pack("<4I", sentinel, actor, data, mode))
        cpu.reg_write(UC_X86_REG_ESP, stack)
        cpu.reg_write(UC_X86_REG_EAX, 0xdead)
        cpu.emu_start(entry, sentinel, count=450)
        require(cpu.reg_read(UC_X86_REG_EIP) == sentinel, "helper failed to return")
        value = cpu.reg_read(UC_X86_REG_EAX)
        value = -1 if value == 0xffffffff else value
        require(value in (-1, 0, 1, 2, 3), "helper value")
        return [value, list(seen)]
    return run


def measure(run, scope):
    examples = [("|".join(map(str, row["target"])) + "|" + row["tail"]) for row in scope["timed"]]
    examples += ["|".join(map(str, row["target"])) for row in scope["returns"]]
    examples += ["", "n", "m", "a", "AM", "AN", "MN", "AMN"]
    decoded = [run(START, s, -1, 0) for s in examples]
    comparisons = []
    for offset in range(DAY):
        row = []
        for field in (-1, 0, 1, 2, 3):
            value, calls = run(START + offset, "", field, 1)
            require(calls == [76], "field-read count")
            row.append(value)
        comparisons.append(row)
    return dict(decode=decoded, comparison_sha256=digest(comparisons),
                counts=[sum(row[i] >= 0 for row in comparisons) for i in range(5)],
                invalid_mode=run(START, "N", 2, 2))


def private_check(root):
    from tools import stoneage_recovered25_clock_phase_replay as clock
    exe = Path(root) / "gmsv.exe"
    raw = exe.read_bytes()
    require(len(raw) == 1897867 and sha256(raw).hexdigest() == EXE_EXPECTED_SHA, "clock source identity")
    source = timed.private_check(root)
    require(digest(source) == digest(timed.source_scope()), "timed sources")
    decoded = subprocess.check_output(["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(exe)],
                                      text=True, errors="replace")
    previous = clock.replay(raw, decoded)
    require(previous["token_literal_order"] == list(LABELS) and previous["exe_sha256"] == EXE_EXPECTED_SHA,
            "clock literal order")
    return dict(clock=previous, helper=measure(_probe(raw, clock), source))


CLOCK_DIGEST = "a53d05806505e050e7c5fb1efaacfa64cf30f48c243e2acf1efe7b2fb9c77cf6"
RANGES = ((0, 200, 2), (201, 300, 3), (301, 700, 0), (701, 930, 1), (931, 1023, 2))
LIMITS = dict(native_warp_call=False, token_installed=False, actual_presence=False,
              player_clock_changed=False, live_transfer=False, new_edge=False)


def phase(unit):
    require(type(unit) is int and 0 <= unit < UNITS, "invalid phase unit")
    return next(p for start, end, p in RANGES if start <= unit <= end)


def _projection():
    # Same comparison epoch as the public clock test. The original clock
    # result is pinned independently for two consecutive periods.
    from tools.stoneage_recovered25_clock_phase_replay import descendant_clock
    outputs = []
    for t in range(START, START + DAY):
        p = phase(descendant_clock(t)[2])
        outputs.append([i if p == i else -1 for i in (-1, 0, 1, 2, 3)])
    return outputs


def collect(data):
    c, h = data["clock"], data["helper"]
    require(digest(c) == CLOCK_DIGEST and c["exe_sha256"] == EXE_EXPECTED_SHA
            and c["descendant_epoch_comparison_matches"] == DAY * 2
            and c["clock_fixture_start_unix"] == START and c["clock_periodicity"]["full_period_seconds"] == DAY
            and c["phase_intervals"] == [dict(first=a, last=b, phase=p) for a, b, p in RANGES],
            "clock comparison")
    scope = timed.source_scope()
    codes = [LABELS.index(r["tail"]) for r in scope["timed"]]
    # Three no-tail returns, an empty string, three lower-case letters, then
    # four mixed strings. Matching follows helper order, not string order.
    all_codes = codes + [-1] * 7 + [1, 0, 0, 0]
    expected = [[v, list(range(3 if v < 0 else v + 1))] for v in all_codes]
    output = _projection()
    counts = [sum(row[j] >= 0 for row in output) for j in range(5)]
    require(codes == [2, 1, 1, 1, 0] and digest(h) == digest(dict(
        decode=expected, comparison_sha256=digest(output), counts=counts, invalid_mode=[-1, []])),
        "unexpected clock helper result")
    require(counts == [0, 2109, 1213, 1550, 528], "sample counts")
    coverage = {}
    for target in (41, 42):
        # Multiple locations sharing a phase are alternatives, not extra time.
        phases = sorted({code for r, code in zip(scope["timed"], codes, strict=True)
                         if r["target"][0] == target})
        coverage[str(target)] = dict(codes=phases, matching_seconds=sum(counts[p + 1] for p in phases))
    return dict(schema="stoneage.quest.request-clock.r1", scope_sha256=digest(scope), observation=data,
                summary=dict(helper_token_cases=len(expected), comparison_cases=DAY * 5, invalid_modes=1,
                             seconds=DAY, coverage=coverage, unmatched_seconds=counts[-1]),
                limits=LIMITS)


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    require(digest(collect(report["observation"])) == digest(report), "clock evidence or scope")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified clock result")
    return report["summary"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(collect(private_check(args.root))))
    else:
        print(serialize(verify(load_report())))
