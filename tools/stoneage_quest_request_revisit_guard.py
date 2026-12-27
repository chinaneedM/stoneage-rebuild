"""Cold-read checks for paired, unpublishable delivery receipts.

After a refusal only the input is on disk. A retry can be evaluated again,
but no checkpoint establishes the right to apply the follow-up. This also
holds when the failed callback left every observable input field unchanged.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_delivery_revisits as audit
from tools import stoneage_quest_request_delivery_restart as disk
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

SLOT = "revisit-guard-r1"
# Reference outcomes of these specific numbered fixtures only.
_AWARDS = MappingProxyType({4: (2418,), 28: (2517,), 53: (20570, 20571, 20572)})


def _inputs(pair):
    # The case label and the contact summary alone do not identify the
    # experiment. Preserve the starting image, change phase and retry plan.
    return {k: pair[k] for k in ("event", "script", "ordinal", "before", "drift",
                                 "fault", "target", "second_plan")}


@cache
def _pairs():
    entries = audit.report()["entries"]
    pairs = {r["key"]: serialize(r) for r in entries}
    inputs = {serialize(_inputs(r)) for r in entries}
    require(len(pairs) == len(entries) == len(inputs) > 0, "ambiguous revisit")
    return MappingProxyType(pairs)


def _pair(key):
    require(type(key) is str and key in _pairs(), "unknown revisit")
    return json.loads(_pairs()[key])


def _contact(pair, phase):
    before = pair["before"] if phase == "first" else pair["first"]["post"]
    return dict(key=pair["key"], event=pair["event"], phase=phase, inputs=_inputs(pair),
                before=before, row=pair[phase])


def _record(pair, phase):
    require(type(phase) is str and phase in ("first", "again"), "unknown contact")
    require(type(pair) is dict and "key" in pair, "missing revisit source")
    original = _pair(pair["key"])
    require(_same(pair, original), "changed revisit source")
    return _contact(original, phase)


def _profile(pair):
    return "revisit-" + digest(pair)


def _initial(pair):
    slots, now, end, level, field = pair["before"]
    state = Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
    return disk._image(_profile(pair), state, tuple(map(tuple, slots)), {})


class _Trial:
    """Own only the fixture and its name. Never carry a cursor across reads."""

    def __init__(self, key):
        initial = _initial(_pair(key))
        self.key = key
        self._temp = TemporaryDirectory(prefix="quest-revisit-")
        try:
            require(self.store.load(SLOT) is None, "occupied test slot")
            self.store.save(SLOT, initial)
        except Exception:
            self._temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._temp.cleanup()
        self._temp = None

    @property
    def store(self):
        require(self._temp is not None, "closed test slot")
        return disk.LocalFilesystemPersistenceStore(Path(self._temp.name))

    def check(self, record):
        pair = _pair(self.key)
        payload = self.store.load(SLOT)
        require(payload == _initial(pair), "damaged or foreign input")
        if _same(record, _contact(pair, "again")):
            return "orphan"
        if not _same(record, _contact(pair, "first")):
            return "unexpected"
        first = record["row"]
        # A failed creation may truncate the request list itself.
        expected = 1 if pair["event"] == -1 else len(_AWARDS[pair["event"]])
        granted = len(first["inserted"])
        require(first["stop"] == "return" and first["requested"] and not first["cleared"]
                and granted <= len(first["requested"]) <= expected, "unreviewed first contact")
        return "incomplete" if granted < expected else "retained"


def report():
    reasons, outcomes = Counter(), Counter()
    equal = 0
    for key in _pairs():
        pair = _pair(key)
        first, again = (_record(pair, phase) for phase in ("first", "again"))
        equal += int(_same(first["before"], again["before"]))
        with _Trial(key) as trial:
            initial = trial.store.load(SLOT)
            require(trial.check(again) == "orphan", "unearned follow-up")
            result = trial.check(first)
            require(result in ("incomplete", "retained") and trial.check(again) == "orphan"
                    and trial.check(first) == result and trial.store.load(SLOT) == initial,
                    "revisit advanced the slot")
            reasons[result] += 1
            outcomes[pair["outcome"]] += 1
    return dict(schema="stoneage.quest.request-revisit-guard.r1", source=audit.BLOB,
                profiles=len(_pairs()), first=dict(reasons), refused_followups=dict(outcomes),
                unchanged_first_inputs=equal,
                limits=dict(player_write=False, completion_saved=False, reward_saved=False,
                            persistent_cursor=False, native_rollback=False, runtime_enabled=False))


def _numbered_outcomes(pairs):
    """Compare new end flags to actual slot contents across both returned contacts."""
    totals = {n: Counter() for n in _AWARDS}
    for pair in pairs:
        n = pair["event"]
        if n == -1:
            continue
        expected = _AWARDS[n]
        first, again = pair["first"], pair["again"]
        require(type(n) is int and n not in pair["before"][2]
                and n in first["post"][2] and n in again["post"][2], "missing new end flag")
        issued = []
        for row in (first, again):
            slots = dict(row["post"][0])
            require(row["stop"] == "return" and not row["cleared"] and len(slots) == len(row["post"][0])
                    and all(type(k) is int and 5 <= k <= 19 for k in slots)
                    and len(set(row["inserted"])) == len(row["inserted"])
                    and all(type(pos) is int and pos in slots for pos in row["inserted"]),
                    "different physical outcome")
            credits = [slots[pos] for pos in row["inserted"]]
            require(_same(credits, row["requested"][:len(credits)])
                    and _same(row["requested"], list(expected[len(issued):len(issued)+len(row["requested"])])),
                    "wrong credited item")
            issued.extend(credits)
        require(_same(issued, list(expected[:len(issued)])), "unexpected issued sequence")
        if len(first["inserted"]) == len(expected):
            status = "full_first"
        elif len(issued) == len(expected):
            status = "completed_on_retry"
        else:
            status = "still_short"
        totals[n][status] += 1
    return {str(n): dict(counts) for n, counts in totals.items()}


def _compare_inputs(pairs):
    """Group equivalent endpoint images without using the case label or the outcome."""
    endpoints = defaultdict(list)
    by_grant = Counter()
    labels = {(False, False): "neither", (True, False): "first",
              (False, True): "again", (True, True): "both"}
    for pair in pairs:
        first, again = pair["first"], pair["again"]
        first_inserted, second_inserted = bool(first["inserted"]), bool(again["inserted"])
        by_grant[labels[first_inserted, second_inserted]] += 1
        endpoint = [pair[k] for k in ("event", "script", "ordinal", "before")]
        endpoints[serialize([*endpoint, again["post"]])].append(pair)
    groups = [g for g in endpoints.values() if len(g) > 1]
    different = [[p["key"] for p in g] for g in groups
                 if len({serialize(p["first"]["post"]) for p in g}) > 1]
    return dict(profiles=len(pairs), inserted_at=dict(by_grant), numbered_outcomes=_numbered_outcomes(pairs),
                endpoint_groups=len(endpoints),
                shared_groups=len(groups), shared_profiles=sum(map(len, groups)),
                different_first_posts=different)


def compare():
    """Try each foreign contact against each fixture, changing only its label."""
    pairs = [_pair(key) for key in _pairs()]
    contacts = [_record(p, phase) for p in pairs for phase in ("first", "again")]
    refused = Counter()
    for p in pairs:
        key = p["key"]
        with _Trial(key) as trial:
            initial = trial.store.load(SLOT)
            for record in contacts:
                if key == record["key"]:
                    continue
                require(trial.check(dict(record, key=key)) == "unexpected", "relabelled contact matched")
                refused[record["phase"]] += 1
            require(trial.store.load(SLOT) == initial, "revisit changed the input")
    return dict(schema="stoneage.quest.request-revisit-comparison.r1", source=audit.BLOB,
                **_compare_inputs(pairs), refused=dict(refused),
                limits=dict(player_write=False, reward_saved=False, service_return=False,
                            runtime_enabled=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="audit labelled pairs in isolated fixtures")
    print(serialize(compare() if parser.parse_args().compare else report()))
