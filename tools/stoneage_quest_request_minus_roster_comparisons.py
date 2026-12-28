"""Compare the two archived first windows for each MINUS-ROSTER position.

An input includes the script, five actor fields and the ordered roster.
A reply reference belongs only to the full opening. The shortened opening
is a separate trial, even when it selects another listed group.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_minus_roster as openings
from tools import stoneage_quest_request_roster_debits as debits
from tools import stoneage_quest_request_roster_switch as switches
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_uncertain as regional
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _ref(source, position, raw):
    return dict(source=source.NAME, blob=source.BLOB, position=position, trace=digest(raw))


def _key(row):
    return row["script"], row["ordinal"], row["group"]


def _signature(row, short=False):
    return [row["script"], row["input"], row["roster"][:-1] if short else row["roster"]]


def _window(row):
    return [row[k] for k in ("selected", "physical_selected", "header", "reads", "stop")]


def _target(row, rows, positions, blocks):
    short = row["short"]
    if short["status"] == "no_match":
        return None
    key = row["script"], *short["selected"]
    block = blocks[key[:2]]
    index = positions.get(key)
    result = dict(type=block["raw_type"], section=block[decisions.SECTION], number=block["event_number"],
                  primary_index=index, same_input=None, differences=None)
    if index is None:
        return result
    peer = rows[index]
    require(peer["section"] == result["section"] and peer["status"] == "selected"
            and _same(_window(short), _window(peer)), "different target observation")
    fields = ("slots", "now", "end", "level", "field17", "roster")
    before = [*row["input"], row["roster"][:-1]]
    other = [*peer["input"], peer["roster"]]
    diffs = [k for k,x,y in zip(fields,before,other,strict=True) if not _same(x,y)]
    require(diffs in ([], ["slots"]), "different shortened roster or actor fields")
    return dict(result, same_input=not diffs, differences=diffs)


def _debit_refs(rows, doc):
    cases = [r for r in rows if r["script"] in debits.PATHS and r["ordinal"] in (0,1)]
    inputs = [[r[k] for k in ("script","ordinal","group","input","roster")] for r in cases]
    require(digest(inputs) == doc["inputs_sha256"] and openings.BLOB in doc["prior_blobs"]
            and _same(debits._validate(cases, doc["entries"]), doc["summary"]), "different debit inputs or observations")
    for i,(row,trial) in enumerate(zip(cases,doc["entries"],strict=True)):
        first, last = trial["opening"], trial["confirm"]
        require(_same([first["selected"], first["header"]], [row["selected"],row["header"]])
                and _same(last["selected"], row["physical_selected"]), "different debit group")
        yield _key(row), dict(_ref(debits, ["entries",i], trial), scope="confirmation_stop", stop=last["stop"])


def _service_refs(by_key, doc, records):
    for i,(trial,record) in enumerate(zip(doc["trials"],records,strict=True)):
        if record["source"] != "roster":
            continue
        decisions.check_observation(record, position=i)
        key = _key(record)
        require(key in by_key, "missing full roster input")
        row = by_key[key]
        require(all(_same(record[k], row[k]) for k in ("section","roster","header"))
                and _same(record["before"], row["input"]) and _same(trial, [record["scans"], record["reads_sha256"]])
                and record["status"] == "team_stop" and record["stop"] == decisions.TEAM
                and _same([x[0] for x in trial[0]], [None,8,4,1]), "different service input or decision")
        for scan in (trial[0][0],trial[0][2],trial[0][3]):
            selected = [scan[1][-1],scan[2]["ExChangeManEventCheck"][-1]]
            require(_same(selected, row["physical_selected"]), "different service group")
        yield key, dict(_ref(decisions, ["trials",i], trial), scope="confirmation_stop", stop=record["stop"])


def _regional(row, doc):
    # The archived 'post' is the unchanged opening state. Only 'both' is
    # the ordered full input. 'reverse' also declines on another input.
    teams = doc["roster_inputs"]["223"]
    trials = doc["observations"]["offers35"]["223"]
    require(_same(doc["sources"]["predicates"][2][:4], [row["script"],row["ordinal"],-1,"ACCEPT"])
            and _same(row["input"], [[],[35],[],1,20]), "different regional opening")
    refs = []
    for tag, window in (("both",row), ("left",row["short"])):
        raw = trials[tag]
        expected = row["roster"] if tag == "both" else row["roster"][:-1]
        require(_same(teams[tag], expected) and _same(raw, dict(selected=window["selected"],
                header=window["header"], declined=tag == "both", post=row["input"])), "different regional control")
        refs.append(_ref(regional, ["observations","offers35","223",tag], raw))
    return dict(refs[0], scope="decline_only", stop=None), refs[1]


def _names(row, controls):
    refs = []
    for short in (False, True):
        target = _signature(row,short)
        matches = [(i,r) for i,r in enumerate(controls) if _same(_signature(r),target)]
        require(len(matches) == 1, "missing or duplicate name input")
        i, control = matches[0]
        scan = control["scan"]
        if short:
            alt = row["short"]
            require(control["case"] == "empty" and _same(scan, [None,alt["header"],[0,1,2,3]*2,
                    {"ExChangeManEventCheck":[-1,-1,-1,1]*2},alt["stop"],[],alt["reads"]])
                    and _same(alt["selected"], [3,1]), "different empty roster control")
        else:
            require(control["case"] == "threshold" and row["selected"] is row["header"] is None
                    and _same(scan, [None,None,[0],{},row["stop"],["_NPC_ExChangeManEventCheck"],row["reads"]]),
                    "unverified name interruption")
        refs.append(_ref(switches, ["controls",i], control))
    return dict(primary=refs[0], short=refs[1])


def _join(rows, debit_doc, service_doc, records, region, names):
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    pos = {_key(r):i for i,r in enumerate(rows)}
    by_key = {_key(r):r for r in rows}
    require(len(rows) == len(pos) == 75, "duplicate or missing primary group")
    refs = dict(_debit_refs(rows,debit_doc))
    for key, ref in _service_refs(by_key,service_doc,records):
        require(key not in refs, "overlapping service evidence")
        refs[key] = ref
    regional_key = regional.PET, 2, 1
    require(len(refs) == 38 and regional_key in by_key and regional_key not in refs, "different confirmation scope")
    refs[regional_key], left = _regional(by_key[regional_key],region)
    primary, short = defaultdict(list), defaultdict(list)
    for i,r in enumerate(rows):
        openings._check_window(_key(r),r)
        openings._check_window(_key(r),r["short"])
        primary[digest(_signature(r))].append(i)
        short[digest(_signature(r,True))].append(i)
    entries = []
    for i,r in enumerate(rows):
        key = _key(r)
        first, second = digest(_signature(r)), digest(_signature(r,True))
        target = _target(r,rows,pos,blocks)
        peer = [target["primary_index"]] if target and target["same_input"] else []
        require(primary.get(second,[]) == peer
                and all(_same(_window(r), _window(rows[n])) for n in primary[first])
                and all(_same(_window(r["short"]), _window(rows[n]["short"])) for n in short[second]),
                "equal inputs with different selections or read counts")
        controls = {}
        if r["status"] == "service_stop":
            controls = _names(r,names["controls"])
        elif key == regional_key:
            controls = dict(short=left)
        entries.append(dict(r, **_ref(openings, ["entries",i], r), index=i, input_trace=first,
                            short_input_trace=second, primary_indices=primary[first], short_indices=short[second],
                            short_target=target, reply_reference=refs.pop(key,None), controls=controls))
    require(not refs, "unused reply reference")
    return entries


def _summary(rows):
    primary = {r["input_trace"] for r in rows}
    short = {r["short_input_trace"] for r in rows}
    targets = [r["short_target"] for r in rows if r["short_target"]]
    external = Counter(t["type"] for t in targets if t["primary_index"] is None)
    scope = Counter(r["reply_reference"]["scope"] if r["reply_reference"] else
                    "opening_only" if r["status"] == "selected" else "interrupted" for r in rows)
    return dict(groups=len(rows), sections=len({_key(r)[:2] for r in rows}), primary_inputs=len(primary),
                short_inputs=len(short), shared_inputs=len(primary & short), distinct_inputs=len(primary | short),
                short_no_match=len(rows)-len(targets), short_redirected=len(targets),
                same_input=sum(t["same_input"] is True for t in targets),
                different_slots=sum(t["differences"] == ["slots"] for t in targets), external_targets=dict(external),
                remapped=[r["index"] for r in rows if r["physical_selected"] != r["selected"]],
                interrupted=[r["index"] for r in rows if r["status"] == "service_stop"], evidence=dict(scope))


@cache
def _public():
    rows = openings.load_report()["entries"]
    entries = _join(rows, _load(debits.NAME,debits.BLOB), *decisions.collect(),
                    _load(regional.NAME,regional.BLOB), _load(switches.NAME,switches.BLOB))
    return serialize(dict(schema="stoneage.quest.request-minus-roster-comparisons.r1",
                          sources={m.NAME:m.BLOB for m in (openings,debits,decisions,regional,switches)},
                          summary=_summary(entries), entries=entries, sha256=digest(entries),
                          limits=dict(new_trials=False, new_replies=False, service_return=False,
                                      roster_write=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a MINUS-ROSTER position")
    return doc["entries"][index]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k:data[k] for k in ("summary","sha256")}))
