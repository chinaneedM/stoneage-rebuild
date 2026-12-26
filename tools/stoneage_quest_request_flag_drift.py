"""Compare 62 isolated inventory replacements to the disposable confirmation guard."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_flag_confirmation as guard
from tools import stoneage_quest_request_flag_masks as masks
from tools import stoneage_quest_request_flag_split as split
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

flag = split.flag
OBSERVED = "132813f9bf5a2a00f08a31f50cfcb432f344106a7cfcb6ab20e6a40567923558"


def _cases():
    for name, items in split.ITEMS.items():
        other = split.SECOND if name == split.FIRST else split.FIRST
        for change in range(1, len(split.route(name)[0].replies)+1):
            bags = dict(same=items, empty=(), reverse=items[::-1], other=split.ITEMS[other],
                        duplicate=items+(items[-1],), extra=items+(2416,))
            for i, item in enumerate(items):
                bags[str(item)] = items[:i]+items[i+1:]
            for tag, new in bags.items():
                yield name, change, tag, new


def _batch(job):
    raw, script, cases = job
    probe = flag.service.pets._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 69, 70, 71, 72, 122, 123))
    probe.roster = ()
    rows = []
    for name, change, tag, new in cases:
        t, bag, _ = talk(probe, script, *probe.start(split._start(name)), drift=(change, new))
        row = compact(t)
        require(row["post"] == probe.state(bag), "unbound inventory after replacement")
        rows.append([name, change, tag, list(new), row])
    return rows


def _measure(root):
    raw, scripts = sources(Path(root), (flag.A,))
    cases = list(_cases())
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [(raw, scripts[flag.A], cases[i:i+8]) for i in range(0, len(cases), 8)]
        return [row for batch in pool.map(_batch, jobs) for row in batch]


def _expand():
    # Reconstruct only these measured callbacks. The original prompt determines
    # the number of replies even when the final section differs.
    fixed = masks.report()["entries"]
    rows = []
    for name, change, tag, new in _cases():
        row = split._expected(name, "normal")[0]
        row["decline"] = False
        index = sum(1 << i for i, item in enumerate(masks.ITEMS) if item in new)
        selection = fixed[index]["trace"]["selected"][0]
        row["selected"] = [selection if i >= change and s is not None else s
                           for i, s in enumerate(row["selected"])]
        post = flag._post(Start(new, flag.SEED.now, flag.SEED.end))
        cleared, requested, inserted, changes = [], [], [], []
        if selection[0] in (1, 3):
            first = selection[0] == 3
            ids = masks.ITEMS[:4] if first else masks.ITEMS
            cleared = [slot for item in ids for slot, v in post[0] if v == item]
            requested, inserted = [19645 if first else 1292], [5]
            post[0] = [[5, requested[0]], *[pair for pair in post[0] if pair[0] not in cleared]]
            ops = [["remove"]]*len(cleared)+[["create"], ["insert"]]
            if not first:
                ops.extend([["finish", 122], ["finish", 123]])
                post[2].extend([122, 123])
            changes = [[len(row["replies"]), ops]]
        row.update(cleared=cleared, requested=requested, inserted=inserted, changes=changes, post=post)
        rows.append([name, change, tag, list(new), row])
    return rows


def _verify(rows):
    require(len(rows) == 62 and digest(rows) == OBSERVED and serialize(rows) == serialize(_expand()),
            "inventory replacement observation mismatch")
    counts = Counter()
    for name, change, tag, items, row in rows:
        if not row["requested"]:
            counts["no_grant"] += 1
        elif row["selected"][0] != row["selected"][-1]:
            counts["different_grant"] += 1
        else:
            counts["original_grant"] += 1
    require(counts == dict(no_grant=32, different_grant=6, original_grant=24), "changed outcomes")
    return dict(counts)


def _lab(name, change, items):
    with guard.Trial(name) as trial:
        step = trial.plan.steps[0]
        page = trial.open()
        for button in step.replies[:change-1]:
            page = trial.respond(page, step.site, button)
        if tuple(items) != split.ITEMS[name]:
            # Keep the same actor and slot while changing the live bag only.
            slots = tuple(enumerate(items, 5))
            state = Start(tuple(items), flag.SEED.now, flag.SEED.end)
            payload = guard.disk._image(trial.plan.profile, state, slots, {})
            live = trial.actor.session.player_state.inventory
            live.clear()
            live.update(guard.disk.seq._decode(trial.plan.profile, payload).session.player_state.inventory)
            try:
                trial.respond(page, step.site, step.replies[change-1])
            except ValueError as exc:
                require(str(exc) == "stale confirmation actor" and trial.reload() == (0,),
                        "invalid state accepted or wrong refusal")
                return "rejected"
            raise ValueError("inventory change accepted")
        for button in step.replies[change-1:]:
            page = trial.respond(page, step.site, button)
        require(page is None and trial.reload() == (1, 2, 3), "unchanged control rejected")
        return "accepted"


def report(root=None, *, details=False):
    rows = _measure(root) if root is not None else _expand()
    observed = _verify(rows)
    guarded = Counter(_lab(n, i, items) for n, i, _, items, _ in rows)
    require(guarded == {"accepted": 6, "rejected": 56}, "confirmation guard scope")
    data = dict(observed_sha256=OBSERVED, cases=len(rows), observed=observed, lab=dict(guarded),
                limits=dict(native_rejection=False, earned_inputs=False, player_write=False))
    if details:
        data["entries"] = rows
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    print(serialize(report(args.root, details=args.details)))
