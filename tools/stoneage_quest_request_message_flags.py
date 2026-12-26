"""Numeric first-call observations for MESSAGE flags without item operations.

Use the actual selected section even when no window is sent. Retain calls
that write a bit already set, and distinguish those from real state changes.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_message_index as index
from tools import stoneage_quest_request_roster as roster
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_minus_openings import _vector
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json"
BLOB = "ea586b9f69cf4b0ec20c0ab53708ad4121f07b48"
SEVEN = ("jaruga/event/event07_10", 0)
EARLIER = ("jaruga/event/event20_4", 3)
EXTRA_ITEMS = {("poru/mary14", 8): 2477, ("poru/mary15", 5): 2432}


def _targets():
    _, table = index.collect()
    refs = {(r["script"], r["ordinal"]): r for r in table if r["group"] in ("number_only", "missing_number")}
    require(len(refs) == 35 and all(len(r["group_sizes"]) == 1 and not r["keyword"] for r in refs.values())
            and {k for k, r in refs.items() if not r["tests_own_active"]} == {index.MISSING, SEVEN},
            "message flag scope")
    return refs


def _inputs(scripts, refs):
    for (p, i), r in refs.items():
        fields = scripts[p].split(b"EventEnd")[i].split(b"|")
        expr, = [s[6:] for s in fields if s.startswith(b"EVENT:")]
        require(b"TYPE:MESSAGE" in fields and sha256(expr).hexdigest() == r["condition"], "section identity")
        terms, = _terms(expr.decode("ascii"))
        party = []
        for f, op, n, code, amount in terms:
            if f == "PET":
                require(op == "<" and n > 1 and code and amount is None, "roster input")
                party.append([code, n-1])
        yield [*_vector([t for t in terms if t[0] != "PET"]), party]


def _cases(refs, inputs):
    for (key, r), (ids, now, end, level, party) in zip(refs.items(), inputs, strict=True):
        require(level == 1 and all(type(v) is int and v > 0 for v in ids+now+end)
                and not set(now) & set(end) and len(party) <= 1 and len(ids) <= 4, "starting state")
        state = Start(tuple(ids), tuple(now), tuple(end), level)
        yield key, "base", state, party
        number = r["number"]
        if number is None:
            continue
        unflagged = replace(state, now=tuple(x for x in now if x != number))
        if key == SEVEN:
            require(not now and not end and len(ids) == 1, "event 7 input")
            yield key, "active", replace(state, now=(number,)), party
            yield key, "absent", replace(state, ids=()), party
        else:
            require(number in now, "missing active flag")
            yield key, "inactive", unflagged, party
        yield key, "ended", replace(unflagged, end=tuple(sorted(end+[number]))), party
        if key in EXTRA_ITEMS:
            yield key, "item", replace(state, ids=(EXTRA_ITEMS[key],)), party
        if key == EARLIER:
            yield key, "ended22", replace(state, end=(*state.end, 22)), party


def _measure(root, refs):
    raw, scripts = sources(root, (p for p, _ in refs))
    inputs = list(_inputs(scripts, refs))
    probe = roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((6,7,17,20,21,22,23,24,25,26,27,
                                     55,56,57,63,64,65,66,67,68))
    rows = []
    for (p, i), tag, state, party in _cases(refs, inputs):
        probe.roster = tuple({53: code, 67: 0, 8: level} for code, level in party)
        row, post, _ = probe.step(scripts[p], *probe.start(state), None, None, None)
        require(not any((row["cleared"], row["writes"], row["prices"], row["retired"]))
                and probe.gold == probe.fixture_gold, "unexpected debit or retirement")
        rows.append(dict(selected=_selected(row), header=row["header"], stop=row["stop"], ops=probe.ops,
                         requested=row["requested"], inserted=row["inserted"], post=probe.state(post),
                         checks=row["checks"], groups=row["returns"].get("ExChangeManEventCheck", []),
                         reads=probe.flag_reads, roster_reads=len(probe.reads_pet)))
    return inputs, rows


def _classify(key, tag, state, number, row):
    checks, groups = row["checks"], row["groups"]
    target = [key[1], 1]
    require(row["stop"] in ("return", "_rand") and len(checks) == len(groups), "check returns")
    selected = _selected(dict(checks=checks, returns={"ExChangeManEventCheck": groups}))
    require(row["selected"] == selected and (row["stop"] == "return" or row["header"] is None),
            "opening identity")
    if key == index.MISSING:
        require(number is None and key[1] not in checks and row["stop"] == "_rand", "missing number inferred")
    if selected == target:
        require(row["stop"] == "return" and row["header"] in (None, [0,4,231]) and
                row["ops"] == [["take", number]] and not row["inserted"] and not row["requested"],
                "unexpected target writes")
        if number in state.now:
            require(row["post"] == _post(state), "reassertion changed state")
            return "reasserted"
        require(key == SEVEN and tag == "base" and state.ids == (2414,) and row["header"] is None
                and row["post"] == _post(replace(state, now=(7,))), "unexpected silent change")
        return "activated"
    if row["requested"]:
        require(tag == "ended" and row["stop"] == "return" and row["ops"] == [["create"], ["insert"]]
                and row["inserted"] == [5+len(state.ids)] and len(row["requested"]) == 1
                and row["post"] == _post(replace(state, ids=state.ids+tuple(row["requested"]))),
                "unreviewed redirected grant")
        return "redirect_credit"
    require(not row["ops"] and not row["inserted"] and row["post"] == _post(state), "unreviewed effect")
    return "random_stop" if row["stop"] == "_rand" else "redirect"


def _entries(refs, inputs, rows):
    for ((p, i), tag, state, _), row in zip(_cases(refs, inputs), rows, strict=True):
        ref = refs[p, i]
        effect = _classify((p, i), tag, state, ref["number"], row)
        yield dict(script=p, ordinal=i, group=1, section=ref["section"], case=tag, effect=effect,
                   selected=row["selected"], header=row["header"], stop=row["stop"])


def _package(refs, inputs, rows):
    entries = list(_entries(refs, inputs, rows))
    hits = [r for r in entries if r["effect"] in ("activated", "reasserted")]
    sections = {(r["script"], r["ordinal"]) for r in hits}
    base = [r for r in hits if r["case"] == "base"]
    summary = dict(sections=len(refs), cases=len(rows), primary=len(base), selected=len(sections),
                   silent_sections=len({(r["script"], r["ordinal"]) for r in hits if r["header"] is None}),
                   effects=dict(Counter(r["effect"] for r in entries)))
    require(len(inputs) == 35 and len(rows) == 107 and sections == set(refs)-{index.MISSING}
            and summary["effects"] == dict(activated=1, reasserted=34, redirect_credit=6, random_stop=41,
                                            redirect=25), "flag coverage")
    return dict(schema="stoneage.quest.request-message-flags.r1", carrier=CARRIER, index_blob=index.BLOB,
                keys_sha256=digest(list(refs)), inputs=inputs, observations=rows, summary=summary,
                entries_sha256=digest(entries), limits=dict(actual_route=False, native_inventory=False,
                missing_number_repaired=False, reply=False, player_write=False, enabled=False))


def collect(root=None):
    refs = _targets()
    if root is None:
        doc = _load(NAME, BLOB)
        result = _package(refs, doc["inputs"], doc["observations"])
        require(serialize(result) == serialize(doc), "message flag receipt")
    else:
        result = _package(refs, *_measure(Path(root).resolve(), refs))
    require(git_blob((serialize(result)+"\n").encode()) == BLOB, "message flag digest")
    return result


def report():
    doc = collect()
    return dict(summary=doc["summary"], entries=list(_entries(_targets(), doc["inputs"], doc["observations"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    doc = collect(args.root)
    print(serialize(doc if args.root or args.details else doc["summary"]))
