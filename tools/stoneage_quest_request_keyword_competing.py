"""Isolated replies to the 72 competing ACCEPT openings.

Do not enter the random item helper. The inventory at the interruption
describes a partial observation, never a completed transaction.
"""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_keyword_endpoints as endpoints
from tools import stoneage_quest_request_minus_openings as offers
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-KEYWORD-COMPETING-20261226.json"
BLOB = "8b20732b7b8652a81c43c4105054ea84373b0508"
OFFER, FINAL = [0, 12, 235], [0, 1, 430]
RANDOM = "_NPC_RandItemGet"


def _cases():
    doc = endpoints.report()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in frozen_catalogue()["source_event_blocks"]
              if b["script_path"] in doc["sites"] and b["raw_type"] == "ACCEPT"}
    prior = offers.collect()
    vectors = offers._cases(offers._keys(offers._targets()), prior["inputs"])
    cases = []
    for (key, tag, state, word), scan in zip(vectors, prior["scans"], strict=True):
        if key[:2] not in blocks:
            continue
        block = blocks[key[:2]]
        require(tag == "standard" and not word and scan[0][-1] == key[1] and scan[1] == key[2]
                and scan[2:] == [OFFER, []] and len(state.ids) == 1 and not state.now and not state.end
                and state.level == 1 and state.ids[0] in block["item_numeric_refs"]["DelItem"],
                "competing vector changed")
        cases.append((key, state, scan, block))
    require(len(blocks) == 18 and len(cases) == len({k for k, *_ in cases}) == 72, "competing coverage")
    return cases


def _probe(raw):
    probe = offers.OpeningProbe(raw, symbols(raw))
    inputs = offers.collect()["inputs"]
    flags = {n for _, now, end, _ in inputs for n in now+end}
    probe.allowed_flags = frozenset(flags | {9, 12, 18, 37, 38, 105, 123, 160, 173, 177, 180})
    probe.display = None
    return probe


def _phase(probe, script, bag, work, header=None, reply=None):
    try:
        row, post, carry = probe.step(script, bag, work, header, reply, None)
    except ValueError as exc:
        if not str(exc).startswith("unsupported call " + RANDOM + " at "):
            raise
        require(header == FINAL and reply == 1 and not probe.windows
                and list(probe.pending.values()) == ["_NPC_AcceptDel"]
                and RANDOM not in probe.native_functions, "random call boundary")
        post = {slot: probe.items[h] for slot, h in probe.slots.items()}
        carry = None
        row = dict(stop=RANDOM, header=None, cleared=probe.removed, requested=probe.requested,
                   inserted=probe.added, checks=probe.checked,
                   returns={k[5:]: v for k, v in probe.results.items() if v})
    require(not probe.writes and not probe.prices and probe.gold == probe.fixture_gold, "wallet effect")
    returns = row["returns"]
    groups = returns.get("ExChangeManEventCheck", [])
    checks = row["checks"]
    require(len(checks) == len(groups), "incomplete selection")
    selected = ([checks[-1], groups[-1]] if groups[-1] > 0 else [-1, -1]) if groups else None
    def status(name):
        values = returns.get(name, [])
        require(values in ([], [0], [1]), "unexpected helper return")
        return values[0] if values else None
    result = dict(reply=reply, stop=row["stop"], header=row["header"], checks=checks, groups=groups,
                  selected=selected, ops=probe.ops, cleared=row["cleared"], credit=row["requested"],
                  inserted=row["inserted"], post=probe.state(post), grant=status("EventAddItem"),
                  outer=status("AcceptDel"), debit=status("EventDelItem"))
    return result, post, carry


def _trial(probe, script, state):
    opening, bag, work = _phase(probe, script, *probe.start(state))
    trial = dict(open=opening, decline=None, decision=None, final=None)
    if opening["header"] != OFFER:
        return trial
    trial["decline"], _, _ = _phase(probe, script, bag, work, OFFER, 8)
    require(trial["decline"]["post"] == opening["post"] and not trial["decline"]["ops"],
            "decline modified positive branch")
    decision, bag, work = _phase(probe, script, bag, work, OFFER, 4)
    trial["decision"] = decision
    if decision["header"] == FINAL:
        trial["final"], _, _ = _phase(probe, script, bag, work, FINAL, 1)
    return trial


def _observe(root, cases):
    raw, scripts = sources(root, {key[0] for key, *_ in cases})
    probe = _probe(raw)
    return [_trial(probe, scripts[key[0]], state) for key, state, *_ in cases]


LIMITS = dict(random_helper_executed=False, random_result=False, reward_verified=False,
              rollback_verified=False, external_service=False, native_inventory=False,
              natural_route=False, player_write=False, completion=False)


def _entry(case, trial):
    (path, n, j), state, scan, block = case
    items = block["item_numeric_refs"]["DelItem"]
    width = len(items)
    random = "GetRandItem" in block["source_operations"]
    require(width in (1, 4, 7) and random == (width == 7)
            and state.ids == (items[j-1],), "branch material mismatch")
    before = _post(state)
    checks, group, header, _ = scan
    first = [-1]*(len(checks)-1) + [group]

    def phase(reply, window, count):
        return dict(reply=reply, header=window, stop="return", selected=[n, j] if count else None,
                    checks=checks*count, groups=first*count, post=before, ops=[], cleared=[], credit=[],
                    inserted=[], debit=None, grant=None, outer=None)

    require(trial.keys() == {"open", "decline", "decision", "final"}
            and digest(trial["open"]) == digest(phase(None, header, 2))
            and digest(trial["decline"]) == digest(phase(8, None, 0))
            and digest(trial["decision"]) == digest(phase(4, FINAL, 1)), "offer, decline or confirmation changed")
    expected = phase(1, None, 2)
    expected.update(ops=[["remove"]], cleared=[5], post=[[], *before[1:]], debit=1,
                    stop=RANDOM if random else "return", outer=None if random else 1)
    final = trial["final"]
    require(digest(expected) == digest(final), "unverified debit or random result")
    decline = {k: trial["decline"][k] for k in ("reply", "stop", "header", "ops", "post")}
    result = {k: final[k] for k in ("stop", "checks", "groups", "post", "ops", "cleared", "credit",
                                    "inserted", "debit", "grant", "outer")}
    return dict(script=path, ordinal=n, group=j, section=block[endpoints.SECTION], width=width,
                before=before, selected=trial["open"]["selected"], header=trial["open"]["header"],
                decline=decline, confirmation=trial["decision"]["header"], replies=[4, 1],
                status="service_stop" if random else "debit_only", **result)


def _package(cases, trials):
    entries = [_entry(case, trial) for case, trial in zip(cases, trials, strict=True)]
    keys = [[r[k] for k in ("script", "ordinal", "group", "section")] for r in entries]
    counts = Counter(r["status"] for r in entries)
    require(counts == {"service_stop": 42, "debit_only": 30}
            and Counter(r["width"] for r in entries) == {7: 42, 4: 24, 1: 6}, "result scope")
    summary = dict(sections=len({(p, n) for p, n, *_ in keys}), groups=len(entries),
                   scripts=len({k[0] for k in keys}), counts=dict(counts),
                   declined=len(entries), confirmations=len(entries),
                   removed=sum(len(r["cleared"]) for r in entries),
                   inserted=sum(len(r["inserted"]) for r in entries))
    receipt = dict(schema="stoneage.quest.request-keyword-competing.r1", carrier_sha256=CARRIER,
                   opening_blob=offers.BLOB, keys=keys, summary=summary, trials=trials,
                   entries_sha256=digest(entries), limits=LIMITS.copy())
    return receipt, entries


def collect(root=None):
    cases = _cases()
    receipt = _load(NAME, BLOB)
    trials = receipt["trials"] if root is None else _observe(Path(root).resolve(), cases)
    result, entries = _package(cases, trials)
    require(serialize(receipt) == serialize(result) and git_blob((serialize(result)+"\n").encode()) == BLOB,
            "competing receipt")
    return result, entries


def report(root=None):
    receipt, entries = collect(root)
    return dict(entries=entries, **{k: v for k, v in receipt.items() if k not in ("keys", "trials")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result, _ = collect(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))

