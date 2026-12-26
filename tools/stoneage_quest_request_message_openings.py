"""Opening observations of ordinary minus-one PC messages, without replies.

Every row has a target. An earlier branch can send a different window, change
inventory, or stop at a service. Do not infer the selected section from the
target input or the header. Never break ties between duplicate script blocks.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_message_index as index
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_roster as roster
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_minus_openings import _vector
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-OPENINGS-20261226.json"
BLOB = "ac5b8b1dcdfc38ba2920ca0ac77be63c91858832"
EXTRA = ("poru/boy01", 2)
DUPLICATE = "poru/samugiru01"
SERVICE = "unsupported call _NPC_EventAddPet at 4abba0, caller 4b0d95"


def _targets():
    _, table = index.collect()
    blocks, _ = index._sources(frozen_catalogue())
    targets = {}
    for r in table:
        k = r["script"], r["ordinal"]
        if (r["group"] == "no_item_operation" and 1 <= len(r["group_sizes"]) <= 10
                and "PET" not in blocks[k]["condition_keywords"]):
            require(k not in targets and r["number"] == -1 and not r["keyword"], "ordinary message scope")
            targets[k] = r
    require(len(targets) == 568 and len({p for p, _ in targets}) == 238, "section count")
    require(targets[DUPLICATE, 2]["section"] == targets[DUPLICATE, 3]["section"], "duplicate drift")
    return targets


def _keys(targets):
    return [(p,i,j) for (p,i), r in sorted(targets.items()) for j in range(1,len(r["group_sizes"])+1)]


def _inputs(scripts, targets):
    for (p, i), r in sorted(targets.items()):
        a = i + int(p == EXTRA[0] and i >= EXTRA[1])
        if (p, i) == EXTRA:
            raw = scripts[p].split(b"EventEnd")[i].split(b"|")
            require(not any(x.startswith((b"TYPE:", b"EVENT:")) for x in raw)
                    and sum(x.find(b"TYPE:") == 1 for x in raw) == 1
                    and sum(x.find(b"EVENT:") == 1 for x in raw) == 1, "extra physical section changed")
        part = scripts[p].split(b"EventEnd")[a]
        fields = part.split(b"|")
        events = [s[6:] for s in fields if s.startswith(b"EVENT:")]
        require(b"TYPE:MESSAGE" in fields and len(events) == 1 and sha256(events[0]).hexdigest() == r["condition"],
                "physical ordinal or condition changed")
        groups = _terms(events[0].decode("ascii"))
        require(list(map(len,groups)) == r["group_sizes"], "group ordering")
        for group in groups:
            yield _vector(group)


def _vectors(keys, inputs):
    require(len(keys) == len(inputs) == 1046, "group scope")
    for k, (ids, now, end, level) in zip(keys, inputs, strict=True):
        require(len(ids) <= 4 and not set(now) & set(end) and all(type(n) is int and n > 0
                for n in ids+now+end+[level]), "unexpected input")
        yield k, Start(tuple(ids), tuple(now), tuple(end), level)


def _batch(job):
    raw, path, script, states = job
    syms = symbols(raw)
    probe = roster._ReadOnlyProbe(raw, syms)
    rows = []
    for state in states:
        probe.allowed_flags = FLAGS
        probe.roster = ()
        try:
            row, post, _ = probe.step(script, *probe.start(state), None, None, None)
        except ValueError as exc:
            if str(exc) == SERVICE:
                stop = "_NPC_EventAddPet"
            elif (str(exc) == "unknown or ambiguous section" and path == DUPLICATE
                  and probe.blocks[2] == probe.blocks[3] and probe.checked == [0, 1]):
                stop = "duplicate"
            else:
                raise
            require(not any((probe.ops, probe.added, probe.removed, probe.requested, probe.ended, probe.writes,
                             probe.prices, probe.windows)) and probe.gold == probe.fixture_gold, "effect before stop")
            rows.append([probe.checked, probe.results["_NPC_ExChangeManEventCheck"], None, stop, None])
            probe = roster._ReadOnlyProbe(raw, syms)
            continue
        require(not row["writes"] and probe.gold == probe.fixture_gold and not row["prices"], "wallet effect")
        delta = None
        if probe.ops or probe.state(post) != _post(state):
            delta = [probe.ops, row["cleared"], row["requested"], row["inserted"], probe.state(post)]
        rows.append([row["checks"], row["returns"].get("ExChangeManEventCheck", []),
                     row["header"], row["stop"], delta])
    return rows


def _measure(root, targets):
    raw, scripts = sources(root, [p for p, _ in targets])
    inputs = list(_inputs(scripts, targets))
    grouped = defaultdict(list)
    for (p, i, j), state in _vectors(_keys(targets), inputs):
        grouped[p].append(state)
    jobs = [(raw, p, scripts[p], states) for p, states in grouped.items()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [r for batch in pool.map(_batch, jobs) for r in batch]
    return inputs, rows


FLAGS = frozenset((1,2,3,4,5,6,7,8,9,10,11,12,13,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,
                   32,33,34,35,37,38,39,40,41,42,44,45,46,47,48,49,50,51,52,53,54,55,56,57,63,64,65,
                   66,67,68,69,70,71,72,105,123,160,161,165,172,173,177,178,180))


def _entry(targets, key, state, row):
    p, i, j = key
    checks, groups, header, stop, delta = row
    require(len(checks) == len(groups) and all(type(a) is int and a >= 0 for a in checks)
            and all(type(n) is int and (n == -1 or 1 <= n <= 14) for n in groups), "condition scan")
    physical, selected = None, None
    if stop == "duplicate":
        require(p == DUPLICATE and i in (2,3,4) and checks == [0,1] and groups == [-1,-1]
                and header is None and delta is None, "ambiguous block")
        status = "held"
    elif stop == "_NPC_EventAddPet":
        require(header is None and delta is None and groups and groups[-1] > 0, "unobserved service")
        physical = selected = [checks[-1], groups[-1]]
        require(selected != [i, j], "mistaken service owner")
        status = "service_stop"
    elif not groups or groups[-1] < 0:
        require(not any(n > 0 for n in groups) and header is None and delta is None
                and stop in ("return", "_rand"), "unmatched effect")
        status = "no_match"
    else:
        physical = [checks[-1], groups[-1]]
        hits = [[a, b] for a, b in zip(checks, groups) if b > 0]
        require(hits in ([physical], [physical, physical]) and stop == "return", "inconsistent selection")
        if p == EXTRA[0] and physical[0] == EXTRA[1]:
            # The prefixed field lines are not a catalogue row. In this
            # observation they still participated in the physical scan.
            status = "redirected"
        else:
            selected = [physical[0]-int(p == EXTRA[0] and physical[0] > EXTRA[1]), physical[1]]
            status = "selected" if selected == [i, j] else "redirected"
        if status == "selected":
            require(header in (None, [0,4,231], [0,32,231]) and delta is None, "unexpected target effect")
    if delta is not None:
        require(status == "redirected" and selected == [1,1] and key == ("poru/team01",4,1)
                and state == Start((18554,), (64,), (55,)) and header == [0,4,231]
                and delta == [[["create"], ["insert"]], [], [18556], [6],
                              _post(replace(state, ids=(18554,18556)))], "operation ownership")
    return dict(script=p, ordinal=i, group=j, section=targets[p, i]["section"], status=status,
                selected=selected, physical_selected=physical, header=header, stop=stop, effect=delta)


def _entries(targets, inputs, rows):
    for (k, s), row in zip(_vectors(_keys(targets), inputs), rows, strict=True):
        yield _entry(targets, k, s, row)


def _package(targets, inputs, rows):
    entries = list(_entries(targets, inputs, rows))
    patterns, indices = long._compress(rows)
    hits = [r for r in entries if r["status"] == "selected"]
    summary = dict(scripts=238, sections=len(targets), groups=len(entries),
                   selected_sections=len({(r["script"],r["ordinal"]) for r in hits}),
                   outcomes=dict(Counter(r["status"] for r in entries)),
                   selected_without_header=sum(r["header"] is None for r in hits),
                   redirected_effects=sum(r["effect"] is not None for r in entries),
                   remapped=sum(r["selected"] != r["physical_selected"] for r in entries))
    return dict(schema="stoneage.quest.request-message-openings.r1", carrier=CARRIER, index_blob=index.BLOB,
                keys_sha256=digest(_keys(targets)), inputs=inputs, patterns=patterns, indices=indices,
                entries_sha256=digest(entries), summary=summary,
                limits=dict(reply=False, inferred_owner=False, native_inventory=False,
                            all_selected=False, player_write=False, gameplay=False))


def collect(root=None):
    targets = _targets()
    if root is None:
        doc = _load(NAME, BLOB)
        result = _package(targets, doc["inputs"], long._expand(doc))
        require(serialize(doc) == serialize(result), "ordinary receipt")
    else:
        result = _package(targets, *_measure(Path(root).resolve(), targets))
    require(git_blob((serialize(result)+"\n").encode()) == BLOB, "ordinary opening digest")
    return result


def report():
    doc = collect()
    return dict(summary=doc["summary"], entries=list(_entries(_targets(), doc["inputs"], long._expand(doc))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = collect(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
