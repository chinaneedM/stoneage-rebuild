"""Audit exact CREATE references for the 51 retained exchange candidates.

The unit of evidence is a configuration block. A single-cell borncorner and
createnum=1 qualify a fixed reference, independently of any window outcome.
Neither the birth rectangle nor a callback experiment proves a live route.
"""
from collections import Counter
import json

from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REC, REPORTS, ROOT, SPECS, Site, bindings, classify_block,
    frozen_catalogue, git_blob, indexed, read, require, verify_site,
)
from tools.stoneage_quest_exchange_comparison import PATHS

BOUNDARIES = "STONEAGE-QUEST-EXCHANGE-BOUNDARIES-20261225.json"
WINDOWS = "STONEAGE-QUEST-EXCHANGE-WINDOWS-20261225.json"
GENERATION = "STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json"
PINS = {
    BOUNDARIES: "a6ff4eac7a46b3353953d50b690956581073e43a",
    WINDOWS: "629501350978bf5b1b81fa9c7c4acff51129b49f",
    GENERATION: "65ea22a70bad6d12b6f57e3d27950962f8ec6076",
}


def _load(name, pin=None):
    raw = (ROOT / REC / name).read_bytes()
    require(git_blob(raw) == (pin or PINS[name]), "placement evidence changed: " + name)
    return json.loads(raw)


def _sections(cat, previous, windows):
    inputs = previous["inputs"]
    require(inputs["carrier_sha256"] == CARRIER and windows["previous_blob"] == PINS[BOUNDARIES]
            and previous["exe_sha256"] == windows["exe_sha256"]
            and windows["limits"]["distance_and_facing_stubbed"]
            and not windows["limits"]["real_delivery"], "window scope")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]
              if classify_block(b) == "ITEM_ONLY_ACCEPT_REVIEW"}
    files = {f["sha256"]: f for f in inputs["files"]}
    scripts = {p: b["source_file_sha"] for (p, _), b in blocks.items()}
    groups = {p: q for q, paths in PATHS.items() for p in paths}
    require(len(files) == len(inputs["files"]) == len(scripts) == 27
            and set(scripts.values()) == files.keys(), "candidate files")
    seen = set()
    for path, digest in scripts.items():
        f = files[digest]
        require(f["focus"] == groups.get(path), "candidate group")
        for section in f["sections"]:
            key = path, section["ordinal"]
            require(key in blocks and key not in seen and blocks[key]["source_file_sha"] == digest
                    and blocks[key]["source_section_decoded_cp950_normalized_UTF8_sha256"]
                    == section["section_sha256"], "section identity")
            seen.add(key)
    require(seen == blocks.keys() and len(seen) == 51, "candidate coverage")
    old, new = [{(r["group"], r["script_index"]): r for r in doc["observations"]}
                for doc in (previous, windows)]
    require(len(previous["observations"]) == len(windows["observations"]) == 7
            and old.keys() == new.keys() == {(q, i) for q in PATHS for i in range(len(PATHS[q]))},
            "window scripts")
    outcomes = {}
    for (q, i), obs in new.items():
        path = PATHS[q][i]
        prior = old[q, i]
        require(prior["script_sha256"] == scripts[path]
                and prior["effects_sha256"] == obs["prior_projection_sha256"], "window script identity")
        for ordinal, kind, count in obs["section_counts"]:
            key = path, ordinal
            require(key not in outcomes and count > 0 and kind in ("accepted", "no_accept", "ack_only"),
                    "window outcome")
            outcomes[key] = kind
    require(outcomes.keys() == {k for k in blocks if k[0] in groups}, "window section coverage")
    return blocks, scripts, outcomes


def _check_report(q, report, site, path, row):
    verify_site(q, report, site, path)
    manifest = report["selected_original_files" if q == "08" else "source_manifest"]
    for name, digest in ((site.key[0], site.file_sha), (path, row[15][0][2])):
        require([r["sha256"] for r in manifest if r["path"] == name] == [digest], "manifest identity")
    # Q17 cuts a different byte range. verify_site checks file, script,
    # ordinal, floor, graphic and corner without equating its block digest.
    if q == "17":
        return
    field = "source_block_sha256" if q == "08" else "block_sha256"
    ref = next(r for r in report["source_creates"] if r[field] == site.block_sha)
    require(ref["direction"] == row[10] and ref["borncenter"] == row[8], "CREATE configuration")
    if q == "08":
        require([ref["source_start_byte"], ref["source_end_byte"]] == row[2:4]
                and ref["template_token"] == row[11] and ref["parameter_sha256"] == row[15][0][2],
                "Q08 CREATE range or script")
    else:
        require([[ref["template_path"], ref["template_ordinal"]]] == row[13]
                and ref["functionset"] == "ExChangeMan", "Q28 template")


def _generation(result, rows, fixed, exe):
    sample = {tuple(r["key"]): r for r in result["source_rows"]}
    require(len(sample) == len(result["source_rows"]) == 148 and result["original_exe_sha256"] == exe
            and not result["original_gate_execution_verified"]
            and not result["native_loader_default_verified"], "generation scope")
    # Absence from this nonfixed sample says nothing about a fixed block's
    # time field. Only the two Poru centres have explicit MISSING evidence.
    require(rows.keys() & sample.keys() == rows.keys() - fixed, "generation sample overlap")
    held = []
    for key in sorted(rows.keys() - fixed):
        row, ref = rows[key], sample[key]
        require(row[7] is None and row[8][2:] == [1, 1] and ref["birth_rect"] == row[8][:2] * 2
                and (ref["block_sha256"], ref["floor"], ref["graphic"], ref["direction"],
                     ref["population_cap"], ref["role"]) ==
                (row[4], row[5], row[6], row[10], row[9], "ExChangeMan")
                and ref["time_status"] == "MISSING" and ref["time_value"] is None
                and not ref["time_field_occurrences"]
                and ref["issues"] == ["RESPAWN_UNRESOLVED_OR_DISABLED"], "centre projection")
        held.append(dict(script=row[15][0][0], key=list(key), floor=row[5], borncenter=row[8],
                         projected_birth_rect=ref["birth_rect"], time_status=ref["time_status"],
                         issues=ref["issues"], reason="BORN_CENTER_ONLY_NO_BORNCORNER"))
    return held


def _audit():
    cat, npc = frozen_catalogue(), read(NPC)
    windows = _load(WINDOWS)
    blocks, scripts, outcomes = _sections(cat, _load(BOUNDARIES), windows)
    by_path, _, _ = bindings(cat, npc)
    rows = {k: r for k, r in indexed(npc["create_rows"]).items()
            if r[11] == "changeevent" and r[15][0][0] in scripts}
    require(len(rows) == 31 and {r[15][0][0] for r in rows.values()} == scripts.keys()
            and all(r[9] == 1 and r[15][0][2] == scripts[r[15][0][0]] for r in rows.values()),
            "candidate CREATE coverage")
    placements = {p: tuple(by_path.get(p, ())) for p in scripts}
    fixed = {s.key for sites in placements.values() for s in sites}
    require(len(fixed) == sum(map(len, placements.values())) == 29
            and fixed == {k for k, r in rows.items() if r[7] and r[7][:2] == r[7][2:] and r[8] is None}
            and all(rows[s.key][15][0][0] == p for p in placements for s in placements[p]),
            "fixed CREATE identity")
    held = _generation(_load(GENERATION)["result"], rows, fixed, windows["exe_sha256"])
    for entry in held:
        entry["sections"] = sorted(i for p, i in blocks if p == entry["script"])
    focus = []
    for q, name, _ in SPECS:
        if q not in PATHS:
            continue
        report = _load(f"STONEAGE-QUEST{q}-{name}-R1.json", REPORTS[q])
        for path in PATHS[q]:
            require(placements[path], "missing window placement")
            for site in placements[path]:
                row = rows[site.key]
                _check_report(q, report, site, path, row)
                focus.append(dict(group=q, script=path, key=list(site.key), floor=site.floor,
                                  x=site.x, y=site.y, graphic=site.graphic, direction=row[10],
                                  population_cap=row[9], file_sha256=site.file_sha,
                                  block_sha256=site.block_sha, script_sha256=scripts[path]))
    links = {key: placements[key[0]] for key in blocks}
    summary = dict(
        candidate_sections=len(links), candidate_scripts=len(scripts), source_configurations=len(rows),
        fixed_sections=sum(bool(v) for v in links.values()), fixed_scripts=sum(map(bool, placements.values())),
        fixed_sites=len(fixed), fixed_floors=len({rows[k][5] for k in fixed}),
        section_site_pairs=sum(map(len, links.values())),
        without_fixed_site_sections=sum(not v for v in links.values()), held=held,
        window=dict(scripts=len({p for p, _ in outcomes}), sections=len(outcomes), sites=len(focus),
                    floors=len({s["floor"] for s in focus}), section_outcomes=dict(Counter(outcomes.values())),
                    section_site_pairs=sum(len(links[k]) for k in outcomes), configurations=focus,
                    generation_sample_matches=0, time_status="NOT_COVERED_BY_GENERATION_SAMPLE"),
        limits=dict(live_presence_verified=False, native_spawn_gate_verified=False,
                    respawn_verified=False, distance_and_facing_verified=False,
                    route_verified=False, official_deployment_verified=False))
    return links, summary


def audit_sites() -> dict[tuple[str, int], tuple[Site, ...]]:
    """Include all candidates, even those without a qualifying fixed CREATE."""
    return _audit()[0]


def site_summary():
    return _audit()[1]


if __name__ == "__main__":
    print(json.dumps(site_summary(), indent=2, sort_keys=True))
