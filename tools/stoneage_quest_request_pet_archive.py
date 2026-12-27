"""Locate literal pet-service stops across the repository's numeric receipts.

This is a position index, not a count of successful awards. Keep unknown
occurrences for review, including keys that have never been classified.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_message_openings as messages
from tools import stoneage_quest_request_pet_stops as stops
from tools import stoneage_quest_request_pet_terminals as terminals
from tools.stoneage_quest_exchange_audit import ROOT, REC, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

service = terminals.service
PINS = {m.NAME: m.BLOB for m in (service, messages, stops.messages, stops.carried)}


def _walk(node, path=()):
    if type(node) is dict:
        for k, v in node.items():
            if k == service.PET:
                yield "key", (*path, k)
            yield from _walk(v, (*path, k))
    elif type(node) is list:
        for i, v in enumerate(node):
            yield from _walk(v, (*path, i))
    elif node == service.PET:
        yield "value", path


def _unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate receipt key")
    return result


def _index(paths):
    pins, hits = {}, []
    for path in sorted(paths):
        data = path.read_bytes()
        require(path.name not in pins, "duplicate receipt filename")
        pins[path.name] = git_blob(data)
        for kind, at in _walk(json.loads(data, object_pairs_hook=_unique)):
            hits.append((path.name, kind, at))
    return pins, hits


def _known():
    """Each key includes the file, scalar/key role and complete address."""
    evidence = stops.report()
    subjects = {e["trial"]: e for e in terminals.report()["entries"]}
    calls = {r["index"]: r for r in evidence["calls"]}
    raw, _ = service.collect()
    records = {}
    for index, row in calls.items():
        scans = raw["trials"][index][0]
        require(scans[-1][4] == service.PET and row["scan"] == digest(scans), "changed trial stop")
        ref = dict(kind="decision", trial=index, number=row["number"],
                   script=row["script"], selected=[row["ordinal"], row["group"]])
        if index in subjects:
            e = subjects[index]
            require(_same([e["number"], e["script"], e["ordinal"], e["group"], e["before"]],
                          [row["number"], row["script"], *ref["selected"], row["before"]]),
                    "changed terminal owner")
            ref["opening"] = e["opening"]
        records[service.NAME, "value", ("trials", index, 0, len(scans)-1, 4)] = ref
    for name in ("section_stops", "stops"):
        count = raw["summary"][name][service.PET]
        require(_same(count, len(calls)), "unexpected service total")
        records[service.NAME, "key", ("summary", name, service.PET)] = dict(kind="counter", count=count)
    for row in evidence["comparisons"]:
        owner = calls[row["index"]]
        records[stops.carried.NAME, "value", ("trials", row["case"], "boundary", "stop")] = dict(
            kind="carried", number=owner["number"], script=owner["script"],
            comparable_trial=row["index"], different=row["different"])
    for row in evidence["messages"]:
        records[stops.messages.NAME, "value", ("openings", row["index"], "stop")] = dict(
            kind="message", script=row["script"], selected=[row["ordinal"], row["group"]], before=row["before"])

    # A compressed pattern can be referenced by many entries. Look up the
    # actual selection, never assign a stop to the originally requested group.
    archive = messages.collect()
    targets = messages._targets()
    vectors = list(messages._vectors(messages._keys(targets), archive["inputs"]))
    for i, pattern in enumerate(archive["patterns"]):
        if pattern[3] != service.PET:
            continue
        users = []
        for j, index in enumerate(archive["indices"]):
            if not _same(index, i):
                continue
            key, state = vectors[j]
            result = messages._entry(targets, key, state, pattern)
            selected = result["selected"]
            before = _post(state)
            sites = [r["index"] for r in evidence["messages"] if r["script"] == result["script"]
                     and _same([r["ordinal"], r["group"]], selected)]
            actors = [r["index"] for r in evidence["messages"] if _same(r["before"], before)]
            require(result["stop"] == service.PET and result["effect"] is None and sites,
                    "unbound pattern or service result")
            users.append(dict(index=j, script=result["script"], target=list(key[1:]), selected=selected,
                              before=before, same_site=sites, same_actor=actors))
        require(users, "unreferenced pet-service pattern")
        records[messages.NAME, "value", ("patterns", i, 3)] = dict(kind="pattern", references=users)
    return records


def _classify(pins, hits, known):
    require(all(pins.get(name) == sha for name, sha in PINS.items()), "missing or changed source receipt")
    require(set(known) <= set(hits) and len(hits) == len(set(hits)), "missing or duplicate occurrence")
    entries = [dict(source=f, position=list(at), role=role, **known.get((f, role, at), dict(kind="unreviewed")))
               for f, role, at in hits]
    targets = [r["opening"] for r in entries if "opening" in r]
    require(_same(targets, list(terminals.TARGETS)), "unverified pet endpoints")
    return dict(schema="stoneage.quest.request-pet-archive.r1", pins=PINS,
                manifest_sha256=digest(pins), occurrences_sha256=digest(entries),
                summary=dict(files=len(pins), values=sum(e["role"] == "value" for e in entries),
                             keys=sum(e["role"] == "key" for e in entries),
                             categories=dict(Counter(r["kind"] for r in entries)), terminals=targets),
                entries=entries, limits=dict(player_write=False, counted_as_awards=False,
                                             missing_returns_inferred=False))


@cache
def _known_entries():
    # Do not cache the directory listing. A later receipt needs its own review.
    return _known()


def report():
    pins, hits = _index((ROOT / REC).glob("STONEAGE-QUEST-REQUEST-*.json"))
    return json.loads(serialize(_classify(pins, hits, _known_entries())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    doc = report()
    print(serialize(doc if args.details else doc["summary"]))
