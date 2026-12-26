"""Exact coverage of the fixed PC source catalogue. No gameplay or save API.

A selected group needs a witness for this section and group. A later, richer
input may add a witness, but cannot erase the baseline outcome. A stopped
service, an unresolved source, and a completed reply are different facts.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_coverage as accepts
from tools import stoneage_quest_request_cleanup as clean
from tools import stoneage_quest_request_condition_coverage as requests
from tools import stoneage_quest_request_message_alternates as alternates
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_keywords as keywords
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_message_index as messages
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_message_openings as ordinary
from tools import stoneage_quest_request_message_special as special
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key
from tools.stoneage_quest_request_probe import digest, sources
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "c4619c4e3f648013d58141f77bb37c71b93022e623746efd26339844a1017395"
TYPES = {"REQUEST": (81,92), "ACCEPT": (494,654), "MESSAGE": (769,1979), "CLEAN": (5,7)}
GROUP_STATUS = {"selected", "masked", "redirected", "no_match", "service_stop", "held"}
RESERVED = {"ACCEPT": {"time_stop": 9, "prior_dr": 5, "malformed": 1},
            "MESSAGE": {"time_stop": 1, "malformed": 4}}


def _source(catalogue, root=None):
    scripts = {r["path"]:r for r in catalogue["source_scripts"]}
    blocks = {_key(b):b for b in catalogue["source_event_blocks"]}
    require(len(blocks) == len(catalogue["source_event_blocks"]) == 1349 and
            len(scripts) == len(catalogue["source_scripts"]) == 295 and
            len({p for p,i in blocks}) == 294, "source cardinality")
    for (p,i), b in blocks.items():
        require(p in scripts and type(i) is int and i >= 0 and b["raw_type"] in TYPES
                and b["source_file_sha"] == scripts[p]["original_sha256"], "unbound source")
    if root is not None:
        _, raw = sources(Path(root).resolve(), scripts)
        _physical(raw, blocks)
    return blocks


def _physical(scripts, blocks):
    # Compare the observer's physical split to the source ordinal before
    # attributing a result. Two gaps and one repeated pair are intentional.
    seen, gaps, duplicate, shifted = set(), set(), set(), set()
    for p,script in scripts.items():
        parts = script.split(b"EventEnd")
        i = 0
        for a,part in enumerate(parts):
            fields = part.split(b"|")
            kinds = [v[5:] for v in fields if v.startswith(b"TYPE:")]
            events = [v[6:] for v in fields if v.startswith(b"EVENT:")]
            if not kinds and not events:
                if a+1 < len(parts):
                    gaps.add((p,a))
                continue
            k = p,i
            require(a+1 < len(parts) and k in blocks and kinds == [blocks[k]["raw_type"].encode("ascii")]
                    and len(events) == 1 and sha256(events[0]).hexdigest() ==
                    blocks[k]["condition_expression_decoded_cp950_UTF8_sha256"], "physical source mismatch")
            seen.add(k)
            if parts.count(part) > 1:
                duplicate.add(k)
            if a != i:
                shifted.add(k)
            i += 1
    expected_shift = {("extra/event/M_3000",i) for i in range(3,11)} | {("poru/boy01",i) for i in range(2,5)}
    require(seen == set(blocks) and gaps == {("extra/event/M_3000",3), ordinary.EXTRA}
            and duplicate == {(ordinary.DUPLICATE,2), (ordinary.DUPLICATE,3)}
            and shifted == expected_shift, "physical gaps or duplicates changed")


def _row(key, source, section, groups, unresolved=None, extra=()):
    return dict(script=key[0], ordinal=key[1], kind=source, section=section, groups=list(groups),
                unresolved=unresolved, additional_groups=sorted(extra))


def _requests():
    doc = requests.load_report()
    refs = requests.request_index()["requests"]
    resolved = requests._resolve(refs, doc["supplements"])
    witnessed = defaultdict(list)
    for (label,j,inverted,_,_), (selected,stop,*_) in zip(requests._cases(resolved),doc["observations"],strict=True):
        if not inverted and j:
            p, i = label.rsplit("#",1)
            require(selected == [int(i),j] and stop == "return", "unmatched request")
            witnessed[p,int(i)].append(j)
    for r in refs:
        k = r["path"], r["ordinal"]
        n = len(resolved[requests.anon._key(r)])
        require(witnessed[k] == list(range(1,n+1)), "request scope")
        yield _row(k, "REQUEST", r["section_sha256"], ["selected"]*n)


def _accepts():
    for r in accepts.report()["entries"]:
        yield _row((r["script"],r["ordinal"]), "ACCEPT", r["section"], r["groups"], r["hold"])


def _cleanup():
    for r in clean.report()["entries"]:
        k = r["script"], r["ordinal"]
        branches = set()
        for trial in r["cases"]:
            _, checks, results, header, stop, *_ = trial["phases"]["open"]
            j = trial["branch"]
            require(checks[-1] == k[1] and results[-1] == j and header == [0,12,237]
                    and stop == "return" and trial["phases"]["confirm"][4] == clean.CLEAR,
                    "CLEAN selection or stop")
            branches.add(j)
        require(branches == set(range(1,len(branches)+1)), "CLEAN branches")
        yield _row(k, "CLEAN", r["section"], ["selected"]*len(branches))


def _identity(r):
    return r["script"], r["ordinal"], r["group"]


def _message_evidence(table):
    for source in (ordinary.report(), long.report(), special.report()):
        for r in source["entries"]:
            yield _identity(r), r["section"], r["status"], False
    for r in credits.load_report()["entries"]:
        better = bool(r["preloaded"])
        if better:
            require(r["status"] == "redirected" and r["preloaded"]["status"] == "selected"
                    and r["preloaded"]["selected"] == [r["ordinal"],r["group"]], "credit contrast")
        yield _identity(r), r["section"], r["status"], better

    marked = defaultdict(dict)
    for r in flags.report()["entries"]:
        marked[_identity(r)][r["case"]] = r
    for k, trials in marked.items():
        r = trials["base"]
        selected = r["selected"] == list(k[1:])
        better = any(x["selected"] == list(k[1:]) for tag,x in trials.items() if tag in ("item", "ended22"))
        status = "selected" if selected else "service_stop" if r["stop"] == "_rand" else "redirected"
        yield k, r["section"], status, better

    for r in table:
        if not r["declared_debit"]:
            continue
        for j, tag, outcome, i, g in r["debit_evidence"]:
            if tag != "primary":
                continue
            k = r["script"], r["ordinal"], j
            if outcome == "skipped":
                require(r["keyword"] and i != k[1], "missing keyword baseline")
                status = "redirected"
            else:
                require((i,g) == k[1:] and not r["keyword"] and outcome in
                        ("service","removed","reasserted","retained"), "debit ownership")
                status = "service_stop" if outcome == "service" else "selected"
            yield k, r["section"], status, False


def _message_rows(table, evidence, supplements):
    refs = {(r["script"],r["ordinal"]):r for r in table}
    require(len(refs) == len(table) == 769, "message denominator")
    seen, better = {}, set()
    for k, section, status, more in evidence:
        require(k[:2] in refs and k not in seen, "unexpected or duplicated message")
        r = refs[k[:2]]
        require(section == r["section"] and status in GROUP_STATUS, "stale message evidence")
        if r["syntax"] == "parsed":
            require(type(k[2]) is int and 1 <= k[2] <= len(r["group_sizes"]), "unknown message group")
        else:
            require(k[2] is None and not more and status == ("held" if r["syntax"] == "malformed"
                    else "service_stop"), "inferred message group")
        seen[k] = status
        if more:
            require(status == "redirected", "additional observation already counted")
            better.add(k)
    tested = set()
    for k, section, selected, status, source in supplements:
        require(k in seen and k not in tested and seen[k] == "redirected" and k not in better
                and status in GROUP_STATUS and refs[k[:2]]["section"] == section, "supplement scope")
        r = refs[k[:2]]
        require((source == "word" and r["keyword"] and r["declared_debit"]) or
                (source == "alternate" and r["group"] == "no_item_operation" and not r["keyword"]),
                "wrong supplement owner")
        if status == "selected":
            require(selected == list(k[1:]), "supplement did not select target")
            better.add(k)
        tested.add(k)
    for k,r in refs.items():
        groups = []
        extra = []
        hold = None
        if r["syntax"] == "parsed":
            for j in range(1,len(r["group_sizes"])+1):
                require((*k,j) in seen, "missing message group")
                groups.append(seen[(*k,j)])
                if (*k,j) in better:
                    extra.append(j)
        else:
            require((*k,None) in seen, "missing unresolved condition")
            hold = "time_stop" if r["syntax"] == "time" else "malformed"
        yield _row(k, "MESSAGE", r["section"], groups, hold, extra)


def _validate(blocks, rows):
    require(len(rows) == len(blocks) == 1349, "catalogue not covered")
    seen = set()
    for r in rows:
        k = r["script"], r["ordinal"]
        require(type(k[1]) is int and k in blocks and k not in seen, "duplicate or unknown ordinal")
        b = blocks[k]
        require(b["raw_type"] == r["kind"] and b["source_section_decoded_cp950_normalized_UTF8_sha256"]
                == r["section"], "section identity")
        seen.add(k)
        groups, extra = r["groups"], r["additional_groups"]
        require(bool(groups) != bool(r["unresolved"]) and set(groups) <= GROUP_STATUS
                and (not r["unresolved"] or r["unresolved"] in RESERVED.get(r["kind"], {})),
                "conditional coverage")
        require(all(type(i) is int and 1 <= i <= len(groups) and groups[i-1] == "redirected" for i in extra)
                and len(extra) == len(set(extra)) and (not extra or r["kind"] == "MESSAGE"),
                "invalid additional selection")
    require(seen == set(blocks), "missing source")
    return sorted(rows, key=lambda r: (r["script"], r["ordinal"]))


def _counts(rows):
    groups = Counter(g for r in rows for g in r["groups"])
    holds = Counter(r["unresolved"] for r in rows if r["unresolved"])
    baseline = sum("selected" in r["groups"] for r in rows)
    witnessed = [r["groups"].count("selected")+len(r["additional_groups"]) for r in rows]
    full = sum(n > 0 and n == len(r["groups"]) for n,r in zip(witnessed,rows))
    return dict(sections=len(rows), parsed=len(rows)-sum(holds.values()), groups=sum(groups.values()),
                baseline_sections=baseline, baseline_groups=dict(groups), unresolved=dict(holds),
                additional_groups=sum(len(r["additional_groups"]) for r in rows),
                selected_groups=sum(witnessed), selected_sections=sum(n > 0 for n in witnessed),
                all_groups_selected=full, partially_selected=sum(n > 0 for n in witnessed)-full,
                no_group_selected=sum(n == 0 for n in witnessed)-sum(holds.values()))


def _build(blocks, rows):
    entries = _validate(blocks, rows)
    parts = {label:_counts([r for r in entries if r["kind"] == label]) for label in TYPES}
    require(all((part["sections"],part["groups"]) == TYPES[label] and
                part["unresolved"] == RESERVED.get(label,{}) for label,part in parts.items()), "wrong denominators")
    totals = _counts(entries)
    require(totals["groups"] == 2732 and totals["parsed"] == 1329 and
            totals["baseline_groups"]["selected"] == 2261 and
            totals["selected_groups"] == totals["baseline_groups"]["selected"]+totals["additional_groups"],
            "aggregate mismatch")
    return dict(schema="stoneage.quest.request-event-coverage.r1", carrier=CARRIER, catalogue_blob=CATALOGUE_BLOB,
                scripts=295, scripts_with_sections=294, summary=totals, by_type=parts, entries=entries,
                entries_sha256=digest(entries),
                limits=dict(all_conditions=False, confirmed_delivery=False, live_service=False, active_battle=False,
                            native_flag_clear=False, real_route=False, production_save=False, release=False))


def _supplements():
    original = {_identity(r) for r in ordinary.report()["entries"] if r["status"] == "redirected"}
    words = keywords.report()["entries"]
    alts = alternates.report()["entries"]
    require(len(original) == len(alts) == 52 and original == {_identity(r) for r in alts}
            and len(words) == 48, "supplement coverage")
    for label, records in (("word",words),("alternate",alts)):
        for r in records:
            yield _identity(r), r["section"], r["selected"], r["status"], label


def _assemble(root=None):
    blocks = _source(frozen_catalogue(), root)
    _, table = messages.collect()
    msg = list(_message_rows(table, _message_evidence(table), _supplements()))
    rows = [*_requests(), *_accepts(), *_cleanup(), *msg]
    return _build(blocks, rows)


def gaps(doc):
    """List only outstanding groups, retaining each unresolved section once."""
    require(doc["entries_sha256"] == digest(doc["entries"]) == ROWS_SHA256 and
            doc["summary"] == _counts(doc["entries"]), "unverified input")
    result = []
    for r in doc["entries"]:
        missing = [[i, outcome] for i, outcome in enumerate(r["groups"], 1)
                   if outcome != "selected" and i not in r["additional_groups"]]
        if r["unresolved"] or missing:
            result.append(dict(script=r["script"], ordinal=r["ordinal"], kind=r["kind"], section=r["section"],
                               missing=missing, unresolved=r["unresolved"]))
    reasons = Counter(status for r in result for _, status in r["missing"])
    require(sum(reasons.values())+doc["summary"]["selected_groups"] == doc["summary"]["groups"],
            "missing or duplicated group")
    return dict(sections=len(result), groups=sum(reasons.values()), reasons=dict(reasons),
                unresolved=doc["summary"]["unresolved"], entries=result)


def report(root=None):
    doc = _assemble(root)
    require(doc["entries_sha256"] == ROWS_SHA256, "changed witness map")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, help="also check all pinned files and the original physical split")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--details", action="store_true")
    output.add_argument("--gaps", action="store_true")
    args = parser.parse_args()
    result = report(args.root)
    if args.gaps:
        result = gaps(result)
    elif not args.details:
        result.pop("entries")
    print(serialize(result))
