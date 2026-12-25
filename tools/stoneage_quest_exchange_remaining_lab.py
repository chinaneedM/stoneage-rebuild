"""Exercise only the fixed-site, one-reward rows of the remaining receipt.

An index selects a verified observation, never a caller's inventory or save.
Keyword indices distinguish observations with identical positions and bags.
They are local prompt constraints and do not represent a native text parser.
"""
from functools import cache

from tools.stoneage_local_runtime_save import encode_local_runtime_save
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_lab import SLOT, Trial, _exercise, _population
from tools.stoneage_quest_exchange_outcomes import Outcome
from tools.stoneage_quest_exchange_reconcile import REPLAY, Sample
from tools.stoneage_quest_exchange_remaining_sources import SINK
from tools.stoneage_quest_exchange_sites import audit_sites


def _check(sample, keyword, sites):
    require(type(sample) is Sample and type(sample.outcome) is Outcome
            and type(keyword) is int and sample.decision == REPLAY, "invalid replay identity")
    row, ids, path = sample.outcome, sample.ids, sample.path
    require(type(row.ordinal) is int and sample.site in sites.get((path, row.ordinal), ())
            and type(ids) is tuple and 0 < len(ids) <= 15 and all(type(i) is int for i in ids)
            and row.kind == "accepted" and row.grant == row.outer == 1
            and all(type(values) is tuple and all(type(n) is int for n in values)
                    for values in (row.cleared, row.requested, row.inserted, (row.grant, row.outer)))
            and sorted(row.cleared) == list(range(5, 5 + len(ids))) and row.inserted == (5,),
            "unsupported remaining effect")
    if path == SINK:
        require(keyword == row.ordinal and keyword in (1, 2, 3)
                and set(ids) == {2708} and row.requested == (2708 + keyword,), "keyword binding")
    elif path in ("jaruga/event/20700_1", "sainasu/event/10900_1"):
        reward = 2480 if path.startswith("jaruga/") else 2479
        require(keyword == 0 and row.ordinal == 1 and set(ids) == {2479, 2480} - {reward}
                and row.requested == (reward,), "certificate binding")
    else:
        tickets = {f"chatroom/ticket{i}012": 2520 + i for i in range(1, 5)}
        reward = tickets.get(path)
        require(keyword == row.ordinal == 0 and reward is not None and row.requested == (reward,)
                and set(ids) <= (set(tickets.values()) | set(range(2597, 2603))) - {reward},
                "ticket binding")


@cache
def _catalogue():
    from tools.stoneage_quest_exchange_remaining import replay_candidates

    pairs = replay_candidates()
    require(type(pairs) is tuple and len(pairs) > 0, "empty remaining receipt")
    sites = audit_sites()
    seen = set()
    for sample, keyword in pairs:
        _check(sample, keyword, sites)
        key = sample.site.key, sample.ids, keyword
        require(key not in seen, "ambiguous remaining observation")
        seen.add(key)
    return pairs, _population({s.site for s, _ in pairs})


def _select(index, keyword):
    pairs, occupancy = _catalogue()
    require(type(index) is int and 0 <= index < len(pairs), "invalid observation index")
    sample, expected = pairs[index]
    require(type(keyword) is int and keyword == expected, "wrong keyword index")
    return sample, occupancy


def _check_prompts(trial, keyword):
    key = trial.sample.site.key
    for wrong in set(range(4)) - {keyword}:
        require(trial.open(key, keyword_index=wrong) == "stale", "wrong keyword opened a prompt")
        first = trial.open(key, keyword_index=keyword)
        require(trial.pending is first and trial.respond(key, first, 4, keyword_index=wrong) == "stale"
                and trial.pending is None,
                "keyword changed at first prompt")
        first = trial.open(key, keyword_index=keyword)
        last = trial.respond(key, first, 4, keyword_index=keyword)
        require(trial.pending is last and trial.respond(key, last, 1, keyword_index=wrong) == "stale"
                and trial.respond(key, last, 1, keyword_index=keyword) == "stale"
                and trial.pending is None, "keyword changed at confirmation")
    require(encode_local_runtime_save(trial.snapshot) == trial.initial == trial.store.load(SLOT),
            "invalid prompt changed state")


def run():
    pairs, _ = _catalogue()
    replayed = 0
    for index, (sample, keyword) in enumerate(pairs):
        with Trial.for_remaining(index, keyword_index=keyword) as trial:
            require(trial.sample is sample, "observation changed")
            _check_prompts(trial, keyword)
            require(_exercise(trial, keyword_index=keyword) == "replayed"
                    and trial.snapshot.session.player_state.character.fields == {"level": 1, "gold": 99}
                    and trial.store.load(SLOT) == encode_local_runtime_save(trial.snapshot),
                    "unexpected remaining save")
            replayed += 1
    return dict(replayed=replayed, cancelled=replayed, stale_after_reload=replayed,
                keyword_bound=sum(bool(word) for _, word in pairs))
