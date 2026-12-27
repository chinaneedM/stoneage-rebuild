"""Audit what was saved for the closest ordinary replies outside the stations.

A section check is not a field read. Keep the opening's scan, the different
input's recorded effects and all other controls in separate namespaces.
"""
import argparse
from collections import Counter
from functools import cache
from hashlib import sha256
import json

from tools import stoneage_quest_request_debit_operands as debit
from tools import stoneage_quest_request_index as index
from tools import stoneage_quest_request_reply_gaps as gaps
from tools import stoneage_quest_request_reply_read_controls as controls
from tools import stoneage_quest_request_reply_sources as sources
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "40fe200dd6149742d9b2c4dfe028c297a28612920090b6082f2b7ed10d62c66a"
COMPACT_KEYS = {"selected", "headers", "replies", "stop", "decline", "changes",
                "cleared", "inserted", "requested", "post"}


def _sections(entries, scans):
    cat = frozen_catalogue()
    blocks = {index._key(b): b for b in cat["source_event_blocks"]}
    scripts = {s["path"]: s["original_sha256"] for s in cat["source_scripts"]}
    conditions = index._conditions(blocks, scripts)
    checked = {(e["script"], i) for e in entries for i in scans[e["index"]][2]}
    results = {}
    for key, block in blocks.items():
        if key not in checked:
            continue
        term_sets = {}
        condition_hash = block["condition_expression_decoded_cp950_UTF8_sha256"]
        if key in conditions:
            _, expression = conditions[key]
            require(sha256(expression.encode()).hexdigest() == condition_hash, "unbound comparison terms")
            for group in index._terms(expression):
                for field, _, value, _, _ in group:
                    term_sets.setdefault(field, set()).add(value)
        # Some sections have only the catalogue summary. Never turn missing
        # term values into a negative test. In particular CLEAN can have SP
        # terms not listed by the catalogue keyword counter.
        results[key] = dict(section=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                            condition=condition_hash, keywords=block["condition_keywords"],
                            terms={k: sorted(v) for k, v in term_sets.items()} if key in conditions else None)
    return results


def _opening(e, scan, sections):
    selected, header, order, groups = scan
    require(_same([selected, header], [[e["ordinal"], e["group"]], e["header"]])
            and len(order) == len(groups) and _same([order[-1], groups[-1]], selected),
            "opening input or group changed")
    checked = {str(i): sections[e["script"], i] for i in order}
    require(checked[str(e["ordinal"])]["section"] == e["section"], "wrong opening section")
    return dict(order=order, groups=groups, checked=checked)


def _mentions(scan, field, target, actual):
    """References in checked sections, without assuming a term was reached."""
    keyword = {"level": "LV", "now": "NOWEV", "end": "ENDEV", "slots": "ITEM", "field30": "SP"}.get(field)
    if keyword is None:
        return dict(keyword=None, status="unmapped")
    delta = None
    if field in ("now", "end"):
        delta = set(target) ^ set(actual)
    elif field == "slots":
        left, right = dict(target), dict(actual)
        delta = {v for s in left.keys() | right.keys() if left.get(s) != right.get(s)
                 for v in (left.get(s), right.get(s)) if v is not None}
    relevant, unresolved = [], []
    for ordinal, section in scan["checked"].items():
        terms = section["terms"]
        if terms is None:
            if keyword in section["keywords"] or keyword == "SP":
                unresolved.append(int(ordinal))
        elif keyword in terms and (delta is None or delta.intersection(terms[keyword])):
            relevant.append(int(ordinal))
    return dict(keyword=keyword, changed_values=None if delta is None else sorted(delta),
                referenced_in=sorted(relevant), unresolved_in=sorted(unresolved),
                status="item_id_only" if field == "slots" and relevant else
                       "referenced" if relevant else "unknown" if unresolved else "not_listed")


def _effects(before, row, source_debit):
    require(set(row) == COMPACT_KEYS and row["stop"] == "return", "changed compact observation")
    # No drift or injected fault is in this subset. Inventory effects are
    # checked against actual physical slots, including an empty effect list.
    bag = dict(before[0])
    removed, inserted = [], []
    for slot in row["cleared"]:
        require(type(slot) is int and slot in bag, "missing source slot")
        removed.append([slot, bag.pop(slot)])
    for slot, item in zip(row["inserted"], row["requested"], strict=True):
        require(type(slot) is int and slot not in bag, "occupied insertion slot")
        bag[slot] = item
        inserted.append([slot, item])
    require(_same([[s, bag[s]] for s in sorted(bag)], row["post"][0]), "unaccounted inventory change")
    if removed:
        require(source_debit and source_debit["terms"], "unknown debit source")
        declared = [item for item, _ in source_debit["terms"]]
        items = [item for _, item in removed]
        require(all(v in declared for v in items) and items == sorted(items, key=declared.index),
                "unbound debit order")
    require(len(row["changes"]) <= 1, "cannot assign slots across phases")
    phase, ops = row["changes"][0] if row["changes"] else (None, [])
    require(not row["changes"] or (type(phase) is int and 0 < phase <= len(row["replies"]) and ops),
            "unbound effect phase")
    inventory_ops = [["remove"]]*len(removed) + [["create"], ["insert"]]*len(inserted)
    require(_same(ops[:len(inventory_ops)], inventory_ops), "different item operation sequence")
    flags = ops[len(inventory_ops):]
    require(all(type(op) is list and len(op) == 2 and type(op[1]) is int
                and op[0] in ("clear", "finish", "field17") for op in flags), "invalid write")
    now, end, level, field17 = before[1:]
    new_end = sorted(set(end) | {v for k, v in flags if k == "finish"})
    remaining = sorted(set(now) - {v for k, v in flags if k == "clear"})
    writes = [v for k, v in flags if k == "field17"]
    require(len(writes) <= 1
            and _same(row["post"][1:], [remaining, new_end, level, writes[0] if writes else field17]),
            "unaccounted post-state")
    return dict(phase=phase, removed=removed, inserted=inserted, state_writes=flags, post=row["post"])


def _comparison(e, c, sample, scan, debit_row):
    path, module, position, before, field, row, label = sample
    require(_same([path, module.NAME, module.BLOB, position, digest(row), label],
                  [e["script"], c["source"], c["blob"], c["position"], c["trace"], ""])
            and c["kind"] == "record" and c["category"] == "ordinary", "different reply owner")
    diff = gaps._difference(e, before, field)
    require(_same(diff, {k: c[k] for k in diff}) and len(diff["differences"]) == e["min_ordinary_fields"],
            "different reply input")
    require(_same([row["selected"], row["headers"], row["replies"]],
                  [c["selections"], c["headers"], c["replies"]]), "different reply sequence")
    target = dict(zip(gaps.outcomes.FIELDS, [*e["before"], e["field30"]], strict=True))
    references = {k: _mentions(scan, k, target[k], v) for k, v in diff["differences"].items()}
    # The original compact format did not save fields or reads. A write
    # cannot fill that gap. Use null, never an invented empty read list.
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=c["trace"],
                differences=diff["differences"], references=references, reads=None,
                replies=row["replies"], effects=_effects(before, row, debit_row))


def _audit(entries):
    scans = gaps.outcomes.openings.collect()["openings"]
    sections = _sections(entries, scans)
    debits = debit.by_section()
    selected = {(c["source"], tuple(c["position"])) for e in entries for c in e["comparisons"]
                if c["category"] == "ordinary" and len(c["differences"]) == e["min_ordinary_fields"]}
    samples = {}
    for sample in sources.observations():
        key = sample[1].NAME, tuple(sample[2])
        if key in selected:
            require(key not in samples, "ambiguous source position")
            samples[key] = sample
    require(samples.keys() == selected, "missing original reply")
    for e in entries:
        scan = _opening(e, scans[e["index"]], sections)
        debit_row = debits.get((e["script"], e["ordinal"]))
        require(not debit_row or debit_row["section"] == e["section"], "different debit section")
        contacts = [_comparison(e, c, samples[c["source"], tuple(c["position"])], scan, debit_row)
                    for c in e["comparisons"] if c["category"] == "ordinary"
                    and len(c["differences"]) == e["min_ordinary_fields"]]
        require(contacts and not e["witnesses"] and e["status"] == "opening_only", "review opening status")
        yield dict(index=e["index"], number=e["number"], script=e["script"], ordinal=e["ordinal"],
                   group=e["group"], before=e["before"], field30=e["field30"], header=e["header"],
                   field_count=e["min_ordinary_fields"], opening=scan, debit=debit_row, comparisons=contacts,
                   expectations=controls.expected_pages(e), status=e["status"])


def _summary(rows, other):
    comparisons = [c for e in rows for c in e["comparisons"]]
    require(len({(c["source"], tuple(c["position"])) for c in comparisons}) == len(comparisons),
            "reply counted twice")
    single = [e for e in rows if e["field_count"] == 1]
    field_counts = Counter(next(iter(e["comparisons"][0]["differences"])) for e in single)
    return dict(inputs=len(rows), single_inputs=len(single), single_by_field=dict(field_counts),
                single_positions=sum(len(e["comparisons"]) for e in single),
                positions=len(comparisons), distinct_traces=len({c["trace"] for c in comparisons}),
                missing_read_logs=sum(c["reads"] is None for c in comparisons),
                expected_comparisons=sum(len(e["expectations"]) for e in rows),
                independent_openings=len(other),
                same_opening=sorted({i for c in other for i in c["same_opening"]}))


@cache
def _public():
    entries = [e for e in gaps.report()["entries"] if "site" not in e and e["comparisons"]]
    rows = list(_audit(entries))
    other = list(controls.nearby(entries))
    fingerprint = digest([rows, other])
    require(fingerprint == ROWS_SHA256, "different read evidence or source attribution")
    return serialize(dict(schema="stoneage.quest.request-reply-reads.r1", entries=rows,
                          independent_openings=other, summary=_summary(rows, other), sha256=fingerprint,
                          replies_sha256=gaps.ROWS_SHA256, openings_blob=gaps.outcomes.openings.BLOB,
                          debit_blob=debit.BLOB, limits=dict(closest_ordinary_only=True, fresh_calls=False,
                                                           proves_equivalence=False, player_write=False)))


def report(*, index=None, number=None, single=False):
    require(type(single) is bool and sum((index is not None, number is not None, single)) <= 1,
            "select one scope")
    doc = json.loads(_public())
    if index is None and number is None and not single:
        return doc
    rows = [e for e in doc["entries"] if _same(index, e["index"]) or _same(number, e["number"])
            or (single and e["field_count"] == 1)]
    require(rows, "no such unresolved input with a comparable off-station reply")
    keep = {e["index"] for e in rows}
    other = [dict(c, indices=[i for i in c["indices"] if i in keep],
                  same_opening=[i for i in c["same_opening"] if i in keep])
             for c in doc["independent_openings"] if keep.intersection(c["indices"])]
    doc.update(scope_sha256=doc["sha256"], sha256=digest([rows, other]), entries=rows,
               independent_openings=other, summary=_summary(rows, other))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int, help="zero-based opening index")
    mode.add_argument("--number", type=int, help="request number")
    mode.add_argument("--single", action="store_true", help="closest controls differing in one field")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = report(index=args.index, number=args.number, single=args.single)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or args.index is not None or args.number is not None
                    else result["summary"]))
