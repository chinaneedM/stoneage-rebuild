"""Bind multi-item declarations to initial window observations only.

One principal input per source condition group. The roster, capacity and
predicate controls have their own positions. Selection does not establish
confirmation, quantity received, inventory changes or task completion.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_accept_openings as ordinary
from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_message_credits as messages
from tools import stoneage_quest_request_minus_openings as minus
from tools import stoneage_quest_request_minus_roster as roster
from tools import stoneage_quest_request_other_accept as other
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SOURCES = {m.NAME: m.BLOB for m in (ordinary, other, minus, roster, messages)}
ROWS_SHA256 = "6449f15df97242300e5490b155580291b7c4865a94dde0e8101c1d4fae5ba616"


def _scope():
    result = {}
    for index, row in enumerate(grants.report()["grants"]):
        terms = row["terms"]
        if len(terms) > 1 or any(q is not None and q > 1 for _, q in terms):
            key = row["script"], row["ordinal"]
            require(key not in result, "duplicate batch section")
            result[key] = dict(**row, index=index, openings=[], controls=[])
    return result


def _bind(entry, module, position, raw, group, before, selected, header, case, *,
          members=None, control=False, stop="return", input_position=None, declined=None):
    target = [entry["ordinal"], group]
    if stop == "early_write_guard":
        require(selected is None and header is None, "guarded selection")
        status = "guard"
    elif _same(selected, [-1, -1]):
        require(header is None and stop in ("return", "_rand"), "unexpected miss")
        status = "no_match"
    else:
        require(stop == "return" and type(selected) is list and len(selected) == 2
                and all(type(v) is int for v in selected) and selected[0] >= 0 and selected[1] >= 1
                and type(header) is list and len(header) == 3 and all(type(v) is int for v in header),
                "invalid selection or header")
        status = "selected" if _same(selected, target) else "redirected"
    row = dict(source=module.NAME, position=position, trace=digest(raw), input_position=input_position,
               case=case, before=before, roster=[] if members is None else members, target=target,
               selected=selected, header=header, status=status, stop=stop, declined=declined)
    entry["controls" if control else "openings"].append(row)


def _accepts(scope, table):
    doc = ordinary.collect()
    targets = ordinary._targets(table)
    vectors = ordinary._vectors(targets, doc["inputs"])
    for n, ((p, i, j, state), scan) in enumerate(zip(vectors, doc["openings"], strict=True)):
        if (p, i) in scope:
            entry = scope[p, i]
            require(entry["section"] == targets[p, i]["section"] and n < len(doc["inputs"])
                    and _same(scan[0], [i, j]), "ordinary opening owner")
            _bind(entry, ordinary, ["openings", n], scan, j, _post(state), scan[0], scan[1],
                  "standard", input_position=["inputs", n])

    doc = other.collect()
    targets = other._targets(table)
    cases = other._cases(other._terms_for(targets, doc["supplements"]))
    for n, ((p, case, state, pets), key, row) in enumerate(zip(cases, doc["cases"], doc["observations"], strict=True)):
        i = targets[p]["ordinal"]
        if (p, i) in scope:
            entry = scope[p, i]
            require(_same(key, [p, i, 1, case]) and entry["section"] == targets[p]["section"],
                    "different controlled opening")
            _bind(entry, other, ["observations", n], row, 1, _post(state), row.get("selected"),
                  row.get("headers", [None])[0], case, members=[list(t) for t in pets],
                  control=case != "full", stop=row["stop"], input_position=["cases", n],
                  declined=row.get("declined"))


def _unnumbered(scope):
    doc, targets = minus.collect(), minus._targets()
    keys = minus._keys(targets)
    positions = {key: n for n, key in enumerate(keys)}
    cases = minus._cases(keys, doc["inputs"])
    for n, ((key, case, state, word), scan) in enumerate(zip(cases, doc["scans"], strict=True)):
        p, i, j = key
        if (p, i) in scope:
            entry = scope[p, i]
            # Scan indices differ from input indices because earlier controls share inputs.
            require(case == "standard" and not word and entry["section"] == targets[p, i]["section"],
                    "unrelated unnumbered opening")
            selected = roster._logical(p, [scan[0][-1], scan[1]])
            _bind(entry, minus, ["scans", n], scan, j, _post(state), selected, scan[2], case,
                  input_position=["inputs", positions[key]])

    for n, row in enumerate(roster.load_report()["entries"]):
        key = row["script"], row["ordinal"]
        if key in scope:
            require(row["section"] == scope[key]["section"], "roster opening owner")
            for short in (False, True):
                record = row["short"] if short else row
                position = ["entries", n] + (["short"] if short else [])
                members = row["roster"][:-1] if short else row["roster"]
                _bind(scope[key], roster, position, record, row["group"], row["input"], record["selected"],
                      record["header"], "short" if short else "standard", members=members,
                      stop=record["stop"], control=short, input_position=["entries", n, "input"])


def _messages(scope):
    for n, row in enumerate(messages.load_report()["entries"]):
        key = row["script"], row["ordinal"]
        if key not in scope:
            continue
        require(row["section"] == scope[key]["section"] and not row["preloaded"], "message opening owner")
        for case in ("standard", "two_free", "one_free", "full"):
            control = case != "standard"
            raw = row[case] if control else row
            position = ["entries", n] + ([case] if control else [])
            before = row["input"]
            if control:
                free = {"two_free": 2, "one_free": 1, "full": 0}[case]
                before = _post(messages._pad(messages._state(before), free))
            _bind(scope[key], messages, position, raw, row["group"], before, raw["selected"],
                  raw["header"], case, members=row["roster"], stop=raw["stop"], control=control,
                  input_position=["entries", n, "input"])


def _validate(entries, groups):
    seen = set()
    primary, controls = [], []
    for entry in entries:
        key = entry["script"], entry["ordinal"]
        expected = [[key[1], g] for g in range(1, groups[key]+1)]
        require(_same([r["target"] for r in entry["openings"]], expected), "missing condition group")
        primary.extend(entry["openings"])
        controls.extend(entry["controls"])
        for r in entry["openings"] + entry["controls"]:
            position = r["source"], tuple(r["position"])
            require(position not in seen and r["source"] in SOURCES, "repeated input reference")
            seen.add(position)
    require(digest(entries) == ROWS_SHA256, "changed batch source, position or opening")
    return dict(sections=len(entries), roles=dict(Counter(e["role"] for e in entries)),
                inputs=len(primary), primary=dict(Counter(r["status"] for r in primary)),
                controls=len(controls), comparison=dict(Counter(r["status"] for r in controls)),
                primary_declines=sum(r["declined"] is True for r in primary),
                control_declines=sum(r["declined"] is True for r in controls))


@cache
def _public():
    scope = _scope()
    _, table = ordinary.index.collect()
    groups = {(r["script"], r["ordinal"]): len(r["group_sizes"]) for r in table}
    _accepts(scope, table)
    _unnumbered(scope)
    _messages(scope)
    entries = list(scope.values())
    groups.update(Counter((p, i) for p, i, _ in messages._keys(messages._blocks())))
    sections = {(b["script_path"], b["script_block_ordinal"]): b[grants.random.SECTION]
                for b in frozen_catalogue()["source_event_blocks"]}
    for e in entries:
        for r in e["openings"] + e["controls"]:
            r["selected_section"] = (sections[e["script"], r["selected"][0]]
                                     if r["status"] in ("selected", "redirected") else None)
    return serialize(dict(schema="stoneage.quest.request-batch-openings.r1", sources=SOURCES,
                          transfers=grants.BLOB, catalogue=grants.CATALOGUE_BLOB, index=ordinary.index.BLOB,
                          grants_sha256=grants.ROWS_SHA256, sha256=ROWS_SHA256, entries=entries,
                          summary=_validate(entries, groups),
                          limits=dict(confirmations_inferred=False, received_from_selection=False,
                                      inputs_joined=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else result["summary"]))
