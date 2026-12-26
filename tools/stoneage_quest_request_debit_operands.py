"""Verify the ordered debit quantities omitted from the item-ID projection.

The frozen catalogue index identifies each source section. Numeric terms
use [item, quantity], where null means no quantity suffix. An unresolved
line has null for the entire operand list, never an empty debit.
"""
import argparse
from collections import Counter
from functools import cache
import json
from pathlib import Path
import re

from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, git_blob, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_index import CATALOGUE_BLOB
from tools.stoneage_quest_request_relay import serialize


NAME = "STONEAGE-QUEST-REQUEST-DEBIT-OPERANDS-20261226.json"
BLOB = "efc543af08d3fef4cb55162b4b55a677430d05d3"
FORM = re.compile(rb"[0-9]+(?:\*[0-9]+)?(?:,[0-9]+(?:\*[0-9]+)?)*")


def _scope():
    blocks = frozen_catalogue()["source_event_blocks"]
    targets = {i: b for i, b in enumerate(blocks) if "DelItem" in b["source_operations"]}
    require(len(blocks) == 1349 and len(targets) == 442
            and len({r["script_path"] for r in targets.values()}) == 198
            and all(r["source_operations"]["DelItem"] == 1 and r["source_End_found"]
                    for r in targets.values()), "different debit scope")
    return targets


def _parse(raw):
    if not FORM.fullmatch(raw):
        return None
    terms = []
    for token in raw.split(b","):
        item, sep, quantity = token.partition(b"*")
        terms.append([int(item), int(quantity) if sep else None])
    return terms


def _section(lines, block):
    first = block["source_type_line"] - 1
    require(lines[first].strip() == b"TYPE:" + block["raw_type"].encode("ascii"), "wrong source type")
    rows = []
    for position, raw in enumerate(lines[first+1:], first+2):
        line = raw.strip()
        require(not line.startswith(b"TYPE:"), "debit crossed a section")
        if line == b"EventEnd":
            break
        if line.startswith(b"DelItem:"):
            rows.append([position, _parse(line[8:])])
    else:
        raise ValueError("unclosed debit section")
    require(len(rows) == 1, "missing or ambiguous debit line")
    return rows[0]


def _measure(root):
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    loaded, rows = {}, []
    for index, block in _scope().items():
        name = block["script_path"]
        require(block["source_file_sha"] == pins[name][1], "different NPC source")
        if name not in loaded:
            loaded[name] = checked(Path(root).resolve(), "data/npc/" + name, pins[name]).splitlines()
        rows.append([index, *_section(loaded[name], block)])
    return dict(schema="stoneage.quest.request-debit-operands.r1", carrier=CARRIER,
                catalogue=CATALOGUE_BLOB, columns=["catalogue_index", "line_one_based", "terms"], rows=rows)


def _kind(block, terms):
    unknown = "DelItem" in block["has_noninteger_operation_arguments"]
    require((terms is None) == unknown, "changed unresolved line")
    if unknown:
        return "unresolved"
    require(type(terms) is list and terms and all(type(t) is list and len(t) == 2 and type(t[0]) is int
            and (t[1] is None or (type(t[1]) is int and t[1] > 0)) for t in terms),
            "invalid quantity or item")
    require(_same(sorted({i for i, _ in terms}), block["item_numeric_refs"]["DelItem"]),
            "different item identity")
    explicit = sum(q is not None for _, q in terms)
    return "omitted" if not explicit else "explicit" if explicit == len(terms) else "mixed"


def _verify(doc):
    scope = _scope()
    require(doc["carrier"] == CARRIER and doc["catalogue"] == CATALOGUE_BLOB
            and len(doc["rows"]) == len(scope), "unverified numeric source")
    result = {}
    for (index, b), (i, line, terms) in zip(scope.items(), doc["rows"], strict=True):
        require(type(i) is type(line) is int and i == index and line > b["source_type_line"],
                "shifted source position")
        category = _kind(b, terms)
        name, ordinal = b["script_path"], b["script_block_ordinal"]
        require((name, ordinal) not in result, "duplicate debit row")
        result[name, ordinal] = dict(script=name, ordinal=ordinal, line=line, role=b["raw_type"],
                                     number=b["event_number"], terms=terms, form=category,
                                     section=b["source_section_decoded_cp950_normalized_UTF8_sha256"])
    require(git_blob((serialize(doc)+"\n").encode()) == BLOB, "changed debit operands")
    return result


@cache
def _rows():
    return serialize(list(_verify(_load(NAME, BLOB)).values()))


def by_section():
    return {(r["script"], r["ordinal"]): r for r in json.loads(_rows())}


def report():
    entries = list(by_section().values())
    groups = {kind: dict(Counter(r["form"] for r in entries if r["role"] == kind))
              for kind in ("REQUEST", "ACCEPT", "MESSAGE")}
    terms = [t for r in entries if r["terms"] for t in r["terms"]]
    require(groups == {"REQUEST": {"omitted": 6, "explicit": 5},
                       "ACCEPT": {"omitted": 190, "explicit": 171, "mixed": 2, "unresolved": 11},
                       "MESSAGE": {"omitted": 54, "explicit": 3}}
            and len(terms) == 738 and sum(q is None for _, q in terms) == 482, "quantity denominator")
    return dict(schema="stoneage.quest.request-debit-operand-review.r1", source=BLOB,
                files=len({r["script"] for r in entries}), sections=len(entries), by_role=groups,
                numeric_terms=len(terms), unresolved_with_numeric_refs=sum(
                    "DelItem" in b["has_noninteger_operation_arguments"] and
                    bool(b["item_numeric_refs"].get("DelItem")) for b in _scope().values()),
                limits=dict(debit_executed=False, quantity_semantics=False, player_write=False), entries=entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--root", type=Path)
    mode.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.root:
        data = _measure(args.root)
        _verify(data)
    else:
        data = report()
        if not args.details:
            del data["entries"]
    print(serialize(data))
