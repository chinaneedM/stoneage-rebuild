"""Refuse every initial keyword MESSAGE effect in a disposable save.

Compare physical inventory slots, including two materials removed for one
credit and an existing credit that survives a second insertion. Reopen only
the original fixture. No keyword text or private inputs are needed.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_message_keywords as audit
from tools import stoneage_quest_request_other_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

SLOT = lab.SLOT
IDENTITY = ("script", "ordinal", "group", "section", "debit_id", "credit_id")


def _state(before):
    slots, now, end, level, field = before
    state = Start(tuple(n for _, n in slots), tuple(now), tuple(end), level, field)
    require(len(slots) <= 15 and serialize(_post(state)) == serialize(before), "wrong initial slots")
    return state


@cache
def _plans():
    plans = {}
    owners = set()
    for row in audit.report()["entries"]:
        identity = {k: row[k] for k in IDENTITY}
        key = row["script"], row["ordinal"], row["group"]
        require(key not in owners and key[2] == 1 and row["debit_id"] != row["credit_id"],
                "ambiguous keyword section")
        owners.add(key)
        primary = {k: v for k, v in row.items() if k not in IDENTITY and k != "controls"}
        variants = dict(primary=primary, **row["controls"])
        for tag, opening in variants.items():
            state = _state(opening["before"])
            record = dict(identity, tag=tag, opening=opening)
            # Every goal is a refusal marker. A post-state cannot become a
            # publication target, even with a successful simulated grant.
            goal = "exchange_refused" if opening["cleared"] else "unchanged"
            plans[f"input-{len(plans)}"] = state, ((serialize(record), goal),)
    require(len(owners) == 48 and len(plans) == len({steps[0][0] for _, steps in plans.values()}) == 312,
            "keyword trial coverage")
    return MappingProxyType(plans)


class _Trial(lab._Trial):
    prefix = "message-keyword-"
    profiles = staticmethod(_plans)

    @staticmethod
    def classify(record, state):
        row = record["opening"]
        before = _post(state)
        require(row["before"] == before and row["stop"] == "return", "wrong keyword input or stop")
        if not row["cleared"]:
            require(row["status"] == "redirected" and row["grant"] is None
                    and not row["ops"] and not row["credit"] and not row["inserted"] and row["post"] == before,
                    "unexpected change without debit")
            return "unchanged"
        debit, credit = record["debit_id"], record["credit_id"]
        bag = dict(before[0])
        removed = [k for k, item in bag.items() if item == debit]
        require(row["status"] == "selected" and row["selected"] == [record["ordinal"], record["group"]]
                and row["header"] == [0, 4, 231] and sorted(row["cleared"]) == removed
                and row["ops"] == [["remove"]]*len(removed) + [["create"], ["insert"]]
                and row["credit"] == [credit] and row["grant"] == row["outer"] == 1,
                "unexpected keyword exchange")
        for k in removed:
            del bag[k]
        slot = next(i for i in range(5, 20) if i not in bag)
        bag[slot] = credit
        require(row["inserted"] == [slot] and row["post"] == [[[i, bag[i]] for i in sorted(bag)], *before[1:]],
                "unexpected credit position or actor change")
        return "exchange_refused"


def report():
    outcomes, variants = Counter(), Counter()
    removed = inserted = doubles = held = full = 0
    for name in _plans():
        with _Trial(name) as trial:
            (text, _), = trial.plan
            record = json.loads(text)
            tag, row = record["tag"], record["opening"]
            before, initial = trial.store.load(SLOT), trial.state
            result = trial.apply(record)
            require(trial.store.load(SLOT) == before, "keyword opening published")
            trial.reopen()
            require(trial.state == initial and trial.last == before == trial.store.load(SLOT)
                    and trial.apply(record) == "closed", "changed keyword fixture after reopen")
            outcomes[result] += 1
            variants[tag] += 1
            removed += len(row["cleared"])
            inserted += len(row["inserted"])
            if result == "exchange_refused":
                require(tag in ("primary", "held", "full", "extra"), "unexpected exchange variant")
                doubles += len(row["cleared"]) == 2 and len(row["inserted"]) == 1
                held += record["credit_id"] in initial.ids
                full += len(initial.ids) == 15
    require(variants == dict(primary=48, empty=48, missing=48, held=48, full=48, extra=48,
                             with17=12, with17_empty=12)
            and outcomes == dict(exchange_refused=192, unchanged=120)
            and (removed, inserted, doubles, held, full) == (240, 192, 48, 48, 48), "keyword storage summary")
    return dict(schema="stoneage.quest.request-message-keywords-lab.r1", source=audit.BLOB,
                profiles=len(_plans()), counts=dict(outcomes), variants=dict(variants),
                cleared_slots_refused=removed, inserted_slots_refused=inserted,
                two_for_one=doubles, already_held=held, full_bag=full,
                limits=dict(player_write=False, native_rollback=False, later_reply=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
