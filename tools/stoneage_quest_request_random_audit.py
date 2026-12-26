"""Join numeric arguments to observed prefixes without interpreting the draw."""
import argparse
from collections import Counter, defaultdict

from tools import stoneage_quest_request_debit_operands as debit
from tools import stoneage_quest_request_random_inputs as inputs
from tools import stoneage_quest_request_random_operands as operands
from tools import stoneage_quest_request_service_review as service
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

FORMS = {"omitted": "slot_cleared", "explicit": "returned_without_clear", "absent": "not_entered"}


def _entry(ref, arg, source, observations):
    owner = ("script", "ordinal", "section")
    require(all(arg[k] == ref[k] for k in (*owner, "kind"))
            and not ref["service_return"] and not ref["write_allowed"], "unbound random declaration")
    reached = ref["boundary"] == "random_call"
    require(reached == bool(observations) == (ref["observed_call"] == "GetRandItem"),
            "declared service confused with observed call")
    form = "absent" if source is None else source["form"]
    if source is not None:
        require(all(arg[k] == source[k] for k in owner) and source["role"] == arg["kind"],
                "wrong debit owner")
    groups = {g["group"]: g["debit"] for g in ref["groups"]}
    require(not reached or set(groups) == {r["group"] for r in observations}, "missing confirmed group")
    terms = source["terms"] if source else []
    ids = {item for item, _ in terms}
    if reached:
        require(form in FORMS and not ids.intersection(arg["catalogue_ids"])
                and all(q == (1 if form == "explicit" else None) for _, q in terms),
                "new quantity or overlapping candidate requires review")
    for r in observations:
        effect = ("slot_cleared" if r["cleared"] else
                  "returned_without_clear" if r["debit_called"] else "not_entered")
        removed = [dict(r["before"][0])[slot] for slot in r["cleared"]]
        require(all(r[k] == ref[k] for k in owner) and r["stop"] == ref["stop"]
                and effect == groups[r["group"]] == FORMS[form] and set(removed) <= ids,
                "changed debit owner, operand or observed prefix")
    return dict(**{k: ref[k] for k in owner}, boundary=ref["boundary"], form=form,
                groups=sorted(groups) if reached else [], observations=len(observations),
                inputs=len({inputs.identity(r) for r in observations}),
                line=arg["line"], argument_sha256=arg["argument_sha256"],
                fields=len(arg["slots"]), empty=arg["empty_positions"],
                repeats=len(arg["repeated_positions"]), ids=len(arg["catalogue_ids"]))


def _counts(rows):
    return dict(sections=len(rows), groups=sum(len(r["groups"]) for r in rows),
                inputs=sum(r["inputs"] for r in rows), observations=sum(r["observations"] for r in rows),
                fields=sum(r["fields"] for r in rows), ids=sum(r["ids"] for r in rows),
                repeats=sum(r["repeats"] for r in rows), empty=sum(len(r["empty"]) for r in rows))


def report():
    args = operands.by_section()
    terms = debit.by_section()
    sources = defaultdict(list)
    for r in inputs.cases().values():
        sources[r["script"], r["ordinal"]].append(r)
    entries = []
    for ref in service.report()["entries"]:
        if "GetRandItem" not in ref["declared"]:
            continue
        key = ref["script"], ref["ordinal"]
        entries.append(_entry(ref, args.pop(key), terms.get(key), sources.pop(key, [])))
    require(not sources and not args and len(entries) == 50, "incomplete random service scope")
    reached = [r for r in entries if r["observations"]]
    held = [r for r in entries if not r["observations"]]
    summary = dict(reached=_counts(reached), held=_counts(held),
                   earlier_stops=dict(Counter(r["boundary"] for r in held)),
                   by_debit={f: _counts([r for r in reached if r["form"] == f]) for f in FORMS})
    return dict(summary=summary, entries=entries, limits=dict(draw=False, probability=False,
                service_return=False, grant=False, native_rollback=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report()
    print(serialize(result if args.details else result["summary"]))
