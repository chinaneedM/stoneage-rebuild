"""Compare the original event-4 debit to four isolated quantity controls.

All held units occupy separate slots with item field 8 supplied as 1.
The helper receives the same quantity operand in both flag cases. No source
parameter is edited. A direct result does not establish window eligibility.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_exchange_debit as debit
from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_debit_probe import DebitProbe, inventory
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols, talk

COUNTS = (14, 15)


class _Window(entrance.EntranceProbe, DebitProbe):
    """Keep the existing original window and the existing deletion instrumentation."""

    def stage(self, *args, **kwargs):
        row, bag, work = super().stage(*args, **kwargs)
        require(self.until is None and row["deletion_flags"] == ([] if self.trace is None else [self.trace["flag"]]),
                "incomplete quantity trace")
        row["debit"] = self.trace
        return row, bag, work


def _reference():
    scope = entrance.source_scope()
    section, = [s for s in scope["sections"] if s["path"] == entrance.FIRST and s["ordinal"] == 0]
    site, = [r for r in scope["sites"] if r["path"] == entrance.FIRST]
    require(section["DelItem"] == [[2417, 15]] and section["GetItem"] == [[2418, None]]
            and section["conditions"] == [[["ITEM", "=", 2417, None, 15]]], "event 4 operands")
    # Both loaders verify the immutable public blob before decoding it.
    old = debit.load_report()
    require(old["carrier_sha256"] == scope["carrier_sha256"] and old["summary"]["sections"] == 21,
            "quantity reference identity")
    prior = sequence.load_report()["observation"]["entrance"]
    rows = [prior["controls"]["fourteen"], prior["chains"]["full_relay"][2]]
    require(rows[1] == prior["chains"]["full_interlock"][2], "divergent full-window references")
    return dict(path=site["path"], ordinal=section["ordinal"], script_sha256=site["script_sha256"],
                section_sha256=section["section_sha256"], terms=section["DelItem"], item_field8=1), rows


def _direct(terms, n, flag):
    bag = inventory((2417,) * n)
    trace = debit._projection(terms, flag, bag)
    return dict(trace, result=1, remaining=sorted(bag.keys() - set(trace["clear"])))


def _counts(n, row):
    return dict(held=n, flag=row["flag"], conversions=row["numbers"], slot_reads=len(row["scan"]),
                id_reads=sum(k == 0 for _, k in row["reads"]), field8_reads=sum(k == 8 for _, k in row["reads"]),
                cleared=len(row["clear"]), retired_old=len(row["retire"]), remaining=len(row["remaining"]),
                result=row["result"])


def _package(source, receipts, traces, helpers):
    windows = []
    for n, row, trace in zip(COUNTS, receipts, traces, strict=True):
        result = row["attempts"][0][-1] if row["attempts"] else {}
        deletion = None
        if trace is not None:
            remaining = [slot for slot, item in row["post"][0] if item == 2417]
            measured = dict(trace, remaining=remaining, result=result["EventDelItem"][0])
            require(digest(measured) == digest(helpers[n, 0]), "window and direct helper disagree")
            deletion = _counts(n, measured)
        windows.append(dict(held=n, ordinal=row["selected"][0][0], headers=row["headers"], replies=row["replies"],
                            deletion=deletion, requested=row["requested"], inserted=row["inserted"],
                            retired_new=row["attempts"][0][3] if row["attempts"] else [],
                            grant=result.get("EventAddItem"), outer=result.get("AcceptDel"),
                            active=row["post"][1], completed=row["post"][2]))
    return dict(schema="stoneage.quest.request-quantity.r1", sequence_blob=sequence.BLOB, debit_blob=debit.BLOB,
                source=source, windows=windows, direct=[_counts(n, t) for (n, _), t in helpers.items()],
                trace_sha256=digest([receipts, traces, list(helpers.values())]),
                summary=dict(windows=len(windows), phases=sum(len(r["selected"]) for r in receipts),
                             decline_forks=sum(r["decline"] for r in receipts),
                             window_deletions=sum(t is not None for t in traces), direct_calls=len(helpers)),
                limits=dict(original_edited=False, direct_is_window=False, flag_one_observed_in_window=False,
                            native_inventory=False, legal_stacks_verified=False, runtime_write=False))


def source_scope():
    source, rows = _reference()
    terms = source["terms"]
    helpers = {(n, flag): _direct(terms, n, flag) for n in COUNTS for flag in (0, 1)}
    return _package(source, rows, [None, debit._projection(terms, 0, inventory(entrance.BAG))], helpers)


def private_check(root):
    root = Path(root).resolve()
    entrance._originals(root)
    raw, scripts = sources(root, [entrance.FIRST])
    script, functions = scripts[entrance.FIRST], symbols(raw)
    source, references = _reference()
    window, helper = _Window(raw, functions), DebitProbe(raw, functions)
    receipts, traces, helpers = [], [], {}
    for n, reference in zip(COUNTS, references, strict=True):
        ids = (2417,) * n
        bag, work = window.start(Start(ids, (4,)))
        require(all(v == (2417, 1) for v in bag.values()), "held item field 8")
        trace, _, _ = talk(window, script, bag, work, option=8 if n == 14 else 4, decline=n == 15)
        row = entrance._detail(trace)
        require(digest(row) == digest(reference) and (not trace["cancel"] or trace["cancel"]["debit"] is None),
                "quantity window drift")
        calls = [(i, p["debit"]) for i, p in enumerate(trace["phases"]) if p["debit"] is not None]
        require([i for i, _ in calls] == ([] if n == 14 else [2]), "unexpected deletion phase")
        traces.append(calls[0][1] if calls else None)
        receipts.append(row)
        for flag in (0, 1):
            helpers[n, flag] = helper.direct(script, source["terms"], flag, inventory(ids))
    result = _package(source, receipts, traces, helpers)
    require(digest(result) == digest(source_scope()), "quantity behavior mismatch")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    local = parser.parse_args().root
    print(json.dumps(private_check(local) if local else source_scope(), sort_keys=True, separators=(",", ":")))
