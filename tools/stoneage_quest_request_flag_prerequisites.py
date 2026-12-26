"""Independent flag controls for two pinned 71 contacts.

Each contact starts from a fresh fixture, including consecutively occupied
slots. Only the existing isolated callback harness is used with --root.
The first random boundary is a stop, never an observed fallback result.
"""
import argparse
from itertools import product
from pathlib import Path

from tools import stoneage_quest_request_flag_71 as flags
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

SCRIPTS = (flags.A, flags.B)
BAGS = ((), (19633, 19634, 19635, 19636), (19645,), (19645, 19637, 19638, 19639, 19640), (1292,))
COMPLETED = (4, 69, 70)
MODES = ("absent", "active", "completed")
SHA256 = "52ac4172ad80bf57dd10ae5427bb75cd7b351fde9f2387f96ead4f28c3f1d089"
# Sparse observed contacts: zero-based case index, selected local ordinal.
# Every omitted case stopped at the same unselected boundary.
SELECTED = ((22, 5), (46, 2), (70, 3), (94, 2), (118, 2),
            (142, 1), (166, 1), (190, 1), (214, 5), (238, 0))


def _cases():
    for items, script, mask, mode in product(BAGS, SCRIPTS, range(8), MODES):
        done = tuple(flag for bit, flag in enumerate(COMPLETED) if mask & (1 << bit))
        yield script, Start(items, (71,) if mode == "active" else (),
                            done + ((71,) if mode == "completed" else ()))


def _measure(root):
    raw, scripts = sources(Path(root).resolve(), SCRIPTS)
    probe = flags.service.pets._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 69, 70, 71, 72, 122, 123))
    probe.roster = ()
    rows = []
    for script, seed in _cases():
        trace, _, _ = talk(probe, scripts[script], *probe.start(seed))
        rows.append([script, _post(seed), compact(trace)])
    return rows


def _expand():
    """Restore compact phase records without running the callbacks."""
    reference = _load(flags.NAME, flags.BLOB)["routes"]["normal"]["rows"]
    selected = dict(SELECTED)
    rows = []
    for i, (script, seed) in enumerate(_cases()):
        before = _post(seed)
        ordinal = selected.get(i)
        row = flags._idle(ordinal, before)
        if ordinal is None:
            row.update(selected=[[-1, -1]], headers=[], replies=[], stop="_rand")
        elif i in (22, 214):
            hit = [ordinal, 1]
            row.update(selected=[hit]+[None]*6+[hit, hit], headers=[[32, 235]]*6+[[12, 235], [1, 430]],
                       replies=[32]*6+[4, 1])
        elif i == 70:
            # The earlier fixture also held the second four items.
            row = dict(reference[0], decline=False, post=_post(Start(BAGS[2], (71,), COMPLETED)))
        elif i == 166:
            # Here slots 6..9 are occupied instead of slots 9..12.
            row = dict(reference[2], decline=False, cleared=[6, 7, 8, 9, 5])
        rows.append([script, before, row])
    return rows


def _summarize(rows):
    require(len(rows) == 240 and digest(rows) == SHA256, "changed prerequisite observations")
    blocks = frozen_catalogue()["source_event_blocks"]
    selected, changes = [], []
    for i, ((script, before, row), (path, seed)) in enumerate(zip(rows, _cases(), strict=True)):
        require(script == path and before == _post(seed), "fixture order")
        changed = row["post"] != before
        require(changed == bool(row["changes"]), "mutation mismatch")
        if row["stop"] == "_rand":
            require(row["selected"] == [[-1, -1]] and not changed, "unexpected fallback")
            continue
        ordinal, group = row["selected"][0]
        block = (806 if path == flags.A else 812) + ordinal
        require(row["stop"] == "return" and group == 1 and seed.now == (71,) and seed.end == COMPLETED
                and (blocks[block]["script_path"], blocks[block]["script_block_ordinal"]) == (path, ordinal),
                "selection scope")
        selected.append([i, ordinal, block, changed])
        if changed:
            changes.append(dict(index=i, cleared=row["cleared"], requested=row["requested"],
                                inserted=row["inserted"], post=row["post"]))
    require(tuple((i, ordinal) for i, ordinal, *_ in selected) == SELECTED and
            [r["index"] for r in changes] == [70, 166], "sparse selection mismatch")
    return dict(schema="stoneage.quest.request-flag-prerequisites.r1", flag_blob=flags.BLOB,
                full_sha256=SHA256, cases=len(rows), scripts=list(SCRIPTS), bags=[list(b) for b in BAGS],
                completed_bits=list(COMPLETED), modes=list(MODES), case_order=["bag", "script", "mask", "mode"],
                selected_columns=["index", "ordinal", "block", "changed"], selected=selected,
                stopped=len(rows)-len(selected), unchanged=len(rows)-len(changes), mutations=changes,
                limits=dict(activation_verified=False, random_return=False, travel_verified=False,
                            battle_executed=False, continuous_delivery=False, player_write=False))


def report(root=None):
    result = _summarize(_expand())
    if root is not None:
        require(_summarize(_measure(root)) == result, "private prerequisite scan")
    return result


def source_scope():
    return report()


def private_check(root):
    return report(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
