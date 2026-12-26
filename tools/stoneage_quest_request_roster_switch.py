"""Check consent-time roster changes under the existing read-only harness.

Only the roster changes between callbacks. The initial REQUEST-to-MESSAGE
control uses its observed complete player input. Different rosters are
independent synthetic controls, not a recruitment or transfer history.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_message_openings as messages
from tools import stoneage_quest_request_roster_debits as decisions
from tools import stoneage_quest_request_unnumbered as requests
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-ROSTER-SWITCH-20261226.json"
BLOB = "2944a3353422693aaf5833fee3e54489802b0c10"
KIKU = "jaruga/event/kikukuev"
OFFER, FINAL = [0, 12, 235], [0, 1, 430]
LOOKUP = "_CHAR_getUseName"


def _source():
    unchanged = decisions.load_report()
    cases = decisions._cases()
    require(unchanged["summary"]["stops"] == {decisions.STOP: 30}, "unexpected previous decision")
    for case in cases:
        position = decisions.PATHS.index(case["script"])
        j, short = case["group"], case["short"]
        selected = [j+1, 1] if j < 5 else [9, position+1]
        header = [0,4,231] if j == 5 else [0,1,231] if (position, j) == (0,4) else OFFER
        require(short["selected"] == short["physical_selected"] == selected
                and short["status"] == "redirected" and short["header"] == header
                and case["roster"] == [[560-position,0,1]]*(6-j), "short opening changed")
    return cases


def _handoff():
    k = KIKU+"#3"
    issued = requests.load_report()["observations"][k]
    base = decisions.prior.load_report()["entries"]
    a, b = [r for r in base if r["script"] == KIKU]
    blocks = {r["script_block_ordinal"]: r for r in frozen_catalogue()["source_event_blocks"]
              if r["script_path"] == KIKU}
    require(a["section"] != b["section"] and a["trace_sha256"] == b["trace_sha256"]
            and blocks[0]["condition_expression_decoded_cp950_UTF8_sha256"] ==
            blocks[1]["condition_expression_decoded_cp950_UTF8_sha256"], "name comparison identity")
    for i, row in enumerate((a,b)):
        require(row["ordinal"] == i and row["group"] == 1 and row["input"] == _post(Start())
                and row["roster"] == [[524,0,15]] and row["stop"] == LOOKUP and row["selected"] is None
                and row["short"]["selected"] == [3,1] and row["short"]["header"] == [0,12,234]
                and blocks[i]["item_numeric_refs"].get("DelItem") == [2456], "changed name comparison")
    doc, targets = messages.collect(), messages._targets()
    inputs = messages._vectors(messages._keys(targets), doc["inputs"])
    (state, opening), = [(s, r) for (key, s), r in zip(inputs, messages.long._expand(doc), strict=True)
                         if key == (KIKU,2,1)]
    require(state == Start((2456,)) and issued["selected"] == [[3,1],[3,1],None]
            and issued["stop"] == "return" and issued["inserted"] == [5] and issued["post"] == _post(state)
            and opening == [[0,1,2]*2,[-1,-1,1]*2,[0,4,231],"return",None], "unrecorded item input")
    return state


def _members(rows):
    return tuple({53:n, 67:f, 8:level} for n,f,level in rows)


def _scan(probe, script, state, roster, bag, work, header=None, reply=None, *, restored=False):
    probe.roster = _members(roster)
    try:
        row, post, carry = probe.stage(script, bag, work, header, reply)
    except ValueError as exc:
        # The observer must stop on the first unresolved call. No reply
        # value, post-state or balance is synthesized for either service.
        caller = "4b136e" if restored else "4b175e"
        if str(exc) == decisions.prior.NAME_LOOKUP and reply is None:
            stop = LOOKUP
        elif (reply == 1 and header == FINAL and
              str(exc) == f"unsupported call {decisions.STOP} at 4a8bf0, caller {caller}"):
            stop = decisions.STOP
        else:
            raise
        require(probe.names.get(probe.cpu.reg_read(probe.ip)) == stop and probe.hooks[stop] == 1
                and not probe.windows and probe.boundary is None, "unexpected service boundary")
        carry = None
        out = None
    else:
        require(row["response"] == reply and post == bag and row["state"] == _post(state)
                and row["stop"] == "return", "changed state during reply")
        out, stop = row["header"], row["stop"]
    finally:
        probe.roster = ()
    require(not any((probe.ops, probe.added, probe.removed, probe.ended, probe.requested, probe.breaks,
                     probe.writes, probe.prices)) and probe.gold == probe.fixture_gold
            and not probe.calls["_NPC_EventDelItem"] and not probe.calls["_NPC_EventAddItem"],
            "unreviewed effect")
    returns = {k[5:]:v for k,v in probe.results.items() if v}
    snapshot = [reply, out, probe.checked, returns, stop, list(probe.pending.values()), len(probe.reads_pet)]
    return snapshot, carry, [probe.reads_pet, probe.flag_reads, sorted(probe.work.items())]


def _switch(probe, script, case):
    state, full = decisions._state(case), case["roster"]
    short = full[:-1]
    bag, initial = probe.start(state)
    rows, traces = [], []

    def observe(units, work, window=None, reply=None, *, restored=False):
        # Actor fields are reset to the same verified input. No callback
        # changes them, and branches never reuse another branch's work.
        probe.start(state)
        scan, carry, record = _scan(probe, script, state, units, bag, work, window, reply, restored=restored)
        rows.append(scan)
        traces.append(record)
        return scan[1], carry

    offer, first = observe(full, initial)
    require(offer == OFFER, "missing first page")
    observe(short, first, offer, 8)
    early, left = observe(short, first, offer, 4)
    late, right = observe(full, first, offer, 4)
    require(early == late == FINAL, "missing confirmation page")
    observe(short, left, early, 1)
    observe(short, right, late, 1)
    observe(full, left, early, 1, restored=True)
    return rows, digest(traces)


def _rosters():
    good = [524,0,15]
    wrong = [525,0,15]
    return dict(empty=[], below=[[524,0,14]], other=[wrong], opaque=[[524,1,15]],
                threshold=[good], above=[[524,0,16]], fifth=[wrong]*4+[good])


def _batch(args):
    raw, script, cases = args
    probe = decisions.roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset()
    return [_switch(probe, script, case) for case in cases]


def _measure(root, cases, held):
    raw, scripts = sources(Path(root).resolve(), [*decisions.PATHS,KIKU])
    probe = decisions.roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset()
    controls = []
    for state in (Start(), held):
        for units in _rosters().values():
            row, _, trace = _scan(probe, scripts[KIKU], state, units, *probe.start(state))
            controls.append([row, digest(trace)])
    jobs = [(raw, scripts[p], [c for c in cases if c["script"] == p]) for p in decisions.PATHS]
    with ProcessPoolExecutor(max_workers=3) as pool:
        return [row for batch in pool.map(_batch, jobs) for row in batch], controls


def _expected(reply, header, selection, reads, *, twice=False, service=False, message=False):
    i,j = selection
    scans = 2 if twice else 1
    returns = dict(ExChangeManEventCheck=([-1]*i+[j])*scans)
    if service or message:
        returns.update(ItemFullCheck=[1], EventFile=[j])
    if message:
        returns["AcceptDel"] = [1]
    return [reply, header, list(range(i+1))*scans, returns, decisions.STOP if service else "return",
            ["_NPC_AcceptDel"] if service else [], reads]


def _check_switch(case, rows):
    original, short = case["selected"], case["short"]["selected"]
    full_reads, short_reads = case["reads"], case["short"]["reads"]
    # The full-roster run and short-roster controls supply field-read counts.
    # Both earlier and later losses are independent measurements. A short
    # roster that no longer has any members selects a MESSAGE on reply 1.
    left = len(case["roster"])-1
    short_end = _expected(1, None, short, short_reads+3*left, twice=bool(left), service=bool(left))
    expected = [
        _expected(None, OFFER, original, full_reads, twice=True),
        [8, None, [], {}, "return", [], 0],
        _expected(4, FINAL, short, short_reads//2),
        _expected(4, FINAL, original, full_reads//2),
        short_end, short_end,
        _expected(1, None, original, full_reads+3*(left+1), twice=True, service=True)]
    require(serialize(rows) == serialize(expected), "changed branch or unverified service result")


def _check_name(state, tag, row):
    if tag in ("threshold","above","fifth"):
        expected = [None, None, [0], {}, LOOKUP, ["_NPC_ExChangeManEventCheck"], 7 if tag == "fifth" else 3]
    else:
        reads = dict(empty=0, below=12, other=4, opaque=8)[tag]
        expected = (_expected(None,[0,4,231],[2,1],reads,twice=True,message=True) if state.ids
                    else _expected(None,[0,12,234],[3,1],reads,twice=True))
    require(serialize(row) == serialize(expected), "unexpected name result or early selection")


PHASES = ("opening", "cancel_short", "decision_short", "decision_full",
          "confirm_early", "confirm_late", "confirm_restored")


def _package(cases, held, switches, names):
    entries = []
    for case, (rows, fingerprint) in zip(cases, switches, strict=True):
        _check_switch(case, rows)
        key = {k:case[k] for k in ("script","ordinal","group","section")}
        entries.append(dict(key, selected=case["selected"], short_selected=case["short"]["selected"],
                            scans=dict(zip(PHASES, rows, strict=True)), trace_sha256=fingerprint))
    controls = []
    for (state, tag, units), (row, fingerprint) in zip(
            [(s, tag, u) for s in (Start(),held) for tag,u in _rosters().items()], names, strict=True):
        _check_name(state, tag, row)
        controls.append(dict(script=KIKU, input=_post(state), roster=units, case=tag,
                             scan=row, trace_sha256=fingerprint))
    stops = Counter(r["scans"][label][4] for r in entries for label in PHASES[-3:])
    name_stops = Counter(r["scan"][4] for r in controls)
    require(stops == {decisions.STOP:78, "return":12} and name_stops == {LOOKUP:6, "return":8},
            "unreviewed stop count")
    summary = dict(sections=6, groups=len(entries), cancellations=len(entries),
                   static_short_same_header=sum(c["short"]["header"] == OFFER for c in cases),
                   decisions_after_change=len(entries), confirmations=sum(stops.values()),
                   confirmation_stops=dict(stops), name_controls=len(controls), name_stops=dict(name_stops))
    return dict(schema="stoneage.quest.request-roster-switch.r1", carrier_sha256=CARRIER,
                prior_blobs=[decisions.BLOB,decisions.prior.BLOB,requests.BLOB,messages.BLOB],
                columns=["reply","header","checks","returns","stop","pending","field_reads"],
                inputs_sha256=digest([[r["input"],r["roster"]] for r in cases]),
                entries=entries, controls=controls, summary=summary,
                limits=dict(real_name=False, service_result=False, field67_meaning=False, pet_transfer=False,
                            reward=False, native_roster=False, completion=False, player_write=False,
                            gameplay_enabled=False))


def collect(root=None):
    cases, held = _source(), _handoff()
    doc = _load(NAME, BLOB)
    if root is None:
        switches = [([r["scans"][k] for k in PHASES],r["trace_sha256"]) for r in doc["entries"]]
        controls = [(r["scan"],r["trace_sha256"]) for r in doc["controls"]]
    else:
        switches, controls = _measure(root,cases,held)
    result = _package(cases, held, switches, controls)
    require(serialize(result) == serialize(doc) and git_blob((serialize(result)+"\n").encode()) == BLOB,
            "roster comparison changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = collect(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
