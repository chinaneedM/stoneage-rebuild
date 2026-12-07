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


def trace_price_functions(functions, literals):
    """Preserve two exact function traces for branch/dataflow review.

    Restrict output to the two previously identified symbols, prove the
    expected key call/test/branch shape, retain both successors, and list
    floating-point arithmetic and call sites for the next replay. No
    function-level semantics are inferred from mnemonic counts alone.
    """
    expected = {
        "_NPC_GetItemList": (0x49bfd0, 0x49c01d, 0x49c022, 0x49c024,
                             0x49c02a, 0x49c290),
        "_NPC_SetNewItem": (0x49c7c0, 0x49c94d, 0x49c952, 0x49c954,
                            0x49c95a, 0x49cb7e),
    }
    key_vas = {hit["va"] for hit in literals["buy_rate"]}
    if key_vas != {0x59d0d1}:
        raise ValueError("original buy_rate literal identity drift")
    traces = []
    for symbol, addresses in expected.items():
        entry, call, test, branch, missing, present = addresses
        candidates = [f for f in functions if f["symbol"] == symbol]
        if len(candidates) != 1:
            raise ValueError("missing or ambiguous price function: " + symbol)
        f = candidates[0]
        ins = f["instructions"]
        by_va = dict(ins)
        if f["va"] != entry or len(ins) != len(by_va):
            raise ValueError("price function entry/instruction identity drift")
        if not all(a in by_va for a in (call, test, branch, missing, present)):
            raise ValueError("price branch target absent: " + symbol)
        if (not by_va[call].startswith("call") or "_NPC_Util_GetStrFromStrWithDelim" not in by_va[call]
                or not re.fullmatch(r"test\s+eax,eax", by_va[test])
                or not re.match(r"jne\s+" + format(present,"x") + r"(?:\s|$)", by_va[branch])):
            raise ValueError("price key branch instruction shape drift")
        ordered = [a for a,_ in ins]
        idx = ordered.index(call)
        if ordered[idx:idx+4] != [call,test,branch,missing]:
            raise ValueError("price key branch fallthrough drift")
        if not any("0x59d0d1" in text for _,text in ins[max(0,idx-12):idx]):
            raise ValueError("buy_rate operand not in call setup")
        def mnemonic(text):
            return text.split()[0] if text.split() else ""
        traces.append({
            "symbol": symbol, "entry_va": entry, "instruction_count": len(ins),
            "decoded_trace_sha256": hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
            "key_call_va": call, "key_test_va": test, "key_branch_va": branch,
            "missing_key_successor_va": missing, "present_key_successor_va": present,
            "floating_point_instruction_vas": [a for a,t in ins if mnemonic(t).startswith("f")],
            "call_sites": [[a,t] for a,t in ins if mnemonic(t)=="call"],
            "instructions": ins,
            "native_default_value_proven": False,
            "native_charge_execution_proven": False,
        })
    return traces


def trace_charge_helpers(functions):
    """Follow the verified rate arguments into the actual price helpers.

    The two entry addresses are observed direct call targets from the
    accepted GetItemList/SetNewItem traces. Publish bounded decoded
    evidence, not the executable. Call-site labels are not enough to
    establish arithmetic or settlement semantics.
    """
    expected = {"_NPC_ItemStrStr": 0x49bed0, "_NPC_AddItemBuy": 0x49c600}
    traces = []
    for symbol, entry in expected.items():
        candidates = [f for f in functions if f["symbol"] == symbol]
        if len(candidates) != 1 or candidates[0]["va"] != entry:
            raise ValueError("charge helper identity drift: " + symbol)
        ins = candidates[0]["instructions"]
        if not ins or ins[0][0] != entry or len(ins) > 512:
            raise ValueError("charge helper instruction scope drift: " + symbol)
        if len({a for a,_ in ins}) != len(ins):
            raise ValueError("duplicate charge helper instruction address")
        traces.append({
            "symbol":symbol, "entry_va":entry, "instruction_count":len(ins),
            "decoded_trace_sha256":hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),
            "instructions":ins,
            "floating_point_instruction_vas":[a for a,t in ins if t.split()[0].startswith("f")],
            "call_sites":[[a,t] for a,t in ins if t.split()[0]=="call"],
            "arithmetic_verified":False,
            "native_charge_execution_proven":False,
        })
    return traces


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
            "price_function_traces": trace_price_functions(functions, literals),
            "charge_helper_traces": trace_charge_helpers(functions),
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
