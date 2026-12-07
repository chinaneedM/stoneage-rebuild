"""Locate ordinary shop price evidence in the exact recovered25 PE.

A reference is not a proven dataflow or executable purchase. This diagnostic
emits only bounded decoded instruction windows and derived identities; no
original executable, NPC text, or item table is published.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections, matches
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA

KEYS = (b"buy_rate", b"ItemList", b"special_rate", b"sell_rate")
HEADER = re.compile(r"^\s*([0-9a-fA-F]+)\s+<([^>]+)>:\s*$")
INSTRUCTION = re.compile(r"^\s*([0-9a-fA-F]+):\s+(.+)$")
SHOP = re.compile(r"itemshop|setnewitem|shop.*price|shop.*cost", re.I)


def locate_literals(data, base, rows, keys=KEYS):
    out = {}
    for key in keys:
        hits = []
        for name, rva, size, ptr, flags in rows:
            for rel in matches(data[ptr:ptr+size], key + b"\0"):
                # Match complete C strings, not a suffix of a longer token.
                if rel and data[ptr+rel-1] not in b"\0":
                    continue
                hits.append({"va": base+rva+rel, "section": name,
                             "file_offset": ptr+rel})
        out[key.decode("ascii")] = hits
    return out


def parse_disassembly(text):
    functions, current = [], None
    for line in text.splitlines():
        h = HEADER.match(line)
        if h:
            current = {"va": int(h[1], 16), "symbol": h[2], "instructions": []}
            functions.append(current)
            continue
        m = INSTRUCTION.match(line)
        if m and current is not None:
            current["instructions"].append((int(m[1], 16), m[2].strip()))
    return functions


def reference_windows(functions, literals, radius=18):
    result = {}
    for key, locations in literals.items():
        values = {entry["va"] for entry in locations}
        hits = []
        for f in functions:
            ins = f["instructions"]
            for i, (address, instruction) in enumerate(ins):
                operands = {int(x, 16) for x in re.findall(
                    r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])", instruction)}
                if not operands.intersection(values):
                    continue
                window = ins[max(0,i-radius):i+radius+1]
                hits.append({"function": f["symbol"], "function_va": f["va"],
                             "reference_va": address, "literal_vas": sorted(operands & values),
                             "window_sha256": hashlib.sha256(json.dumps(window,
                                 separators=(",", ":")).encode()).hexdigest(),
                             "instructions": window})
        # Keep the report bounded even for common shop keys; count all hits.
        result[key] = {"count": len(hits),
                       "shop_count": sum(bool(SHOP.search(h["function"])) for h in hits),
                       "windows": sorted(hits, key=lambda h: (
                           not bool(SHOP.search(h["function"])), h["reference_va"]))[:8]}
    return result


def screen(data, disassembly):
    if hashlib.sha256(data).hexdigest() != EXE_EXPECTED_SHA:
        raise ValueError("recovered25 executable fingerprint mismatch")
    base, rows = sections(data)
    literals = locate_literals(data, base, rows)
    functions = parse_disassembly(disassembly)
    return {"schema": "stoneage.recovered25.shop-price-binary-screen.r1",
            "exe_sha256": EXE_EXPECTED_SHA,
            "qualification": "DECODED_REFERENCE_CANDIDATES_NOT_PURCHASE_EXECUTION",
            "literal_locations": literals,
            "shop_symbols": [{"va": f["va"], "symbol": f["symbol"],
                              "instruction_count": len(f["instructions"])}
                             for f in functions if SHOP.search(f["symbol"])][:100],
            "references": reference_windows(functions, literals),
            "native_buy_rate_default_proven": False,
            "native_price_execution_proven": False,
            "historical_official_deployment_verified": False}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, required=True)
    args = ap.parse_args()
    raw = args.exe.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXE_EXPECTED_SHA:
        raise ValueError("recovered25 executable fingerprint mismatch")
    decoded = subprocess.check_output(
        ["objdump", "-d", "-Mintel", "--no-show-raw-insn", str(args.exe)],
        text=True, errors="replace")
    report = screen(raw, decoded)
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
