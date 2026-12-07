"""Read-only recovered25 PE table/absolute-reference preflight.

This is a source compatibility screen, not proof of the enemy reward routine.
No executable or raw table is emitted. An absent exact match does not exclude
other encodings or modified tables.
"""
import argparse
import hashlib
import json
from itertools import product
from pathlib import Path
import re
import struct
import subprocess

from tools.stoneage_recovered25_enemy_exp_runtime import (
    EXE_SHA256 as EXE_SHA, RANK_BONUSES, load_recovered25_enemy_exp_runtime,
)

HEADER_SHA = "c6a6e71dc61ac252d539c77fbf2016ad761a33033df1b7d5cc6f471cacc0c3a4"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_table(raw):
    body = re.search(rb"enemybaseexptbl\s*\[\s*\]\s*=\s*\{([^}]+)\}", raw)
    if body is None:
        raise ValueError("reference array absent")
    text = re.sub(rb"//[^\r\n]*|/\*.*?\*/", b"", body[1], flags=re.S)
    values = tuple(int(x) for x in text.split(b",") if x.strip())
    if len(values) != 200 or any(not 0 < v < 2**31 for v in values):
        raise ValueError("reference array shape drift")
    return values

def matches(data, needle):
    out, pos = [], 0
    while True:
        pos = data.find(needle, pos)
        if pos < 0:
            return out
        out.append(pos)
        pos += 1

def sections(data):
    if data[:2] != b"MZ":
        raise ValueError("not DOS/PE")
    pe, = struct.unpack_from("<I", data, 0x3c)
    if data[pe:pe+4] != b"PE\0\0":
        raise ValueError("not PE")
    machine, count = struct.unpack_from("<HH", data, pe+4)
    optsize, = struct.unpack_from("<H", data, pe+20)
    opt = pe+24
    magic, = struct.unpack_from("<H", data, opt)
    if machine != 0x14c or magic != 0x10b:
        raise ValueError("not expected x86 PE32")
    base, = struct.unpack_from("<I", data, opt+28)
    rows = []
    for i in range(count):
        off = opt+optsize+40*i
        name = data[off:off+8].rstrip(b"\0").decode("ascii")
        vsize, rva, rawsize, rawptr = struct.unpack_from("<IIII", data, off+8)
        flags, = struct.unpack_from("<I", data, off+36)
        if rawsize and rawptr+rawsize > len(data):
            raise ValueError("section exceeds file")
        rows.append((name, rva, rawsize, rawptr, flags))
    return base, rows

def scan(data, values, disassembly=""):
    base, rows = sections(data)
    results = {}
    for count in (200, 32, 12):
        pattern = struct.pack("<"+"i"*count, *values[:count])
        hits = []
        for name,rva,size,ptr,flags in rows:
            for rel in matches(data[ptr:ptr+size], pattern):
                va = base+rva+rel
                # Only decoded instruction lines, not arbitrary byte matches.
                # Absolute operand text is a candidate reference, not dataflow proof.
                refs = []
                pattern_va = re.compile(r"(?<![0-9a-f])0x"+format(va,"x")+r"(?![0-9a-f])",re.I)
                for line in disassembly.splitlines():
                    m = re.match(r"\s*([0-9a-f]+):\s+(.+)",line,re.I)
                    if m and pattern_va.search(m[2]):
                        insn = m[2].split("\t")[-1].strip().split()
                        if insn:
                            refs.append({"instruction_va": int(m[1],16), "mnemonic": insn[0]})
                hits.append({"section": name, "file_offset": ptr+rel, "va": va,
                             "section_executable": bool(flags & 0x20000000),
                             "decoded_absolute_operand_candidates": refs[:32],
                             "decoded_candidate_count": len(refs)})
        results[str(count)] = hits
    return results

def replay_reward_block(data, runtime):
    """Execute the exact override/computed branch in an isolated x86 CPU."""
    from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
    from unicorn.x86_const import (
        UC_X86_REG_EBP, UC_X86_REG_EBX, UC_X86_REG_EDX,
        UC_X86_REG_EFLAGS, UC_X86_REG_ESP, UC_X86_REG_FPCW,
    )

    base, rows = sections(data)
    end = max(rva + size for _, rva, size, _, _ in rows)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(base, (end + 4095) & ~4095)
    for _, rva, size, offset, _ in rows:
        if size:
            cpu.mem_write(base + rva, data[offset:offset + size])
    rank_pairs = tuple(struct.iter_unpack("<if", cpu.mem_read(0x575010, 48)))
    if tuple(bonus for _, bonus in rank_pairs) != RANK_BONUSES:
        raise ValueError("compiled rank bonus mismatch")
    if cpu.mem_read(0x597DF0, 4) != struct.pack("<f", 100):
        raise ValueError("compiled template divisor mismatch")

    scratch = 0x20000000
    cpu.mem_map(scratch, 0x9000)
    variant, template, frame, stack = (scratch + i for i in (0, 0x1000, 0x5000, 0x8000))

    def poke(address, value):
        cpu.mem_write(address, struct.pack("<i", value))

    # Enemy and enemybase array contents are synthetic witness inputs. In the
    # compiled enemybase prefix these fields are GET, the six status rates,
    # CRITICAL, COUNTER and RARE. The source text names the same operands.
    for offset, value in {0x2614: 0, 0x2618: template}.items():
        poke(frame - offset, value)
    cpu.mem_write(frame - 0x25FE, struct.pack("<H", 0x037F))
    cpu.mem_write(frame - 0x2600, struct.pack("<H", 0x0F7F))

    cases = 0
    modifiers = (3, 11, 23, 37, 47, 59, 61, 71, 89)
    fields = (0x20, 0x34, 0x38, 0x3C, 0x40, 0x44, 0x48, 0x6C, 0x70)
    # Isolate every modifier field and test exact arithmetic on all table rows.
    cases_to_run = (
        [(level, rank, modifiers, 1, -1) for level, rank in product(range(1, 201), range(6))]
        + [(20, 5, tuple(-7 if i == index else 0 for i in range(9)), 0, -1)
           for index in range(9)]
        + [(level, rank, (1,) * 9, rare, override)
           for level, rank, rare, override in product((0, 1, 100, 200, 201), (-1, 0, 5, 6),
                                                      (-100, 0, 2), (-2, -1, 0, 37))]
    )
    for level, rank, rates, rare, override in cases_to_run:
        poke(variant + 0x1C, override)
        for offset, value in zip(fields, rates):
            poke(template + offset, value)
        poke(template + 0x68, rare)
        poke(frame - 0x260C, level)
        poke(frame - 0x2610, level - 1)
        poke(frame - 0x23DC, -10001)
        for register, value in (
            (UC_X86_REG_EBP, frame), (UC_X86_REG_EBX, rank),
            (UC_X86_REG_EDX, variant), (UC_X86_REG_ESP, stack),
            (UC_X86_REG_EFLAGS, 2), (UC_X86_REG_FPCW, 0x037F),
        ):
            cpu.reg_write(register, value)
        cpu.emu_start(0x46C7C1, 0x46C3B8, count=100)
        actual, = struct.unpack("<i", cpu.mem_read(frame - 0x23DC, 4))
        expected = override if override != -1 else runtime.calculate(level, rank, sum(rates), rare)
        if actual != expected:
            raise AssertionError(f"x86 enemy EXP mismatch at case {cases}: {actual} != {expected}")
        cases += 1
    return cases



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, required=True)
    ap.add_argument("--reference-header", type=Path, required=True)
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()
    exe, header = args.exe.read_bytes(), args.reference_header.read_bytes()
    if len(exe) != 1897867 or sha(exe) != EXE_SHA or sha(header) != HEADER_SHA:
        raise ValueError("source fingerprint mismatch")
    vals = read_table(header)
    disasm = subprocess.run(["objdump","-d","-Mintel",str(args.exe)],
                            text=True,check=True,capture_output=True).stdout
    hits = scan(exe, vals, disasm)
    cases = 0
    if args.replay:
        runtime = load_recovered25_enemy_exp_runtime(args.exe)
        if runtime.values != vals:
            raise ValueError("runtime table differs from the reference comparison")
        cases = replay_reward_block(exe, runtime)
    print(json.dumps({"schema":"stoneage.recovered25.enemy_exp_binary_preflight.r1",
        "exe_sha256":sha(exe),"reference_header_sha256":sha(header),
        "reference_table_le32_sha256":sha(struct.pack("<200i",*vals)),
        "matches":hits,
        "compiled_reward_branch_cases": cases,
        "compiled_branch_start": "0x46c7c1",
        "compiled_branch_result_join": "0x46c3b8",
        "rule_confirmed": cases > 0,
        "official_deployment_confirmed": False},
        indent=2))

if __name__ == "__main__":
    main()
