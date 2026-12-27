"""Verify transfer positions before comparing observed direct grants.

The transfer table numbers only contexts containing operations. Its index is
not the ordinal used by dialogue receipts. An omitted quantity remains None.
No command is executed and no source declaration is treated as an award.
"""
import argparse
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_debit_operands as debits
from tools import stoneage_quest_request_random_operands as random
from tools.stoneage_character_npc_exchange_reference import CATALOGUE, CATALOGUE_BLOB
from tools.stoneage_character_npc_world_census import PINS
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-23-NPC-ITEM-TRANSFERS-R1.json"
BLOB = "6b31accf02b95c63faa88a6055d99a78341eb099"
FIELDS = ("GetItem", "DelItem", "GetRandItem")
ROWS_SHA256 = "b63b291a746fb4f5ac3ee27ee27a83f4d0906ef6e6925cf652ced47cc479714f"


def _components(raw, slots):
    """Preserve comma and ampersand positions, empty operands and unfinished quantities."""
    entries = []
    for j, (group, slot) in enumerate(zip(raw.split(","), slots, strict=True), 1):
        require(_same(slot[:2], [j, group]), "shifted comma position")
        for k, (text, part) in enumerate(zip(group.split("&"), slot[2], strict=True), 1):
            item = qty = None
            if not text:
                kind = "EMPTY_COMPONENT"
            elif text == "EVDEL":
                kind = "SYMBOLIC_OR_UNRESOLVED"
            else:
                code, sep, amount = text.partition("*")
                require(code.isdecimal() and (not amount or amount.isdecimal()), "unexpected numeric form")
                item = int(code)
                if not sep:
                    kind = "BARE_ITEM_INTEGER"
                elif amount:
                    kind, qty = "EXPLICIT_QUANTITY", int(amount)
                else:
                    kind = "INCOMPLETE_QUANTITY"
            require(_same(part, [k, text, kind, item, qty]), "different transfer component")
            entries.append([item, qty, kind])
    return entries


def _join(blocks, file, line, context):
    path, _, sha, _, refs, contexts, _ = file
    roles = {role for ref in refs for role in ref[8]}
    require(len(roles) <= 1, "ambiguous transfer owner")
    if "ExChangeMan" not in roles:
        return None
    require(type(context) is int and 0 <= context < len(contexts), "missing transfer context")
    ctx = contexts[context]
    block = blocks.get((path, ctx["type_line"]))
    require(block and block["source_file_sha"] == sha
            and _same([block["source_type_line"], block["raw_type"], block["source_eventno_line"]],
                      [ctx["type_line"], ctx["type"], ctx["first_line"]])
            and block["source_type_line"] < line < ctx["EventEnd_line"], "different transfer section")
    return block


def _crosscheck(block, field, line, terms, debit_index, random_index):
    key = block["script_path"], block["script_block_ordinal"]
    numeric = sorted({item for item, _, _ in terms if item is not None})
    require(_same(block["source_operations"].get(field), 1)
            and _same(block["item_numeric_refs"].get(field, []), numeric), "different transfer items")
    simple = all(form in ("BARE_ITEM_INTEGER", "EXPLICIT_QUANTITY") for _, _, form in terms)
    values = [[item, qty] for item, qty, _ in terms] if simple else None
    if field == "GetItem":
        require(simple and len(numeric) == len(terms) and all(q is None or q > 0 for _, q in values),
                "ambiguous direct grant")
        return values
    if field == "DelItem":
        other, name, expected = debit_index[key], "terms", values
    else:
        other, name, expected = random_index[key], "slots", [v[0] for v in terms]
    require(other["section"] == block[random.SECTION] and _same([other["line"], other[name]], [line, expected]),
            "different debit or random operands")


def _scan(doc, npc, catalogue):
    sources = {r[0]: r[:4] for r in npc["source_files"]}
    require(len(sources) == len(npc["source_files"]) == doc["private_source_zip"]["members"] == 2205
            and doc["parent_RAR_sha256"] == npc["original_rar_sha256"] == CARRIER, "different source inventory")
    for name, blob in ((NPC, PINS[NPC]), (CATALOGUE, CATALOGUE_BLOB), (random.WORLD, random.WORLD_BLOB)):
        require(doc["input_git_blobs"]["research/recovered/"+name] == blob, "different transfer manifest")
    blocks = {(b["script_path"], b["source_type_line"]): b for b in catalogue}
    require(len(blocks) == len(catalogue), "duplicate source anchor")
    expected = {(b["script_path"], b["script_block_ordinal"], field)
                for b in catalogue for field in FIELDS if field in b["source_operations"]}
    debit_index, random_index = debits.by_section(), random.by_section()
    seen, grants, uses = set(), [], []
    for fi, f in enumerate(doc["files"]):
        path = f[0]
        require(_same(f[:4], sources.get(path)), "different transfer file")
        for oi, (line, field, raw, sha, ctx, slots) in enumerate(f[6]):
            require(type(line) is int and field in FIELDS, "invalid operation")
            parts = _components(raw, slots)
            b = _join(blocks, f, line, ctx)
            ordinal = None
            if b is not None:
                ordinal = b["script_block_ordinal"]
                key = path, ordinal, field
                require(key in expected and key not in seen, "duplicate or unexpected transfer")
                seen.add(key)
                terms = _crosscheck(b, field, line, parts, debit_index, random_index)
                if field == "GetItem":
                    grants.append(dict(script=path, ordinal=ordinal, section=b[random.SECTION],
                                       type_line=b["source_type_line"], number=b["event_number"], role=b["raw_type"],
                                       context=ctx, line=line, position=[fi, oi], line_sha256=sha, terms=terms))
            uses.append(dict(script=path, ordinal=ordinal, position=[fi, oi], line=line, field=field,
                             items=[v[0] for v in parts if v[0] is not None]))
    require(seen == expected, "missing exchange section")
    return grants, uses


def _summary(grants, uses):
    terms = [t for r in grants for t in r["terms"]]
    return dict(operations=dict(Counter(r["field"] for r in uses)),
                exchange_operations=dict(Counter(r["field"] for r in uses if r["ordinal"] is not None)),
                direct=len(grants), roles=dict(Counter(r["role"] for r in grants)),
                shifted_context=sum(r["context"] != r["ordinal"] for r in grants),
                terms=len(terms), items=len({v for v, _ in terms}),
                omitted=sum(q is None for _, q in terms), above_one=sum(q is not None and q > 1 for _, q in terms),
                multiple=sum(len(r["terms"]) > 1 for r in grants),
                unsorted=sum(r["terms"] != sorted(r["terms"]) for r in grants))


@cache
def _public():
    grants, uses = _scan(_load(NAME, BLOB), read(NPC), frozen_catalogue()["source_event_blocks"])
    require(digest([grants, uses]) == ROWS_SHA256, "changed transfer provenance")
    return serialize(dict(schema="stoneage.quest.request-grant-operands.r1", transfers=BLOB,
                          catalogue=CATALOGUE_BLOB, debit=debits.BLOB, random=random.BLOB, sha256=ROWS_SHA256,
                          summary=_summary(grants, uses), grants=grants, uses=uses,
                          limits=dict(implicit_quantity_proven=False, reward_observed=False, drops=False,
                                      travel=False, player_write=False, gameplay=False)))


@cache
def _index():
    table = {(b["script_path"], b["script_block_ordinal"]): (b[random.SECTION], ())
             for b in frozen_catalogue()["source_event_blocks"]}
    for r in json.loads(_public())["grants"]:
        table[r["script"], r["ordinal"]] = (r["section"], tuple(map(tuple, r["terms"])))
    return MappingProxyType(table)


def check_requests(key, section, requested):
    """Check only the confirmed samples whose complete request list was recorded.

    In this cohort each unsuffixed term was observed once. This is not an
    assumed award for other inputs, service stops, refusals or failed writes.
    """
    require(len(key) == 2 and type(key[0]) is str and type(key[1]) is int, "invalid grant position")
    source = _index().get(tuple(key))
    require(source is not None and section == source[0], "unrelated grant section")
    ordered = [item for item, qty in source[1] for _ in range(1 if qty is None else qty)]
    require(_same(requested, ordered), "different grant order or quantity")


def report(*, item=None):
    doc = json.loads(_public())
    if item is None:
        return doc
    require(type(item) is int and item > 0, "invalid transfer item")
    uses = [r for r in doc["uses"] if item in r["items"]]
    require(uses, "item not in transfer table")
    grants = [r for r in doc["grants"] if any(code == item for code, _ in r["terms"])]
    return dict(item=item, uses=uses, grants=grants, scope_sha256=doc["sha256"], transfers=BLOB,
                operations=dict(Counter(r["field"] for r in uses)), limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details", action="store_true")
    mode.add_argument("--item", type=int)
    args = parser.parse_args()
    result = report(item=args.item)
    print(serialize(result if args.details or args.item is not None else result["summary"]))
