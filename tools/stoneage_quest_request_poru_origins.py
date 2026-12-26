"""Compare numeric event-64 material sources with the two supplied inventories.

An opening, an inventory-only callback and a five-field post-state establish
different facts. None licenses combining the independent inputs into a route.
"""
from tools import stoneage_quest_exchange_pending as exchange
from tools import stoneage_quest_request_carried_stops as carried
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_other_accept as offers
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_team_checks as teams
from tools.stoneage_quest_exchange_audit import REPORTS, frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_relay import serialize

MATERIALS = (18556, 18557, 18558, 18559)
MARY = "poru/mary12"
FINAL = "poru/mary01"
# Path, reissue ordinal, completion ordinal, flag, material, payment, level, pet.
TEAM = (("poru/team01", 1, 5, 55, 18556, 2474, 30, 720),
        ("poru/team02", 2, 3, 56, 18557, 2478, 30, 719),
        ("poru/team03", 2, 3, 57, 18559, 2432, 33, 721))


def _check(actual, expected, reason):
    require(_same(actual, expected), reason)


def _one(rows, **fields):
    row, = (r for r in rows if all(_same(r[k], v) for k, v in fields.items()))
    return row


def _sources():
    events = {(s["path"], e["ordinal"]): e for s in _report("23")["source_scripts"]
              for e in s["events"]}
    grants = {}
    for b in frozen_catalogue()["source_event_blocks"]:
        refs = b["item_numeric_refs"]
        if not any(set(refs.get(op, ())).intersection(MATERIALS) for op in ("GetItem", "GetRandItem")):
            continue
        key = b["script_path"], b["script_block_ordinal"]
        require(key in events and key not in grants and not refs.get("GetRandItem"), "unbound grant")
        e = events[key]
        _check([b["raw_type"], b["event_number"], b["source_section_decoded_cp950_normalized_UTF8_sha256"]],
               [e["type"], e["event_no"], e["section_sha256"]], "section mismatch")
        grants[key] = (refs["GetItem"], e)
    return grants, events[FINAL, 0]


def _inputs():
    grants, finale = _sources()
    opened = offers.collect()
    pending = exchange.load_report()
    exchange._windows(pending["windows"])
    window = _one(pending["windows"], path=MARY)
    pairs = zip(exchange.cases(MARY), window["rows"], strict=True)
    return dict(grants=grants, finale=finale,
                trial=carried._verify(_load(carried.NAME, carried.BLOB))["trials"]["64"],
                separate=_one(service.report()["entries"], script=FINAL, ordinal=0, group=1),
                transfer=_one(teams.report()["entries"], script="poru/team03", ordinal=3,
                              group=1, case="order_0"),
                messages={k: v for k, v in credits.by_group().items() if k[0] in offers.TEAM},
                offers=[(c, r) for c, r in zip(opened["cases"], opened["observations"], strict=True)
                        if c[0] in offers.TEAM and c[-1] == "full"],
                exchanges=[(list(c.ids), r) for c, r in pairs if c.tag == "same"])


def _target(d):
    trial, separate, finale = d["trial"], d["separate"], d["finale"]
    slots = [[s, i] for s, i in enumerate(MATERIALS, 5)]
    _check(list(poru.MATERIALS[64]), list(MATERIALS), "supplied materials")
    _check([finale["event_no"], finale["commands"]],
           [64, dict(DelItem=["18556,18557,18558*1,18559"], GetPet=["310"], EndSetFlg=["64"])],
           "finale operands")
    _check(trial["start"], [slots, [], [63], 1, 20], "preloaded start")
    before = trial["boundary"]["before"]
    _check(before, [slots, [64], [63], 1, 20], "carried flags or slots")
    _check([r["post"] for r in trial["contacts"]], [before, before], "contact drift")
    _check(trial["boundary"], dict(before=before, declined=True, selected=[[0, 1], [0, 1]],
           headers=[[0, 12, 235], [0, 1, 430]], replies=[4, 1], stop="_NPC_EventAddPet",
           calls=[], cleared=[], requested=[], inserted=[]), "unobserved finale")
    require(all("post" not in d[k] and "service_return" not in d[k] for k in ("separate", "transfer")),
            "invented service result")
    _check([separate[k] for k in ("script", "ordinal", "group", "section", "before", "stop", "debit")],
           [FINAL, 0, 1, finale["section_sha256"], [slots, [64], [], 1, 20], "_NPC_EventAddPet", "not_entered"],
           "independent offer merged")
    return dict(start=trial["start"], carried=before, independent=separate["before"])


def _bind(d):
    target = _target(d)
    grants = d["grants"]
    expected = {(p, i) for p, a, b, *_ in TEAM for i in (a, b)} | {(MARY, 0), (MARY, 1)}
    require(set(grants) == expected and len(d["offers"]) == 3, "grant scope")
    observations, candidates, conversions = [], [], []
    for path, a, b, flag, item, price, level, pet in TEAM:
        refs, e = grants[path, a]
        condition = f"NOWEV=64&ENDEV={flag}&ITEM!={item}" + ("&ENDEV!=64" if flag != 55 else "")
        _check([refs, e["type"], e["event_no"], e["condition_literal"], e["commands"]],
               [[item], "MESSAGE", -1, condition, dict(GetItem=[str(item)])], "reissue section")
        row = d["messages"][path, a, 1]
        _check([row[k] for k in ("script", "ordinal", "group", "section", "selected", "header",
                "status", "declared", "requested", "inserted", "ops", "stop", "input", "post")],
               [path, a, 1, e["section_sha256"], [a, 1], [0, 4, 231], "selected", [item], [item], [5],
                [["create"], ["insert"]], "return", [[], [64], [flag], 1, 20],
                [[[5, item]], [64], [flag], 1, 20]], "reissue observation")
        observations.append(dict(script=path, ordinal=a, item=item, before=row["input"], post=row["post"]))

        refs, e = grants[path, b]
        rewards = [18554, 18555, item] if flag == 55 else [item]
        commands = dict(GetItem=[",".join(map(str, rewards))], DelItem=[str(price)],
                        DelPet=[f"PET={level}-{pet}*1"], EndSetFlg=[str(flag)])
        if flag == 57:
            commands["GetPet"] = ["333"]
        _check([refs, e["type"], e["event_no"], e["condition_literal"], e["commands"]],
               [rewards, "ACCEPT", flag, f"NOWEV=64&NOWEV={flag}&PET={level}-{pet}&ITEM={price}",
                commands], "completion section")
        terms, = _terms(e["condition_literal"])
        state, pets = offers._case(terms, path)
        before, roster = _post(state), list(map(list, pets))
        offer, = (r for c, r in d["offers"] if _same(c, [path, b, 1, "full"]))
        _check(offer, dict(selected=[b, 1], checks=list(range(b+1))*2, groups=([-1]*b+[1])*2,
               declined=True, headers=[[0, 12, 235]], reads=[[0, 53], [0, 67], [0, 8]]*2,
               stop="return"), "completion offer")
        if flag == 57:
            t = d["transfer"]
            _check([t[k] for k in ("script", "ordinal", "group", "case", "section", "before",
                                    "initial", "final", "selected", "stop")],
                   [path, b, 1, "order_0", e["section_sha256"], before, roster, roster,
                    [b, 1], "_NPC_EventDelPet"],
                   "transfer boundary")
        candidates.append(dict(script=path, ordinal=b, flag=flag, declared=rewards, before=before,
                               roster=roster, evidence="transfer_stop" if flag == 57 else "offer_declined"))

    require(len(d["exchanges"]) == 2, "exchange coverage")
    for i, (ids, row) in enumerate(d["exchanges"]):
        refs, e = grants[MARY, i]
        price, count = 18562-i, 2-i
        _check([refs, e["type"], e["event_no"], e["condition_literal"], e["commands"], ids],
               [[18558], "ACCEPT", -1, f"ITEM={price}",
                dict(DelItem=[str(price)], GetItem=[f"18558*{count}"]), [price]], "exchange section")
        slots = list(range(5, 5+count))
        _check(row, [i, "same", [[i, 1]]*3, [235, 430], True, 1, 1, 1, [5], [18558]*count,
                     slots, [[s, 18558] for s in slots], [[-1, -1], None, "_rand"]], "exchange callback")
        conversions.append(dict(script=MARY, ordinal=i, before_slots=[[5, price]], cleared=row[8],
                                post_slots=row[11]))
    matches = sum(_same(r["post"], s) for r in observations for s in target.values())
    require(not matches and all(c["post_slots"] != target["start"][0] for c in conversions),
            "unexpected state join")
    return dict(schema="stoneage.quest.request-poru-origins.r1", source=REPORTS["23"],
                numeric_grant_sections=len(grants), supplied=target, reissues=observations,
                completion_candidates=candidates, inventory_only=conversions, full_state_matches=matches,
                limits=dict(continuous_acquisition=False, service_return=False, player_write=False))


def report():
    return _bind(_inputs())


if __name__ == "__main__":
    print(serialize(report()))
