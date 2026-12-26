"""Check all eleven noncanonical debit lines without normalizing the source.

The trailing empty field is retained. For the six symbolic lines we have a
service boundary only. No result here enables saving a completion.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_debit_operands as operands
from tools import stoneage_quest_request_roster_debits as roster
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import RequestProbe, Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_ruri import SERVICE

NAME = "STONEAGE-QUEST-REQUEST-DEBIT-EXCEPTIONS-20261226.json"
BLOB = "075cb5dd48df59639845a5b53c2ae9e69609f4c1"
KING = "king/event69_11"
SINK = tuple("giiru/event/sink/sink044"+tag for tag in ("", "a", "b", "c"))
NUMERIC = {**{p: tuple(range(2710, 2719)) for p in SINK},
           KING: (*range(19633, 19641), 19645)}


def _targets():
    table = {k:v for k, v in operands.by_section().items() if v["form"] == "unresolved"}
    expected = {(p, 3) for p in SINK} | {(KING, 1)} | {(p, i) for p in roster.PATHS for i in (0, 1)}
    require(set(table) == expected and all(r["role"] == "ACCEPT" and r["number"] == -1
            and r["terms"] is None for r in table.values()), "changed exception list")
    return table


def _line(row, raw):
    require(operands._parse(raw) is None, "strict parser unexpectedly accepted exception")
    path = row["script"]
    if path in NUMERIC:
        require(raw.endswith(b",") and operands._parse(raw[:-1]) == [[n, None] for n in NUMERIC[path]],
                "different numeric prefix or missing final field")
        form = "empty_last_field"
    else:
        require(path in roster.PATHS and raw == b"EVDEL", "unknown nonnumeric token")
        form = "symbolic"
    return [path, row["ordinal"], row["line"], row["section"], form, sha256(raw).hexdigest()]


def _read(root, table):
    files = {r["path"]:(r["original_size"], r["original_sha256"])
             for r in operands.frozen_catalogue()["source_scripts"]}
    lines = {path:operands.checked(root, "data/npc/"+path, files[path]).splitlines()
             for path in {k[0] for k in table}}
    rows = []
    for row in table.values():
        raw = lines[row["script"]][row["line"]-1].strip()
        require(raw.startswith(b"DelItem:"), "debit line moved")
        rows.append(_line(row, raw[8:]))
    return rows


def _cases(path):
    if path == KING:
        ids = (19637, 19638, 19639, 19640, 19645)
        state = Start(ids, (71,), (4, 69, 70))
        yield "nine", Start(ids+(19633, 19634, 19635, 19636), state.now, state.end), None
        yield "duplicate", Start(ids+(19637,), state.now, state.end), None
        for flags in ((122,), (123,), (122, 123)):
            for failure in (None, "factory", "insert"):
                label = "-".join(map(str, (*flags, failure or "normal")))
                yield label, Start(ids, state.now+flags, state.end), failure
    else:
        state = Start((2710,))
        yield "reverse", Start((2718, 2717, 2716, 2715, 2714, 2711, 2710)), None
        yield "duplicate", Start((2710, 2710)), None
    yield "normal", state, None
    for tag in ("factory", "insert"):
        yield tag, state, tag


def _observe(probe, script, state, fault):
    opening, bag, work = probe.stage(script, *probe.start(state))
    require(opening["header"] == [0, 12, 235], "unexpected offer")
    confirm, bag, work = probe.stage(script, bag, work, opening["header"], 4)
    require(confirm["header"] == [0, 1, 430], "unexpected decision")
    selected = [_selected(opening), _selected(confirm)]
    try:
        result, bag, work = probe.stage(script, bag, work, confirm["header"], 1, fault)
    except ValueError as error:
        if not str(error).startswith("unsupported call " + SERVICE + " at "):
            raise
        outcome = dict(stop=SERVICE)
    else:
        require(result["header"] is None and result["stop"] == "return", "unclosed window")
        selected.append(_selected(result))
        outcome = dict(stop="return", post=result["state"])
    require(not probe.prices and not probe.writes and probe.gold == 99, "unverified wallet effect")
    row = dict(outcome, selected=selected, ops=probe.ops, requested=probe.requested,
               inserted=probe.added, cleared=probe.removed)
    if "post" in row:
        trace, _, _ = talk(probe, script, bag, work)
        row["again"] = compact(trace)
    return row


def _measure(root):
    root = Path(root).resolve()
    lines = _read(root, _targets())
    raw, scripts = sources(root, NUMERIC)
    probe = RequestProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 69, 70, 71, 122, 123))
    trials = [[path, tag, _observe(probe, scripts[path], state, fault)]
              for path in sorted(NUMERIC) for tag, state, fault in _cases(path)]
    return lines, trials


def _check(path, state, fault, row):
    # Compare all occurrences in source order, including duplicate units.
    # The calls before a transfer do not establish a final actor state.
    returned = path == KING
    slots = list(enumerate(state.ids, 5))
    cleared = [pos for value in NUMERIC[path] for pos, item in slots if value == item]
    ops = [["remove"]]*len(cleared) + [["create"]]
    if fault != "factory":
        ops.append(["insert"])
    item = 1292 if returned else 2708
    expected = dict(ops=ops, requested=[item], inserted=[] if fault else [5], cleared=cleared)
    if returned:
        ops.extend([["finish", 122], ["finish", 123]])
        post = [[] if fault else [[5, item]], list(state.now), [4, 69, 70, 122, 123], 1, 20]
        again = dict(stop="return", selected=[[0, 1], None], headers=[[4, 231]], replies=[4],
                     decline=False, changes=[], cleared=[], requested=[], inserted=[], post=post)
        expected.update(stop="return", selected=[[1, 1]]*3, post=post, again=again)
    else:
        expected.update(stop=SERVICE, selected=[[3, 1]]*2)
    require(serialize(row) == serialize(expected), "different debit, call order or service return")
    if not returned:
        return "transfer_stop"
    if set(row["post"][1]) & set(row["post"][2]):
        return "conflict_and_short" if fault else "conflict"
    return "short_grant" if fault else "returned"


def _roster(table):
    seen = set()
    for entry in roster.load_report()["entries"]:
        path, i, j = (entry[k] for k in ("script", "ordinal", "group"))
        step = entry["confirm"]
        require(path in roster.PATHS and table[path, i]["section"] == entry["section"]
                and step["stop"] == roster.STOP and step["entered"] ==
                dict(AcceptDel=1, EventDelItem=0, EventAddItem=0) and not step["ops"]
                and "post" not in step, "symbolic debit not established")
        seen.add((path, i, j))
    require(seen == {(p, i, j) for p in roster.PATHS for i in (0, 1) for j in range(1, 6)},
            "unmatched roster checks")
    return len(seen)


def _package(lines, trials):
    table = _targets()
    expected = []
    for row in table.values():
        path = row["script"]
        payload = (",".join(map(str, NUMERIC[path]))+",").encode() if path in NUMERIC else b"EVDEL"
        expected.append(_line(row, payload))
    require(serialize(lines) == serialize(expected), "changed raw operands")
    inputs, counts = [], Counter()
    cases = ((p, *c) for p in sorted(NUMERIC) for c in _cases(p))
    for (path, tag, state, fault), (source, name, row) in zip(cases, trials, strict=True):
        require((path, tag) == (source, name), "misbound numeric exception")
        inputs.append([path, tag, _post(state), fault])
        counts[_check(path, state, fault, row)] += 1
    require(counts == dict(transfer_stop=20, short_grant=2, returned=3, conflict=3, conflict_and_short=6),
            "wrong exception counts")
    return dict(schema="stoneage.quest.request-debit-exceptions.r1", carrier=CARRIER,
                sources=[operands.BLOB, roster.BLOB], lines=lines, inputs=inputs, trials=trials,
                roster_stops=_roster(table), outcomes=dict(counts),
                limits=dict(service_return_assumed=False, empty_field_interpreted=False,
                            player_write=False, gameplay_enabled=False))


def collect(root=None):
    if root is None:
        doc = _load(NAME, BLOB)
        result = _package(doc["lines"], doc["trials"])
        require(serialize(doc) == serialize(result), "changed exception receipt")
    else:
        result = _package(*_measure(root))
    require(git_blob((serialize(result)+"\n").encode()) == BLOB, "unverified exceptions")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    data = collect(args.root)
    print(serialize(data if args.details else dict(outcomes=data["outcomes"], roster_stops=data["roster_stops"],
          forms=dict(Counter(r[4] for r in data["lines"])), limits=data["limits"])))
