"""Read-only recovered25 PE table/absolute-reference preflight.

This is a source compatibility screen, not proof of the enemy reward routine.
No executable or raw table is emitted. An absent exact match does not exclude
other encodings or modified tables.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

EXE_SHA = "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00"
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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, required=True)
    ap.add_argument("--reference-header", type=Path, required=True)
    args = ap.parse_args()
    exe, header = args.exe.read_bytes(), args.reference_header.read_bytes()
    if len(exe) != 1897867 or sha(exe) != EXE_SHA or sha(header) != HEADER_SHA:
        raise ValueError("source fingerprint mismatch")
    vals = read_table(header)
    disasm = subprocess.run(["objdump","-d","-Mintel",str(args.exe)],
                            text=True,check=True,capture_output=True).stdout
    hits = scan(exe, vals, disasm)
    print(json.dumps({"schema":"stoneage.recovered25.enemy_exp_binary_preflight.r1",
        "exe_sha256":sha(exe),"reference_header_sha256":sha(header),
        "reference_table_le32_sha256":sha(struct.pack("<200i",*vals)),
        "matches":hits,
        "rule_confirmed":False,"official_deployment_confirmed":False,
        "next":"If a data-table match exists, trace actual decoded operand references and the reward calculation/guard; otherwise preserve mismatch and seek alternate table encoding or function anchors. Do not activate EXP=-1 by table match alone."},
        indent=2))

if __name__ == "__main__":
    main()
