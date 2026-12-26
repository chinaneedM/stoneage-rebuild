"""Isolated decision forks for the six non-numeric ACCEPT debit declarations.

Revisit a separate MESSAGE on its own controlled input. Neither a positive
reply nor entry to AcceptDel proves a debit, transfer, grant or completion.
"""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_message_debits as message
from tools import stoneage_quest_request_minus_roster as prior
from tools import stoneage_quest_request_roster as roster
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-ROSTER-DEBITS-20261226.json"
BLOB = "c49878bf5f85c366a4edb4d88d63741e1cb3502c"
STOP = "_NPC_PetLvCheckType2"
PATHS = tuple("jaruga/event/bait_03" + code + "2" for code in "abc")


def _cases():
    _, rows = index.collect()
    targets = {(r["script"], r["ordinal"]): r for r in rows if r["declared_debit"] and not r["numeric_debit"]}
    require(set(targets) == {(p, i) for p in PATHS for i in (0, 1)}, "non-numeric debit scope")
    blocks, _ = index._sources(frozen_catalogue())
    cases = []
    for row in prior.load_report()["entries"]:
        p, i, j = row["script"], row["ordinal"], row["group"]
        if (p, i) not in targets:
            continue
        ref, b = targets[p, i], blocks[p, i]
        require(ref["group"] == "minus_one" and ref["noninteger"] == ["DelItem"]
                and row["section"] == ref["section"] and b["source_operations"].get("DelPet") == 1
                and b["item_numeric_refs"].get("GetItem") == [2591-i]
                and len(ref["group_sizes"]) == 5, "wrong debit section")
        require(row["selected"] == row["physical_selected"] == [i, j] and row["status"] == "selected"
                and row["stop"] == "return" and row["header"] == [0, 12, 235], "unverified offer")
        state = _state(row)
        require(state.ids == (2590,)*(1-i) + (2589,)*(j-1) + (2594+PATHS.index(p),)
                and len(row["roster"]) == 6-j, "fixture changed")
        cases.append(row)
    require([(r["script"], r["ordinal"], r["group"]) for r in cases] ==
            [(p, i, j) for p in PATHS for i in (0, 1) for j in range(1, 6)], "missing or duplicated offer")
    return cases


def _state(case):
    state = Start(tuple(n for slot, n in case["input"][0]))
    require(serialize(_post(state)) == serialize(case["input"]), "unexpected opening input")
    return state


def _message(root=None):
    # This input belongs to an independent script. Never carry inventory or
    # work state to or from a roster case.
    doc = message.load_report()
    blocks = message._catalogue()
    cases = message._cases(blocks, doc["conditions"])
    ((key, j, tag, state), row), = [(case, r) for case, r in zip(cases, doc["openings"], strict=True)
                                  if case[0] == message.BAIT]
    b = blocks[key]
    require(b["script_path"] not in PATHS and state == Start((2593,), level=5)
            and message._verify_opening(b, key, j, tag, state, row) == "removed", "MESSAGE source")
    if root is not None:
        one = {key: b}
        groups = message._read(root, one)
        require(serialize(groups[key]) == serialize(doc["conditions"][key]), "MESSAGE input")
        fresh, = message._observe(root, one, groups)
        require(serialize(fresh) == serialize(row), "MESSAGE opening changed")
    selected = [row["checks"][-1], row["groups"][-1]]
    effects = [row[k] for k in ("ops", "cleared", "credit", "inserted", "post")]
    previous = message.conditions.load_report()["repeat_openings"][3]
    require(serialize(previous) == serialize([selected, row["stop"], row["header"], False, effects])
            and selected == [23, 1] and row["cleared"] == [5], "independent removal mismatch")
    return dict(script=b["script_path"], ordinal=b["script_block_ordinal"], group=j,
                section=b["source_section_decoded_cp950_normalized_UTF8_sha256"], input=_post(state),
                selected=selected, header=row["header"], stop=row["stop"], replies=[],
                ops=row["ops"], cleared=row["cleared"], post=row["post"])


def _phase(probe, script, bag, work, state, header=None, reply=None):
    row, post, carry = probe.stage(script, bag, work, header, reply)
    require(row["stop"] == "return" and row["response"] == reply and post == bag
            and row["state"] == _post(state) and not any(row[k] for k in
            ("ops", "cleared", "retired", "requested", "inserted", "deletion_flags")),
            "early mutation or interruption")
    phase = dict(reply=row["response"], selected=_selected(row), header=row["header"], stop=row["stop"])
    trace = [row["checks"], row["returns"], probe.reads_pet, row["work"]]
    return phase, trace, post, carry


def _confirm(probe, script, bag, work, header):
    require(header == [0, 1, 430], "unexpected confirmation window")
    try:
        probe.stage(script, bag, work, header, 1)
    except ValueError as exc:
        if str(exc) != "unsupported call " + STOP + " at 4a8bf0, caller 4b136e":
            raise
    else:
        raise ValueError("unreviewed continuation past the service boundary")
    require(probe.names.get(probe.cpu.reg_read(probe.ip)) == STOP and probe.hooks[STOP] == 1
            and not probe.windows and probe.boundary is None and not probe.writes and not probe.prices
            and probe.gold == probe.fixture_gold and probe.before_add is None, "service boundary")
    # The exception prevents a normal stage result. Capture only the completed
    # predicate returns and effects before the stop. No post-state is inferred.
    checks = probe.checked
    returns = {k[5:]: values for k, values in probe.results.items() if values}
    phase = dict(reply=1, stop=STOP, selected=_selected(dict(checks=checks, returns=returns)),
                 checks=checks, returns=returns, pending=list(probe.pending.values()),
                 entered={k: probe.calls["_NPC_" + k] for k in ("AcceptDel", "EventDelItem", "EventAddItem")},
                 ops=probe.ops, cleared=probe.removed, retired=probe.ended, requested=probe.requested,
                 inserted=probe.added, deletion_flags=probe.breaks)
    return phase, [probe.reads_pet, probe.flag_reads]


def _observe(root, cases):
    raw, scripts = sources(root, PATHS)
    probe = roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset()
    entries = []
    for case in cases:
        script, state = scripts[case["script"]], _state(case)
        probe.roster = tuple({53: code, 67: f, 8: level} for code, f, level in case["roster"])
        try:
            opening, t0, bag, work = _phase(probe, script, *probe.start(state), state)
            require(opening["header"] == case["header"] and opening["selected"] == case["selected"]
                    and len(probe.reads_pet) == case["reads"], "offer changed")
            # Fork from exactly the same opening. The cancellation carry and
            # inventory are discarded, and the original actor fields restored.
            decline, t8, _, _ = _phase(probe, script, bag, work, state, opening["header"], 8)
            require(decline["header"] is None, "decline did not close")
            probe.start(state)
            decision, t4, bag, work = _phase(probe, script, bag, work, state, opening["header"], 4)
            require(decision["selected"] == case["selected"], "decision changed branch")
            final, t1 = _confirm(probe, script, bag, work, decision["header"])
        finally:
            probe.roster = ()
        entry = {k: case[k] for k in ("script", "ordinal", "group", "section")}
        entries.append(dict(entry, opening=opening, decline=decline, decision=decision, confirm=final,
                            trace_sha256=digest([t0, t8, t4, t1])))
    return entries


def _validate(cases, entries):
    require(len(entries) == len(cases) == 30, "incomplete decision coverage")
    for case, row in zip(cases, entries, strict=True):
        i, j = case["ordinal"], case["group"]
        expected = {k: case[k] for k in ("script", "ordinal", "group", "section")}
        expected.update(opening=dict(reply=None, selected=[i, j], header=[0, 12, 235], stop="return"),
                        decline=dict(reply=8, selected=None, header=None, stop="return"),
                        decision=dict(reply=4, selected=[i, j], header=[0, 1, 430], stop="return"),
                        trace_sha256=row["trace_sha256"])
        expected["confirm"] = dict(reply=1, stop=STOP, selected=[i, j], checks=list(range(i+1))*2,
                                   returns=dict(ExChangeManEventCheck=([-1]*i + [j])*2,
                                                ItemFullCheck=[1], EventFile=[j]),
                                   pending=["_NPC_AcceptDel"],
                                   entered=dict(AcceptDel=1, EventDelItem=0, EventAddItem=0),
                                   ops=[], cleared=[], retired=[], requested=[], inserted=[], deletion_flags=[])
        require(serialize(row) == serialize(expected), "opening, decline or service stop changed")
    finals = [r["confirm"] for r in entries]
    return dict(scripts=len(PATHS), sections=len({(r["script"], r["ordinal"]) for r in entries}),
                groups=len(entries), declined=sum(r["decline"]["stop"] == "return" for r in entries),
                confirm_prompts=sum(r["decision"]["header"] == [0, 1, 430] for r in entries),
                confirm_replies=sum(r["reply"] == 1 for r in finals),
                stops=dict(Counter(r["stop"] for r in finals)),
                accept_entered=sum(r["entered"]["AcceptDel"] for r in finals),
                accept_returned=sum("AcceptDel" in r["returns"] for r in finals),
                item_debit_entered=sum(r["entered"]["EventDelItem"] for r in finals),
                cleared_before_stop=sum(len(r["cleared"]) for r in finals))


def _package(cases, entries, control):
    summary = _validate(cases, entries)
    return dict(schema="stoneage.quest.request-roster-debits.r1", carrier_sha256=CARRIER,
                prior_blobs=[index.BLOB, prior.BLOB, message.BLOB, message.conditions.BLOB],
                inputs_sha256=digest([[c[k] for k in ("script", "ordinal", "group", "input", "roster")]
                                      for c in cases]),
                entries=entries, summary=summary, separate_message=control,
                limits=dict(resolved_debit_operand=False, service_result=False, accept_completion=False,
                            pet_transfer=False, reward=False, continuous_route=False,
                            native_roster=False, player_write=False, runtime_enabled=False))


def private_check(root):
    root = Path(root).resolve()
    cases = _cases()
    return _package(cases, _observe(root, cases), _message(root))


def verify(doc):
    rebuilt = _package(_cases(), doc["entries"], _message())
    require(serialize(rebuilt) == serialize(doc) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "roster debit receipt changed")
    return doc


def load_report():
    return verify(_load(NAME, BLOB))


def collect(root=None):
    return load_report() if root is None else verify(private_check(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(collect(parser.parse_args().root)))
