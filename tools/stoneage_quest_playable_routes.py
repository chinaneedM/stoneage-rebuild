"""Project isolated desktop checks onto verified route milestones, never a game percentage."""
import json
from pathlib import Path
from hashlib import sha256

NAME = "STONEAGE-QUEST-PLAYABLE-ROUTES-20270101.json"
PIN = "d8eb31241d2efa6fce74111fff0343e96a054d7de3521823835b4aaeb45b48e2"
ROOT = Path(__file__).resolve().parents[1]/"research/recovered"


def _digest(value):
    encoded=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")
    return sha256(encoded).hexdigest()


def _check(ok,reason):
    if not ok:
        raise ValueError(reason)


def _same(value,expected,reason):
    _check(_digest(value)==_digest(expected),reason)


def _fields(row,names):
    return {k:row[k] for k in names.split()}


def _courier(track,number):
    info=_fields(track,"requests deliveries save_reloads injected_items position_substitutions wallet_changes timed_entries")
    expected=dict(requests=2,deliveries=2,save_reloads=8 if number==1 else 4,
                  injected_items=0,position_substitutions=0,wallet_changes=0,timed_entries=0)
    _same(info,expected,"changed courier outcome or artificial setup")
    rows=track["rows"]
    if number==1:
        info.update(receipts=track["receipts"],returns=[r["birth"] for r in track["returns"]])
        _same([info["receipts"],info["returns"]],[2,[3,4]],"receipt or return missing")
        visits=[[3,1],[3,2],[3,1],[4,1],[4,2],[4,1]]
    else:
        visits=[[1,22],[1,21],[2,21],[2,22]]
    _same([[r["birth"],r["station"]] for r in rows],visits,"changed starting village or visit order")
    info["births"]=sorted({r["birth"] for r in rows})
    return info


def _chain(chain,next_stage):
    for stage in (chain,next_stage):
        _same(_fields(stage,"actual_modern_ui actual_pet_created battle_run position_substitutions user_save_modified"),
              dict(actual_modern_ui=True,actual_pet_created=False,battle_run=False,
                   position_substitutions=0,user_save_modified=False),"changed desktop limits")
        _same([r["birth"] for r in stage["rows"]],[3,4],"missing or repeated birth")
    _same([chain["provided_2414"],next_stage["material_obtained"],next_stage["warp_executed"]],
          [False,False,False],"different material or transfer boundary")
    routes=[]
    for a,b in zip(chain["rows"],next_stage["rows"],strict=True):
        _same([a["completed"],a["active"],b["completed"],b["active"]],
              [[1,7,8],[6],[1,7,8],[6,17]],"different quest milestones")
        _same([a["held_reward_contacts"],b["gate_readonly"]],[1,1],"missing stop")
        _same([len(a["items"]),len(b["items"]),a["items"]],[4,5,b["items"][:4]],"inventory carryover changed")
        steps=a["rows"]
        _same([[s["step"],s["readbacks"]] for s in steps],[[i,1] for i in range(7)],"missing step readback")
        _same([a["transactions"],a["save_readbacks"],b["transactions"],b["readbacks"]],[7,7,1,2],
              "transaction or readback drift")
        _check(all(type(r["walk_steps"]) is int and r["walk_steps"]>=0 for r in steps),
               "invalid step count")
        _same(a["walk_steps"],sum(r["walk_steps"] for r in steps),"walk total drift")
        _same(b["total_steps"],b["approach_steps"]+b["inside_steps"],"approach total drift")
        routes.append(dict(birth=a["birth"],carried_slots=len(a["items"]),
                           chain=_fields(a,"completed active transactions save_readbacks walk_steps journal_views held_reward_contacts"),
                           seventeen=_fields(b,"completed active transactions readbacks total_steps journal_views gate_readonly")))
    return routes


def _exchange(receipts):
    _check(len(receipts)==2,"expected both exchange and recheck")
    x,y=receipts
    _same(x,y,"exchange recheck differs")
    base=_fields(x,"cases keyword_cases sections settled_sections settled_sites settled_keyword_cases")
    _same(base,dict(cases=55,keyword_cases=6,sections=14,settled_sections=14,settled_sites=12,
                    settled_keyword_cases=6),"changed exchange population")
    _same(x["results"],dict(settled_and_reloaded=55),"exchange reload missing")
    _same(x["binding"],dict(bound_cases=55,bound_sites=12,held_sites=0,keyword_cases_bound=6,
                            keyword_cases_held=0),"unbound exchanges")
    return dict(cases=base["cases"],settled_and_reloaded=x["results"]["settled_and_reloaded"],
                sites=base["settled_sites"],sections=base["settled_sections"],keywords=base["keyword_cases"])


def project(subset,exchanges):
    """Reduce numeric test summaries in memory. Exclude raw items, coordinates and dialogue."""
    return dict(one=_courier(subset["one_journey"],1),two=_courier(subset["two_journey"],2),
                continuation=_chain(subset["chain_live_journey"],subset["seventeen_live_journey"]),
                exchanges=_exchange(exchanges))


def assemble(runs):
    refs=[]
    baseline=None
    for row in runs:
        ref=_fields(row["ref"],"pr commit run job")
        _check(all(type(ref[k]) is int and ref[k]>0 for k in ("pr","run","job"))
               and len(ref["commit"])==40 and all(c in "0123456789abcdef" for c in ref["commit"]),
               "invalid run reference")
        _check(all(all(old[k]!=ref[k] for k in ref) for old in refs),"reused run or candidate")
        reduced=project(row["subset"],row["exchanges"])
        if baseline is None:
            baseline=reduced
        _same(reduced,baseline,"different route observations")
        refs.append(dict(ref,source_digest=_digest([row["subset"],row["exchanges"]])))
    _check(len(refs)>=2,"no independent repeat")
    return dict(schema="stoneage.quest.playable-routes.r1",sources=refs,observed=baseline,
                sha256=_digest([refs,baseline]))


def report():
    raw=(ROOT/NAME).read_bytes()
    _check(sha256(raw).hexdigest()==PIN,"different route archive")
    doc=json.loads(raw)
    refs,results=doc["sources"],doc["observed"]
    _check(doc["schema"]=="stoneage.quest.playable-routes.r1" and
           doc["sha256"]==_digest([refs,results]),"different route summary")
    return dict(runs=len(refs),observed=results,sources=refs,
                limits=dict(user_pc=False,whole_game=False,material_acquired=False,pet_granted=False,
                            warp_executed=False,battle_executed=False,user_save_modified=False))


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True))
