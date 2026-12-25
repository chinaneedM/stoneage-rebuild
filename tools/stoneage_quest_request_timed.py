"""Read-only source checks for five timed Warp entries and two paid WarpMan references.

The geometry records indicate a conditional direction. The observed letters
and CREATE time values come from a separate pinned numeric projection. The
letters are opaque and no clock, wallet, dialogue or travel is executed.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_character_npc_world_census import PINS as NPC_PINS
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_access import GEOMETRY_REPORT_REF, WARP, WARP_PIN, _fields, _receipt, _text
from tools.stoneage_versioned_world_geometry_probe import _four_ints


GEOMETRY_PIN = "41d900714e2b302e4563ed7399fa7b20d7ad9a7b"
PROJECTION_SHA256 = "bcb8d5b3e8b6840ecbc932b1303ce649581671f64e831f23a894d884d1f1e927"
TEMPLATE = "genout/npcgen.template"
FIRST = "genout/mugendungeon.create"
SECOND = "genout/mugendungeon2.create"
ENTRIES = ((2786, FIRST, 0, "A"), (2788, FIRST, 2, "M"), (2789, FIRST, 3, "M"),
           (2791, FIRST, 5, "M"), (2843, SECOND, 0, "N"))
RETURNS = ((2787, FIRST, 1, None), (2790, FIRST, 4, None), (2844, SECOND, 1, None))
PAID = ("genout/wpm_40_12_18", "genout/wpm_40_1_8")


def _geometry():
    result = {}
    for line in _text(GEOMETRY_REPORT_REF, GEOMETRY_PIN).splitlines():
        if not line.startswith("MATERIALIZABLE_WARP|"):
            continue
        fields = _fields(line, "MATERIALIZABLE_WARP")
        src, dst = (list(map(int, fields[k].split(","))) for k in ("source", "destination"))
        if {src[0], dst[0]} in ({400, 41}, {400, 42}):
            result[int(fields["placement"])] = src, dst, int(fields["conditional_time"])
    require(set(result) == {e[0] for e in ENTRIES + RETURNS}, "entry and return census")
    return result


def _site(row, files, position, template):
    require(row[5] == position[0] and row[7:10] == [position[1:] * 2, None, 1]
            and row[11] == ("npcgen_warp" if template == 21 else "npcgen_warpman")
            and row[12:14] == ["SAME_DIRECTORY_EXACT_TOKEN", [[TEMPLATE, template]]], "CREATE site")
    return dict(key=row[:2], source=position, create_sha256=files[row[0]][1], block_sha256=row[4],
                template=template, time=0, graphic=row[6], direction=row[10])


def _paid(records, files):
    warp = _load(WARP, WARP_PIN)
    require(warp["source"]["parent_RAR_sha256"] == CARRIER, "WarpMan carrier")
    evidence = _receipt("FLOOR40")["warpman"]["result"]["rows"]
    for path in PAID:
        script, = [s for s in warp["source_control_segments"] if s["script_path"] == path]
        site, = [s for s in evidence if s["script"] == path]
        row = records[site["create"], site["create_ordinal"]]
        fee = site["fixed_fee_source"]
        require(site["source_hashes_verified"] and site["bounds_verified"]
                and site["create_sha256"] == files[row[0]][1]
                and site["script_sha256"] == files[path][1] == script["original_file_sha256"]
                and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", files[path][1]]]
                and site["source_floor"] == 40 and site["source_rect"] == row[7]
                and site["branch_ordinal"] == script["source_segment_ordinal"] == 0
                and site["status"] == "MONEY_DIALOGUE_HELD" and fee["confirmation_required_for_candidate"]
                and fee["empty_free"] and script["original_FREE_line_count"] == 1
                and script["original_FREE_decoded_cp950_utf8_sha256"] == sha256(b"").hexdigest()
                and not script["source_condition_keywords"]
                and script["source_warp_coordinate_triples"] == [site["target"]]
                and site["source_money"] == fee["stone_fee"] == script["source_misc_numeric_fields"]["MONEY"] == 300,
                "fixed fee reference")
        yield dict(_site(row, files, [40, *row[7][:2]], 11), path=path, target=site["target"],
                   money=300, free_empty=True, confirmation_required=True, script_sha256=files[path][1])


def _projection(rows):
    fields = ("key", "block_sha256", "source", "target", "time", "tail", "money", "free_empty")
    values = [[r.get(k) for k in fields] for r in rows]
    digest = sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()
    require(digest == PROJECTION_SHA256, "timed and paid numeric projection")
    return digest


def source_scope():
    npc = read(NPC)
    require(npc["original_rar_sha256"] == CARRIER, "CREATE carrier")
    records, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    files = {path: (size, digest) for path, size, digest, *_ in npc["source_files"]}
    for index, token, role in ((21, "npcgen_warp", "Warp"), (11, "npcgen_warpman", "WarpMan")):
        require(templates[TEMPLATE, index][3:5] == [token, role], "template binding")
    geometry, timed, returns = _geometry(), [], []
    for placement, ref, ordinal, tail in ENTRIES + RETURNS:
        source, target, conditional = geometry[placement]
        require(conditional == int(tail is not None) == int(source[0] == 400), "conditional direction")
        site = _site(records[ref, ordinal], files, source, 21)
        (timed if conditional else returns).append(dict(site, placement=placement, target=target, tail=tail))
    paid = list(_paid(records, files))
    return dict(schema="stoneage.quest.request-timed.r1", timed=timed, returns=returns, paid=paid,
                npc_blob=NPC_PINS[NPC], geometry_blob=GEOMETRY_PIN, warp_blob=WARP_PIN,
                projection_sha256=_projection(timed + returns + paid),
                limits=dict(clock_interpreted=False, entry_verified=False, payment_executed=False,
                            arrival_verified=False, topology_changed=False))


def _paid_fields(raw):
    values = {}
    for line in raw.splitlines():
        k, sep, v = line.partition(b":")
        if k in (b"WARP", b"FREE", b"MONEY"):
            require(sep and k not in values, "duplicate or malformed fee field")
            values[k] = v
    require(set(values) == {b"WARP", b"FREE", b"MONEY"} and not values[b"FREE"]
            and values[b"MONEY"] == b"300", "empty FREE and fixed fee")
    return dict(target=list(map(int, values[b"WARP"].split(b","))), money=int(values[b"MONEY"]), free_empty=True)


def private_check(root):
    """Check three CREATE files, two arguments and one shared template offline."""
    root = Path(root).resolve()
    report = source_scope()
    npc = read(NPC)
    pins = {path: (size, digest) for path, size, digest, *_ in npc["source_files"]}
    records, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    sources = {}

    def block(ref, index, expected_sha):
        if ref not in sources:
            name = "data/npc/" + ref
            raw = checked(root, name, pins[ref])
            sources[ref] = raw, list(re.finditer(rb"\{[^{}]*\}", raw)), list(iter_blocks(root / name))
        raw, braces, blocks = sources[ref]
        start, end = braces[index].span()
        end += 1
        require(not raw[end - 1:end].strip() and sha256(raw[start:end]).hexdigest() == expected_sha
                and (ref == TEMPLATE or [start, end] == records[ref, index][2:4]), "block digest")
        return blocks[index]

    for index in (11, 21):
        row = templates[TEMPLATE, index]
        fields = dict(block(TEMPLATE, index, row[2]))
        require(fields[b"templatename"] == row[3].encode() and fields[b"functionset"] == row[4].encode(),
                "template function")
    observed = []
    for site in report["timed"] + report["returns"] + report["paid"]:
        entries = block(*site["key"], site["block_sha256"])
        fields = dict(entries)
        rect = list(_four_ints(fields[b"borncorner"]))
        require(len(entries) == len(fields) and b"borncenter" not in fields
                and rect[:2] == rect[2:] and int(fields[b"createnum"]) == 1, "fixed placement")
        row = dict(key=site["key"], block_sha256=site["block_sha256"],
                   source=[int(fields[b"floorid"]), *rect[:2]], time=int(fields[b"time"]))
        if site["template"] == 21:
            parts = fields[b"enemy"].split(b"|")
            require(parts[0] == b"npcgen_warp" and len(parts) in (4, 5), "Warp target fields")
            row.update(target=list(map(int, parts[1:4])), tail=parts[4].decode("ascii") if len(parts) == 5 else None)
        else:
            path = site["path"]
            require(fields[b"enemy"] == b"npcgen_warpman|file:" + path.encode()
                    and int(fields[b"graphicname"]) == site["graphic"] and int(fields[b"dir"]) == site["direction"],
                    "WarpMan argument binding")
            row.update(_paid_fields(checked(root, "data/npc/" + path, pins[path])))
        observed.append(row)
    _projection(observed)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="optional mixed25 root for numeric cross-check")
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
