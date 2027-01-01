"""Bind quoted offers and roster controls to the original condition groups."""
import argparse
from collections import Counter
from copy import deepcopy

from tools import stoneage_quest_station_quoted_fees as quotes
from tools import stoneage_quest_station_roster_inputs as rosters
from tools import stoneage_quest_transfer_evidence as prior
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

QUOTES = "STONEAGE-QUEST-QUOTED-FEES-20270101.json"
QUOTE_PIN = "d32e785f091f0955bf3d48788882358fd6d3ad6d"
ROSTERS = "STONEAGE-QUEST-ROSTER-PREFIXES-20270101.json"
ROSTER_PIN = "97a2a19c8eb40c3dde132b5fca4f15cc307019d0"


def _records(receipt, targets, kind, pin):
    rows = receipt["records"]
    require(receipt["schema"] == f"stoneage.quest.{kind}.r1" and receipt["inputs"] == pin
            and receipt["repeat"] == 2 and receipt["rows"] == len(rows) == len(targets)
            and receipt["sha256"] == digest(rows) and receipt["player_write"] is False
            and [r[0] for r in rows] == list(targets), "changed receipt or address")
    return rows


def _quotes(doc):
    targets = quotes.targets()[0]
    rows = _records(doc,targets,"quoted-fees",quotes.PIN)
    require(doc["live_wallet"] is False, "different wallet")
    result = []
    for i,identity,yes,no in rows:
        ref, _, scan, src = targets[i]
        price, = ref["display"]
        initial, before = ref["fixture_gold"], ref["before"]
        selected = ref["physical_selected"]
        require(identity == digest([src["trace"],before,scan,initial]) and initial == 99
                and src["section"] == ref["section"] and src["multiplier"]*before[3] == price,
                "different quote address")
        for trial,option in ((yes,4),(no,8)):
            require(trial["headers"][0] == [12,235] and trial["replies"][0] == option
                    and trial["selected"][0] == selected and trial["balances"][0] == [[price],[],initial],
                    "different offer")
        decision = ([1,430],1)
        refused = prior.previous._wallet(no,initial,-price,decision)
        require(not refused["change"] and no["post"] == before and no["selected"] == [selected,None]
                and not any(no[k] for k in ("cleared","requested","inserted","changes")), "changed decline")
        funds = prior.previous._wallet(yes,initial,-price,decision)
        keys = ("selected","headers","replies","changes","cleared","requested","inserted","post")
        effects = quotes.currency.current.ordinary._effects(before,[*(yes[k] for k in keys),None])
        require(yes["selected"][:3] == [selected]*3 and yes["headers"][:2] == [[12,235],[1,430]]
                and yes["replies"][:2] == [4,1] and not effects["removed"], "wrong confirmation target")
        if funds["change"]:
            require(funds["written_at"] == 2 and yes["balances"][2:] == [[[price],[initial-price],initial-price]]
                    and yes["requested"] == ref["item_refs"] and yes["inserted"] == [5]
                    and yes["changes"] == [[2,[["create"],["insert"]]]], "different paid outcome")
        else:
            require(yes["selected"][3:] == [None] and yes["headers"][2:] == [[1,231]]
                    and yes["replies"][2:] == [1] and yes["post"] == before
                    and not any(yes[k] for k in ("changes","requested","inserted")), "unverified unpaid outcome")
        result.append(dict(index=i, script=ref["script"], ordinal=ref["ordinal"], group=ref["group"],
                section=ref["section"], before=before, price=price, item=ref["item_refs"][0],
                funds=funds, effects=effects, answer=digest(yes), refusal=digest(no), status="returned"))
    return result


def _rosters(doc):
    targets = rosters.targets()
    rows = _records(doc,targets,"roster-inputs",rosters.PIN)
    require(doc["service_return"] is False, "unexpected service return")
    result = []
    for i,identity,trace in rows:
        ref = targets[i]
        selection = ref["physical_selected"]
        require(identity == digest(ref) and trace["offer"] == dict(reply=None,selected=selection,
                header=ref["header"],stop="return"), "different roster offer")
        if i == 36:
            require("final" not in trace and "decline" not in trace and trace["notice"]["reply"] == 1
                    and trace["notice"]["stop"] == "return" and trace["notice"]["header"] is None,
                    "notice promoted to decision")
            status, stop = "notice", None
        else:
            final = trace["final"]
            require(trace["decline"] == dict(reply=8,selected=None,header=None,stop="return")
                    and trace["decision"] == dict(reply=4,selected=selection,header=[0,1,430],stop="return")
                    and final["reply"] == 1 and final["stop"] == rosters.checks.STOP and final["selected"] == selection
                    and "post" not in final, "unverified service boundary")
            checks = final["checks"]
            half = checks[:len(checks)//2]
            require(half and half == sorted(set(half)) and half[-1] == selection[0] and checks == half*2
                    and final["returns"] == dict(ExChangeManEventCheck=([-1]*(len(half)-1)+[selection[1]])*2,
                                                EventFile=[selection[1]],ItemFullCheck=[1])
                    and final["pending"] == ["_NPC_AcceptDel"]
                    and not any(final[k] for k in ("cleared","ops","retired")), "unexpected pre-service effect")
            status, stop = "service_stop", final["stop"]
        result.append(dict(index=i, script=ref["script"], ordinal=ref["ordinal"], group=ref["group"],
                section=ref["section"], before=ref["input"], roster=ref["roster"], selected=selection,
                status=status, stop=stop, trace=digest(trace)))
    return result


def _overlay(previous, priced, teams):
    out = deepcopy(previous)
    owners = {(r["script"],r["ordinal"]):r for r in out if r["role"] == "ACCEPT" and r["number"] == -1}
    for source,rows in (("quote",priced),("roster",teams)):
        for r in rows:
            owner = owners[r["script"],r["ordinal"]]
            group, = [g for g in owner["groups"] if g["group"] == r["group"]]
            require(owner["section"] == r["section"] and group["status"] in ("declined","opening_only","comparison_only")
                    and "response" not in group, "different or repeated group")
            group.update(response=dict(source=source,index=r["index"],prior=group["status"],trace=digest(r)),
                         status=r["status"])
    return out


def report():
    before = prior.report()
    first, second = _load(QUOTES,QUOTE_PIN), _load(ROSTERS,ROSTER_PIN)
    require(all(first[k] == second[k] for k in ("commit","run","job")), "different evidence run")
    priced, teams = _quotes(first), _rosters(second)
    current = _overlay(before["groups"],priced,teams)
    require(digest(before["groups"]) == before["coverage_sha256"], "altered historical groups")
    counts = dict(quotes=len(priced), paid=sum(bool(r["funds"]["change"]) for r in priced),
                  added=sum(len(r["effects"]["added"]) for r in priced),
                  roster=dict(Counter(r["status"] for r in teams)))
    return dict(schema="stoneage.quest.remaining-evidence.r1", summary=counts,
                sources=dict(quote=QUOTE_PIN, roster=ROSTER_PIN, previous=before["coverage_sha256"]),
                quotes=priced, rosters=teams, sha256=digest([priced,teams]), groups=current,
                coverage=quotes.currency.current.summary(current), coverage_sha256=digest(current),
                limits=dict(player_write=False, service_return=False, live_wallet=False, actual_pet_transfer=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--quote",type=int)
    selection.add_argument("--roster",type=int)
    args = parser.parse_args()
    result = report()
    out = {k:v for k,v in result.items() if k not in ("quotes","rosters","groups")}
    for key,arg in (("quotes",args.quote),("rosters",args.roster)):
        if arg is not None:
            out["entry"] = next((r for r in result[key] if r["index"] == arg),None)
            if out["entry"] is None:
                parser.error("no input at this address")
    print(serialize(out))
