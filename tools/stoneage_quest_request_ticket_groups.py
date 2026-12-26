"""Separate the five verified level witnesses from fifteen unresolved DR terms.

Only the unmodified ticket parameter is eligible. The structural view counts
source positions, never a new sale, free ticket, actor field or DR meaning.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_exchange_ticket as ticket
from tools import stoneage_quest_exchange_ticket_probe as trial
from tools import stoneage_quest_request_minus_exceptions as earlier
from tools import stoneage_quest_request_time_windows as clocks
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-TICKET-GROUPS-20261226.json"
BLOB = "bcd5d6cef7e0f050f29d705a2581b226e44bf4f4"
GAPS = "8e571c93b2bf15abd9f7d84e8f1cdcefe3cd70fe13a178f09c88537ce62b834d"
LEVELS = (1,9,10,11,12)
TERMS = (("LV","<",11),("DR","<",11),("DR","=",77),("DR","=",777))


def _sources():
    entries = [r for r in earlier.report()["entries"] if r["status"] == "prior_dr"]
    original = ticket.load_report()
    ticket.verify(original)
    windows = {w["path"]:w["conditions"] for w in original["windows"] if w["conditions"]}
    text = ",".join(f"{op}{cmp}{value}" for op,cmp,value in TERMS).encode("ascii")
    require(text == trial.ORIGINAL and len(entries) == len(windows) == 5
            and {(r["script"],r["ordinal"]) for r in entries} == earlier.index.DR_KEYS
            and {(p,0) for p in windows} == earlier.index.DR_KEYS
            and all(r["condition"] == sha256(text).hexdigest() for r in entries),
            "ticket expression identity")
    return entries,windows


def _measure(root, entries):
    raw,scripts = sources(Path(root),[r["script"] for r in entries])
    probe = trial.TicketProbe(raw,symbols(raw))
    observed = []
    for r in entries:
        script = scripts[r["script"]]
        key = b"EVENT:" + trial.ORIGINAL + b"|"
        require(script.count(key) == 1 and script.split(b"EventEnd")[0].count(key) == 1,
                "unexpected ticket condition location")
        # The same input as the pinned ticket probe. No substituted conditions.
        for level in LEVELS:
            observed.append(trial.condition(probe,script,level,trial.ORIGINAL))
    return observed


def _join(entries,windows,observed):
    rows = []
    require(len(observed) == len(entries)*len(LEVELS) == 25, "ticket controls")
    for i,entry in enumerate(entries):
        p = entry["script"]
        old = windows[p]
        samples = []
        for j,level in enumerate(LEVELS):
            trace = observed[i*len(LEVELS)+j]
            if level in (10,11,12):
                require(serialize(trace) == serialize(old[f"original-{level}"]), "prior ticket trace")
            if level <= 10:
                expected = [[[[11],[8],1,1]],1,[0,1],[]]
            else:
                comparisons = [[[11],[8],1,0]]+[[[n],[],1,0] for n in (11,77,777)]
                expected = [comparisons,-1,[2,1],[3*level]]
            require(serialize(trace) == serialize(expected), "changed condition read, result or price")
            samples.append(dict(level=level,checked=len(trace[0]),first=trace[1],selected=trace[2],
                                prices=trace[3]))
        rows.append(dict(script=p,ordinal=0,section=entry["section"],condition=entry["condition"],
                         witnessed=[1],unresolved=[2,3,4],samples=samples))
    summary = dict(sections=len(rows),source_groups=len(TERMS)*len(rows),witnessed_groups=len(rows),
                   unresolved_dr=3*len(rows),controls=len(observed),
                   first_group_hits=sum(t[1] == 1 for t in observed),
                   other_section_hits=sum(t[2] == [2,1] for t in observed))
    doc = dict(schema="stoneage.quest.request-ticket-groups.r1",carrier=CARRIER,
               prior=[ticket.BLOB,earlier.BLOB],terms=TERMS,levels=LEVELS,
               actor=dict(gold=36,items=[2521]),observations=observed,summary=summary,
               entries_sha256=digest(rows),limits=dict(dr_meaning=False,dr_value=False,
               dr_unreachable=False,new_admission=False,transfer=False,player_write=False,
               native_eligibility=False,gameplay_enabled=False))
    return doc,rows


def collect(root=None):
    pinned = _load(NAME,BLOB)
    entries,windows = _sources()
    obs = pinned["observations"] if root is None else _measure(root,entries)
    doc,rows = _join(entries,windows,obs)
    require(serialize(doc) == serialize(pinned) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "changed ticket group receipt")
    return doc,rows


def reconcile(previous, rows):
    # Preserve the time-window baseline, including its unparsed DR sections.
    # This separate denominator describes ordered groups in the source only.
    s = previous["summary"]
    require(previous["receipt"] == clocks.BLOB and digest(previous["entries"]) == GAPS
            and s == dict(sections=1349,parsed=1339,groups=2742,selected_groups=2373,
                selected_sections=1304,fully_selected_sections=1263,remaining_sections=86,
                remaining_groups=369,unparsed=dict(prior_dr=5,malformed=5)), "changed prior census")
    require(digest(rows) == _load(NAME,BLOB)["entries_sha256"], "unverified source witnesses")
    refs = {(r["script"],r["ordinal"]):r for r in rows}
    remaining = []
    for item in previous["entries"]:
        if item["unresolved"] == "prior_dr":
            ref = refs.pop((item["script"],item["ordinal"]))
            require(ref["section"] == item["section"] and not item["findings"]
                    and ref["witnessed"] == [1] and ref["unresolved"] == [2,3,4],
                    "wrong new group binding")
            item = dict(item,unresolved=None,findings=[
                dict(group=j,prior="prior_dr",outcome="unresolved_dr",reason="unverified_dr",
                     selected=None) for j in ref["unresolved"]])
        remaining.append(item)
    reasons = Counter(f["outcome"] for r in remaining for f in r["findings"])
    require(not refs and len(remaining) == 86 and reasons == dict(redirected=338,masked=23,
            service_stop=8,unresolved_dr=15), "changed remaining groups")
    summary = dict(sections=s["sections"], structured_sections=s["parsed"]+len(rows),
                   source_groups=s["groups"]+len(TERMS)*len(rows),
                   selected_groups=s["selected_groups"]+len(rows),
                   selected_sections=s["selected_sections"]+len(rows),
                   fully_selected_sections=s["fully_selected_sections"],
                   remaining_sections=len(remaining), remaining_groups=sum(reasons.values()),
                   reasons=dict(reasons), malformed=sum(r["unresolved"]=="malformed" for r in remaining))
    require(summary["source_groups"] - summary["selected_groups"] == summary["remaining_groups"]
            and summary["structured_sections"] + summary["malformed"] == summary["sections"],
            "inconsistent structural totals")
    return dict(schema="stoneage.quest.request-ticket-coverage.r1",previous_entries=GAPS,
                receipt=BLOB,summary=summary,entries=remaining)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--gaps",action="store_true")
    view.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc,rows = collect(args.root)
    if args.gaps:
        from tools import stoneage_quest_request_event_review as review
        print(serialize(reconcile(clocks.reconcile(review.report(),clocks.collect()[1]),rows)))
    else:
        print(serialize(doc if args.root else rows if args.details else doc["summary"]))
