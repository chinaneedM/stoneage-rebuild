"""Read archived responses for a specific MINUS opening and physical actor."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tools import stoneage_quest_station_ordinary_inputs as inputs
from tools import stoneage_quest_request_minus_exchange_groups as legacy
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

PATH = Path(__file__).resolve().parents[1] / "research/recovered/STONEAGE-QUEST-ORDINARY-REPLIES-20270101.json"
FILE_SHA = "54ce350c702de383fc4e1fb4301cc54d656df8a12eaea10f1b2e25158ab2e6f9"


def _check_flow(ref, trace, option):
    selected, headers, replies, changes, removed, requested, inserted, post, reads = trace
    require(len(selected) == len(headers)+1 == len(replies)+1 and headers
            and re.fullmatch("[a-f0-9]{64}", reads) and selected[0] == ref["physical_selected"]
            and [0, *headers[0]] == ref["header"], "wrong initial selection")
    if option is None:
        require(headers == [[1, 231]] and replies == [1], "invalid notification")
    else:
        require(headers.count([12, 235]) == 1 and
                all(type(reply) is int and reply == (option if header == [12, 235] else header[0])
                    for header, reply in zip(headers, replies, strict=True)), "wrong offered reply")
    sel = ref["physical_selected"]
    if option is None:
        require(selected == [sel, None], "unexpected notice selection")
    else:
        k = headers.index([12, 235])
        require(headers[:k] == [[32, 235]]*k and selected[:k+1] == [sel]+[None]*k, "initial pages")
        if option == 8:
            require(headers[k+1:] == [] and selected[-1] is None, "different decline")
        else:
            extra = len(headers)-k-2
            require(extra >= 0 and headers[k+1:] == [[32, 430]]*extra+[[1, 430]]
                    and selected[k+1:] == [sel]*(extra+2), "different final selection")
    if option != 4:
        require(serialize(post) == serialize(ref["before"]) and not any((changes, removed, requested, inserted)),
                "decline or notice changed actor")
    else:
        require(all(type(k) is int and headers.index([12, 235]) < k <= len(headers)
                    for k, _ in changes), "change before decision")


def _effects(before, trace):
    _, _, _, changes, cleared, requested, inserted, post, _ = trace
    slots, now, end, level, flag = before
    bag = dict(slots)
    now, end = set(now), set(end)
    removed, added = [], []
    calls = [op for _, ops in changes for op in ops]
    for slot in cleared:
        require(type(slot) is int and slot in bag, "removal outside initial inventory")
        removed.append([slot, bag.pop(slot)])
    require(len(inserted) <= len(requested) and all(type(n) is int and n > 0 for n in requested),
            "unverified item request")
    for i, item in enumerate(requested):
        empty = next((s for s in range(5, 20) if s not in bag), None)
        if i >= len(inserted):
            require(empty is None, "unexplained unfilled request")
            continue
        slot = inserted[i]
        require(type(slot) is int and slot == empty, "different insertion slot")
        bag[slot] = item
        added.append([slot, item])
    require(sum(op == ["remove"] for op in calls) == len(cleared)
            and sum(op == ["create"] for op in calls) == len(requested)
            and sum(op == ["insert"] for op in calls) == len(requested), "item callback count")
    for op in calls:
        if op in (["remove"], ["create"], ["insert"]):
            continue
        require(len(op) == 2 and type(op[1]) is int and op[1] > 0, "unverified operation")
        if op[0] == "field17":
            flag = op[1]
        elif op[0] == "clear":
            now.discard(op[1])
        elif op[0] == "finish":
            end.add(op[1])
        else:
            raise ValueError("unexpected operation")
    require(serialize([sorted(bag.items()), sorted(now), sorted(end), level, flag]) == serialize(post),
            "unverified final state")
    return dict(removed=removed, requested=requested, added=added,
                unfilled=requested[len(inserted):], changed=post != before)


def _entries(records, targets, comparisons):
    require([r[0] for r in records] == sorted(targets), "missing, duplicated or unordered input")
    entries = []
    for i, identity, *responses in records:
        ref, _, scan, earlier = targets[i]
        require(type(i) is int and identity == digest([ref, scan, earlier]), "wrong original scan")
        notice = i in inputs.NOTICES
        require(len(responses) == (1 if notice else 2), "wrong response count")
        hold = i == 321
        if hold:
            require(responses[0]["header"] in ([0, 1, 430], [0, 32, 430]) and
                    responses[0] == dict(stop="before_charge_response", header=responses[0]["header"],
                                         reply=4, source_line=13, declared=50, initial=99),
                    "invalid charge preview")
        else:
            _check_flow(ref, responses[0], None if notice else 4)
        if not notice:
            _check_flow(ref, responses[1], 8)
        delta = None if hold else _effects(ref["before"], responses[0])
        comparison = None
        if ref["category"] == "prior_exchange":
            old = comparisons[i]
            require(old["before"] == ref["before"] and old["section"] == ref["section"]
                    and old["input_index"] == ref["input_index"] and old["trace"] == ref["trace"],
                    "foreign slot comparison")
            result = old["comparison"]
            comparison = dict(source=old["archive"], trace=digest(result),
                              different=[k for k in ("removed", "requested", "added")
                                         if serialize(result[k]) != serialize(delta[k])])
        keys = ("index", "input_index", "script", "ordinal", "group", "section", "before", "header", "keyword")
        entries.append(dict(**{k:ref[k] for k in keys}, earlier=earlier, notice=notice,
                            status="charge_preview" if hold else "notice" if notice else "returned",
                            responses=responses,
                            effects=delta, comparison=comparison))
    return entries


def _summary(rows):
    complete = [r for r in rows if r["effects"] is not None]
    return dict(inputs=len(rows), prior=dict(Counter(r["earlier"] for r in rows)),
                choices=sum(not r["notice"] for r in rows), notices=sum(r["notice"] for r in rows),
                status=dict(Counter(r["status"] for r in rows)),
                changed=sum(r["effects"]["changed"] for r in complete),
                totals={k:sum(len(r["effects"][k]) for r in complete) for k in ("removed", "requested", "added", "unfilled")},
                partial=[r["index"] for r in complete if r["effects"]["unfilled"]],
                comparison_count=sum(bool(r["comparison"]) for r in rows),
                slot_differences=[r["index"] for r in rows if r["comparison"] and r["comparison"]["different"]])


def compare_final_actors(rows, paired):
    """Equal slots and actor fields do not identify an input or a history."""
    results = []
    for row in rows:
        if row["status"] != "returned":
            continue
        for candidate in paired:
            if serialize(candidate["confirm"][7]) != serialize(row["responses"][0][7]):
                continue
            fields = ("slots", "now", "end", "level", "field17")
            differs = [key for key, left, right in zip(fields, row["before"], candidate["before"], strict=True)
                       if serialize(left) != serialize(right)]
            results.append(dict(scan=row["index"], paired_opening=candidate["index"], differs=differs,
                                same_section=row["section"] == candidate["section"]))
    return results


def report():
    raw = PATH.read_bytes()
    require(sha256(raw).hexdigest() == FILE_SHA, "different ordinary evidence")
    doc = json.loads(raw)
    require(doc["schema"] == "stoneage.quest.ordinary-replies.r1" and doc["inputs"] == inputs.PIN
            and doc["openings"] == inputs.openings.BLOB and doc["sha256"] == digest(doc["records"])
            and doc["rows"] == len(doc["records"]) == 124 and doc["repeat"] == 2
            and all(doc[k] is False for k in ("service_return", "gameplay", "player_write")), "different provenance")
    targets, _ = inputs.targets()
    previous = legacy.report()
    rows = _entries(doc["records"], targets, {r["index"]:r for r in previous["entries"]})
    summary = _summary(rows)
    require(summary["prior"] == doc["earlier"], "different original status counts")
    return dict(schema="stoneage.quest.ordinary-evidence.r1", entries=rows, summary=summary,
                sha256=digest(rows), sources=dict(archive=FILE_SHA, job=doc["job"], inputs=inputs.PIN,
                                                 previous=previous["sha256"]),
                limits=dict(player_write=False, natural_route=False, native_service=False, gameplay=False))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", type=int, help="zero-based MINUS scan position")
    args = parser.parse_args()
    data = report()
    out = {k:v for k, v in data.items() if k != "entries"}
    if args.scan is not None:
        matches = [r for r in data["entries"] if r["index"] == args.scan]
        if not matches:
            parser.error("scan outside the 124 input cohort")
        out["entry"] = matches[0]
    from tools import stoneage_quest_accept_evidence as paired
    positives = paired.report()
    compare = [out["entry"]] if args.scan is not None else data["entries"]
    out["same_final_actor"] = compare_final_actors(compare, positives["entries"])
    out["paired_evidence"] = positives["sha256"]
    print(serialize(out))
