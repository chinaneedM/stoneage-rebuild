"""Read-only PC MESSAGE openings with GetItem as the only declared action.

The target predicate, actual selector, simulated attempts and inserted slots
are separate facts. Each opening starts independently. No reply is sent.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_collections as collections
from tools import stoneage_quest_request_message_debits as debits
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_roster as roster
from tools.stoneage_quest_request_grant_operands import check_requests
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import CATALOGUE_BLOB
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json"
BLOB = "751d991d1cdbf0fa1c6ff2a2c267a2c4688dba1a"
TEAM, PAIR, WAIT = "poru/team01", "poru/boy04", "giiru/event/garunaev6"
TWO_GROUPS = {("extra/event/marju01", 1), (WAIT, 4), ("king/event69_7", 0)}
FILLER = 2479


def _blocks():
    blocks = {}
    for b in frozen_catalogue()["source_event_blocks"]:
        ops = b["source_operations"]
        if b["raw_type"] != "MESSAGE" or "GetItem" not in ops or "DelItem" in ops:
            continue
        key = b["script_path"], b["script_block_ordinal"]
        require(key not in blocks and b["source_End_found"] and ops["GetItem"] == 1
                and set(ops) == {"TYPE", "EVENT", "EventNo", "GetItem"}
                and len(b["item_numeric_refs"].get("GetItem", [])) == 1
                and FILLER not in b["item_numeric_refs"]["predicate_ITEM"], "unexpected credit section")
        blocks[key] = b
    require(len(blocks) == 28 and len({p for p, _ in blocks}) == 26, "MESSAGE credit scope")
    return dict(sorted(blocks.items()))


def _keys(blocks):
    return [(p, i, j) for p, i in blocks for j in range(1, 3 if (p, i) in TWO_GROUPS else 2)]


def _inputs(root, blocks):
    groups = debits._read(root, blocks)
    for key, branches in groups.items():
        expressions = []
        counts = Counter()
        for group in branches:
            words = []
            for k, op, value, code, count in group:
                require(count is None and ((k == "PET" and op == "=" and code is not None)
                        or (code is None and ((k == "LV" and op == ">")
                            or (k == "NOWEV" and op == "=")
                            or (k in ("ENDEV", "ITEM") and op in ("=", "!="))))), "predicate shape")
                words.append(k + op + str(value) + ("-" + str(code) if code is not None else ""))
                counts[k] += 1
            expressions.append("&".join(words))
        require(counts == blocks[key]["condition_keywords"] and len(branches) == 1 + int(key in TWO_GROUPS)
                and sha256(",".join(expressions).encode("ascii")).hexdigest()
                == blocks[key]["condition_expression_decoded_cp950_UTF8_sha256"], "credit condition identity")
    for p, i, j in _keys(blocks):
        group = groups[p, i][j-1]
        ordinary = [term for term in group if term[0] != "PET"]
        state, bits = debits.conditions._input(ordinary)
        require(not bits and all(debits.conditions._truth(ordinary, state, bits)), "incomplete credit input")
        members = [[code, 0, level] for k, _, level, code, _ in group if k == "PET"]
        yield (p, i, j), state, members


def _pad(state, free):
    require(0 <= free <= 15-len(state.ids), "invalid free slots")
    return replace(state, ids=state.ids+(FILLER,)*(15-free-len(state.ids)))


def _earlier(path, ordinal):
    # The two later branches share their flag input with the first branch.
    # Hold the preceding items only in the independent priority controls.
    return (18556, 18554)[:ordinal-1] if path == TEAM and ordinal in (2, 3) else ()


def _open(probe, script, key, state, members):
    _, i, j = key
    probe.roster = tuple({53: n, 67: f, 8: level} for n, f, level in members)
    try:
        # Like the MESSAGE debit audit, allow observed early simulated
        # inventory and flag effects. Never reply or bypass a service stop.
        row, bag, _ = probe.step(script, *probe.start(state), None, None, None)
    finally:
        probe.roster = ()
    require(row["stop"] == "return" and row["response"] is None and probe.gold == probe.fixture_gold
            and not any(row[k] for k in ("prices", "writes", "cleared", "retired", "deletion_flags")),
            "unexpected service or unrelated debit")
    selected = _selected(row)
    require(selected not in (None, [-1, -1]), "unexpected fallback")
    trace = [row["checks"], row["returns"], probe.flag_reads, probe.reads_pet]
    return dict(status="selected" if selected == [i, j] else "redirected", selected=selected,
                header=row["header"], stop=row["stop"], ops=probe.ops, requested=row["requested"],
                inserted=row["inserted"], post=probe.state(bag), trace_sha256=digest(trace))


def _suite(probe, script, key, state, members):
    first = _open(probe, script, key, state, members)
    return dict(first, input=_post(state), one_free=_open(probe, script, key, _pad(state, 1), members),
                full=_open(probe, script, key, _pad(state, 0), members))


def _observe(root, blocks):
    raw, scripts = sources(root, [p for p, _ in blocks])
    probe = roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 13, 18, 19, 23, 24, 25, 26, 37, 38, 39, 44, 47, 55, 56, 57,
                                     63, 64, 65, 66, 67, 68, 69, 70, 71, 178, 180))
    entries = []
    for key, state, members in _inputs(root, blocks):
        p, i, j = key
        b = blocks[p, i]
        base = _suite(probe, scripts[p], key, state, members)
        extras = _earlier(p, i)
        control = (_suite(probe, scripts[p], key, replace(state, ids=state.ids+extras), members)
                   if extras else None)
        entries.append(dict(script=p, ordinal=i, group=j, section=b["source_section_decoded_cp950_normalized_UTF8_sha256"],
                            declared=b["item_numeric_refs"]["GetItem"], roster=members, **base, preloaded=control,
                            two_free=_open(probe, scripts[p], key, _pad(state, 2), members) if p == PAIR else None))
    return entries


def _state(vector):
    slots, now, end, level, field17 = vector
    state = Start(tuple(n for _, n in slots), tuple(now), tuple(end), level)
    require(field17 == 20 and serialize(_post(state)) == serialize(vector), "credit slot identity")
    return state


def _verify_opening(row, blocks, key, state, redirected):
    p, i, j = key
    selected = [1, 1] if redirected else [i, j]
    owner = blocks[p, selected[0]]
    code, = owner["item_numeric_refs"]["GetItem"]
    number = owner["event_number"]
    # One source GetItem entry does not specify how many factory calls occur.
    count = 2 if p == PAIR else 1
    enough = 15-len(state.ids) >= count
    credits = [code]*count if p != WAIT and enough else []
    if credits:
        check_requests((p, selected[0]), owner["source_section_decoded_cp950_normalized_UTF8_sha256"],
                       row["requested"])
    button = 32 if p == WAIT else 4 if enough else 1
    first = 5+len(state.ids)
    now = set(state.now)
    ops = [["create"], ["insert"]]*len(credits)
    if credits and number > 0:
        now.add(number)
        ops.append(["take", number])
    post = replace(state, ids=state.ids+tuple(credits), now=tuple(sorted(now)))
    expected = dict(selected=selected, status="redirected" if redirected else "selected",
                    stop="return", header=[0, button, 231], requested=credits,
                    inserted=list(range(first, first+len(credits))), ops=ops, post=_post(post))
    require(serialize(expected) == serialize({k: row[k] for k in expected})
            and len(row["trace_sha256"]) == 64, "selector or first-window effect changed")


def _verify_suite(row, blocks, key, state, redirected):
    require(serialize(row["input"]) == serialize(_post(state)), "unexpected capacity input")
    _verify_opening(row, blocks, key, state, redirected)
    _verify_opening(row["one_free"], blocks, key, _pad(state, 1), redirected)
    _verify_opening(row["full"], blocks, key, _pad(state, 0), redirected)


def _previous(lookup):
    controls = poru.load_report()["observations"]
    thirteen = collections.load_report()["observations"]["13"]["matrix"]["0"]
    for key, old in (((PAIR, 0, 1), controls["63"]["controls"]["refill"]),
                     (("poru/titan", 1, 1), controls["65"]["controls"]["refill"]),
                     (("sainasu/event/event13_1", 1, 1), thirteen)):
        # The latter two controls use different actor fields. Compare only
        # the common selection, window and observed inventory operations.
        row = lookup[key]
        require(old["selected"][0] == row["selected"] and old["headers"][0] == row["header"][1:]
                and old["requested"] == row["requested"] and old["inserted"] == row["inserted"]
                and old["changes"] == [[0, row["ops"]]] and old["post"][0] == row["post"][0],
                "prior opening disagrees")
        if key[0] == PAIR:
            require(row["input"] == _post(Start(end=(63,))) and old["post"] == row["post"], "prior pair")


def _counts(rows):
    return dict(groups=len(rows), selected=sum(r["status"] == "selected" for r in rows),
                redirected=sum(r["status"] == "redirected" for r in rows),
                inserted_groups=sum(bool(r["inserted"]) for r in rows),
                target_insertions=sum(bool(r["inserted"]) and r["status"] == "selected" for r in rows),
                inserted_slots=sum(len(r["inserted"]) for r in rows),
                takes=sum(op[0] == "take" for r in rows for op in r["ops"]))


def _package(blocks, entries):
    keys = [(r["script"], r["ordinal"], r["group"]) for r in entries]
    require(serialize(keys) == serialize(_keys(blocks)) and len(keys) == 31, "MESSAGE group identity")
    for key, row in zip(keys, entries, strict=True):
        p, i, j = key
        block = blocks[p, i]
        require(row["section"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and row["declared"] == block["item_numeric_refs"]["GetItem"]
                and bool(row["roster"]) == ("PET" in block["condition_keywords"]), "credit source")
        state = _state(row["input"])
        extra = _earlier(p, i)
        _verify_suite(row, blocks, key, state, bool(extra))
        if extra:
            _verify_suite(row["preloaded"], blocks, key, replace(state, ids=state.ids+extra), False)
        else:
            require(row["preloaded"] is None, "unexpected priority control")
        if p == PAIR:
            _verify_opening(row["two_free"], blocks, key, _pad(state, 2), False)
        else:
            require(row["two_free"] is None, "unexpected pair control")
    _previous(dict(zip(keys, entries)))
    preloaded = [r["preloaded"] for r in entries if r["preloaded"]]
    reached = [r["preloaded"] or r for r in entries]
    summary = dict(scripts=len({p for p, _ in blocks}), sections=len(blocks), groups=len(keys),
                   observations=3*(len(keys)+len(preloaded))+sum(bool(r["two_free"]) for r in entries),
                   primary=_counts(entries), one_free=_counts([r["one_free"] for r in entries]),
                   full=_counts([r["full"] for r in entries]), preloaded=_counts(preloaded),
                   target_cases=_counts(reached),
                   new_flags=sum(len(set(r["post"][1])-set(r["input"][1])) for r in entries))
    require(summary["observations"] == 100 and summary["primary"]["selected"] == 29
            and summary["target_cases"]["target_insertions"] == 29 and summary["new_flags"] == 1,
            "credit controls changed")
    return dict(schema="stoneage.quest.request-message-credits.r1", carrier_sha256=CARRIER,
                catalogue_blob=CATALOGUE_BLOB, prior_blobs=[poru.BLOB, collections.BLOB],
                filler=FILLER, entries=entries, summary=summary,
                limits=dict(acknowledgement=False, native_inventory=False, service_result=False,
                            source_quantity=False, natural_inputs=False, roster_write=False,
                            player_write=False, runtime_enabled=False))


def private_check(root):
    blocks = _blocks()
    return _package(blocks, _observe(Path(root).resolve(), blocks))


def verify(doc):
    rebuilt = _package(_blocks(), doc["entries"])
    require(serialize(rebuilt) == serialize(doc) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "MESSAGE credit receipt changed")
    return doc


def load_report():
    return verify(_load(NAME, BLOB))


def by_group():
    return {(r["script"], r["ordinal"], r["group"]): r for r in load_report()["entries"]}


def collect(root=None):
    return load_report() if root is None else verify(private_check(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(collect(parser.parse_args().root)))
