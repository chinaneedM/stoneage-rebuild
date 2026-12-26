"""Read-only adjacent MESSAGE checks using the prior numeric post-state.

Each destination is a fresh first call with its own original trigger. Carry
every observed inventory slot, flag, level and field 17 without filling in
destination prerequisites. No movement, work-register continuity or saves.
"""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_message_keywords as keywords
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-KEYWORD-HANDOFFS-20261226.json"
BLOB = "5d3142a43c27c5e74bb6af3c383b9918c6ad710f"
LIMITS = dict(natural_route=False, walking=False, native_presence=False, work_continuity=False,
              incoming_flags_added=False, incoming_items_added=False, service_execution=False,
              keyword_export=False, reply=False, player_write=False, completion=False)


def _key(row):
    return row["script"], row["ordinal"], row["group"]


def _edges(entries):
    by_key = {_key(e): e for e in entries}
    require(len(by_key) == len(entries) == 48 and all(e["status"] == "selected" and
            e["post"][0] == [[5, e["credit_id"]]] and e["post"][1:] == e["before"][1:]
            for e in entries), "unverified upstream state")
    sources_here = Counter(e["credit_id"] for e in entries)
    targets = Counter(e["debit_id"] for e in entries)
    require(len(sources_here) == len(targets) == 24 and len(sources_here.keys() & targets.keys()) == 22
            and set(sources_here.values()) == set(targets.values()) == {2}, "item intersection")
    edges = [(a, b) for a in entries for b in entries if a["credit_id"] == b["debit_id"]]
    require(len(edges) == 88 and len({_key(a) for a, _ in edges}) == len({_key(b) for _, b in edges}) == 44,
            "adjacent section coverage")
    return edges


def _start(post):
    slots, now, end, level, field17 = post
    require(len(slots) == 1 and slots[0][0] == 5 and type(slots[0][1]) is int
            and type(level) is type(field17) is int and not set(now) & set(end)
            and all(type(n) is int for n in now+end), "non-transferable state")
    state = Start(tuple(item for _, item in slots), tuple(now), tuple(end), level, field17)
    require(digest(keywords.old._post(state)) == digest(post), "state reconstruction")
    return state


def _observe(root, edges):
    _, targets = keywords._scope()
    paths = {e["script"] for pair in edges for e in pair}
    raw, scripts = sources(root, paths)
    probe = keywords.old._Opening(raw, symbols(raw))
    pins = {s["path"]: (s["original_size"], s["original_sha256"]) for s in frozen_catalogue()["source_scripts"]}
    words = {}
    for ref, block, _ in targets:
        path = ref["script"]
        if path in paths:
            data = checked(root, "data/npc/"+path, pins[path])
            words[path], _ = keywords._binding(data, scripts[path], block)

    def first(path, state):
        return keywords._call(probe, scripts[path], state, words[path])

    verified, observations = {}, []
    for a, b in edges:
        if _key(a) not in verified:
            raw_row = first(a["script"], _start(a["before"]))
            require(digest(raw_row) == digest([a[k] for k in keywords.COLUMNS]), "upstream opening")
            verified[_key(a)] = raw_row[keywords.COLUMNS.index("post")]
        incoming = verified[_key(a)]
        require(digest(incoming) == digest(a["post"]), "post-state drift")
        observations.append(first(b["script"], _start(incoming)))
    require(len(verified) == 44, "incomplete upstream evidence")
    return observations


def _project(a, b, values):
    obs = dict(zip(keywords.COLUMNS, values, strict=True))
    incoming = a["post"]
    _start(incoming)
    require(incoming[0] == [[5, b["debit_id"]]] and incoming[:2] == b["before"][:2]
            and incoming[3:] == b["before"][3:], "incompatible item or actor")
    matched = digest(incoming) == digest(b["before"])
    if matched:
        relation = "same_input"
        require(digest(values) == digest([b[k] for k in keywords.COLUMNS]), "repeat input changed")
    elif incoming[2] == [17] and b["before"][2] == []:
        relation = "carried_17"
        alternate = b["controls"]["with17"]
        require(incoming == alternate["before"] and digest(values) == digest(
            [alternate[k] for k in keywords.COLUMNS]), "prior completion control")
    elif incoming[2] == [] and b["before"][2] == [17]:
        relation = "without_17"
    else:
        require(incoming[2] == [2] and b["before"][2] == [], "unreviewed carried flags")
        relation = "carried_2"
    checks, groups = obs["checks"], obs["groups"]
    require(checks and len(checks) == len(groups) and all(type(i) is int for i in checks+groups),
            "handoff scan")
    selected = [checks[-1], groups[-1]]
    direct = selected == [b["ordinal"], b["group"]]
    require(direct == (relation in ("same_input", "carried_2")) and obs["header"] == [0, 4, 231]
            and obs["stop"] == "return" and obs["outer"] == 1, "handoff selection")
    if direct:
        expected = dict(cleared=[5], credit=[b["credit_id"]], inserted=[5], grant=1,
                        ops=[["remove"], ["create"], ["insert"]],
                        post=[[[5, b["credit_id"]]], *incoming[1:]])
        require(checks == b["checks"] and groups == b["groups"], "different direct scan")
    else:
        expected = dict(cleared=[], credit=[], inserted=[], grant=None, ops=[], post=incoming)
        if relation == "without_17":
            # The first scan includes the intended section, the second omits it.
            require(checks == [0, 1, 2, 3, 4, 1, 2, 3, 4] and 2 <= groups[-1] <= 12
                    and groups == [groups[-1] if n == 4 else -1 for n in checks], "fallback scan")
    require(digest({k: obs[k] for k in expected}) == digest(expected), "adjacent effect")
    return dict(upstream=list(_key(a)), upstream_section=a["section"], script=b["script"],
                ordinal=b["ordinal"], group=b["group"], section=b["section"], debit_id=b["debit_id"],
                credit_id=b["credit_id"], before=incoming, matched_input=matched, relation=relation,
                status="selected" if direct else "redirected", selected=selected, **obs)


def _package(previous, edges, observations):
    entries = [_project(a, b, row) for (a, b), row in zip(edges, observations, strict=True)]
    for label in ("carried_17", "without_17"):
        require(sorted(r["selected"][1] for r in entries if r["relation"] == label)
                == list(range(2, 13)), "fallback branch coverage")
    summary = dict(candidates=len(entries), item_intersection=len({e["debit_id"] for e in entries}),
                   upstream_sections=len({tuple(e["upstream"]) for e in entries}),
                   downstream_sections=len({_key(e) for e in entries}),
                   counts=dict(Counter(e["status"] for e in entries)),
                   relations=dict(Counter(e["relation"] for e in entries)),
                   removed=sum(len(e["cleared"]) for e in entries),
                   inserted=sum(len(e["inserted"]) for e in entries))
    return dict(schema="stoneage.quest.request-keyword-handoffs.r1", carrier_sha256=CARRIER,
                keywords_blob=keywords.BLOB, prior_entries_sha256=previous["entries_sha256"],
                summary=summary, entries=entries, entries_sha256=digest(entries), limits=LIMITS.copy())


def report(root=None):
    previous = keywords.report()
    edges = _edges(previous["entries"])
    receipt = _load(NAME, BLOB)
    observations = ([[e[k] for k in keywords.COLUMNS] for e in receipt["entries"]] if root is None
                    else _observe(Path(root).resolve(), edges))
    result = _package(previous, edges, observations)
    require(serialize(receipt) == serialize(result) and git_blob((serialize(result)+"\n").encode()) == BLOB,
            "adjacent evidence changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))

