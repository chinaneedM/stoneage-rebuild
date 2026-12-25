"""Refuse to save effects of the first opening of a MESSAGE.

Validate the 2603 revisit against the earlier confirmed grant. Reuse the
2593 grant check by matching both the input and its measured removal.
"""
from collections import Counter
from dataclasses import replace
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_message_debits as audit
from tools import stoneage_quest_request_other_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize


@cache
def _plans():
    doc = audit.load_report()
    prior = audit.conditions.load_report()
    blocks = audit._catalogue()
    plans = {}
    for i, ((key,j,tag,state),row) in enumerate(zip(audit._cases(blocks,doc["conditions"]),
                                                  doc["openings"],strict=True)):
        kind = audit._verify_opening(blocks[key],key,j,tag,state,row)
        outcome = kind if kind not in ("already_held","alternate","skipped") else "unchanged"
        step = (serialize(row),outcome)
        if key == audit.RETURN and tag == "both":
            grant = prior["second_unnumbered"]["seimu/event/event01_1#4"]
            require(grant["post"] == audit._post(state) and state.ids == (2603,)
                    and row["groups"][-1] == 1 and kind == "removed", "wrong revisit")
            plans["return"] = replace(state,ids=()), ((serialize(grant),state),step)
        else:
            if key == audit.BAIT:
                opening = prior["repeat_openings"][3]
                require(row["checks"][-1] == opening[0][0] and row["post"] == opening[-1][-1]
                        and row["cleared"] == opening[-1][1] and state.ids == (2593,), "different removal")
            plans[f"input-{i}"] = state,(step,)
    require(len(plans) == 95 and "return" in plans, "profile scope")
    return MappingProxyType(plans)


class _Trial(lab._Trial):
    prefix = "message-"
    profiles = staticmethod(_plans)

    @staticmethod
    def classify(row,state):
        if "checks" not in row:
            return lab._classify(row,state)
        if row["stop"] == audit.STOP:
            require("post" not in row, "invented service result")
            return "service"
        if row["cleared"]:
            require(not row["credit"] and row["post"] != audit._post(state), "not an early debit")
            return "removed"
        if row["credit"]:
            if len(row["inserted"]) != len(row["credit"]):
                return "incomplete"
            require(row["post"][0][:len(state.ids)] == audit._post(state)[0], "unexpected debit")
            return "retained"
        require(row["post"] == audit._post(state), "unknown opening effects")
        return "reasserted" if row["ops"] else "unchanged"


def report():
    stat = Counter()
    for name in _plans():
        with _Trial(name) as trial:
            for text, _ in trial.plan:
                before = trial.last
                result = trial.apply(json.loads(text))
                trial.reopen()
                require((trial.last != before) == (result == "returned"), "unexpected publication")
                stat[result] += 1
            if name == "return":
                require(trial.state.ids == (2603,) and trial.state.end == (4,32,33,34), "lost grant")
    require(stat == dict(returned=1,unchanged=63,removed=19,reasserted=5,retained=2,incomplete=2,service=4),
            "save protection")
    return dict(schema="stoneage.quest.request-message-debits-lab.r1", source=audit.BLOB,
                previous=audit.conditions.BLOB, profiles=len(_plans()), counts=dict(stat),
                limits=dict(player_write=False, continuous_native_session=False, native_rollback=False,
                            service_result=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(json.dumps(report(),sort_keys=True))
