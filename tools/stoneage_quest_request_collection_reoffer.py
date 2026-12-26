"""Probe request, abandonment and immediate re-offer without acquiring materials."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_collection_retry as retry
from tools import stoneage_quest_request_delivery_restart as disk
from tools import stoneage_quest_request_quartet_handoffs as binding
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

events = retry.events
TRACE = "3cbe4db064d531373c3e6cbd3a65c873741a1c38e6e6998af668afce5bfabc02"


def _vacancies():
    yield ()
    for count in (1, 2):
        for offset in range(15):
            yield tuple(sorted(5 + (offset + k) % 15 for k in range(count)))


def _run(probe, script, n, holes):
    bag, work = probe.start(Start((retry.FILLER,) * 15, level=events.LEVELS[n]))
    for slot in holes:
        require(bag.pop(slot) == (retry.FILLER, 1), "wrong initial slot")
    rows = []
    for i in range(3 if holes else 1):
        if (i == 0 and holes) or (i == 2 and len(holes) == 2):
            # A failure fork starts from exactly the same actor and work
            # as the normal attempt, never from the previous failed draft.
            state = probe.state(bag)
            start = Start(tuple(v for _, v in state[0]), tuple(state[1]), tuple(state[2]), *state[3:])
            for fault in retry.FAULTS[1:]:
                trace, _, _ = talk(probe, script, dict(bag), deepcopy(work), fault=fault)
                rows.append(compact(trace))
                probe.start(start)
        trace, bag, work = talk(probe, script, bag, work)
        rows.append(compact(trace))
    return [n, list(holes), rows]


def _batch(job):
    raw, scripts, n, holes = job
    probe = events.CollectionProbe(raw, symbols(raw))
    return [_run(probe, scripts[events.PATHS[n]], n, free) for free in holes]


def _measure(root):
    root = Path(root).resolve()
    events._scope(root)
    raw, scripts = sources(root, events.PATHS.values())
    vacancies = list(_vacancies())
    jobs = [(raw, scripts, n, vacancies[i:i+8]) for n in events.PATHS for i in range(0, len(vacancies), 8)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        return [r for batch in pool.map(_batch, jobs) for r in batch]


def _project(n, holes, templates):
    bag = {k: retry.FILLER for k in range(5, 20) if k not in holes}
    rows = []
    field = 20

    def push(key, active=False, position=None):
        post = [list(map(list, sorted(bag.items()))), [n] if active else [], [], events.LEVELS[n], field]
        rows.append(dict(templates[key], post=post, inserted=[] if position is None else [position]))

    if not holes:
        push("full")
    for i, slot in enumerate(holes):
        push("request_factory")
        push("request_insert")
        bag[slot] = events.ITEMS[n][0]
        push("last", True, slot)
        if i == 0:
            field = 19
            push("abandon")
            if len(holes) == 1:
                push("full")
    return rows


def _expand():
    old = events.load_report()["observations"]
    return [[n, list(h), _project(n, h, old[str(n)]["controls"])]
            for n in events.PATHS for h in _vacancies()]


def _replay(n, holes, rows, templates, counts):
    profile = f"collection-reoffer-{n}-" + ("-".join(map(str, holes)) or "none")
    slots = tuple((k, retry.FILLER) for k in range(5, 20) if k not in holes)
    state = Start(tuple(v for _, v in slots), level=events.LEVELS[n])
    prior = disk._image(profile, state, slots, {})
    origins = {}
    with TemporaryDirectory(prefix="quest-collection-reoffer-") as root:
        slot = "reoffer"
        disk.LocalFilesystemPersistenceStore(Path(root)).save(slot, prior)
        for i, (row, template) in enumerate(zip(rows, templates, strict=True), 1):
            store = disk.LocalFilesystemPersistenceStore(Path(root))
            require(store.load(slot) == prior, "unexpected reoffer checkpoint")
            step = binding._step(n, state, slots, row, template)
            old = disk.seq._decode(profile, prior)
            draft = disk.encode(disk._stage(old, step, i))
            require(disk.encode(old) == prior, "changed reoffer input")
            if step.grants:
                (k, item), = step.grants
                require(item == events.ITEMS[n][0] and k in holes and k not in origins, "wrong issued item")
                origins[k] = i
                counts["issued"] += 1
            elif step.before.now and not step.after.now:
                require(step.slots == step.post_slots and step.after.field17 == 19, "wrong abandonment")
                counts["abandoned"] += 1
            else:
                require(draft == prior, "damaged full or failed request")
                counts["failed" if row["requested"] else "full"] += 1
            state, slots = step.after, step.post_slots
            expected = disk._image(profile, state, slots, origins)
            require(draft == expected, "lost or moved item")
            if draft != prior:
                store.save(slot, draft)
                counts["writes"] += 1
            require(disk.LocalFilesystemPersistenceStore(Path(root)).load(slot) == expected, "reload mismatch")
            prior = expected
    require(state.now == ((n,) if len(holes) == 2 else ()) and not state.end
            and state.ids.count(events.ITEMS[n][0]) == len(holes), "reoffer result")


def _verify(records):
    retry._scope()
    expected = _expand()
    require(digest(records) == TRACE and serialize(records) == serialize(expected), "reoffer trace")
    counts = Counter()
    for (n, holes, rows), (_, _, templates) in zip(records, expected, strict=True):
        _replay(n, holes, rows, templates, counts)
        counts["cases"] += 1
        counts["contacts"] += len(rows)
    require(counts == dict(cases=62, contacts=362, failed=180, full=32, issued=90, abandoned=60,
                           writes=150), "reoffer cases")
    return dict(schema="stoneage.quest.collection-reoffer.r1", observations_sha256=TRACE,
                source=events.BLOB, counts=dict(counts), limits=dict(materials_acquired=False,
                player_write=False, native_save=False, delivery_reached=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(_verify(_measure(args.root) if args.root else _expand())))
