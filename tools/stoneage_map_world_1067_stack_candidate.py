"""Last 67 isolated map candidates, source-scoped and without new ingress."""
import json
from pathlib import Path
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_inventory_audit import require,dat_inventory
from tools.stoneage_client_hitmap_core import ClientCollisionAttr

ROOT=Path(__file__).resolve().parents[1]
VISUAL="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-69-VISUAL-CI-20261219.json"
VISUAL_BLOB="ad6bdf551219421ef3a75b6228c173cfb60ee26d"
COLLISION="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-50-COLLISION-CI-20261219.json"
COLLISION_BLOB="76830bbfed5d60a135cd340280f4879e25b9a4df"


def visual_rows():
    rec=json.loads(pinned(ROOT/VISUAL,VISUAL_BLOB))
    require(rec["job_id"]==155836835426 and rec["checks_passed"]==5,"visual receipt identity")
    v=rec["result"]
    require(v["layout_count"]==69 and v["distinct_floor_ids"]==68 and
            v["late_aliases_used"]==2524 and v["floor147_selected_variant"] is None,
            "visual scope")
    require(all(r["sample_frames"] and any(x["late_aliases"] for x in r["sample_frames"]) for r in v["rows"]),
            "missing fallback witness")
    dat={r["floor"]:r for r in v["rows"] if r["source_kind"]=="DAT"}
    server={r["floor"]:r for r in v["rows"] if r["source_kind"]=="LS2MAP" and r["floor"]!=147}
    require(len(dat)==50 and len(server)==17 and not dat.keys()&server.keys() and
            len([r for r in v["rows"] if r["floor"]==147])==2,"visual partition")
    return dat,server


def load_client_candidates():
    dat,_=visual_rows()
    rec=json.loads(pinned(ROOT/COLLISION,COLLISION_BLOB))
    require(rec["job_id"]==155837696311 and rec["checks_passed"]==5,"collision receipt identity")
    c=rec["result"]
    require(len(c["rows"])==50 and not c["held"] and not c["uncorroborated_aliases"] and
            len(c["server_literal_aliases"])==2069 and not c["original_native_collision_verified"],
            "collision candidate scope")
    attrs={r["alias"]:r["attrs"] for r in c["alias_evidence"] if r["server_literal_walkability_equal"]}
    hits={r["floor"]:r for r in c["rows"]}
    require(len(attrs)==2069 and hits.keys()==dat.keys() and
            set(attrs)==set().union(*(set(r["candidate_aliases"]) for r in hits.values())),
            "collision attribute membership")
    inv,_,_,_=dat_inventory()
    extras={}
    for f,r in dat.items():
        hit=hits[f]
        require(r["source_sha256"]==hit["source_sha256"]==inv[f][1] and
                r["geometry"]==hit["geometry"]==inv[f][3] and
                set(r["late_visual_aliases"])==set(hit["candidate_aliases"]),
                "DAT source join")
        extras[f]={k:ClientCollisionAttr(map_number=k,**{n:attrs[k][n] for n in
            ("bitmapno","atari_x","atari_y","hit_raw","height_flag")}) for k in hit["candidate_aliases"]}
    return dat,extras,hits
