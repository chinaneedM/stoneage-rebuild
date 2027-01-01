"""Keep the actual selection of a redirected opening distinct from the missed group."""
import argparse
from collections import Counter
from copy import deepcopy
import re

from tools import stoneage_quest_ordinary_evidence as ordinary
from tools import stoneage_quest_remaining_evidence as prior
from tools import stoneage_quest_station_redirect_inputs as redirected
from tools import stoneage_quest_station_two_team_inputs as other
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

REDIRECT = "STONEAGE-QUEST-REDIRECT-REPLIES-20270101.json"
REDIRECT_PIN = "d0254192397804d9cdb959cfa9e064a1ac8ffafd"
TEAM = "STONEAGE-QUEST-OTHER-ROSTER-20270101.json"
TEAM_PIN = "ce334306b95c5731b808f8b9e488290161acbf6d"


def _check(receipt, kind, indices):
    records = receipt["records"]
    require(receipt["schema"] == f"stoneage.quest.{kind}.r1" and receipt["repeat"] == 2
            and receipt["rows"] == len(records) == len(indices) and receipt["sha256"] == digest(records)
            and receipt["player_write"] is False and [r[0] for r in records] == indices,
            "unverified trial order or receipt")
    return records


def _ordinary_reply(ref, yes, no):
    ordinary._check_flow(ref,yes,4)
    ordinary._check_flow(ref,no,8)
    effects = ordinary._effects(ref["before"],yes)
    return dict(status="returned", effects=effects, confirm=digest(yes), decline=digest(no))


def _redirects(receipt):
    cases = redirected.targets()[0]
    different = [i for i,(e,_) in cases.items() if not e["actual"]["same_input"]]
    records = _check(receipt,"redirect-inputs",different)
    require(receipt["intended_selection"] is False and receipt["inputs"] == redirected.PIN,
            "incorrect intended ownership")
    observed = {r[0]:r[1:] for r in records}
    normal = {r["index"]:r for r in ordinary.report()["entries"]}
    stops = {r["index"]:r for r in prior.prior.report()["entries"]}
    out = []
    for i,(entry,(ref,_,scan,_)) in cases.items():
        j = ref["index"]
        actual = normal[j] if j in normal else stops[j]
        require(actual["section"] == ref["section"] and actual["group"] == ref["group"]
                and (ref["before"] == actual["before"]) == entry["actual"]["same_input"],
                "wrong response anchor")
        if i in observed:
            target, address, yes, no = observed[i]
            require(target == j and address == digest([entry["section"],ref["section"],ref["before"],scan])
                    and j in normal, "wrong redirected input")
            detail = _ordinary_reply(ref,yes,no)
            source = "redirect"
        elif j in normal:
            detail = _ordinary_reply(ref,*actual["responses"])
            source = "ordinary"
        else:
            detail = dict(status="service_stop",stop=actual["stop"],prefix=digest(actual["results"]["ordinary"]))
            source = "transfer"
        out.append(dict(index=i,script=entry["script"], ordinal=entry["ordinal"],group=entry["group"],
                        section=entry["section"],before=ref["before"],actual=j,selected=entry["selected"],
                        selected_section=ref["section"],source=source,reference=digest(actual),**detail))
    return out


def _team_trace(ref, scans, reads):
    checks = list(range(ref["ordinal"]+1))
    values = [-1]*ref["ordinal"]+[1]
    key = "ExChangeManEventCheck"
    calls = {key:values*2,"ItemFullCheck":[1],"EventFile":[1]}
    other.check_path(ref,scans)
    expected = [[None,checks*2,{key:values*2},ref["header"],"return",[],[],[]],
                [8,[],{},None,"return",[],[],[]]]
    for offset in range(len(scans)-3):
        header = other.decisions.FINAL if offset==len(scans)-4 else [0,32,430]
        expected.append([32 if offset else 4,checks,{key:values},header,"return",[],[],[]])
    expected.append([1,checks*2,calls,None,other.decisions.TEAM,[],[],[]])
    require(re.fullmatch("[0-9a-f]{64}",reads) and serialize(scans)==serialize(expected),
            "unexpected team response or effects")
    return dict(stop=scans[-1][4],trace=digest(scans),reads=reads,page_turns=len(scans)-4)


def _teams(receipt):
    refs = other.targets()
    rows = _check(receipt,"other-roster-inputs",list(refs))
    require(receipt["service_return"] is False, "unverified team return")
    result = []
    for i,address,scans,reads in rows:
        ref = refs[i]
        require(address == digest(ref), "different original refusal")
        keys = ("index","script","ordinal","group","number","section","before","roster")
        result.append(dict(**{k:ref[k] for k in keys},status="service_stop",reference=address,
                           **_team_trace(ref,scans,reads)))
    return result


def _overlay(groups, redirects, teams):
    result = deepcopy(groups)
    owners = {(r["script"],r["ordinal"],g["group"]):(r,g)
              for r in result if r["role"] == "ACCEPT" for g in r["groups"]}
    for row in redirects + teams:
        owner, g = owners[row["script"],row["ordinal"],row["group"]]
        require(owner["section"] == row["section"] and "alternative" not in g,
                "foreign or repeated target")
        if "actual" in row:
            actual, selected = owners[row["script"],*row["selected"]]
            require(owner["number"] == actual["number"] == -1 and g["status"] == "redirected"
                    and row["selected_section"] == actual["section"] and selected["status"] == row["status"],
                    "redirect cannot stand for intended result")
        else:
            require(owner["number"] == row["number"] and g["status"] == "declined"
                    and row["status"] == "service_stop", "wrong team owner")
            g["status"] = row["status"]
        g["alternative"] = dict(index=row["index"],trace=digest(row))
    return result


def report():
    previous = prior.report()
    first, second = _load(REDIRECT,REDIRECT_PIN), _load(TEAM,TEAM_PIN)
    require(all(first[k] == second[k] for k in ("commit","run","job")), "different evidence run")
    redirects, teams = _redirects(first), _teams(second)
    groups = _overlay(previous["groups"],redirects,teams)
    require(digest(previous["groups"]) == previous["coverage_sha256"], "altered source data")
    summary = dict(redirects=len(redirects),teams=len(teams),targets=len({r["actual"] for r in redirects}),
                   sources=dict(Counter(r["source"] for r in redirects)),
                   outcomes=dict(Counter(r["status"] for r in redirects)))
    return dict(schema="stoneage.quest.redirect-evidence.r1",summary=summary,
                sources=dict(redirect=REDIRECT_PIN,team=TEAM_PIN,previous=previous["coverage_sha256"]),
                redirects=redirects,teams=teams,sha256=digest([redirects,teams]),groups=groups,
                coverage=prior.quotes.currency.current.summary(groups),coverage_sha256=digest(groups),
                limits=dict(player_write=False,service_return=False,intended_selection=False,live_route=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--redirect",type=int)
    selection.add_argument("--team",type=int)
    args = parser.parse_args()
    doc = report()
    out = {k:v for k,v in doc.items() if k not in ("redirects","teams","groups")}
    for key,arg in (("redirects",args.redirect),("teams",args.team)):
        if arg is not None:
            out["entry"] = next((r for r in doc[key] if r["index"] == arg),None)
            if out["entry"] is None:
                parser.error("no input at this address")
    print(serialize(out))
