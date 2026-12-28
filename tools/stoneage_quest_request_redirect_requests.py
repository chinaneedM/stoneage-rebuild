"""Compare 15 redirected REQUEST windows to the actually selected section.

Keep the recorded issue (if any) independent of the first-window experiment.
The two cases can select the same header without using the same actor.
"""
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_inversions as controls
from tools import stoneage_quest_request_issue_comparisons as positive
from tools import stoneage_quest_request_unnumbered_issues as negative
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ADDRESS = ("source", "blob", "position", "trace")


def _differences(r, witness):
    bits = witness.get("field30")
    require(bits is None or type(bits) is int, "invalid field 30")
    return [k for k, a, b in zip(controls.openings.FIELDS,
            [*r["before"], r["field30"]], [*witness["before"], 0 if bits is None else bits], strict=True)
            if not _same(a, b)]


def _group(row, target):
    require(all(_same(row["target"][k], target[k]) for k in ("script", "ordinal", "number", "section", "group"))
            and row["status"] == "REQUEST" and row["field30_read"] is False and _same(row["field30"], 0),
            "different redirect owner")
    anonymous = target["number"] == -1
    first = target["opening"] if anonymous else target
    require(_same(first["selected"], row["selected"]) and first["trace"] == row["trace"]
            and _same(row["header"], first["header"]) and first["source"] == row["source"]
            and first["blob"] == row["blob"] and not _same(first["position"], row["position"]),
            "same-group opening not independently verified")
    diff = _differences(row, first)
    trials = [target] if anonymous else [*target["issues"], *target["additional"]]
    replies = []
    for trial in trials:
        changed = _differences(row, trial)
        if changed:
            continue
        require(not (trial["source"] == row["source"] and _same(trial["position"], row["position"])),
                "a first window has no recorded confirmation")
        effect = trial["status"] if anonymous else trial.get("outcome", "taken")
        replies.append(dict(**{k: trial[k] for k in ADDRESS}, effect=effect))
    return dict(row, comparison=dict(**{k: first[k] for k in ADDRESS}, before=first["before"],
                                     differences=diff, same_input=not diff),
                compared_addresses=len(trials), same_input_replies=replies)


def _join(rows, numbered, anonymous):
    targets = {(r["script"], r["ordinal"], r["group"]): r for r in [*numbered, *anonymous]}
    require(len(targets) == len(numbered)+len(anonymous) == 92, "missing or duplicate input group")
    entries = []
    for row in rows:
        if row["status"] == "REQUEST":
            key = row["script"], *row["selected"]
            require(key in targets, "unmatched target group")
            entries.append(_group(row, targets[key]))
    require(len(entries) == len({r["index"] for r in entries}) == 15, "changed redirect set")
    return entries


@cache
def _public():
    a, b, c = controls.report(), positive.report(), negative.report()
    rows = _join(a["entries"], b["entries"], c["entries"])
    replies = [v for r in rows for v in r["same_input_replies"]]
    summary = dict(redirects=len(rows), distinct_targets=len({tuple(r["comparison"]["position"]) for r in rows}),
                   same_input_openings=sum(r["comparison"]["same_input"] for r in rows),
                   differing_fields=dict(Counter(k for r in rows for k in r["comparison"]["differences"])),
                   with_independent_reply=[r["index"] for r in rows if r["same_input_replies"]],
                   independent_results=dict(Counter(r["effect"] for r in replies)))
    return serialize(dict(schema="stoneage.quest.request-redirect-requests.r1", entries=rows, summary=summary,
                          sources=dict(controls=a["sha256"], numbered=b["sha256"], anonymous=c["sha256"]),
                          sha256=digest(rows), limits=dict(redirect_replied=False, service_return=False,
                                                          player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("summary", "sha256")}))
