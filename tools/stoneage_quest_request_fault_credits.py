"""Compare interrupted handoffs with independently seeded message observations.

Five visible fields are compared exactly. No matching observation was run as
a continuation, so even equal inputs and outputs cannot prove recovery.
"""
import argparse
from collections import Counter
import json

FIELDS = ("slots", "active", "finished", "level", "field17")


def _vector(step):
    actor = step.after
    return [[list(item) for item in step.post_slots], list(actor.now),
            list(actor.end), actor.level, actor.field17]


def _diff(left, right):
    return [key for key, a, b in zip(FIELDS, left, right, strict=True)
            if json.dumps(a) != json.dumps(b)]


def _controls(entries, poru, seeds):
    # Only the 31 primary inputs. Do not relabel two redirected trials as
    # their requested sections, or add padded bags and preloaded controls.
    for i, row in enumerate(entries):
        yield dict(source="message_credits", index=i, script=row["script"],
                   selected=row["selected"], status=row["status"], roster=bool(row["roster"]),
                   before=row["input"], post=row["post"])
    for number, path, state, ordinal in seeds:
        row = poru["observations"][str(number)]["controls"]["refill"]
        if row["selected"][0] != [ordinal, 1] or row["stop"] != "return":
            raise ValueError("unverified independent refill")
        yield dict(source="poru_refill", index=number, script=path,
                   selected=row["selected"][0], status="selected", roster=False,
                   before=state, post=row["post"])


def _compare(cases, controls):
    counts = Counter()
    rows = []
    for key, failed, target in cases:
        if not _diff(failed, target):
            raise ValueError("identical failed and normal state")
        links = []
        for c in controls:
            before = _diff(failed, c["before"])
            after = _diff(target, c["post"])
            same_bags = "slots" not in before and "slots" not in after
            counts["pairs"] += 1
            counts["same_input"] += not before
            counts["same_output"] += not after
            counts["same_bags"] += same_bags
            counts["same_bags_only"] += same_bags and bool(before or after)
            counts["same_both"] += not before and not after
            if same_bags or not before or not after:
                links.append(dict(source=c["source"], index=c["index"], selected=c["selected"],
                                  script=c["script"], status=c["status"], roster=c["roster"],
                                  input_difference=before, output_difference=after))
        rows.append(dict(fault=list(key), failed=failed, normal=target, comparisons=links))
    if len({tuple(r["fault"]) for r in rows}) != len(rows):
        raise ValueError("duplicate fault")
    exact = [dict(fault=r["fault"], source=c["source"], index=c["index"], roster=c["roster"])
             for r in rows for c in r["comparisons"]
             if not c["input_difference"] and not c["output_difference"]]
    return dict(summary=dict(faults=len(rows), controls=len(controls), **counts),
                equal_vectors=exact, entries=rows)


def report():
    from tools import stoneage_quest_request_handoff_recovery as handoffs
    from tools import stoneage_quest_request_message_credits as credits
    from tools import stoneage_quest_request_poru as poru
    from tools.stoneage_quest_request_probe import digest

    observations = poru.load_report()
    seeds = [(n, path, poru._post(state), ordinal) for n in (63, 65)
             for label, path, state, ordinal, mode in poru.controls(n)
             if label == "refill" and mode == "opening"]
    controls = list(_controls(credits.load_report()["entries"], observations, seeds))
    cases = []
    for key, failed in sorted(handoffs._faults().items()):
        name, index, _, _ = key
        normal = handoffs._plan(name).steps[index]
        if (failed.slots, failed.before) != (normal.slots, normal.before):
            raise ValueError("different original handoff input")
        cases.append((key, _vector(failed), _vector(normal)))
    result = _compare(cases, controls)
    if len(cases) != 104 or len(controls) != 33 or result["summary"]["pairs"] != 3432:
        raise ValueError("changed comparison population")
    matched = [r for r in result["equal_vectors"] if r["fault"][0] == "supplied-65"]
    if matched != [dict(fault=["supplied-65", 1, mode, 1], source="poru_refill",
                        index=65, roster=False) for mode in ("factory", "insert")]:
        raise ValueError("unbound event 65 comparison")
    return dict(schema="stoneage.quest.fault-credit-comparison.r1",
                sources=dict(message_credits=credits.BLOB, poru=poru.BLOB,
                             handoff_vectors=digest(cases), controls=digest(controls)),
                fields=FIELDS, **result, sha256=digest(result["entries"]),
                limits=dict(full_state=False, followed_fault=False, proved_recovery=False,
                            service_executed=False, player_write=False, gameplay_enabled=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--route", help="show retained comparisons for a handoff name")
    args = parser.parse_args()
    doc = report()
    rows = doc.pop("entries")
    if args.route:
        doc["entries"] = [r for r in rows if r["fault"][0] == args.route]
        if not doc["entries"]:
            parser.error("unknown fault route")
    print(json.dumps(doc, sort_keys=True, separators=(",", ":")))
