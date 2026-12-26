"""Why eight target groups still lack a completed baseline observation.

Keep the intended group separate from the last completed condition and
from the service that interrupted a callback. Do not change the census.
"""
import argparse
from collections import Counter

from tools import stoneage_quest_request_event_review as review
from tools import stoneage_quest_request_roster_switch as switches
from tools import stoneage_quest_request_message_debits as debits
from tools import stoneage_quest_request_message_flags as flags
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_request_index import _key
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

INPUTS = "e0eb723f9e401fc1f7257d25ae3caa7515a6c5840c6ad28e2523e549a265f911"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _join(services, names, bits, pets):
    require(digest(services) == INPUTS, "changed service-stop projection")
    for doc,pin in ((names,switches.BLOB),(bits,flags.BLOB),(pets,debits.BLOB)):
        require(git_blob((serialize(doc)+"\n").encode()) == pin, "changed callback receipt")
    rows = {(r["script"],r["ordinal"],r["group"]):(r,reason) for r,reason in services}
    require(len(rows) == len(services) == 8, "duplicate service group")
    entries = []

    def add(key, reason, last, reached, observed):
        row, expected = rows.pop(key)
        require(reason == expected, "changed stop reason")
        entries.append(dict(script=key[0],ordinal=key[1],group=key[2],section=row["section"],
                            reason=reason, last_visited=last, selected=reached, stop=observed,
                            service_return=False, baseline_selected=False))

    # These targets share a single initial input and stop inside section zero.
    first, second = [rows[switches.KIKU,n,1][0] for n in (0,1)]
    require(first["trace_sha256"] == second["trace_sha256"] and first["roster"] == second["roster"]
            and first["input"] == second["input"], "different name inputs")
    matched, = [r for r in names["controls"] if r["input"] == first["input"]
                and r["roster"] == first["roster"]]
    require(matched["script"] == switches.KIKU and matched["scan"] ==
            [None,None,[0],{},switches.LOOKUP,["_NPC_ExChangeManEventCheck"],3],
            "unverified incomplete condition")
    for ordinal in (0,1):
        add((switches.KIKU,ordinal,1),"name_lookup",0,None,switches.LOOKUP)

    targets = flags._targets()
    active = zip(flags._cases(targets,bits["inputs"]),bits["observations"],strict=True)
    random, = [obs for (key,tag,_,_),obs in active if key == flags.index.MISSING and tag == "base"]
    skipped = flags.index.MISSING
    require(random["checks"] == [0,1,2,*range(4,15)] and random["groups"] == [-1]*14
            and targets[skipped]["number"] is None and random["stop"] == "_rand",
            "missing event number or changed fallback")
    add((*skipped,1),"random_fallback",random["checks"][-1],None,random["stop"])

    blocks = debits._catalogue()
    owners = set()
    for (k,j,tag,state),obs in zip(debits._cases(blocks,pets["conditions"]),pets["openings"],strict=True):
        if obs["stop"] != debits.STOP:
            continue
        block = blocks[k]
        key = (*_key(block),j)
        require(rows[key][0]["section"] == block[SECTION] and
                debits._verify_opening(block,k,j,tag,state,obs) == "service", "changed service owner")
        owners.add(key)
        add(key,"pet_service",obs["checks"][-1],[key[1],j],obs["stop"])
    earlier, = rows
    redirect = rows[earlier][0]
    require((earlier[0],*redirect["selected"]) in owners and redirect["selected"] == [0,1]
            and redirect["stop"] == debits.STOP and earlier[1:] == (1,1), "unbound earlier call")
    add(earlier,"earlier_pet_service",0,redirect["selected"],debits.STOP)
    counts = Counter(r["reason"] for r in entries)
    require(not rows and counts == dict(name_lookup=2,random_fallback=1,pet_service=4,
                                        earlier_pet_service=1), "incomplete service accounting")
    return dict(schema="stoneage.quest.request-service-holds.r1",carrier=CARRIER,
                review_sha256=review.REVIEW_SHA256, inputs_sha256=INPUTS,
                summary=dict(groups=len(entries),reasons=dict(counts),name_inputs=1,
                             direct_condition_matches=len(owners),service_returns=0,added_coverage=0),
                entries=entries,limits=dict(name_supplied=False,number_repaired=False,
                pet_granted=False,player_write=False,gameplay_enabled=False))


def _sources():
    return list(review._services()),switches.collect(),flags.collect(),debits.load_report()


def report():
    return _join(*_sources())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details",action="store_true")
    check = report()
    print(serialize(check if parser.parse_args().details else check["summary"]))
