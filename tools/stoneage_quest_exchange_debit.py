"""Reconcile measured deletion calls without changing any live exchange rule.

The reference projections cover only the frozen inputs. They verify the numeric
receipts, not the validity of equipment, stacks, player saves or game routes.
"""
import json

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_debit_probe import MODES, helper_cases
from tools.stoneage_quest_exchange_debit_sources import source_report
from tools.stoneage_quest_exchange_handoff_probe import inventory
from tools.stoneage_quest_exchange_handoff_sources import UPSTREAM
from tools.stoneage_quest_exchange_outcomes import load_outcomes
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_window import check_scans, passive

NAME = "STONEAGE-QUEST-EXCHANGE-DEBIT-20261225.json"
BLOB = "5fedd25ee0c9d3303ad880f7d65d65b337e77ed7"
LIMITS = dict(native_bag=False, legal_stacks=False, real_currency=False, player_write=False,
              parameter_patch=False, second_confirmation=False, promoted_sections=False)
COLUMNS = ["mode", "flag", "numeric_conversions", "slot_reads", "id_reads", "cleared",
           "requested", "inserted", "grant", "outer"]


def _projection(terms, flag, bag):
    """Finite cross-check of numeric conversion and slot order, by operand."""
    held = dict(bag)
    scan, reads, clear, numbers = [], [], [], []
    for item, quantity in terms:
        if quantity is not None:
            numbers.extend([item, quantity])
            if flag == 0:
                continue
        removed = 0
        for slot in range(20):
            scan.append(slot)
            if slot not in held:
                continue
            if quantity is None:
                numbers.append(item)
            reads.append([slot, 0])
            if held[slot][0] != item:
                continue
            reads.append([slot, 0])
            clear.append(slot)
            del held[slot]
            removed += 1
            if removed == quantity:
                break
    return dict(terms=terms, flag=flag, stars=[q is not None for _, q in terms],
                numbers=numbers, scan=scan, reads=reads, clear=clear, retire=clear)


def _terms(row, mode):
    terms = row["DelItem"]
    if mode == "omitted":
        terms = [[n, None] for n, _ in terms]
    return terms, int(mode in ("break_zero", "break_one"))


def _reference():
    source = load_outcomes()[UPSTREAM, (2446,) * 11]
    require(source.ordinal == 0 and source.branch == 1 and source.cleared == tuple(range(5, 16))
            and source.requested == (2449,) and source.inserted == (5,), "implicit reference changed")
    return dict(path=UPSTREAM, ordinal=0, branch=1, ids=[2446] * 11, DelItem=[[2446, None]],
                GetItem=[[2449, None]], requested=list(source.requested), inserted=list(source.inserted),
                cleared=list(source.cleared), grant=source.grant, outer=source.outer)


def _projected_effect(row, mode):
    terms, flag = _terms(row, mode)
    trace = _projection(terms, flag, inventory(row["ids"]))
    clear = trace["clear"]
    occupied = set(inventory(row["ids"])) - set(clear)
    free = sorted(set(range(5, 20)) - occupied)
    award = [item for item, n in row["GetItem"] for _ in range(n or 1)]
    requested, inserted = award[:len(free) + 1], free[:len(award)]
    grant = int(len(inserted) == len(award))
    if mode == "original":
        require((clear, requested, inserted, grant, 1) ==
                tuple(row[k] for k in ("cleared", "requested", "inserted", "grant", "outer")),
                "prior observation differs")
    return [mode, flag, len(trace["numbers"]), len(trace["scan"]), len(trace["reads"]),
            clear, requested, inserted, grant, 1]


def _observe_window(row, mode, result):
    trace, debit = result["window"], result["debit"]
    phases, decline = trace["phases"], trace["decline"]
    first, *pages, middle, last = phases
    paged = row["path"].startswith("giiru/")
    headers = ([[0, 32, 235]] if paged else []) + [[0, 12, 235], [0, 1, 430], None]
    require([p["header"] for p in phases] == headers and all(p["stop"] == "return" for p in phases)
            and [p["response"] for p in phases] == [None] + ([32] if paged else []) + [4, 1]
            and decline and decline["response"] == 8 and not decline["header"]
            and all(passive(p) for p in phases[:-1] + [decline])
            and all(not p["checks"] for p in pages), "unexpected interaction")
    selected = [row["ordinal"], row["branch"]]
    for phase, repeats in ((first, 2), (middle, 1), (last, 2)):
        require(check_scans(phase, repeats) == selected, "section or branch changed")
    terms, flag = _terms(row, mode)
    require(digest(debit) == digest(_projection(terms, flag, inventory(row["ids"]))),
            "inconsistent in-call reads or writes")
    calls = last["returns"]
    require(calls["ItemFullCheck"] == calls["EventDelItem"] == [1]
            and calls["EventFile"] == [row["branch"]]
            and last["deletion_flags"] == [flag] and last["cleared"] == debit["retire"]
            and last["before_add"] == len(last["cleared"]), "wrong event boundary")
    observation = [mode, debit["flag"], len(debit["numbers"]), len(debit["scan"]), len(debit["reads"]),
                   last["cleared"], last["requested"], last["inserted"],
                   *calls["EventAddItem"], *calls["AcceptDel"]]
    require(digest(observation) == digest(_projected_effect(row, mode)), "unexpected effect")
    held = {k: v[0] for k, v in inventory(row["ids"]).items() if k not in debit["clear"]}
    for i, slot in enumerate(last["inserted"]):
        require(slot not in held, "overwritten slot")
        held[slot] = last["requested"][i]
    require(trace["post"] == [[k, held[k]] for k in sorted(held)], "post image")
    return observation


def _direct(row):
    results = {}
    for name, terms, flag, bag in helper_cases(row):
        trace = _projection(terms, flag, bag)
        results[name] = dict(trace, remaining=sorted(bag.keys() - set(trace["clear"])), result=1)
    return results


def _example(row, windows, helpers):
    require(windows.keys() == set(MODES) and windows["break_zero"] == windows["break_one"]
            and windows["original"]["window"] == windows["neutral"]["window"]
            and all(windows[k]["reopen"] is None for k in MODES[1:]), "control separation")
    effects = [_observe_window(row, m, windows[m]) for m in MODES]
    opening = windows["original"]["reopen"]
    require(opening["stop"] == "return" and opening["response"] is None and not any(
        opening[k] for k in ("cleared", "retired", "requested", "inserted")), "reopen effect")
    selection = check_scans(opening, 2)
    require(digest(helpers) == digest(_direct(row)), "standalone comparison")
    for mode, flag in (("original", 0), ("break_one", 1)):
        require(all(helpers[f"source-{flag}"][key] == value
                    for key, value in windows[mode]["debit"].items()), "direct versus window")
    return dict(path=row["path"], ordinal=row["ordinal"], section_sha256=row["section_sha256"],
                ids=row["ids"], branch=row["branch"], debit=row["DelItem"], effects=effects,
                reopen=[*selection, opening["header"]], helper_sha256=digest(helpers),
                window_sha256=digest(windows))


def _summary(examples):
    by_mode = {}
    for i, mode in enumerate(MODES):
        rows = [dict(zip(COLUMNS, item["effects"][i], strict=True)) for item in examples]
        by_mode[mode] = dict(
            flag_one=sum(r["flag"] for r in rows), numeric_conversions=sum(r["numeric_conversions"] for r in rows),
            slot_reads=sum(r["slot_reads"] for r in rows), id_reads=sum(r["id_reads"] for r in rows),
            cleared=sum(len(r["cleared"]) for r in rows), requested=sum(len(r["requested"]) for r in rows),
            inserted=sum(len(r["inserted"]) for r in rows), complete=sum(r["grant"] for r in rows))
    repeat = sum(e["reopen"][:2] == [e["ordinal"], e["branch"]] for e in examples)
    return dict(sections=len(examples), same_selection_on_reopen=repeat,
                message_on_reopen=len(examples)-repeat, window_groups=len(examples)*len(MODES),
                standalone=sum(len(_direct_input_names(item)) for item in examples),
                by_mode=by_mode, new_replays=0)


def _direct_input_names(item):
    return [t[0] for t in helper_cases(dict(DelItem=item["debit"], ids=item["ids"]))]


def collect(report, windows, helpers, reference):
    examples = [_example(row, w, h) for row, w, h in zip(report["sections"], windows, helpers, strict=True)]
    return dict(schema="stoneage.quest.exchange.debit.r1", prior_blob=report["prior_blob"],
                carrier_sha256=report["carrier_sha256"], source_sha256=digest(report),
                columns=COLUMNS, sections=examples, reference=_observe_window(_reference(), "original", reference),
                reference_sha256=digest(reference), limits=LIMITS, summary=_summary(examples))


def serialize(data):
    pieces = []
    for key, value in sorted(data.items()):
        def encode(x):
            return json.dumps(x, sort_keys=True, separators=(",", ":"))
        payload = "[\n" + ",\n".join("  " + encode(r) for r in value) + "\n ]" if key == "sections" else encode(value)
        pieces.append(" " + json.dumps(key) + ": " + payload)
    return "{\n" + ",\n".join(pieces) + "\n}"


def load_report():
    return _load(NAME, BLOB)


def verify(data):
    report = source_report()
    require(data["schema"] == "stoneage.quest.exchange.debit.r1" and data["columns"] == COLUMNS
            and data["prior_blob"] == report["prior_blob"] and data["carrier_sha256"] == report["carrier_sha256"]
            and data["source_sha256"] == digest(report) and digest(data["limits"]) == digest(LIMITS),
            "debit identity")
    require(data["reference"] == _projected_effect(_reference(), "original"), "implicit reference")
    examples = data["sections"]
    require(len(examples) == len(report["sections"]) == 21, "section count")
    for source, item in zip(report["sections"], examples, strict=True):
        for key in ("path", "ordinal", "section_sha256", "ids", "branch"):
            require(digest(source[key]) == digest(item[key]), "different origin")
        require(source["DelItem"] == item["debit"] and item["helper_sha256"] == digest(_direct(source)),
                "helper behavior")
        require(digest(item["effects"]) == digest([_projected_effect(source, mode) for mode in MODES]),
                "mode comparison")
        # Only the first screen of the second interaction was observed.
        if item["path"] == "jaruga/event/20501ev2":
            expected = [0, 1, [0, 4, 231]]
        elif item["path"] == "jaruga/event/event01_2":
            expected = [1, 1, [0, 4, 231]]
        else:
            expected = [source["ordinal"], source["branch"],
                        [0, 32 if source["path"].startswith("giiru/") else 12, 235]]
        require(item["reopen"] == expected, "reopen selection")
    require(digest(data["summary"]) == digest(_summary(examples)), "summary drift")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "receipt drift")
    return data["summary"]


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_failure_guard import run
    print(json.dumps(dict(debit=verify(load_report()), guard=run()), sort_keys=True, indent=1))
