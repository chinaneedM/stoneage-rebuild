"""Compare numeric WarpMan FREE clauses with synthetic levels and flags.

The original FREE digests bind the exact comparisons. Separate DelItem and
MONEY fields are recorded without treating either as a predicate or effect.
No callback, payment, travel or live NPC verification is performed.
"""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re

from tools.stoneage_character_npc_world_census import PINS as NPC_PINS
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_access import WARP, WARP_PIN
from tools.stoneage_versioned_world_geometry_probe import _four_ints


# CREATE key, source, destination, exclusive lower bound, ENDEV, MONEY, DelItem.
GATES = (
    (("genout/genou.create", 54), (100, 278, 325), (11201, 29, 79), 69, 4, -1, None),
    (("genout/genou.create", 59), (11206, 5, 42), (11206, 5, 34), 69, None, -1, 2758),
    (("genout/11100npc.create", 6), (100, 443, 127), (11101, 33, 29), 0, None, None, None),
)


def _free_digest(level, end):
    numeric = f"LV>{level}" + ("" if end is None else f"&ENDEV={end}")
    return sha256(numeric.encode("ascii")).hexdigest()


def _public_gate(spec, record, files, script):
    key, source, target, lower, end, money, delete = spec
    path = script["script_path"]
    expected_hash = files[path][1]
    require(record[5] == source[0] and record[7:10] == [list(source[1:]) * 2, None, 1]
            and record[11:14] == ["npcgen_warpman", "SAME_DIRECTORY_EXACT_TOKEN",
                                 [["genout/npcgen.template", 11]]]
            and record[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", expected_hash]]
            and script["original_file_sha256"] == expected_hash, "WarpMan CREATE reference")
    terms = {"LV": 1} if end is None else {"LV": 1, "ENDEV": 1}
    items = {"condition_ITEM": []}
    if delete is not None:
        items["DelItem"] = [delete]
    free_hash = _free_digest(lower, end)
    require(script["source_header_marker"] == "PLAIN" and script["source_segment_ordinal"] == 0
            and script["original_FREE_line_count"] == 1
            and script["original_FREE_decoded_cp950_utf8_sha256"] == free_hash
            and script["source_condition_keywords"] == terms
            and script["source_ENDEV_number_values"] == ([] if end is None else [end])
            and not script["source_NOWEV_number_values"] and not script["source_unparsed_numeric_fields"]
            and script["source_warp_coordinate_triples"] == [list(target)]
            and script["source_item_numbers_by_operation"] == items
            and script["source_misc_numeric_fields"] == ({} if money is None else {"MONEY": money}),
            "WarpMan numeric projection")
    return dict(key=list(key), path=path, create_sha256=files[key[0]][1], block_sha256=record[4],
                script_sha256=expected_hash, free_sha256=free_hash, source=list(source), target=list(target),
                graphic=record[6], direction=record[10], level_gt=lower, end_event=end, money=money,
                del_item=delete, condition_items=[])


def source_scope():
    npc, warp = read(NPC), _load(WARP, WARP_PIN)
    require(npc["original_rar_sha256"] == warp["source"]["parent_RAR_sha256"] == CARRIER,
            "WarpMan source carrier")
    records = indexed(npc["create_rows"])
    files = {path: (size, digest) for path, size, digest, *_ in npc["source_files"]}
    template = indexed(npc["template_rows"])["genout/npcgen.template", 11]
    require(template[3:5] == ["npcgen_warpman", "WarpMan"], "WarpMan template")
    gates = []
    for spec in GATES:
        path = "genout/wpm_" + "_".join(map(str, spec[1]))
        script, = [r for r in warp["source_control_segments"] if r["script_path"] == path]
        gates.append(_public_gate(spec, records[spec[0]], files, script))
    cases = []
    for level, end4, item in product((0, 1, 30, 69, 70), (False, True), (False, True)):
        completed = {4} if end4 else set()
        matches = [level > g["level_gt"] and (g["end_event"] is None or g["end_event"] in completed)
                   for g in gates]
        cases.append(dict(level=level, end4=end4, item2758=item, free_match=matches))
    return dict(schema="stoneage.quest.request-conditions.r1", npc_blob=NPC_PINS[NPC], warp_blob=WARP_PIN,
                gates=gates, cases=cases, limits=dict(callback_executed=False, admission_verified=False,
                item_consumed=False, money_changed=False, arrival_verified=False, topology_changed=False))


def _verify_script(raw, gate):
    fields = {}
    for line in raw.splitlines():
        key, sep, value = line.partition(b":")
        if key in (b"FREE", b"MONEY", b"WARP", b"DelItem"):
            require(sep and key not in fields, "duplicate or malformed numeric field")
            fields[key] = value
    condition = fields.get(b"FREE", b"")
    match = re.fullmatch(rb"LV>([0-9]+)(?:&ENDEV=([0-9]+))?", condition)
    require(match and sha256(condition).hexdigest() == gate["free_sha256"]
            and int(match[1]) == gate["level_gt"]
            and (int(match[2]) if match[2] else None) == gate["end_event"], "original FREE comparison")
    require(fields.get(b"WARP") == b",".join(str(n).encode() for n in gate["target"]), "original target")
    for key, name in ((b"MONEY", "money"), (b"DelItem", "del_item")):
        expected = gate[name]
        require(fields.get(key) == (None if expected is None else str(expected).encode()), "original numeric field")


def private_check(root):
    """Check only three arguments and two CREATE files in the supplied local root."""
    root = Path(root).resolve()
    report = source_scope()
    npc = read(NPC)
    records = indexed(npc["create_rows"])
    pins = {path: (size, digest) for path, size, digest, *_ in npc["source_files"]}
    creates = {}
    for gate in report["gates"]:
        path = gate["path"]
        _verify_script(checked(root, "data/npc/" + path, pins[path]), gate)
        ref, ordinal = gate["key"]
        if ref not in creates:
            name = "data/npc/" + ref
            raw = checked(root, name, pins[ref])
            creates[ref] = raw, list(re.finditer(rb"\{[^{}]*\}", raw)), list(iter_blocks(root / name))
        raw, braces, blocks = creates[ref]
        start, end = records[ref, ordinal][2:4]
        brace = braces[ordinal]
        require(brace.start() == start and brace.end() <= end and not raw[brace.end():end].strip()
                and sha256(raw[start:end]).hexdigest() == gate["block_sha256"], "original CREATE boundaries")
        fields = dict(blocks[ordinal])
        require(len(fields) == len(blocks[ordinal]) and b"borncenter" not in fields
                and fields[b"enemy"] == b"npcgen_warpman|file:" + path.encode("ascii")
                and int(fields[b"floorid"]) == gate["source"][0]
                and list(_four_ints(fields[b"borncorner"])) == gate["source"][1:] * 2
                and int(fields[b"graphicname"]) == gate["graphic"] and int(fields[b"dir"]) == gate["direction"]
                and int(fields[b"createnum"]) == 1 and int(fields[b"time"]) == 0, "original CREATE reference")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="optional local mixed25 root for numeric cross-check")
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
