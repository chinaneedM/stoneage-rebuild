"""Read-only audit of privately supplied mixed25 exchange inputs.

Emit numeric operands, source digests and aggregate counts only. No dialogue,
item names, callback strings, save data or executable behaviour is exported.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_item05_shop_stock import parse_table
from tools.stoneage_itemset_schema_probe import INDEX
from tools.stoneage_preserved_item_shop_r44 import EXPECTED, parse_items
from tools.stoneage_quest_exchange_audit import (
    Case, REC, REPORTS, ROOT, SPECS, audit, frozen_catalogue, git_blob, require,
)

FOCUS = {
    "08": {f"sainasu/event/nevent03_{n}" for n in (1, 2, 3)},
    "17": {f"jaruga/event/bait_03{n}2" for n in "abc"},
    "28": {"sainasu/event/nevent02_2"},
}
ROLES = ("predicate_ITEM", "DelItem", "GetItem")
FIELDS = ("initfunc", "upinums", "campile")


def digest(raw):
    return sha256(raw).hexdigest()


def checked(root, name, pin):
    path = (root / name).resolve()
    require(path.is_relative_to(root) and path.is_file(), "missing or external source")
    raw = path.read_bytes()
    require((len(raw), digest(raw)) == pin, "source identity mismatch")
    return raw


def check_setup(raw):
    keys = [f"itemset{n}file".encode() for n in range(3, 7)]
    settings = []
    for line in raw.splitlines():
        key, sep, value = line.partition(b"#")[0].partition(b"=")
        key = key.strip().lower()
        if sep and key in keys:
            require(value.strip() == b"data/itemset.txt", "unexpected item table")
            settings.append(key)
    require(sorted(settings) == keys, "missing or duplicate item table binding")


def number(value):
    if not value:
        return None
    require(re.fullmatch(rb"-?[0-9]+", value), "unexpected item numeric field")
    return int(value)


def table_audit(raw, ids):
    """Join complete physical rows to the existing non-comment projection."""
    physical = parse_table(raw)
    items, count = parse_items(raw)
    marked = {i for i, row in physical.items() if row["marked"]}
    require(set(physical) - marked == set(items) and ids <= set(items),
            "inconsistent projections or missing/marked item")
    lines = raw.splitlines()
    counts = {key: Counter() for key in FIELDS}
    selected = []
    for item, record in sorted(physical.items()):
        line = record["line"]
        if item in marked:
            cells = [c.strip() for c in lines[line - 1].split(b",")]
        else:
            n, _, body, cells = items[item]
            require((line, record["sha256"]) == (n, digest(body)), "item row mismatch")
        init = bool(cells[INDEX["initfunc"]])
        counts["initfunc"]["present" if init else "blank"] += 1
        values = {key: number(cells[INDEX[key]]) for key in ("campile", "upinums")}
        for key, value in values.items():
            counts[key]["blank" if value is None else str(value)] += 1
        if item in ids:
            numeric = {k: number(cells[INDEX[k]]) for k in ("imagenumber", "cost", "type", "level")}
            selected.append(dict(id=item, line=line, sha256=record["sha256"],
                                 initfunc_present=init, **values, **numeric))
    return dict(physical=len(physical), unmarked=count, marked_ids=sorted(marked),
                columns_one_based={k: INDEX[k] + 1 for k in FIELDS},
                physical_counts=counts, items=selected)


def operands(value):
    out = []
    for token in value.split(","):
        match = re.fullmatch(r"([0-9]+)(?:\*([1-9][0-9]*))?", token)
        require(match, "invalid item operand")
        out.append([int(match[1]), int(match[2]) if match[2] else None])
    return out


def inspect_section(lines, block, candidate):
    """Keep operand order, negation and absent quantities. No dispatch inference."""
    start = block["source_eventno_line"] - 1
    anchor = block["source_type_line"] - 1
    end = next((i for i in range(start, len(lines)) if lines[i].strip() == "EventEnd"), None)
    require(end is not None and 0 <= start < anchor < end
            and lines[start].strip() == "EventNo:-1" and lines[anchor].strip() == "TYPE:ACCEPT",
            "section anchor")
    section = "\n".join(lines[start:end + 1]) + "\n"
    require(digest(section.encode()) == block["source_section_decoded_cp950_normalized_UTF8_sha256"],
            "section digest")
    fields = {}
    bare = 0
    for line in lines[start:end]:
        if not line.strip():
            continue
        k, sep, v = line.strip().partition(":")
        if not sep:
            bare += 1
            continue
        require(k not in fields, "repeated section key")
        fields[k] = v.strip()
    expression = fields["EVENT"]
    require(digest(expression.encode()) == block["condition_expression_decoded_cp950_UTF8_sha256"],
            "condition digest")
    predicates = []
    keywords = Counter()
    for branch, group in enumerate(expression.split(","), 1):
        for term in group.split("&"):
            match = re.fullmatch(r"(ITEM|LV|DR)(!=|=|<|>)([0-9]+(?:\*[1-9][0-9]*)?)", term)
            require(match, "unrecognized condition")
            keywords[match[1]] += 1
            if match[1] == "ITEM":
                require(match[2] in ("=", "!="), "unexpected item predicate")
                predicates.append([branch, *operands(match[3])[0], match[2] == "!="])
    amounts = {k: operands(fields[k]) for k in ("DelItem", "GetItem")}
    refs = {k: {v[0] for v in values} for k, values in amounts.items()}
    refs["predicate_ITEM"] = {v[1] for v in predicates}
    require({k: sorted(v) for k, v in refs.items()} == block["item_numeric_refs"], "item IDs differ")
    extras = set(fields) - set(block["source_operations"])
    extras = {key for key in extras if not re.fullmatch(r"[A-Za-z]+Msg[0-9]*", key)}
    require(extras <= {"DelStone", "KeyWord"}, "unreviewed field")
    missing = sorted(set(keywords) - set(block["condition_keywords"]))
    if isinstance(candidate, Case):
        require(not extras and not missing and candidate.condition == expression
                and candidate.args == f"EVENT:{expression}|DelItem:{fields['DelItem']}|GetItem:{fields['GetItem']}",
                "fixture operands disagree")
    return dict(ordinal=block["script_block_ordinal"], section_sha256=digest(section.encode()),
                prior="fixture" if isinstance(candidate, Case) else candidate,
                predicate_ITEM=predicates, **amounts, extra_fields=sorted(extras),
                extra_condition_keys=missing, unparsed_lines=bare)


def focus_hashes(q):
    name = next(n for code, n, _ in SPECS if code == q)
    raw = (ROOT / REC / f"STONEAGE-QUEST{q}-{name}-R1.json").read_bytes()
    require(git_blob(raw) == REPORTS[q], "changed focus report")
    report = json.loads(raw)
    if q == "08":
        return {r[0]: r[1] for r in report["prior_item01_numeric_rows_2469_to_2474"]}
    return {r.get("item_id", r.get("item_ID")): s["sha256"]
            for r in report["source_items"] for s in r["source_rows"] if s["table"] == "itemset.txt"}


def run(root):
    root = Path(root).resolve()
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    cat = frozen_catalogue()
    scripts = {v["path"]: v for v in cat["source_scripts"]}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]}
    _, candidates = audit()
    paths = {p for p, _ in candidates}
    require((len(paths), len(candidates)) == (27, 51) and set.union(*FOCUS.values()) <= paths,
            "candidate scope changed")
    roles = {k: set() for k in ROLES}
    focus_ids = defaultdict(set)
    files, rows = [], []
    for path in sorted(paths):
        entry = scripts[path]
        pin = entry["original_size"], entry["original_sha256"]
        raw = checked(root, "data/npc/" + path, pin)
        text = raw.decode("cp950")
        require(text.encode("cp950") == raw, "script encoding")
        lines = text.replace("\r\n", "\n").splitlines()
        group = next((q for q in FOCUS if path in FOCUS[q]), None)
        sections = []
        for key in sorted(k for k in candidates if k[0] == path):
            block = blocks[key]
            require(block["source_file_sha"] == pin[1], "catalogue script mismatch")
            sections.append(inspect_section(lines, block, candidates[key]))
            for role, ids in block["item_numeric_refs"].items():
                roles[role].update(ids)
                if group:
                    focus_ids[group].update(ids)
        files.append(dict(sha256=pin[1], focus=group, sections=sections))
        rows.extend(sections)
    table = table_audit(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]),
                        set.union(*roles.values()))
    require((table["physical"], table["unmarked"]) == (13254, 13252), "item row counts")
    hashes = {r["id"]: r["sha256"] for r in table["items"]}
    for q, ids in focus_ids.items():
        expected = focus_hashes(q)
        require(all(hashes[i] == expected.get(i) for i in ids), "focus item row digest")
    return dict(schema="stoneage.quest.exchange.inputs.r1", carrier_sha256=cat["source"]["original_RAR_sha256"],
                setup_sha256=EXPECTED["setup.cf"][1], itemset_sha256=EXPECTED["data/itemset.txt"][1],
                files=files, table=table, focus_item_ids={q: sorted(v) for q, v in focus_ids.items()},
                summary=dict(scripts=len(files), sections=len(rows), unique_items=len(hashes),
                             distinct_ids_by_role={k: len(v) for k, v in roles.items()},
                             additional_fields=Counter(k for r in rows for k in r["extra_fields"]),
                             additional_condition_sections=Counter(k for r in rows for k in r["extra_condition_keys"]),
                             unparsed_lines=sum(r["unparsed_lines"] for r in rows),
                             implicit_deletion_sections=sum(any(q is None for _, q in r["DelItem"]) for r in rows)),
                operand_columns=dict(predicate_ITEM=["alternative_1_based", "id", "quantity", "negated"],
                                     DelItem=["id", "quantity"], GetItem=["id", "quantity"]),
                limits=dict(implicit_quantity_is_null=True, original_runtime_executed=False,
                            item_initialization_verified=False, stacking_verified=False,
                            section_priority_verified=False, original_payload_exported=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().root), sort_keys=True, indent=2))
