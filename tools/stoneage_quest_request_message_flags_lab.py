"""Keep unconfirmed MESSAGE flag effects in temporary observation profiles."""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_message_flags as audit
from tools import stoneage_quest_request_other_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize


@cache
def _plans():
    doc = audit.collect()
    refs = audit._targets()
    profiles = {}
    for (key, tag, state, _), row in zip(audit._cases(refs, doc["inputs"]), doc["observations"], strict=True):
        effect = audit._classify(key, tag, state, refs[key]["number"], row)
        record = dict(script=key[0], ordinal=key[1], number=refs[key]["number"], tag=tag,
                      before=audit._post(state), row=row)
        profiles[str(len(profiles))] = state, ((serialize(record), effect),)
    require(len(profiles) == 107 and len({q[0][0] for s, q in profiles.values()}) == 107, "profile identity")
    return MappingProxyType(profiles)


class _Trial(lab._Trial):
    profiles = staticmethod(_plans)
    prefix = "message-flag-"

    @staticmethod
    def classify(record, state):
        require(audit._post(state) == record["before"], "different starting state")
        key = record["script"], record["ordinal"]
        return audit._classify(key, record["tag"], state, record["number"], record["row"])


def report():
    counts = Counter()
    for name, (state, ((text, expected),)) in _plans().items():
        with _Trial(name) as trial:
            before = trial.last
            record = json.loads(text)
            result = trial.apply(record)
            trial.reopen()
            require(result == expected and trial.last == trial.store.load(lab.SLOT) == before
                    and trial.state == state and trial.apply(record) == "closed", "opening published")
            counts[result] += 1
    require(counts == dict(activated=1, reasserted=34, redirect_credit=6, redirect=25, random_stop=41),
            "message profiles")
    return dict(schema="stoneage.quest.request-message-flags-lab.r1", source=audit.BLOB,
                profiles=len(_plans()), counts=dict(counts), changes_refused=counts["activated"]+counts["redirect_credit"],
                limits=dict(player_save=False, gameplay=False, native_flags=False, natural_route=False))


if __name__ == "__main__":
    print(serialize(report()))
