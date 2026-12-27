"""Trace recorded materials by sample, original slot and insertion step.

All results are observations, never transitions between separate histories.
A declaration, a failed attempt and a physical insert are distinct. The
opening index refers to a different input and does not supply a successor.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_debit_operands as debits
from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_material_gates as gates
from tools import stoneage_quest_request_material_history as history
from tools import stoneage_quest_request_reply_variants as variants
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ITEMS = (2414, 2499, 2500, 2501, 2502, 2503, 2504, 2767, 2768, 2769, 2770)
NUMBERS = (23, 24, 25, 26, 46)
ROWS_SHA256 = "62838fe1ced9c85df424b3680201cb5992f6cdd453a426299628411e71bae119"


def _position(doc, step):
    value = doc
    for key in step["position"]:
        require((type(value) is list and type(key) is int and 0 <= key < len(value))
                or (type(value) is dict and type(key) is str and key in value), "unknown source position")
        value = value[key]
    require(digest(value) == step["trace"] and _same(value["selected"][0], step["selected"])
            and all(_same(value[k], step[k]) for k in ("headers", "replies", "stop", "requested", "post"))
            and _same(value["cleared"], [s for s, _, _ in step["removed"]])
            and _same(value["inserted"], [s for s, _ in step["inserted"]]), "different contact")
    return value


def _operations(step, raw, fault):
    changes = raw["changes"]
    require(len(changes) <= 1, "ambiguous effect phase")
    phase, ops = changes[0] if changes else (None, [])
    if changes:
        require(type(phase) is int and 1 <= phase <= len(step["replies"])
                and _same(raw["selected"][phase], step["selected"]) and ops, "different write page")
    prefix = [["remove"]] * len(step["removed"])
    if step["requested"]:
        prefix.append(["create"])
        if fault != "factory":
            prefix.append(["insert"])
    require(_same(ops[:len(prefix)], prefix), "different debit or grant attempt")
    writes = ops[len(prefix):]
    require(all(type(op) is list and len(op) == 2 and op[0] in ("take", "clear", "finish", "field17")
                and type(op[1]) is int for op in writes), "unknown flag operation")
    return phase, writes


def _declarations(step, index, debit):
    i, j = step["selected"]
    if _same([i, j], [-1, -1]):
        require(step["stop"] == "_rand" and not step["removed"] and not step["requested"]
                and _same(step["post"], step["before"]), "changed stopped snapshot")
        return None, [], []
    key = step["script"], i
    require(type(i) is int and type(j) is int and j > 0 and key in index, "unknown selection")
    section, grant_terms = index[key]
    source = debit.get(key)
    require(source is None or (source["section"] == section and source["terms"]), "unknown debit source")
    terms = source["terms"] if source else []
    declared = [v for v, _ in terms]
    removed = [v for _, v, _ in step["removed"]]
    require(all(v in declared for v in removed) and removed == sorted(removed, key=declared.index),
            "undeclared material or different order")
    if step["requested"]:
        grants.check_requests(key, section, step["requested"])
    return section, terms, [list(t) for t in grant_terms]


def _transfer(active, records, step, fault):
    """Close each instance before opening a new one at a reused slot."""
    k = step["step"]
    removed = {}
    for slot, item, origin in step["removed"]:
        require(type(slot) is int and slot in active, "absent source")
        prior = active.pop(slot)
        require(prior and _same([slot, item, origin], [prior["slot"], prior["item"], prior["origin"]])
                and origin < k, "debit belongs to another item or step")
        prior["removed_at"] = k
        removed[slot] = prior
    if fault:
        require(fault in ("factory", "insert") and len(step["requested"]) == 1 and not step["inserted"],
                "unverified failure")
    else:
        require(_same(step["requested"], [v for _, v in step["inserted"]]), "missing grant")
    for slot, item in step["inserted"]:
        require(type(slot) is int and slot not in active, "occupied credit slot")
        if slot in removed:
            removed[slot]["replaced_by"] = item
        current = dict(slot=slot, item=item, origin=k, removed_at=None, replaced_by=None)
        records.append(current)
        active[slot] = current
    held = [[s, active[s]["item"], active[s]["origin"]] for s in sorted(active)]
    require(_same(step["held"], held) and _same(step["post"][0], [r[:2] for r in held]),
            "incorrect retained origin")


def _owned(trial, step, k):
    name = trial["case"]
    if trial["source"] == history.garuna.NAME:
        if "." in name:
            position = ["observations", "controls", *name.split(".", 1)]
            require(len(trial["steps"]) == 1, "joined independent control")
        else:
            position = ["observations", "routes", name, k]
    else:
        require(trial["source"] == history.split.NAME, "unknown source")
        position = ["observations", name, k]
    require(_same(position, step["position"]), "wrong trial or sequence index")


def _sample(trial, doc, index, debit):
    active = {s: dict(slot=s, item=v, origin=-1, removed_at=None, replaced_by=None)
              for s, v in trial["initial"][0]}
    instances, contacts, visits = list(active.values()), [], {}
    before = trial["initial"]
    for k, s in enumerate(trial["steps"]):
        require(_same([k, before, visits.get(s["script"])], [s["step"], s["before"], s["previous_visit"]])
                and (not k or contacts[-1]["stop"] == "return"), "disconnected sample")
        _owned(trial, s, k)
        raw = _position(doc, s)
        phase, writes = _operations(s, raw, trial["fault"])
        section, terms, grant = _declarations(s, index, debit)
        _transfer(active, instances, s, trial["fault"])
        reference = {f: s[f] for f in ("step", "script", "position", "trace", "selected", "replies",
                     "stop", "before", "post", "requested", "removed", "inserted", "previous_visit")}
        contacts.append(dict(**reference, section=section, phase=phase, writes=writes,
                             next_step=k+1 if k+1 < len(trial["steps"]) else None,
                             debit_terms=terms, grant_terms=grant))
        before = s["post"]
        visits[s["script"]] = k
    return dict(source=trial["source"], case=trial["case"], fault=trial["fault"], contacts=contacts,
                instances=[r for r in instances if r["item"] in ITEMS])


def _match(opening, comparison, contact):
    same = (opening["script"] == contact["script"] and opening["section"] == contact["section"]
            and _same(contact["selected"], [opening["ordinal"], opening["group"]]))
    require(same and _same(comparison["before"], [*contact["before"], None])
            and _same(comparison["position"], contact["position"])
            and comparison["trace"] == contact["trace"] and _same(comparison["post"], contact["post"]),
            "wrong observation for opening")
    fields = variants.gaps.outcomes.FIELDS
    delta = [name for name, a, b in zip(fields, opening["target_before"], comparison["before"], strict=True)
             if not _same(a, b)]
    require(delta and opening["status"] == "opening_only", "review matching reply")
    return delta


def _gate(g, sample, step):
    previous = None
    if step["step"]:
        p = sample["contacts"][step["step"]-1]
        previous = dict(contact=p["step"], script=p["script"], trace=p["trace"])
    require(all(_same(g[k], step[k]) for k in ("script", "section", "trace", "before", "post", "replies",
                "requested")) and _same(g["initial"], sample["contacts"][0]["before"])
            and _same([g["case"], g["contact"], g["fault"], g["previous"]],
                      [sample["case"], step["step"], sample["fault"], previous])
            and _same([g["ordinal"], g["group"]], step["selected"])
            and _same(g["cleared"], [slot for slot, _, _ in step["removed"]])
            and _same(g["inserted"], [slot for slot, _ in step["inserted"]]), "different site-11 evidence")


def _audit():
    receipts = {m.NAME: m.load_report() for m in (history.split, history.garuna)}
    sites = {history.split.PATHS[i] for i in (9, 10, 11, 12)} | set(history.garuna.PATHS.values())
    index, debit = grants._index(), debits.by_section()
    records, by_position = [], {}
    checks = {(g["case"], g["contact"]): g for g in gates.report()["inputs"]}
    for trial in history.report()["histories"]:
        if not any(s["script"] in sites for s in trial["steps"]):
            continue
        require(all(s["script"] in sites for s in trial["steps"]), "mixed history")
        row = _sample(trial, receipts[trial["source"]], index, debit)
        for step in row["contacts"]:
            if step["script"] == history.split.PATHS[11]:
                key = row["case"], step["step"]
                require(key in checks, "unverified exchange contact")
                _gate(checks.pop(key), row, step)
            key = row["source"], tuple(step["position"])
            require(key not in by_position, "duplicated source position")
            by_position[key] = row, step
        records.append(row)
    require(not checks, "missing exchange history")
    for e in variants.report()["entries"]:
        if e["number"] not in NUMBERS:
            continue
        for c in e["positions"]:
            key = variants._key(c)
            require(key in by_position, "missing comparison contact")
            row, step = by_position[key]
            require("opening" not in step and history.SOURCES[row["source"]] == c["blob"]
                    and c["category"] == ("fault" if row["fault"] else "ordinary"), "wrong control")
            step["opening"] = dict(index=e["index"], number=e["number"], target=e["target_before"],
                                   differences=_match(e, c, step))
    return records


def _items(rows):
    # Counts here are per physical copy within a sample. The same request
    # number may have many trials. No item is carried between them.
    for item in ITEMS:
        instances = [v for r in rows for v in r["instances"] if v["item"] == item]
        offered = [s for r in rows for s in r["contacts"] if any(v == item for v, _ in s["grant_terms"])]
        requested = sum(s["requested"].count(item) for s in offered)
        debit_refs = sum(any(v == item for v, _ in s["debit_terms"]) for r in rows for s in r["contacts"])
        initial = sum(v["origin"] == -1 for v in instances)
        issued = len(instances) - initial
        used = [v for v in instances if v["removed_at"] is not None]
        preset = sum(v["origin"] == -1 for v in used)
        yield dict(item=item, initial=initial, inserted=issued, removed_input=preset,
                   contacts_declaring_debit=debit_refs, removed_total=len(used),
                   removed_earlier=len(used)-preset, reused=sum(v["replaced_by"] is not None for v in used),
                   retained=len(instances)-len(used), requested=requested, failed=requested-issued,
                   selected_without_request=sum(item not in s["requested"] for s in offered))


def _summary(rows):
    steps = [s for r in rows for s in r["contacts"]]
    matches = [s["opening"] for s in steps if "opening" in s]
    return dict(samples=len(rows), contacts=len(steps), distinct_traces=len({s["trace"] for s in steps}),
                adjacent=sum(len(r["contacts"])-1 for r in rows),
                revisits=sum(s["previous_visit"] is not None for s in steps),
                comparisons=len(matches), openings=sorted({c["index"] for c in matches}),
                removed=sum(len(s["removed"]) for s in steps), inserted=sum(len(s["inserted"]) for s in steps),
                requested=sum(len(s["requested"]) for s in steps),
                failures=sum(r["fault"] is not None for r in rows), stops=dict(Counter(s["stop"] for s in steps)))


@cache
def _public():
    rows = _audit()
    fingerprint = digest(rows)
    require(fingerprint == ROWS_SHA256, "changed material links or opening attribution")
    return serialize(dict(schema="stoneage.quest.request-material-links.r1", samples=rows,
                          summary=_summary(rows), items=list(_items(rows)), sha256=fingerprint,
                          sources={m.NAME: m.BLOB for m in (history.garuna, history.split, grants, debits)},
                          history_sha256=history.ROWS_SHA256, gates_sha256=gates.ROWS_SHA256,
                          variants_sha256=variants.ROWS_SHA256,
                          limits=dict(trials_joined=False, new_replies=False, service_return=False,
                                      player_write=False, movement=False)))


def _touches(row, items):
    return (any(v["item"] in items for v in row["instances"]) or
            any(v in items for s in row["contacts"] for v, _ in s["grant_terms"] + s["debit_terms"]))


def report(*, items=None, case=None, opening=None):
    """Return whole samples. Multiple item IDs form a union, not a concatenation."""
    require(sum(x is not None for x in (items, case, opening)) <= 1, "choose one filter")
    doc = json.loads(_public())
    rows = doc["samples"]
    wanted = set(ITEMS)
    if items is not None:
        require(type(items) in (list, tuple) and items and all(type(i) is int and i in ITEMS for i in items),
                "unsupported item")
        wanted = set(items)
        rows = [r for r in rows if _touches(r, wanted)]
    elif case is not None:
        rows = [r for r in rows if _same(case, r["case"])]
    elif opening is not None:
        rows = [r for r in rows if any(_same(opening, s.get("opening", {}).get("index")) for s in r["contacts"])]
    else:
        return doc
    require(rows, "no material evidence for this selection")
    doc.update(scope_sha256=doc["sha256"], sha256=digest(rows), samples=rows, summary=_summary(rows),
               items=[v for v in _items(rows) if v["item"] in wanted])
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--item", action="append", type=int, help="repeat to combine item IDs in a single query")
    mode.add_argument("--case")
    mode.add_argument("--opening", type=int, help="zero-based opening index")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = report(items=args.item, case=args.case, opening=args.opening)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or "scope_sha256" in result else
                    dict(summary=result["summary"], items=result["items"])))
