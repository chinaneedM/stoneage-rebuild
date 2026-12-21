"""Source-bound 10202 access dependency preflight; never admit a warp."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_gate_facing_replay import ROOT, pinned
from tools.stoneage_map_world_priority_warpman import key_fields, require
from tools.stoneage_transport_usage_probe import assigned_file, iter_blocks, merge_file
from tools.stoneage_item05_shop_stock import parse_argument
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields

GATES = (
    ("genout/wpm_10202_22_28", (22,28), (10202,21,33), b"ITEM=2422"),
    ("genout/wpm_10202_22_32", (22,32), (10202,21,27), b"ITEM=2422"),
    ("genout/wpm_10202_31_13", (31,13), (10204,2,6), b"LV>29"),
)

def literal_gate(data, condition, destination, digest):
    fields = key_fields(data)
    require(fields.get(b"free") == [condition] and
            sha256(condition).hexdigest() == digest, "FREE identity")
    require(fields.get(b"money") == [b"-1"], "MONEY identity")
    require(fields.get(b"warp") == [b",".join(str(x).encode() for x in destination)],
            "WARP identity")

def source_bytes(npc, path, digest):
    raw = (npc / path).read_bytes()
    require(sha256(raw).hexdigest() == digest, "source identity: " + path)
    return raw

def placement(npc, create, argument, floor, rect, template):
    matches = []
    for n, block in enumerate(iter_blocks(npc / create)):
        refs = []
        for k, v in block:
            if k == b"enemy":
                token, sep, arg = v.partition(b"|")
                if sep and token.strip() == template and assigned_file(arg) == argument:
                    refs.append(v)
        if refs:
            fields = {k:v for k,v in block if k != b"enemy"}
            require(len(refs) == 1 and fields.get(b"floorid") == str(floor).encode()
                    and _rect_from_fields(fields, center_key=b"borncenter", corner_key=b"borncorner") == rect,
                    "placement identity")
            matches.append(n)
    require(len(matches) == 1, "placement ambiguity")
    return matches[0]

def inspect(npc):
    warp = pinned(ROOT / "STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json",
                  "006f47a7aed7a565a643d6bf0d1f477a584d63db")
    shops = pinned(ROOT / "STONEAGE-ITEM-EQUIPMENT-SHOP-MODULE-01-224-SOURCE-ITEMLISTS-191-CREATE-REFERENCES-R1.json",
                   "3bde3b7df43725f28cdac355823667a0ba87e9b1")
    char = pinned(ROOT / "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json",
                  "a088b61a3212f7049e7793f587123ffb29bebad7")
    items = pinned(ROOT / "item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json",
                   "b91bc8335db508998f4595144ce371979ea8c849")
    gates = []
    for path, point, dest, cond in GATES:
        seg, = (x for x in warp["source_control_segments"] if x["script_path"] == path)
        ref, = (x for x in warp["source_create_references"] if x["original_source_script_path"] == path)
        create = ref["source_create_path"]
        raw = source_bytes(npc, create, ref["source_create_sha256"])
        source_bytes(npc, path, seg["original_file_sha256"])
        require(seg["original_file_sha256"] == ref["original_source_script_sha256"]
                and seg["source_warp_coordinate_triples"] == [list(dest)], "source join")
        literal_gate(merge_file(npc / path), cond, dest, seg["original_FREE_decoded_cp950_utf8_sha256"])
        n = placement(npc, create, path, 10202, (*point,*point), b"npcgen_warpman")
        row, = (x for x in char["create_rows"] if x[0] == create and x[1] == n)
        require(row[5] == 10202 and row[7] == list((*point,*point))
                and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "create block")
        gates.append(dict(point=[10202,*point], destination=list(dest), predicate=cond.decode(),
                          money_raw=-1, create=create, ordinal=n, create_slice_sha256=row[4],
                          script_sha256=seg["original_file_sha256"]))
    stock = []
    candidates = [x for x in shops["shop_argument_rows"] if 2422 in x["expanded_candidate_IDs_not_proven_runtime"]]
    require(len(candidates) == 2, "shop candidate count")
    for x in candidates:
        path = x["path"]
        raw = source_bytes(npc, path, x["source_sha256"])
        require(parse_argument(raw)["tokens"] == [2422], "shop stock")
        ref, = (v for v in shops["npcgen_shop_creation_rows"] if v["argument_path"] == path)
        require(ref["argument_sha256"] == x["source_sha256"], "shop reference identity")
        create, floor = ref["create_path"], ref["source_floorid_raw"]
        source_bytes(npc, create, ref["create_full_sha256"])
        rect = tuple(map(int, ref["source_location_raw"].split(",")))
        n = placement(npc, create, path, floor, rect, b"npcgen_shop")
        stock.append(dict(floor=floor, rect=list(rect), ordinal=n, argument=path,
                          source_sha256=x["source_sha256"], create=create,
                          buy_rate=x["source_buy_rate_text"], sell_rate=x["source_sell_rate_text"]))
    item, = (v for v in items["rows"] if v[0] == 2422)
    require(item[1] == item[2] and item[5] == "200", "item table drift")
    return dict(schema="stoneage.map-world.10202-access-source.r1", gates=gates, shop_candidates=stock,
                item_id=2422, item_source_row_sha256=item[2], item_source_cost_raw=item[5],
                player_purchase_verified=False, predicate_execution_verified=False,
                birth_access_verified=False, money_semantics_verified=False, new_active_edges=0)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npc-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect(args.npc_dir), sort_keys=True))
