"""Locate the numbered REQUEST sections outside the 48 indexed handoffs.

One archived issue per section. A take call need not leave an active flag.
Duplicated mail receipts do not create a second history or a continuation.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_collections as materials
from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_multiple_inputs as multiple
from tools import stoneage_quest_request_pair_inputs as pairs
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_returned_effects as effects
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_uncertain as mail
from tools import stoneage_quest_request_unpaired as lone
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import CATALOGUE_BLOB
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _remaining(blocks, single, multi):
    owners = {(b["script_path"], b["script_block_ordinal"]): (i, b)
              for i, b in enumerate(blocks) if b["raw_type"] == "REQUEST" and b["event_number"] > 0}
    taken = [(r["number"], [r["request"]["script"], r["request"]["ordinal"]])
             for r in single for _ in r.get("endpoints", [])]
    require(len(owners) == 58 and len(taken) == 30 and len(multi) == 18, "changed issue scope")
    taken.extend((r["number"], r["request"]) for r in multi)
    for n, key in taken:
        require(type(key[1]) is int and tuple(key) in owners
                and _same(n, owners[tuple(key)][1]["event_number"]), "wrong interval issue")
    covered = {tuple(k) for n, k in taken}
    require(len(covered) == 34 and len({n for n, k in taken}) == 29, "different interval owners")
    return {key: value for key, value in owners.items() if key not in covered}


def _cases():
    # A None input explicitly requires the immediately preceding return
    # from this same array. All other starts are independent fixtures.
    yield branch, 6, branch.PATHS[61], 2, ["6", "route", 0], Start()
    for i, (n, level, end, _, _) in enumerate(roster.CASES, 2):
        yield roster, n, roster.MAIN, i, [str(n), "request"], Start(end=end, level=level)
    yield split, 21, split.PATHS[6], 2, ["initial", 4], None
    state, = (s for tag, s, *_ in split.cases() if tag == "request27")
    yield split, 27, split.PATHS[7], 3, ["request27", 0], state
    replace, = (s for tag, site, s, _ in stations.controls() if tag == "replace" and site == 24)
    yield stations, 31, stations.PATHS[24], 1, ["controls", "replace"], replace
    yield stations, 31, stations.PATHS[24], 2, ["chain", 7], None
    yield mail, 35, mail.PET, 3, ["request35"], Start()
    yield mail, 38, mail.HAND, 0, ["prefix", 1], None
    yield quiz, 44, quiz.ASK, 3, ["trials", "0", 0], Start()
    yield materials, 45, materials.PATHS[45], 1, ["45", "request"], Start(level=materials.LEVELS[45])
    for n in (63, 64):
        yield poru, n, poru.ASK[n], poru.SECTIONS[n][0], [str(n), "request"], poru.INITIAL[n]
    for n, (script, ordinal, _, state) in lone.REQUESTS.items():
        yield lone, n, script, ordinal, ["requests", str(n)], state


def _check(block, before, raw):
    n, i = block["event_number"], block["script_block_ordinal"]
    phase = 3 if n in (30, 72) else 2 if n in (27, 35, 45, 54, 70, 173) or (n, i) == (31, 1) else 1
    tail = [[1, 231]]
    if n in (29, 64):
        tail = [[32, 238]] * (1 if n == 29 else 2) + [[1, 238]]
    pages = [[32, 234]] * (phase - 1) + [[12, 234]] + tail
    selected = [[i, 1]] + [None] * (phase - 1) + [[i, 1]] + [None] * len(tail)
    require(raw["stop"] == "return" and _same(raw["selected"], selected)
            and _same(raw["headers"], pages) and _same(raw["replies"], [4 if p == 12 else p for p, _ in pages]),
            "wrong request section or confirmation")
    require(n not in before[1] + before[2] and not set(before[1]).intersection(before[2]),
            "preexisting or conflicting input")
    inventory = effects._inventory(before, raw)
    refs = block["item_numeric_refs"]
    require(_same([v for _, v in inventory["removed"]], refs.get("DelItem", []))
            and _same(raw["requested"], refs.get("GetItem", []))
            and _same([v for _, v in inventory["added"]], raw["requested"]), "wrong issue items")
    actions = [["remove"]] * len(raw["cleared"]) + [["create"], ["insert"]] * len(raw["requested"])
    actions.append(["take", n])
    if n == 38:
        actions.extend([["clear", 38], ["finish", 37]])
    require(_same(raw["changes"], [[phase, actions]]), "wrong issue phase or call order")
    now = before[1] if n == 38 else sorted([*before[1], n])
    ended = [37] if n == 38 else []
    post = raw["post"]
    require(_same(block["end_set_flags"], ended)
            and _same(post[1:], [now, sorted(before[2]+ended), *before[3:]]), "different flag return")
    overlap = sorted(set(post[1]) & set(post[2]))
    require(overlap == ended and (n != 38 or _same(before, _post(mail.LETTER))), "wrong mail conflict")
    take, = ([p, j, op[1]] for p, ops in raw["changes"] for j, op in enumerate(ops) if op[0] == "take")
    return dict(take_call=take, active_added=sorted(set(post[1])-set(before[1])), end_added=ended,
                overlap=overlap, **inventory)


def _entry(case, owners, doc):
    module, n, path, i, suffix, state = case
    key = path, i
    require(type(i) is int and key in owners and _same(n, owners[key][1]["event_number"]),
            "wrong or duplicate issue owner")
    index, block = owners[key]
    position = ["observations", *suffix]
    raw = multiple._at(doc, position)
    previous = None
    if state is None:
        require(type(position[-1]) is int and position[-1] > 0, "missing predecessor")
        at = [*position[:-1], position[-1]-1]
        prior = multiple._at(doc, at)
        require(prior["stop"] == "return", "interrupted predecessor")
        before = prior["post"]
        previous = dict(position=at, trace=digest(prior))
    else:
        before = _post(state)
    if module is lone:
        require(_same(before, doc["sources"]["events"][str(n)]["start"]), "unpaired fixture drift")
    return dict(catalogue_index=index, script=path, ordinal=i, group=1, number=n, section=block[SECTION],
                source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw), previous=previous,
                before=before, **{k: raw[k] for k in ("selected", "headers", "replies", "changes", "stop",
                                                     "requested", "inserted", "cleared", "post")},
                **_check(block, before, raw))


def _review(owners, docs):
    rows = [_entry(case, owners, docs[case[0]]) for case in _cases()]
    rows.sort(key=lambda r: r["catalogue_index"])
    require(len(rows) == len(owners) == 24 and {(r["script"], r["ordinal"]) for r in rows} == owners.keys()
            and len({(r["source"], serialize(r["position"])) for r in rows}) == len(rows),
            "missing or duplicate receipt")
    old = docs[lone]["observations"]
    require(_same(docs[mail]["observations"]["prefix"], [old["requests"]["37"], old["writers"]["37/0"]]),
            "different mail receipt copies")
    return rows


@cache
def _public():
    single, multi = pairs.report(), multiple.report()
    owners = _remaining(frozen_catalogue()["source_event_blocks"], single["entries"], multi["entries"])
    docs = {module: module.load_report() for module in dict.fromkeys(c[0] for c in _cases())}
    rows = _review(owners, docs)
    summary = dict(sections=len(rows), numbers=len({r["number"] for r in rows}), files=len(docs),
                   phases=dict(Counter(str(r["take_call"][0]) for r in rows)),
                   active_added=sum(bool(r["active_added"]) for r in rows),
                   conflicts=[r["number"] for r in rows if r["overlap"]],
                   predecessors=sum(r["previous"] is not None for r in rows),
                   inserted=sum(len(r["inserted"]) for r in rows), cleared=sum(len(r["cleared"]) for r in rows))
    sources = dict(catalogue=CATALOGUE_BLOB, pairs=single["sha256"], multiple=multi["sha256"],
                   receipts={m.NAME: m.BLOB for m in docs})
    return serialize(dict(schema="stoneage.quest.request-other-issues.r1", entries=rows, sources=sources,
                          sha256=digest(rows), summary=summary, limits=dict(all_inputs=False, conflict_repaired=False,
                          further_delivery=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
