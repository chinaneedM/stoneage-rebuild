"""Verify the next offered choice after immediate task 13 replacement.

Each choice forks from the same successful opening. The acknowledgment and
interruption paths retain their own work state. Only offered buttons are used.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from functools import cache
from types import MappingProxyType
from pathlib import Path

from tools import stoneage_quest_request_collection_replacement as replacement
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

PATH = replacement.PATH


def _eligible():
    return [seed for seed in replacement.seeds() if seed[0][1] != 0]


def _observe(probe, script, seed):
    (mask, hole), state, slots = seed
    _, work = probe.start(state)
    initial = {k: (v, 1) for k, v in slots}
    first, bag, work = replacement._open(probe, script, initial, work)
    require(first["header"] == [0, 4, 231] and first["inserted"]
            and first["state"][1:] == [[13], [], 16, 20], "missing replacement")
    ack, post, next_work = probe.stage(script, dict(bag), deepcopy(work), first["header"], 4)
    require(not ack["header"] and not ack["ops"] and post == bag, "ack changed actor")
    after = Start(tuple(v for _, v in first["state"][0]), state.now, state.end, state.level)
    branches = []
    for carry in (next_work, work):
        for button in (8, 4):
            probe.start(after)
            require(probe.state(bag) == first["state"], "changed replacement between choices")
            result, _, _ = talk(probe, script, dict(bag), deepcopy(carry), option=button)
            branches.append(compact(result))
    return [mask, hole, first, branches]


def _batch(job):
    raw, script, cases = job
    probe = replacement._OpeningProbe(raw, symbols(raw))
    return [_observe(probe, script, case) for case in cases]


def _measure(root):
    root = Path(root).resolve()
    replacement.events._scope(root)
    raw, scripts = sources(root, (PATH,))
    cases = _eligible()
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [(raw, scripts[PATH], cases[i:i+4]) for i in range(0, len(cases), 4)]
        return [row for batch in pool.map(_batch, jobs) for row in batch]


TRACE = "ec9e2963b06a33d57881da55687f79d79ce20c237d2dc90aa5ecbb2c2dad8bce"


def _expand():
    reference = replacement.events.load_report()["observations"]["13"]
    rows = []
    for (mask, hole), _, _ in _eligible():
        _, _, first, _ = replacement.plans()[mask, hole, None]
        # Keep and abandon have different first replies and the same receipt.
        # Both retain every original slot, including the replacement.
        keep = deepcopy(reference["matrix"][str(mask+1)])
        leave = deepcopy(reference["controls"]["abandon"])
        for branch in (keep, leave):
            branch["post"][0] = deepcopy(first["state"][0])
        rows.append([mask, hole, first, [keep, leave, deepcopy(keep), deepcopy(leave)]])
    return rows


def _bind(rows):
    from tools import stoneage_quest_request_quartet_handoffs as binding

    expected = _expand()
    require(digest(rows) == TRACE and serialize(rows) == serialize(expected), "different post-replacement choice")
    choices = {}
    for (mask, hole, first, branches), template in zip(rows, expected, strict=True):
        raw, now, end, level, field = first["state"]
        slots = tuple(map(tuple, raw))
        actor = Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
        for (interrupted, button), observed, baseline in zip(
                ((False, 8), (False, 4), (True, 8), (True, 4)), branches, template[3], strict=True):
            step = binding._step(13, actor, slots, observed, baseline)
            require(not step.grants and not step.cleared and step.post_slots == slots
                    and step.replies == (button, 1) and step.headers == ((12, 232), (1, 231))
                    and step.commit_index == (0 if button == 4 else -1), "invalid revisit step")
            choices[mask, hole, interrupted, button] = step
    return MappingProxyType(choices)


@cache
def plans():
    return _bind(_expand())


def report(root=None, *, details=False):
    rows = _measure(root) if root is not None else _expand()
    counts = Counter()
    for (_, _, interrupted, button), step in _bind(rows).items():
        counts["interrupted" if interrupted else "acknowledged"] += 1
        if button == 8:
            require(step.before == step.after, "not retained")
            counts["kept"] += 1
        else:
            require(not step.after.now and not step.after.end and step.after.field17 == 19,
                    "unexpected abandonment")
            counts["abandoned"] += 1
    require(counts == dict(acknowledged=224, interrupted=224, kept=224, abandoned=224), "revisit coverage")
    data = dict(schema="stoneage.quest.collection-revisit.r1", observations_sha256=TRACE,
                replacement_sha256=replacement.TRACE, inputs=len(rows), counts=dict(counts),
                limits=dict(natural_loss=False, earned_materials=False, native_save=False, player_write=False))
    if details:
        data["entries"] = rows
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    print(serialize(report(args.root, details=args.details)))
