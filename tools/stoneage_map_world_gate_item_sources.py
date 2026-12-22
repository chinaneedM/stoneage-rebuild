"""Read-only cross-check of event 4, event 40 and access-ticket dependencies.

A condition, a listed operation and a positive encounter reference are
different observations. No shop, event, drop or dialogue is executed.
"""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import re

from tools.stoneage_map_world_gate_facing_replay import ROOT, pinned

SINK = "giiru/event/sink/sink"
ADULT = "jaruga/event/event04_"
ITEMS = (2417, 2706, 2751, 2752, 2755, 2756, 2757)
# Verify complete byte-level conditions so the existing keyword index cannot
# silently collapse a multiplier, comparison direction, or a conjunction.
SECTIONS = (
    (ADULT+"1", 1, "LV>0"), (ADULT+"2", 0, "NOWEV=4&ITEM!=2417"),
    (ADULT+"1", 0, "ITEM=2417*15"),
    (SINK+"07", 0, "ENDEV=4&ENDEV=40"), (SINK+"07", 1, "ENDEV=4&NOWEV=40&ITEM=2706"),
    (SINK+"07", 2, "ENDEV=4"), (SINK+"01", 1, "NOWEV=40&ITEM!=2706"),
    (SINK+"02", 0, "LV>0&NOWEV=40&ENDEV=4&ITEM=2706"),
    ("quiz/uketuke", 0, "LV>69"), ("quiz/uketuke", 1, "LV>49"),
    ("quiz/uketuke", 2, "LV>29"), ("quiz/uketuke", 3, "LV>0"),
    ("quiz/uketuke2", 0, "LV>69"),
)


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def fields(raw, row, condition):
    lines = raw.splitlines()
    i = row["source_type_line"] - 1
    require(0 <= i < len(lines), "missing TYPE")
    label, sep, value = lines[i].strip().partition(b":")
    require(sep and label == b"TYPE" and value.strip() == row["raw_type"].encode(), "TYPE mismatch")
    commands = {}
    for line in lines[i+1:]:
        line = line.strip()
        if line == b"EventEnd" or line.startswith((b"TYPE:", b"EventNo:")):
            break
        k, delim, val = line.partition(b":")
        if not delim or k not in (b"EVENT", b"GetItem", b"DelItem", b"EndSetFlg"):
            continue
        key, token = k.decode("ascii"), val.strip().decode("ascii")
        require(key not in commands, "ambiguous section operation")
        if key != "EVENT":
            require(re.fullmatch(r"[0-9]+(?:\*[0-9]+)?", token) is not None, "unqualified numeric operation")
        commands[key] = token
    require(commands.pop("EVENT", None) == condition and
            sha256(condition.encode("ascii")).hexdigest() == row["condition_expression_decoded_cp950_UTF8_sha256"],
            "event predicate mismatch")
    for token in ("GetItem", "DelItem", "EndSetFlg"):
        expected = row["end_set_flags"] if token == "EndSetFlg" else row["item_numeric_refs"].get(token, [])
        actual = [int(commands[token].split("*")[0])] if token in commands else []
        require(expected == actual, "command ID or count mismatch")
    return commands


def event_sources(npc):
    catalog = pinned(ROOT/"STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json",
                     "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2")
    pairs = pinned(ROOT/"STONEAGE-INTEGRATION40-FOUR-CAVE-FLAG-BYPASS-FLOOR2000-SOURCE-R1.json",
                   "63db0b971c3d03a8eddc5a3790bcc17baff8c44c")["original_same_archive_exact_flag_setter_pairs"]
    rows = catalog["source_event_blocks"]
    result = []
    for path, ordinal, condition in SECTIONS:
        row, = (r for r in rows if r["script_path"] == path and r["script_block_ordinal"] == ordinal)
        raw = (npc / path).read_bytes()
        require(sha256(raw).hexdigest() == row["source_file_sha"], "event script drift")
        commands = fields(raw, row, condition)
        if "EndSetFlg" in commands:
            pair, = (p for p in pairs if p["flag"] == int(commands["EndSetFlg"]))
            primary = pair["different_source_flag_setter"]
            require(primary["path"] == path and primary["original_sha256"] == row["source_file_sha"]
                    and pair["shortcut"]["original_arg_path"].startswith("my/")
                    and primary["direct_raw_first_ACCEPT_EVENT_predicate_verified"] == condition,
                    "conflicting event source")
        result.append(dict(path=path, ordinal=ordinal, event_number=row["event_number"],
                           kind=row["raw_type"], condition=condition, commands=commands))
    grants = {i: sorted((r["script_path"], r["script_block_ordinal"]) for r in rows
                        if not r["script_path"].startswith("my/")
                        and i in r["item_numeric_refs"].get("GetItem", [])) for i in ITEMS}
    return dict(sections=result, indexed_noncustom_getitem=grants, shortcut_scripts_used=False)


def positive_sources(enemies, groups, areas, *, items=ITEMS):
    """Keep zero-weight candidates separate. Respect first-record identity."""
    def first(rows):
        table = {}
        for r in rows:
            table.setdefault(r["id"], r)
        return table

    primary, formation = first(enemies), first(groups)
    result = []
    for item in items:
        slots = [(r["id"], n, value) for r in primary.values()
                 for n, (key, value) in enumerate(zip(r["itemids"], r["itemprobs"], strict=True))
                 if key == item]
        candidates = {e for e, _, weight in slots if weight > 0}
        linked = {g for g, row in formation.items()
                  if any(e in candidates and w > 0 for e, w in zip(row["enemyids"], row["enemyprobs"], strict=True))}
        floors = Counter()
        controls = set()
        for row in areas:
            if row["pmax"] <= 0 or row["enemymax"] <= 0:
                continue
            if any(g in linked and w > 0 for g, w in zip(row["groupids"], row["groupprobs"], strict=True)):
                floors[row["floor"]] += 1
                controls.add((row["event_now"], row["event_end"]))
        result.append(dict(item=item, slot_count=len(slots), positive_enemy_count=len(candidates),
                           positive_group_count=len(linked), area_rows=sum(floors.values()),
                           floor_ids=sorted(floors), event_field_pairs=sorted(controls)))
    return result


def active_tables(npc, setup):
    from tools.stoneage_encount_chain_probe import setup_values, parse_encount, parse_group, parse_enemy

    original = (ROOT/"STONEAGE-25-ENCOUNT-CHAIN-R1.txt").read_bytes()
    require(sha1(b"blob %d\0" % len(original) + original).hexdigest()
            == "06eac4aae62f72e372d5ca9feda3fa76a47db538", "encounter manifest drift")
    report = original.decode("utf-8")
    config = setup_values(setup)
    data_dir = npc.parent
    rows = {}
    identity = {}
    for k, parse in (("enemy", parse_enemy), ("group", parse_group), ("encount", parse_encount)):
        name = Path(config[k+"file"].replace(chr(92), "/")).name
        path = data_dir / name
        digest = sha256(path.read_bytes()).hexdigest()
        require(f"ACTIVE_FILE|{k}|{name}|sha256={digest}" in report.splitlines(), "active data source changed")
        raw, rows[k], bad, *_ = parse(path)
        require(not bad and len(raw) == len(rows[k]) > 0, "incomplete active records")
        identity[k] = dict(name=name, sha256=digest, parsed=len(raw))
    return rows, identity


def inspect(npc, setup):
    rows, identity = active_tables(npc, setup)
    return dict(schema="stoneage.map-world.gate-item-sources.r1", inputs=identity,
                encounter_references=positive_sources(rows["enemy"], rows["group"], rows["encount"]),
                **event_sources(npc), drops_executed=False, event_selection_verified=False,
                predicates_applied=False, grants_executed=False, new_active_edges=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npc-dir", type=Path, required=True)
    parser.add_argument("--setup", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect(args.npc_dir, args.setup), sort_keys=True))
