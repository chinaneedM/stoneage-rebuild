"""Bind the three held Poru sections to two existing visual references.

The optional private check inspects two CREATE blocks and replays only the
previously bounded numeric time/cap predicate with synthetic records. Neither
the source files nor the visual references establish live generation.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_character_npc_generation_time_gate_replay import (
    ENTRY, EXE_BYTES, EXE_EXPECTED_SHA, expected_gate, fixtures, replay,
)
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, indexed, read, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_remaining import BLOB, load_report
from tools.stoneage_quest_exchange_remaining_probe import BOY, MARY
from tools.stoneage_quest_exchange_remaining_sources import source_report
from tools.stoneage_quest_exchange_sites import GENERATION, PINS, _load
from tools.stoneage_versioned_world_geometry_probe import _four_ints, _rect_from_fields


RECEIPTS = {
    "SOURCE": (PINS[GENERATION], 51294306735, 158453096231),
    "DEFAULT": ("64208b9021a7c73d5f242a4e65d659385e38ff95", 51295762151, 158457965216),
    "REUSE": ("c18392f8b546aafe109137b964a8807af3cfb503", 51298733893, 158468041172),
    "INTERACTIONS": ("1cda642e8413ed5d3b0b7a635514aa1827e26ab9", 51302131177, 158479592242),
}
TARGETS = {
    BOY: (("poru/poru01.create", 24), [0], "QUALIFIED_TEMPORARY_ADDITION"),
    MARY: (("poru/poru02.create", 15), [0, 1], "REUSED_EXISTING_SEED"),
}


def _receipt(name):
    blob, run, job = RECEIPTS[name]
    doc = _load(f"STONEAGE-CHARACTER-NPC-GENERATION-{name}-CI-20261223.json", blob)
    require((doc["run_id"], doc["job_id"]) == (run, job), "generation evidence")
    return doc["result"]


def _gate(source, default, reuse):
    fn, = [r for r in source["compiled_functions"] if r["symbol"] == "_NPC_createCheckGenerateFromTime"]
    loader, = [r for r in default["loader_candidates"] if r["symbol"] == "_NPC_readNPCCreateFiles"]
    follow = reuse["loader_followup"]
    require(source["original_exe_sha256"] == EXE_EXPECTED_SHA and fn["entry"] == ENTRY
            and fn["instruction_count"] == len(fn["instructions"]) == 46
            and fn["trace_sha256"] == digest(fn["instructions"]), "bounded generation predicate")
    require(loader["trace_sha256"] == follow["trace_sha256"] and loader["entry"] == follow["loader_entry"]
            and default["missing_time_fixed_rows"] == 147 and not default["call_sites"]
            and not any((default["native_default_proven"], default["native_loader_path_proven"],
                         follow["native_loader_path_proven"], source["native_loader_default_verified"],
                         reuse["native_generation_verified"])), "unverified loader path")
    # Indices refer to the existing 28 fixtures, not CREATE ordinals or game times.
    cases = fixtures()
    allowed = [i for i, case in enumerate(cases) if expected_gate(**case)]
    require(len(cases) == 28 and allowed == [1, 2, 3, 4, 5, 9, 10, 11, 17, 26], "gate matrix")
    gate = dict(trace_sha256=fn["trace_sha256"], loader_trace_sha256=loader["trace_sha256"],
                synthetic_records=True, fixture_sha256=digest(cases), cases=len(cases),
                allowed=allowed, rejected=len(cases) - len(allowed))
    return gate, fn


def _site(path, sections, source, reuse, interactions):
    key, ordinals, status = TARGETS[path]
    selected = sorted((r for r in sections if r["path"] == path), key=lambda r: r["ordinal"])
    require([r["ordinal"] for r in selected] == ordinals, "centre section identity")
    ref = selected[0]["center_only"]
    require(ref and tuple(ref["key"]) == key and ref["borncenter"][2:] == [1, 1]
            and ref["time"] is None and ref["population_cap"] == 1
            and all(r["center_only"] == ref and not r["sites"] for r in selected), "centre only")
    point = ref["borncenter"][:2]
    gen, visual, arg = [_row(rows, key) for rows in
                        (source["source_rows"], reuse["rows"], interactions["rows"])]
    require(all(r["floor"] == ref["floor"] and r["role"] == "ExChangeMan" for r in (gen, visual, arg))
            and arg["block_sha256"] == gen["block_sha256"] == ref["block_sha256"]
            and arg["argument_ref"] == path and all(r["script_sha256"] == arg["argument_sha256"]
                                                   for r in selected)
            and not arg["callback_execution_verified"], "visual argument identity")
    require(gen["birth_rect"] == point * 2 and gen["move_rect"] is None
            and gen["population_cap"] == gen["retained_cap_projection"] == 1
            and gen["graphic"] == ref["graphic"] and gen["direction"] == ref["direction"]
            and gen["time_status"] == "MISSING" and gen["time_value"] is None
            and gen["retained_time_projection"] is None and gen["time_field_occurrences"] == []
            and gen["issues"] == ["RESPAWN_UNRESOLVED_OR_DISABLED"], "missing time or geometry")
    require(visual["point"] == point and visual["status"] == status, "visual point or occupancy")
    return dict(path=path, key=list(key), ordinals=ordinals.copy(), floor=ref["floor"], point=point,
                birth_rect=gen["birth_rect"], borncenter=ref["borncenter"], graphic=gen["graphic"],
                direction=gen["direction"], block_sha256=gen["block_sha256"], file_sha256=ref["file_sha256"],
                script_sha256=arg["argument_sha256"], visual_status=status, population_cap=1,
                time_status="MISSING", delay_ms=None, live_presence="UNVERIFIED")


def _row(rows, key):
    matches = [r for r in rows if tuple(r["key"]) == key]
    require(len(matches) == 1, "missing or duplicate generation source")
    return matches[0]


def _report_and_gate():
    source, default, reuse, interactions = map(_receipt, ("SOURCE", "DEFAULT", "REUSE", "INTERACTIONS"))
    gate, fn = _gate(source, default, reuse)
    prior, old = source_report(), load_report()
    held = {(r["path"], r["ordinal"]): r["section_sha256"] for r in old["sections"]
            if r["decision"] == "centre_only" and not r["sites"] and not r["replay_inputs"]}
    require(old["sources_sha256"] == digest(prior) and len(held) == 3 and held == {
        (r["path"], r["ordinal"]): r["section_sha256"] for r in prior["sections"] if r["center_only"]
    }, "held Poru scope")
    require(reuse["candidate_visuals"] == reuse["removed_source_rejections"] == interactions["source_rows"] == 54
            and reuse["isolated_birth_save_round_trips"] == 4 and not reuse["production_admissions"]
            and not interactions["new_live_interactions"], "reference-only evidence")
    sites = [_site(path, prior["sections"], source, reuse, interactions) for path in TARGETS]
    return dict(schema="stoneage.quest.exchange.pending-birth.r1", carrier_sha256=CARRIER,
                previous_blob=BLOB, evidence_blobs={k: v[0] for k, v in RECEIPTS.items()},
                sites=sites, gate=gate,
                summary=dict(sections=len(held), single_cell_references=len(sites),
                             missing_time=len(sites), new_live_sites=0),
                limits=dict(native_loader_verified=False, native_generation_verified=False,
                            live_presence_verified=False, route_verified=False, production_write=False)), fn


def birth_report():
    return _report_and_gate()[0]


def _verify_fields(entries, site):
    fields = dict(entries)
    require(len(fields) == len(entries) and set(fields) ==
            {b"name", b"floorid", b"borncenter", b"dir", b"createnum", b"enemy", b"graphicname"},
            "Poru CREATE fields")
    rect = _rect_from_fields(fields, center_key=b"borncenter", corner_key=b"borncorner")
    require(list(_four_ints(fields[b"borncenter"])) == site["borncenter"]
            and list(rect) == site["birth_rect"] and fields[b"enemy"].partition(b"|")[2] ==
            b"file:" + site["path"].encode("ascii") and int(fields[b"createnum"]) == site["population_cap"]
            and int(fields[b"floorid"]) == site["floor"] and int(fields[b"graphicname"]) == site["graphic"]
            and int(fields[b"dir"]) == site["direction"], "Poru CREATE values")


def private_check(root):
    """Read the two local sources and simulate the numeric predicate only."""
    root = Path(root).resolve()
    report, fn = _report_and_gate()
    rows = indexed(read(NPC)["create_rows"])
    for site in report["sites"]:
        ref, ordinal = site["key"]
        row = rows[ref, ordinal]
        path = (root / "data/npc" / ref).resolve()
        require(path.is_relative_to(root), "CREATE path")
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == site["file_sha256"]
                and sha256(raw[row[2]:row[3]]).hexdigest() == site["block_sha256"], "CREATE identity")
        _verify_fields(list(iter_blocks(path))[ordinal], site)
    exe = (root / "gmsv.exe").resolve()
    require(exe.is_relative_to(root), "binary path")
    raw = exe.read_bytes()
    require((len(raw), sha256(raw).hexdigest()) == (EXE_BYTES, EXE_EXPECTED_SHA), "binary identity")
    gate = report["gate"]
    results = replay(raw, fn, fixtures())
    allowed = [i for i, r in enumerate(results) if r["original_result"]]
    require(len(results) == gate["cases"] and allowed == gate["allowed"], "numeric gate replay")
    return dict(exe_sha256=EXE_EXPECTED_SHA, report_sha256=digest(report), create_blocks=len(report["sites"]),
                synthetic_gate_cases=len(results), allowed=len(allowed), rejected=gate["rejected"],
                native_loader_verified=False, live_presence_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else birth_report(), sort_keys=True))
