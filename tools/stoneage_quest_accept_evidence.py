"""Validate new numerical ACCEPT observations separately from the frozen opening table."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_station_accept_replies as source
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ARCHIVE = Path(__file__).resolve().parents[1] / "research/recovered/STONEAGE-QUEST-ACCEPT-REPLIES-20270101.json"
FILE_SHA = "0d25d9d558117b2fa514b16b83fd6c6185e9b0d128932a5f26cdc5110eeb4f27"


def _verify_pages(ref, trace, accept):
    selected, headers, replies, changes, cleared, requested, inserted, post, reads = trace
    choice = headers.index([12, 235])
    sel = [ref["ordinal"], ref["group"]]
    require(re.fullmatch("[a-f0-9]{64}", reads) and len(headers) == len(replies)
            and len(selected) == len(headers)+1 and [0, *headers[0]] == ref["header"]
            and headers[:choice] == [[32, 235]] * choice and headers.count([12, 235]) == 1
            and replies[:choice+1] == [32]*choice + [4 if accept else 8]
            and selected[:choice+1] == [sel]+[None]*choice, "different first page or choice")
    if not accept:
        require(len(headers) == choice+1 and selected[-1] is None
                and not any((changes, cleared, requested, inserted)) and serialize(post) == serialize(ref["before"]),
                "decline changed actor")
        return
    pages = len(headers)-choice-2
    require(pages >= 0 and headers[choice+1:] == [[32, 430]]*pages + [[1, 430]]
            and replies[choice+1:] == [32]*pages+[1] and selected[choice+1:] == [sel]*(pages+2),
            "incomplete final pages")
    require(not changes or (len(changes) == 1 and changes[0][0] == len(headers) and changes[0][1]),
            "early effects")


def _check_effects(ref, trace):
    selected, headers, replies, changes, cleared, requested, inserted, post, _ = trace
    slots, now, end, level, field = ref["before"]
    now, end, bag = set(now), set(end), dict(slots)
    calls = changes[0][1] if changes else []
    for slot in cleared:
        require(type(slot) is int and slot in bag, "invalid removal")
        del bag[slot]
    outcomes.check_requests((ref["script"], ref["ordinal"]), ref["section"], requested)
    for item, slot in zip(requested, inserted, strict=True):
        require(type(item) is int and type(slot) is int and item > 0
                and slot == next((s for s in range(5, 20) if s not in bag), None), "invalid insert")
        bag[slot] = item
    inventory = [["remove"]]*len(cleared)+[["create"], ["insert"]]*len(requested)
    require(calls[:len(inventory)] == inventory, "unexpected item call order")
    for op in calls[len(inventory):]:
        require(len(op) == 2 and type(op[1]) is int and op[1] > 0, "invalid actor call")
        name, value = op
        if name == "clear":
            now.discard(value)
        elif name == "finish":
            end.add(value)
        elif name == "field17":
            field = value
        else:
            raise ValueError("unexpected actor call")
    require(serialize(post) == serialize([sorted(bag.items()), sorted(now), sorted(end), level, field]),
            "unexplained final actor")
    if "site" in ref:
        row = dict(selected=selected, headers=headers, replies=replies, changes=changes, cleared=cleared,
                   requested=requested, inserted=inserted, post=post, stop="return", decline=False)
        require(outcomes.station._returned(ref["site"], ref["before"], row) == "returned",
                "wrong station output")
    return "inserted" if inserted else "unchanged" if post == ref["before"] else "changed"


def _rows(records, targets):
    require([r[0] for r in records] == sorted(targets), "incomplete or reordered replies")
    result = []
    for i, identity, yes, no in records:
        ref, _, scan = targets[i]
        require(type(i) is int and identity == digest([ref, scan]), "wrong input or first scan")
        _verify_pages(ref, no, False)
        _verify_pages(ref, yes, True)
        status = _check_effects(ref, yes)
        row = {k: ref[k] for k in source.FIELDS}
        result.append(dict(**row, result=status, confirm=yes, decline=no))
    return result


def _summary(rows, base):
    observed = {r["index"]:r["result"] for r in rows}
    groups = defaultdict(set)
    old = defaultdict(set)
    totals = Counter()
    for r in base:
        key = (r["script"], r["ordinal"], r["group"])
        prior = r["status"]
        status = observed.get(r["index"], prior)
        require((prior == "opening_only") == (r["index"] in observed), "unverified replacement")
        if r["index"] == 162:
            require(prior == "declined", "different earlier station status")
            status = "observer_stop"
        old[key].add("returned" if prior in outcomes.RETURNS else prior)
        groups[key].add("returned" if status in outcomes.RETURNS else status)
        totals[status] += 1
    require(len(groups) == 132 and all(len(s) == 1 for s in groups.values()), "unresolved group")
    return dict(new_inputs=len(rows), new_results=dict(Counter(r["result"] for r in rows)),
                new_groups=sum(v == {"opening_only"} for v in old.values()),
                improved_groups=sum(v == {"returned", "opening_only"} for v in old.values()),
                station_inputs=sum(r["number"] == 28 for r in rows),
                complete_results=dict(totals), complete_groups=dict(Counter(next(iter(v)) for v in groups.values())),
                returned=sum(totals[k] for k in outcomes.RETURNS),
                unchanged_refusals=len(rows), cleared=sum(len(r["confirm"][4]) for r in rows),
                inserted=sum(len(r["confirm"][6]) for r in rows),
                reused=sum(len(set(r["confirm"][4]) & set(r["confirm"][6])) for r in rows),
                held_listed_ids=sum(bool(r["present_unremoved_ids"]) for r in rows),
                field17_changed=[r["index"] for r in rows if r["confirm"][7][4] != r["before"][4]])


def _station_checks(doc, old):
    from tools import stoneage_quest_station_empty_offer as empty

    extra = doc["empty"]
    records = extra["records"]
    require(extra["schema"] == "stoneage.quest.station-empty.r1" and extra["openings"] == doc["openings"]
            and extra["outcomes"] == doc["outcomes"] and extra["repeat"] == 2
            and extra["sha256"] == digest(records)
            and all(extra[k] is False for k in ("live_route", "gameplay", "player_write")), "station identity")
    require(serialize(records[3:]) == serialize([r for r in doc["records"] if r[0] in (165, 166)]),
            "different repeats for the two ordered bags")
    refs = empty.targets()
    require([r[0] for r in records] == list(empty.POSITIONS), "different positions")
    checked = []
    for i, identity, yes, no in records:
        ref, _, scan = refs[i]
        require(i == ref["index"] and identity == digest([ref, scan]) and ref == old[i], "unrelated station offer")
        _verify_pages(ref, no, False)
        if i == 162:
            expected = dict(stop="nonnumeric_operand", pending=[[0, 1, 430], 1],
                            pages=[[[2, 1], [0, 12, 235], None], [[2, 1], [0, 1, 430], 4]])
            require(serialize(yes) == serialize(expected), "unverified empty boundary")
        else:
            _verify_pages(ref, yes, True)
            require(_check_effects(ref, yes) == "inserted", "different occupied station result")
        if i <= 164:
            prior = no if i == 162 else yes
            fields = ("selected", "headers", "replies", "changes", "cleared", "requested", "inserted", "post")
            projection = dict(zip(fields, prior[:8], strict=True), stop="return", decline=False)
            require(len(ref["witnesses"]) == 1 and digest(projection) == ref["witnesses"][0]["trace"],
                    "different prior station response")
        checked.append(dict(index=i, earlier=ref["status"], ordinal=ref["ordinal"], before=ref["before"],
                            confirm=yes, decline=no))
    return checked



def _debits(rows, table):
    counts = Counter()
    for row in rows:
        owner = table.get((row["script"], row["ordinal"]))
        if owner is None:
            require(not row["declared_debit_ids"] and not row["removed_items"], "lost debit line")
            row["debit_comparison"] = None
            continue
        require(owner["section"] == row["section"] and owner["role"] == "ACCEPT"
                and owner["number"] == row["number"] and owner["terms"], "different debit source")
        terms = owner["terms"]
        require(sorted(item for item, _ in terms) == row["declared_debit_ids"], "different debit terms")
        slots = {item: slot for slot, item in row["before"][0]}
        require(len(slots) == len(row["before"][0]), "ambiguous duplicate material")
        observations = []
        for item, qty in terms:
            slot = slots.get(item)
            require(qty is None or (type(qty) is int and qty == 1), "different debit quantity")
            status = "absent" if slot is None else "removed" if slot in row["confirm"][4] else "retained"
            counts[("omitted_" if qty is None else "one_") + status] += 1
            observations.append([item, qty, slot, status])
        require([slot for _, _, slot, status in observations if status == "removed"] == row["confirm"][4],
                "different debit order")
        row["debit_comparison"] = dict(line=owner["line"], observations=observations)
    return dict(counts)


def report():
    from tools import stoneage_quest_request_debit_operands as debits
    raw = ARCHIVE.read_bytes()
    require(sha256(raw).hexdigest() == FILE_SHA, "different ACCEPT archive")
    doc = json.loads(raw)
    require(doc["schema"] == "stoneage.quest.accept-replies.r1" and doc["openings"] == source.openings.BLOB
            and doc["inputs"] == source.INPUTS_SHA and doc["outcomes"] == outcomes.ROWS_SHA256
            and doc["rows"] == len(doc["records"]) == 72 and doc["repeat"] == 2
            and doc["sha256"] == digest(doc["records"])
            and all(doc[k] is False for k in ("native_services", "gameplay", "player_write")), "receipt identity")
    rows = _rows(doc["records"], source.targets()[0])
    missing = dict(source.absent_debits(rows))
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in source.frozen_catalogue()["source_event_blocks"]}
    for r in rows:
        r["absent_debit_ids"] = missing.get(r["index"], [])
        r["removed_items"] = [[s, dict(r["before"][0])[s]] for s in r["confirm"][4]]
        block = blocks[r["script"], r["ordinal"]]
        declared = set(block["item_numeric_refs"].get("DelItem", []))
        removed = {item for _, item in r["removed_items"]}
        require(removed <= declared, "unlisted removal")
        r["declared_debit_ids"] = sorted(declared)
        r["present_unremoved_ids"] = sorted(declared - set(r["absent_debit_ids"]) - removed)
    base = outcomes.report()["entries"]
    station = _station_checks(doc, base)
    summary = _summary(rows, base)
    summary["debit_terms"] = _debits(rows, debits.by_section())
    return dict(schema="stoneage.quest.accept-evidence.r1", entries=rows, sha256=digest([rows, station]),
                summary=summary, station_controls=station,
                sources=dict(archive=FILE_SHA, debits=debits.BLOB, job=doc["job"], outcomes=doc["outcomes"], inputs=doc["inputs"]),
                limits=dict(natural_delivery=False, service_return=False, player_write=False,
                            all_possible_inputs=False, gameplay_enabled=False))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int, help="original opening position, zero based")
    args = parser.parse_args()
    doc = report()
    out = {k:v for k, v in doc.items() if k not in ("entries", "station_controls")}
    out["station_empty"] = doc["station_controls"][0]["confirm"]
    if args.index is not None:
        match = [r for r in doc["entries"] if r["index"] == args.index]
        if not match:
            match = [r for r in doc["station_controls"] if r["index"] == args.index]
        if not match:
            parser.error("position outside the new observations and station controls")
        out["entry"] = match[0]
    print(serialize(out))
