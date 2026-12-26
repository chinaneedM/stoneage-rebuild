"""Test alternative decisions from the four recorded chain histories.

A debit-only return and a stop after removal cannot supply the next input.
Compare independent decisions at the same complete incoming state, including
all carried flags and level. Never combine their outcomes or reply to a service.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_keyword_competing as competing
from tools import stoneage_quest_request_keyword_paths as paths
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest, sources
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-KEYWORD-FORKS-20261226.json"
BLOB = "c5e29de4adc7684a58e279edbe5951931ca96c36"


def _inputs():
    histories = paths.report()["entries"]
    raw_cases = competing._cases()
    material = defaultdict(list)
    for key, state, _, _ in raw_cases:
        require(len(state.ids) == 1 and not state.now and not state.end, "wrong unmarked case")
        material[state.ids[0]].append((key,state))
    require(len(material) == 24 and all(len(rows) == 3 for rows in material.values()), "candidate sites")
    for h in histories:
        for n, step in enumerate(h["steps"], 1):
            state = paths.adjacent._start(step["before"])
            item, = state.ids
            require(item in material and not state.now and state.end in ((),(2,),(17,)), "unknown history")
            for key, original in material[item]:
                require(_post(state)[:2]+_post(state)[3:] == _post(original)[:2]+_post(original)[3:],
                        "different initial item or actor")
                yield h["start"], n, key, state


def _batch(args):
    raw, script, states = args
    probe = competing._probe(raw)
    probe.allowed_flags = probe.allowed_flags | {2,17}
    return [competing._trial(probe, script, state) for state in states]


def _measure(root, cases):
    raw, scripts = sources(root, [k[0] for _,_,k,s in cases])
    groups = defaultdict(list)
    for _,_,key,state in cases:
        if state.end:
            groups[key[0]].append((key,state))
    jobs = [(raw,scripts[p],[s for _,s in pairs]) for p,pairs in groups.items()]
    observed = {}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for pairs, rows in zip(groups.values(),pool.map(_batch,jobs),strict=True):
            for (k,_),r in zip(pairs,rows,strict=True):
                require(k not in observed, "duplicate trial")
                observed[k] = r
    require(len(observed) == 72, "carried-flag count")
    return [observed[key] for _,_,key,state in cases if state.end]


def _expected(baseline, state):
    # Public compression only. The original observation digest is separately
    # checked for each carried state, including all four decision phases.
    return {name: dict(phase, post=[phase["post"][0], *_post(state)[1:]]) for name,phase in baseline.items()}


def _package(cases, base, digests):
    prior = {tuple(k[:3]): (k[3],trial) for k,trial in zip(base["keys"],base["trials"],strict=True)}
    require(len(prior) == len(digests) == 72 and len(cases) == 144, "trial scope")
    pinned = {key: (state, scan, block) for key, state, scan, block in competing._cases()}
    require(set(prior) == set(pinned), "opening keys")
    seen, records, verified = set(), [], []
    carried = iter(digests)
    for start, n, key, state in cases:
        section, baseline = prior[key]
        who = (key, bool(state.end))
        require(who not in seen and state.end in ((),(2,),(17,)), "duplicate or unsupported case")
        seen.add(who)
        trial = _expected(baseline, state)
        if state.end:
            require(digest(trial) == next(carried), "carried-state observation differs")
        else:
            require(serialize(trial) == serialize(baseline), "unmarked case differs from prior observation")
        original, scan, block = pinned[key]
        require(_post(state) == [*_post(original)[:2], list(state.end), *_post(original)[3:]],
                "changed item or actor")
        entry = competing._entry((key, state, scan, block), trial)
        require(entry["section"] == section, "unbound section")
        verified.append(entry)
        status = {"service_stop": "random_stop", "debit_only": "debit_only"}[entry["status"]]
        final = trial["final"]
        records.append(dict(start=start,step=n,script=key[0],ordinal=key[1],group=key[2],
                            section=section,before=_post(state),status=status,stop=final["stop"],
                            observed_slots=final["post"][0], cleared=final["cleared"],
                            completed_callback=final["stop"]=="return", observation_sha256=digest(trial)))
    require(len(seen) == 144 and next(carried,None) is None, "missing marked result")
    per_step = Counter((tuple(r["start"]),r["step"]) for r in records)
    require(sorted(Counter(tuple(r["start"]) for r in records).values()) == [36]*4 and
            {r["step"] for r in records} == set(range(1,13)), "history scope")
    require(len(per_step) == 48 and set(per_step.values()) == {3}, "decision sites")
    counts = Counter(r["status"] for r in records)
    require(counts == dict(debit_only=60,random_stop=84), "decision outcomes")
    summary = dict(starts=4,steps=len(per_step),choices=len(records),sites_per_step=3,
                   replayed_baseline=len(prior),carried_trials=len(digests),declined_unchanged=len(records),
                   cleared_before_return_or_stop=sum(len(r["cleared"]) for r in records),outcomes=dict(counts))
    return dict(schema="stoneage.quest.request-keyword-forks.r1",carrier=CARRIER,
                paths_blob=paths.BLOB, competing_blob=competing.BLOB, summary=summary,
                marked_sha256=digests,entries_sha256=digest(records),
                limits=dict(random_item=False,completed_all=False,native_travel=False,
                            persistent_effect=False,player_write=False,release=False)), records, verified


def _verified(root=None):
    cases = list(_inputs())
    base, _ = competing.collect()
    doc = _load(NAME, BLOB)
    digests = doc["marked_sha256"] if root is None else [
        digest(r) for r in _measure(Path(root).resolve(),cases)]
    rebuilt, records, verified = _package(cases,base,digests)
    require(serialize(rebuilt) == serialize(doc) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "supplement identity")
    return doc, records, verified


def collect(root=None):
    doc, records, _ = _verified(root)
    return doc, records


def report(root=None):
    doc, records = collect(root)
    return dict(summary=doc["summary"], entries=records, limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc,_ = collect(args.root)
    print(serialize(doc if args.root or args.details else doc["summary"]))
