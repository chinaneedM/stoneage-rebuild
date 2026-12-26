"""Verify the comma fields of each GetRandItem declaration without drawing.

WORLD09 retains the sorted distinct IDs for each section. The source projection
preserves repetitions and represents an empty field as null. Positions below
are one-based source positions, with no implied runtime range or probability.
"""
import argparse
from collections import Counter
from pathlib import Path
import re

from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked, digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-RANDOM-OPERANDS-20261226.json"
BLOB = "105b601ec0b800e923c608720fd09730533d1327"
WORLD = "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-09-GETRANDITEM-SOURCE-SLOTS-R1.json"
WORLD_BLOB = "0c0841b43cfb6b3964b7f1f2753fc8405b004bfb"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
FIELD = "GetRandItem"


def _scope():
    catalogue = frozen_catalogue()
    world = _load(WORLD, WORLD_BLOB)
    graph = world["source_original_script_graph"]
    require(graph["git_blob_sha"] == CATALOGUE_BLOB and graph["original_archive_sha256"] == CARRIER,
            "different candidate catalogue")
    rows = world["original_getranditem_blocks"]
    owners = {(r["script_path"], r["block_ordinal"]): r for r in rows}
    pins = {s["path"]: (s["original_size"], s["original_sha256"]) for s in catalogue["source_scripts"]}
    scope = {i: b for i, b in enumerate(catalogue["source_event_blocks"]) if FIELD in b["source_operations"]}
    require(len(rows) == len(owners) == len(scope) == 50 and
            len({b["script_path"] for b in scope.values()}) == 33, "candidate owner count")
    for b in scope.values():
        path = b["script_path"]
        row = owners.pop((path, b["script_block_ordinal"]), None)
        require(row and row["source_file_sha256"] == b["source_file_sha"] == pins[path][1]
                and row["type_line"] == b["source_type_line"] and row["source_type"] == b["raw_type"]
                and row["source_section_sha256"] == b[SECTION] and b["source_End_found"]
                and b["source_operations"][FIELD] == 1 and
                row["original_item_candidates_ordered"] == b["item_numeric_refs"][FIELD],
                "candidate section mismatch")
    return scope, pins


def _section(lines, block):
    first, anchor = block["source_eventno_line"] - 1, block["source_type_line"] - 1
    require(0 <= first < anchor < len(lines)
            and lines[first].strip() == "EventNo:" + str(block["event_number"])
            and lines[anchor].strip() == "TYPE:" + block["raw_type"], "candidate anchor")
    found = []
    for index in range(anchor + 1, len(lines)):
        line = lines[index].strip()
        require(not line.startswith(("TYPE:", "EventNo:")), "candidate crossed a section")
        if line == "EventEnd":
            section = "\n".join(lines[first:index + 1]) + "\n"
            require(digest(section.encode()) == block[SECTION], "candidate section digest")
            break
        if line.startswith(FIELD + ":"):
            value = line.partition(":")[2]
            cells = value.split(",")
            require(any(cells) and all(not v or re.fullmatch("[1-9][0-9]*", v) for v in cells),
                    "invalid candidate field")
            found.append([index + 1, [int(v) if v else None for v in cells], digest(value.encode())])
    else:
        raise ValueError("unclosed candidate section")
    require(len(found) == 1, "missing or duplicate candidate declaration")
    return found[0]


def _measure(root):
    root = Path(root).resolve()
    scope, pins = _scope()
    files, rows = {}, []
    for i, b in scope.items():
        path = b["script_path"]
        if path not in files:
            raw = checked(root, "data/npc/" + path, pins[path])
            text = raw.decode("cp950")
            require(text.encode("cp950") == raw, "script encoding")
            files[path] = text.splitlines()
        rows.append([i, *_section(files[path], b)])
    return dict(schema="stoneage.quest.request-random-operands.r1", carrier=CARRIER,
                catalogue=CATALOGUE_BLOB, world09=WORLD_BLOB,
                columns=["catalogue_index", "line_one_based", "slots", "argument_sha256"], rows=rows)


def _positions(slots, expected, argument):
    require(type(slots) is list and slots and
            all(v is None or (type(v) is int and v > 0) for v in slots), "invalid candidate slots")
    seen, empty, repeated = set(), [], []
    for position, item in enumerate(slots, 1):
        if item is None:
            empty.append(position)
        elif item in seen:
            repeated.append(position)
        else:
            seen.add(item)
    require(seen and sorted(seen) == expected, "different candidate IDs")
    literal = ",".join("" if v is None else str(v) for v in slots)
    require(digest(literal.encode()) == argument, "candidate argument digest")
    form = "repeated" if repeated else "exact" if slots == expected else "reordered"
    return dict(form=form, empty_positions=empty, repeated_positions=repeated)


def _verify(doc):
    scope, _ = _scope()
    require(doc["carrier"] == CARRIER and doc["catalogue"] == CATALOGUE_BLOB
            and doc["world09"] == WORLD_BLOB and len(doc["rows"]) == len(scope),
            "unverified candidate projection")
    result = {}
    for (index, b), (i, line, slots, argument) in zip(scope.items(), doc["rows"], strict=True):
        require(type(i) is type(line) is int and i == index and line > b["source_type_line"],
                "shifted candidate section")
        path, ordinal = b["script_path"], b["script_block_ordinal"]
        ids = b["item_numeric_refs"][FIELD]
        result[path, ordinal] = dict(script=path, ordinal=ordinal, section=b[SECTION], kind=b["raw_type"],
                                     line=line, slots=slots, argument_sha256=argument, catalogue_ids=ids,
                                     **_positions(slots, ids, argument))
    require(git_blob((serialize(doc) + "\n").encode()) == BLOB, "changed candidate projection")
    return result


def by_section(root=None):
    return _verify(_load(NAME, BLOB) if root is None else _measure(root))


def report(root=None):
    rows = list(by_section(root).values())
    positions = [v for r in rows for v in r["slots"]]
    summary = dict(sections=len(rows), files=len({r["script"] for r in rows}),
                   forms=dict(Counter(r["form"] for r in rows)), source_positions=len(positions),
                   numeric_positions=sum(v is not None for v in positions), empty_positions=positions.count(None),
                   repeated_positions=sum(len(r["repeated_positions"]) for r in rows),
                   catalogue_positions=sum(len(r["catalogue_ids"]) for r in rows),
                   distinct_ids=len(set(positions) - {None}))
    return dict(schema="stoneage.quest.request-random-operand-review.r1", source=BLOB, world09=WORLD_BLOB,
                summary=summary, entries=rows, limits=dict(runtime_slots=False, selection=False,
                probability=False, service_return=False, award=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--root", type=Path, help="verify private NPC files and emit the numeric receipt")
    mode.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.root:
        result = _measure(args.root)
        _verify(result)
    else:
        result = report()
        if not args.details:
            result = result["summary"]
    print(serialize(result))
