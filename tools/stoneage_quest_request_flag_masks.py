"""Verify the 512 packed, distinct-item inputs at one preloaded flag-71 contact.

Bit i includes bit_items[i] in ascending slot order. Every observation starts
independently with the same flags. No path, source of items, or save follows.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_flag_71 as prior
from tools.stoneage_quest_exchange_audit import CARRIER, REPORTS, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_condition_coverage import _truth
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-FLAG-MASKS-20261226.json"
BLOB = "7987e37c70bc9600f06366ab4ca3d7ba5b8d0662"
ITEMS = (*prior.SEED.ids, 19645)
MASKS = range(1 << len(ITEMS))


def _start(mask):
    require(type(mask) is int and mask in MASKS, "invalid material mask")
    ids = tuple(item for i, item in enumerate(ITEMS) if mask & (1 << i))
    return Start(ids, prior.SEED.now, prior.SEED.end)


def _batch(job):
    raw, script, masks = job
    probe = prior.service.pets._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 69, 70, 71, 72, 122, 123))
    probe.roster = ()
    rows = []
    for mask in masks:
        state = _start(mask)
        bag, work = probe.start(state)
        before = probe.state(bag)
        observed, after, _ = talk(probe, script, bag, work)
        row = compact(observed)
        require(serialize(row["post"]) == serialize(probe.state(after)), "different returned inventory")
        rows.append(dict(mask=mask, before=before, trace=row))
    return rows


def _measure(root):
    raw, scripts = sources(Path(root).resolve(), (prior.A,))
    jobs = [(raw, scripts[prior.A], MASKS[i:i+16]) for i in range(0, len(MASKS), 16)]
    with ProcessPoolExecutor(max_workers=6) as pool:
        return [row for batch in pool.map(_batch, jobs) for row in batch]


def _scope():
    """Bind every group to its own catalogue section before reading the receipt."""
    previous = _load(prior.NAME, prior.BLOB)
    require(previous["before"] == _post(prior.SEED) and prior.A == previous["order"][0]
            and ITEMS == prior.exceptions.NUMERIC[prior.A], "different preloaded input")
    source, = [r for r in _report("29")["source_event_scripts"] if r["path"] == prior.A]
    blocks = [b for b in frozen_catalogue()["source_event_blocks"] if b["script_path"] == prior.A]
    sections, groups = [], []
    for i, (event, block) in enumerate(zip(source["events"], blocks, strict=True)):
        expr = event["condition_literal"]
        require(event["ordinal"] == block["script_block_ordinal"] == i
                and source["sha256"] == block["source_file_sha"]
                and event["section_sha256"] == block[prior.service.SECTION]
                and sha256(expr.encode()).hexdigest() == block["condition_expression_decoded_cp950_UTF8_sha256"],
                "different condition owner")
        sections.append(event["section_sha256"])
        for j, terms in enumerate(_terms(expr), 1):
            require(all(k in ("ITEM", "NOWEV", "ENDEV") and op in ("=", "!=")
                        and a is b is None for k, op, _, a, b in terms), "unexpected condition")
            groups.append(((i, j), terms))
    require(len(sections) == 6 and len(groups) == 12 and sections[:2] == previous["owner_sections"][:2],
            "different flag sections")
    selections = []
    for mask in MASKS:
        state = _start(mask)
        key = next((k for k, terms in groups if all(_truth(terms, state, 0))), None)
        require(key and key[0] != 0, "unreviewed flag selection")
        selections.append(key)
    return sections, selections


def _effects(before, ordinal):
    """Only packed, single-copy inputs at this contact have been tested."""
    if ordinal not in (1, 3):
        return dict(changes=[], cleared=[], requested=[], inserted=[], post=deepcopy(before))
    final = ordinal == 1
    amount = len(before[0]) if final else 4
    item = 1292 if final else 19645
    post = deepcopy(before)
    cleared = [pos for pos, _ in post[0][:amount]]
    post[0] = [[5, item], *post[0][amount:]]
    ops = [["remove"] for _ in cleared] + [["create"], ["insert"]]
    if final:
        ops.extend([["finish", 122], ["finish", 123]])
        post[2].extend([122, 123])
    return dict(changes=[[2 if final else 4, ops]], cleared=cleared,
                requested=[item], inserted=[5], post=post)


def _witness(mask, key):
    before = _post(_start(mask))
    i, j = key
    if i in (2, 4):
        selected, headers, replies = [[i, j], None], [[4, 231]], [4]
    else:
        pages = {1: 0, 3: 2, 5: 6}[i]
        selected = [[i, j]] + [None] * pages + [[i, j], [i, j]]
        headers = [[32, 235] for _ in range(pages)] + [[12, 235], [1, 430]]
        replies = [32] * pages + [4, 1]
    trace = dict(selected=selected, headers=headers, replies=replies, decline=False,
                 stop="return", **_effects(before, i))
    return dict(mask=mask, before=before, trace=trace)


def _expand(witnesses, selections):
    # Store the lowest numbered input for every observed section/group pair.
    # Never carry an outgoing inventory to the next mask.
    first = {}
    for mask, key in enumerate(selections):
        first.setdefault(key, mask)
    require(len(first) == len(witnesses) == 11, "incomplete selection witnesses")
    patterns = {}
    for (key, mask), row in zip(first.items(), witnesses, strict=True):
        require(serialize(row) == serialize(_witness(mask, key)), "wrong selection witness")
        patterns[key] = row["trace"]
    entries = []
    for mask, key in enumerate(selections):
        before = _post(_start(mask))
        trace = deepcopy(patterns[key])
        trace.update(_effects(before, key[0]))
        entries.append(dict(mask=mask, before=before, trace=trace))
    return entries


def _package(observed=None, receipt=None):
    require((observed is None) != (receipt is None), "choose one mask source")
    sections, selections = _scope()
    if observed is not None:
        require(len(observed) == len(MASKS), "incomplete mask observations")
        first = {}
        for key, row in zip(selections, observed, strict=True):
            first.setdefault(key, row)
        witnesses = list(first.values())
    else:
        witnesses = receipt["witnesses"]
    entries = _expand(witnesses, selections)
    if observed is not None:
        require(serialize(entries) == serialize(observed), "mask observations failed reconstruction")
    counts = Counter(selections)
    summary = dict(inputs=len(entries), selection_counts=[[i, j, counts[i, j]] for i, j in sorted(counts)],
                   unchanged=sum(e["trace"]["post"] == e["before"] for e in entries),
                   cleared_slots=sum(len(e["trace"]["cleared"]) for e in entries),
                   inserted_slots=sum(len(e["trace"]["inserted"]) for e in entries))
    result = dict(schema="stoneage.quest.request-flag-masks.r1", carrier=CARRIER, prior=prior.BLOB,
                  source=REPORTS["29"], script=prior.A, sections=sections, bit_items=list(ITEMS),
                  summary=summary, witnesses=witnesses, entries_sha256=digest(entries),
                  limits=dict(reachable_start=False, materials_acquired=False, other_orders=False,
                              duplicate_items=False, player_write=False, gameplay_enabled=False))
    if receipt is not None:
        require(serialize(result) == serialize(receipt), "changed mask receipt")
    return result, entries


def _verified(root):
    result, entries = (_package(receipt=_load(NAME, BLOB)) if root is None
                       else _package(observed=_measure(root)))
    require(git_blob((serialize(result) + "\n").encode()) == BLOB, "unverified mask observations")
    return result, entries


def collect(root=None):
    return _verified(root)[0]


def report(root=None):
    doc, entries = _verified(root)
    return dict(doc, entries=entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="remeasure only the isolated contact")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    output = report(args.root) if args.details else collect(args.root)
    print(serialize(output if args.root or args.details else output["summary"]))
