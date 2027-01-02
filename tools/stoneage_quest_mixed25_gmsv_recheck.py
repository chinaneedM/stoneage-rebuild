from __future__ import annotations
import argparse
import hashlib
import json
import re
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

ARCHIVE_SHA256 = "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"
ARCHIVE_BYTES = 361255180
GMSV_MEMBER = "石器2.5客戶端+服務端+登入器/SA2.5服務端/gmsv/gmsv.exe"
GMSV_SHA256 = "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00"
GMSV_CRC32 = "6e31b63a"
GMSV_BYTES = 1897867
NPC_PREFIX = "石器2.5客戶端+服務端+登入器/SA2.5服務端/gmsv/data/npc/"
NPC_FILES = [
    ("giiru/event/garunaev2", 2606, "39b51285", "db015bddb63050dc087de8150502efc24d9348c796dbfbd84f872629359fc88f"),
    ("giiru/event/garunaev3", 3068, "87e1219b", "538e5a28e4e5e72f9af133a0e60a8cacc4569db0f18601694b72d73ef06005c2"),
    ("giiru/event/garunaev5", 2601, "7c3ee688", "4f9ef934cc023f22dd932433dc1c151f191b66b39d67be650c6b385bac764856"),
    ("giiru/event/garunaev6", 3704, "42359721", "7e65595abe618ab67d2d2d444b6f3aeeadbe79a7b015efdb40f1b3865e04a45f"),
    ("jaruga/event/20501ev1", 2584, "ee98f796", "1480b572a607efa84a6343e879fa32078b2b7abfa178fe474d65d749f283efae"),
    ("jaruga/event/event07_1", 1331, "8c78fde3", "240b89e05ff0c40f36cae0200525560924b1693e1a08dc9bcc0aa1811df3c121"),
    ("jaruga/event/event07_2", 982, "db73bf74", "4725b09a3b84c17861da734593115efe95c57c0339627d430efa178c8c0a1c26"),
    ("jaruga/event/ruri01", 2285, "1016c6e0", "c843bf8f2a57c3542ec922188f3ba0e380c298af87cc824b224fc62ccc58fa70"),
    ("jaruga/event/ruri02", 1766, "7353ffa8", "833bbeb1e88a83f1b72f71f50586177577f4824a5b135128976ae2bdf24ef71d"),
    ("sainasu/event/event02_1", 1185, "1f8535ba", "6f4d04e6be5c34ce989bb4cba8adb1e87ef7d852835583adeaf569cc8ec6c49c"),
    ("sainasu/event/event02_2", 1131, "745d963a", "eb3f9a9c9bbf1776de7533f57c529c1948c2cc8c1fb22945c49d61950f153e9b"),
    ("sainasu/event/event13_1", 1724, "621fc922", "b876eb2967a97eaf82e68570c36aee123161febe31a45d7e65c28be9d205dd6b"),
    ("seimu/event/event01_1", 4750, "d55c4df9", "ac2c035d074904a575448ee424e1c5d0ff9939de60a73f149ddb47799ed9189d"),
    ("seimu/event/event01_2", 3079, "712a1e19", "38479dec3f115343debb9d1ad74ee6383bf9847595fa514f0a720f7b77587d0b"),
]
FUNCTIONS = [
    "_NPC_MsgDisp", "_NPC_TypeCheck", "_NPC_EventAdd", "_NPC_AcceptDel",
    "_NPC_EventAddItem", "_NPC_EventDelItem", "_NPC_ItemFullCheck",
    "_NPC_NowEventSetFlg", "_NPC_NowEventSetFlgCls", "_NPC_NowEventCheckFlg",
    "_NPC_NowEndEventSetFlgCls", "_NPC_EventSetFlg", "_NPC_EventCheckFlg",
    "_NPC_RequestMain", "_NPC_AcceptMain", "_NPC_CleanMain",
]
EXPECTED_FUNCTION_SHA = {
    "_NPC_MsgDisp": "e2928ffa984786c14a29fb679a6249cd23c8f98bc766de23314dd3322064f5e8",
    "_NPC_TypeCheck": "4e3f4e8275e83980f17108a61ecfc510d23562f17f69c687274fc463d449f337",
    "_NPC_EventAdd": "0c172f55578127c5663ccb6694fe01a2413b04301c60a011265d99ac954ff381",
    "_NPC_AcceptDel": "7958b10debd6700b6bcf0babb45b69cc58ea3b0e19942a1f59b554e60b0ecbf7",
    "_NPC_EventAddItem": "df642b1ad92394e4cf5efb0edd673c6c1a14cde48be5006f81d610f35f03d82e",
    "_NPC_EventDelItem": "f80f900dbda4028a2b8d17f9dcdd6da1ce9a25d1819a0075b928ee2b029345c0",
    "_NPC_ItemFullCheck": "390c0e86bef82133339fdf3e28fe0a4087de9412ce8b08916de5369213cdad3c",
    "_NPC_NowEventSetFlg": "2cce7c777a884ba2c46acdf0a1828c5df62da7214a0d3f3f5a8e646481ecfcdf",
    "_NPC_NowEventSetFlgCls": "0e44776fd6272c4f07e096e9a77001bb0427c8bd16621c37a3395814248236f2",
    "_NPC_NowEventCheckFlg": "bcbaddac58785c79cc3a15fddc500b70467ec59ed96c1d171768464306dbdd24",
    "_NPC_NowEndEventSetFlgCls": "b19df953af65b9dbb8d3baa2303ebde971067ec3587a2275e043f498b3c8ac8f",
    "_NPC_EventSetFlg": "b35fd17eb499b2dc27161ee08db711775ae52fb1ecd84570da07acafae78d8bd",
    "_NPC_EventCheckFlg": "0671fdab6823dc64f088775ab1cd0fa749ab51f479dfdb7f547cd88a69161f8e",
    "_NPC_RequestMain": "02a30f5394a397d86b52af9c23794b744fae4b11816c7de5959a81564f4ecfa9",
    "_NPC_AcceptMain": "05d42063aee6b233aae09959bb03c6e4fe76e009ceec8b476a7daa9efe4c4f92",
    "_NPC_CleanMain": "33138b059a802172c3977508aed69e0bdbd7947e1e1b88ab9d4747aeddb56529",
}

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def crc(data: bytes) -> str:
    return f"{zlib.crc32(data) & 0xffffffff:08x}"

def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, text=True, capture_output=True, encoding="utf-8", errors="replace")

def main() -> None:
    ap = argparse.ArgumentParser(description="Reverify preserved mixed25 GMSV and priority NPC source identities without publishing source bytes.")
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--gmsv", type=Path, required=True)
    ap.add_argument("--7zz", dest="seven", type=Path, default=Path("7zz"))
    ap.add_argument("--objdump", default="objdump")
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()

    archive_data = args.archive.read_bytes()
    gmsv_data = args.gmsv.read_bytes()
    assert len(archive_data) == ARCHIVE_BYTES and sha(archive_data) == ARCHIVE_SHA256, "parent RAR identity mismatch"
    assert len(gmsv_data) == GMSV_BYTES and sha(gmsv_data) == GMSV_SHA256 and crc(gmsv_data) == GMSV_CRC32, "GMSV member identity mismatch"

    listing = run([str(args.seven), "l", "-slt", str(args.archive), GMSV_MEMBER]).stdout
    meta = {}
    for line in listing.splitlines():
        if " = " in line:
            k, v = line.split(" = ", 1)
            meta[k] = v
    assert meta.get("Size") == str(GMSV_BYTES) and meta.get("CRC", "").lower() == GMSV_CRC32, "RAR member header mismatch"
    test = run([str(args.seven), "t", str(args.archive), GMSV_MEMBER])
    assert "Everything is Ok" in test.stdout + test.stderr, "7-Zip member CRC test did not pass"

    with tempfile.TemporaryDirectory(prefix="stoneage-mixed25-npc-") as td:
        npc_files = []
        for rel, size, expected_crc, expected_sha in NPC_FILES:
            member = NPC_PREFIX + rel
            run([str(args.seven), "x", "-y", f"-o{td}", str(args.archive), member])
            file_path = Path(td) / member
            data = file_path.read_bytes()
            assert len(data) == size and crc(data) == expected_crc and sha(data) == expected_sha, f"NPC source mismatch: {rel}"
            npc_files.append({"path": "gmsv/data/npc/" + rel, "bytes": size, "rar_header_crc32": expected_crc, "extracted_crc32": crc(data), "sha256": sha(data), "sha256_matches_prior_raw_condition_receipt": True})

    import pefile
    pe = pefile.PE(str(args.gmsv), fast_load=True)
    sections = []
    for sec in pe.sections:
        data = sec.get_data()
        sections.append({"name": sec.Name.rstrip(b"\0").decode("ascii", "replace"), "rva": hex(sec.VirtualAddress), "virtual_size": sec.Misc_VirtualSize, "raw_offset": sec.PointerToRawData, "raw_size": sec.SizeOfRawData, "raw_end": sec.PointerToRawData + sec.SizeOfRawData, "sha256": sha(data)})
    e_lfanew = struct.unpack_from("<I", gmsv_data, 0x3c)[0]
    coff = e_lfanew + 4
    machine, nsec, _, ptrsym, nsym, _, _ = struct.unpack_from("<HHIIIHH", gmsv_data, coff)
    string_off = ptrsym + nsym * 18
    string_len = struct.unpack_from("<I", gmsv_data, string_off)[0]
    assert string_off + string_len == len(gmsv_data), "COFF string table incomplete"

    table = run([args.objdump, "-t", str(args.gmsv)]).stdout
    rows = []
    for line in table.splitlines():
        m = re.search(r"\(sec\s+1\).*\(ty\s+20\).*0x([0-9a-fA-F]+)\s+(\S+)$", line)
        if m:
            rows.append((int(m.group(1), 16), m.group(2)))
    rows = sorted(set(rows))
    text_sec = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".text")
    functions = []
    for name in FUNCTIONS:
        ix = next((i for i, row in enumerate(rows) if row[1] == name), None)
        assert ix is not None, f"missing COFF function symbol {name}"
        start = rows[ix][0]
        end = next((rows[j][0] for j in range(ix + 1, len(rows)) if rows[j][0] > start), start)
        rawoff = text_sec.PointerToRawData + start
        window = gmsv_data[rawoff:rawoff + (end - start)]
        digest = sha(window)
        assert digest == EXPECTED_FUNCTION_SHA[name], f"function window changed: {name}"
        functions.append({"name": name, "va": hex(pe.OPTIONAL_HEADER.ImageBase + text_sec.VirtualAddress + start), "section_relative_offset": hex(start), "raw_file_offset": hex(rawoff), "window_end_section_relative": hex(end), "window_bytes": len(window), "window_sha256": digest})

    report = {
        "schema": "stoneage.quest.mixed25_gmsv_static_semantics.r1",
        "source_archive": {"bytes": len(archive_data), "sha256": sha(archive_data), "full_archive_sha256_reverified": True},
        "extractor": {"name": "7-Zip", "version": "26.07 (externally pinned binary)", "member_test_result": "Everything is Ok"},
        "member": {"path": GMSV_MEMBER, "bytes": len(gmsv_data), "rar_header_crc32": meta["CRC"].lower(), "extracted_crc32": crc(gmsv_data), "sha256": sha(gmsv_data), "complete_member_verified": True},
        "pe": {"machine": hex(machine), "machine_name": "IMAGE_FILE_MACHINE_I386" if machine == 0x14c else "unknown", "optional_header": "PE32" if pe.OPTIONAL_HEADER.Magic == 0x10b else hex(pe.OPTIONAL_HEADER.Magic), "image_base": hex(pe.OPTIONAL_HEADER.ImageBase), "size_of_image": pe.OPTIONAL_HEADER.SizeOfImage, "section_count": nsec, "sections": sections, "coff_symbol_table_offset": ptrsym, "coff_symbol_count": nsym, "coff_symbol_table_end": ptrsym + nsym * 18, "coff_symbol_table_complete": ptrsym + nsym * 18 <= len(gmsv_data), "string_table_offset": string_off, "string_table_length_field": string_len, "string_table_bytes_available": len(gmsv_data) - string_off, "string_table_complete": string_off + string_len == len(gmsv_data)},
        "symbol_windows": functions,
        "priority_npc_source_files": npc_files,
        "limits": {"whole_server_started": False, "original_client_started": False, "real_player_save_loaded": False, "official_early_deployment_identity_authenticated": False, "gameplay_verified": False}
    }
    out = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(out, encoding="utf-8")
    else:
        print(out, end="")

if __name__ == "__main__":
    main()
