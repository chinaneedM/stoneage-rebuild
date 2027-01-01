"""Reconcile synthetic balances, ordered slots and source operands for individual trials."""
import argparse
from collections import Counter
from copy import deepcopy

from tools import stoneage_quest_currency_coverage as baseline
from tools import stoneage_quest_currency_owners as owners
from tools import stoneage_quest_station_credit_inputs as credit
from tools import stoneage_quest_station_fixed_fees as fees
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

CREDITS = "STONEAGE-QUEST-CREDIT-RETURNS-20270101.json"
FEES = "STONEAGE-QUEST-FIXED-FEE-RETURNS-20270101.json"


CREDIT_PIN = "01080b5783a3d6ff97e3804afe5cfaacd73971fc"
FEE_PIN = "c17ec8ae2ff4f8897bfffb907359d94033be2166"


def _wallet(row, start, delta, decision):
    n = len(row["headers"])
    require(row["stop"] == "return" and not row["decline"] and len(row["replies"]) == n
            and len(row["selected"]) == len(row["balances"]) == n+1, "partial response")
    balance, events = start, []
    for phase, (prices, writes, end) in enumerate(row["balances"]):
        require(type(end) is int and all(type(x) is int and x == abs(delta) for x in prices),
                "different price")
        if writes:
            require(phase and not events and type(writes[0]) is int and writes == [end] and end-balance == delta
                    and (row["headers"][phase-1], row["replies"][phase-1]) == decision,
                    "unexpected balance write")
            events.append(phase)
        else:
            require(balance == end, "balance changed without write")
        balance = end
    return dict(initial=start, final=balance, written_at=events[0] if events else None, change=balance-start)


def _materials(ref, cleared):
    bag = dict(ref["before"][0])
    terms = ref["debit"]["terms"]
    require(len(cleared) == len(set(cleared)) and all(type(slot) is int and slot in bag for slot in cleared),
            "missing or repeated material slot")
    require(all(bag[slot] in dict(terms) for slot in cleared), "undeclared removal")
    observations = []
    for item, quantity in terms:
        supplied = [slot for slot, v in bag.items() if v == item]
        removed = [slot for slot in cleared if bag[slot] == item]
        observations.append(dict(item=item, quantity=quantity, supplied=supplied, cleared=removed,
                                 retained=[slot for slot in supplied if slot not in removed]))
    return observations


def _input_rows(records, targets):
    require([r[0] for r in records] == sorted(targets), "unexpected scan set")
    for i, identity, confirm, decline in records:
        ref, _, scan = targets[i]
        require(identity == digest([ref["section"], ref["before"], scan, ref["getstone"]]),
                "different credit input")
        yield i, ref, confirm, decline


def _validate_receipt(data, schema, size):
    require(data["schema"] == schema and data["repeat"] == 2 and data["player_write"] is False
            and data["live_wallet"] is False and data["rows"] == len(data["records"]) == size
            and data["sha256"] == digest(data["records"]), "invalid receipt")


def _coverage(before, rows):
    after = deepcopy(before)
    table = {(r["script"],r["ordinal"]):r for r in after if r["role"] == "ACCEPT"}
    for row in rows:
        section = table[row["script"], row["ordinal"]]
        group, = [g for g in section["groups"] if g["group"] == row["group"]]
        require(section["section"] == row["section"] and group["status"] == row["prior"]
                and "settlement" not in group, "wrong coverage owner")
        group.update(status="returned", settlement=dict(index=row["index"], trace=digest(row)))
    return after


def _credit(ref, yes, no):
    before, selected = ref["before"], ref["physical_selected"]
    for raw, option in ((yes,4),(no,8)):
        require(raw["headers"][0] == [12,235] and raw["replies"][0] == option and raw["selected"][0] == selected,
                "unbound confirmation")
    decision = ([1,430], 1)
    amount = ref["getstone"]
    refused = _wallet(no, 99, amount, decision)
    require(not refused["change"] and no["headers"] == [[12,235]] and no["post"] == before and
            not any(no[k] for k in ("changes","cleared","requested","inserted")), "unexpected decline effect")
    require(yes["selected"] == [selected]*3 and yes["headers"] == [[12,235],[1,430]] and yes["replies"] == [4,1]
            and no["selected"] == [selected,None] and no["balances"] == [[[],[],99]]*2
            and yes["balances"] == [[[],[],99],[[],[],99],[[amount],[99+amount],99+amount]]
            and all(phase == 2 for phase, _ in yes["changes"]), "different sequence or payment")
    funds = _wallet(yes, 99, amount, decision)
    fields = ("selected","headers","replies","changes","cleared","requested","inserted","post")
    effects = baseline.current.ordinary._effects(before, [*(yes[k] for k in fields), None])
    require(yes["requested"] == ref["declared_items"], "different item")
    materials = _materials(ref, yes["cleared"])
    return dict(script=ref["script"], ordinal=ref["ordinal"], group=ref["group"], section=ref["section"],
                index=ref["index"], physical=selected, before=before, declared=amount, funds=funds, effects=effects,
                materials=materials, confirm=digest(yes), decline=digest(no))


def _credits(data):
    _validate_receipt(data, "stoneage.quest.credit-inputs.r1", 87)
    require(data["inputs"] == credit.PIN and data["openings"] == credit.openings.BLOB
            and data["controls"] == len(data["comparisons"]) == 14
            and data["controls_sha256"] == digest(data["comparisons"]), "different credit controls")
    targets, _, _ = credit.targets()
    rows = []
    for i, ref, yes, no in _input_rows(data["records"], targets):
        outcome = _credit(ref, yes, no)
        prior = ref["witnesses"]+ref["adjacent"]
        require(all(not r["same_input"] for r in prior), "prior input overlap")
        outcome.update(prior="comparison_only" if prior else "opening_only", comparisons=len(prior))
        rows.append(outcome)
    alternatives = list(credit.contrasts(targets))
    require([r[:2] for r in data["comparisons"]] == [[item,i] for i,item,_ in alternatives], "different contrast")
    controls = []
    for i, ref, yes, no in _input_rows([r[1:] for r in data["comparisons"]], {i:t for i,_,t in alternatives}):
        controls.append(_credit(ref, yes, no))
    return rows, controls


def _fees(data):
    _validate_receipt(data, "stoneage.quest.fixed-fees.r1", 14)
    sites = fees.targets()
    expected = [[i, digest(ref), *spec] for i,ref in sites.items() for spec in fees.cases(ref["price"])]
    require([r[:-1] for r in data["records"]] == expected, "different trial order or input")
    rows = []
    for i, _, tag, gold, option, fault, raw in data["records"]:
        ref = sites[i]
        decision = ([12,234],4) if i == 111 else ([1,430],1)
        funds = _wallet(raw,gold,-ref["price"],decision)
        require(raw["selected"][0] == [0,1] and raw["headers"][0] == ref["header"][1:]
                and raw["replies"][0] == option and not raw["cleared"], "different offer")
        issued = raw["inserted"]
        require(issued in ([],[5]) and raw["requested"] in ([],[ref["item"]])
                and raw["post"] == [[[5,ref["item"]]] if issued else [], *ref["before"][1:]],
                "unexplained item or flags")
        paid = option == 4 and gold >= ref["price"]
        ops = [["create"]] if fault == "factory" else [["create"],["insert"]]
        if i == 111 and not fault:
            ops.append(["take",-1])
        phase = 1 if i == 111 else 2
        require(funds["written_at"] == (phase if paid else None)
                and raw["requested"] == ([ref["item"]] if paid else [])
                and issued == ([5] if paid and not fault else [])
                and raw["changes"] == ([[phase, ops]] if paid else [])
                and all(sel == [0,1] for sel in raw["selected"][:-1])
                and raw["selected"][-1] in (None,[0,1]), "unreconciled fee or item outcome")
        rows.append(dict(index=i, script=ref["script"], section=ref["section"], ordinal=0, group=1,
                         case=tag, option=option, fault=fault, before=ref["before"], item=ref["item"],
                         price=ref["price"], funds=funds, requested=raw["requested"], inserted=issued,
                         changes=raw["changes"], trace=digest(raw)))
    return rows


def _compare(rows, contrasts):
    by_index = {r["index"]:r for r in rows}
    for contrast in contrasts:
        original = by_index[contrast["index"]]
        before = contrast["before"][0]
        require(before[:-1] == original["before"][0] and before[-1][0] == 4+len(before),
                "original slots changed")
        slot, item = before[-1]
        declared = [r for r in contrast["materials"] if r["item"] == item]
        contrast["comparison"] = dict(added=[slot,item], declared=bool(declared),
            extra_cleared=any(slot in r["cleared"] for r in declared),
            prior_removals_unchanged=original["effects"]["removed"] == [
                pair for pair in contrast["effects"]["removed"] if pair[0] != slot],
            same_credit=contrast["funds"] == original["funds"])


def _summary(rows, contrasts, charges):
    short, missing = [], []
    for row in rows:
        for r in row["materials"]:
            if not r["supplied"]:
                missing.append(row["index"])
            if r["quantity"] is not None and r["quantity"] > len(r["supplied"]):
                short.append(row["index"])
    patterns = Counter()
    for row in rows:
        quantities = {t["quantity"] is None for t in row["materials"]}
        require(len(quantities) == 1, "mixed quantity syntax")
        kind = "omitted" if quantities.pop() else "explicit"
        patterns[kind + ("_cleared" if row["effects"]["removed"] else "_retained")] += 1
    return dict(patterns=dict(patterns), groups=len(rows), sections=len({r["section"] for r in rows}),
                scripts=len({r["script"] for r in rows}), prior=dict(Counter(r["prior"] for r in rows)),
                comparisons=sum(r["comparisons"] for r in rows),
                with_credit=sum(r["funds"]["change"] > 0 for r in rows),
                without_credit=[r["index"] for r in rows if not r["funds"]["change"]],
                cleared=sum(len(r["effects"]["removed"]) for r in rows),
                inserted=sum(len(r["effects"]["added"]) for r in rows),
                explicit_short=short, missing=missing, contrasts=len(contrasts),
                also_cleared=[r["index"] for r in contrasts if r["comparison"]["extra_cleared"]],
                credit_changed=[r["index"] for r in contrasts if not r["comparison"]["same_credit"]],
                fixed_fee_trials=len(charges), debited=sum(bool(r["funds"]["change"]) for r in charges),
                paid_not_inserted=sum(bool(r["funds"]["change"]) and not r["inserted"] for r in charges))


def report():
    receipt, fee_receipt = _load(CREDITS, CREDIT_PIN), _load(FEES, FEE_PIN)
    require(all(receipt[k] == fee_receipt[k] for k in ("commit","run","job")), "different test sessions")
    rows, contrasts = _credits(receipt)
    charges = _fees(fee_receipt)
    _compare(rows, contrasts)
    original = baseline.current.report()
    ownership = owners.report()
    sites = {r["script"]: r for r in ownership["entries"]}
    require(all(sites[r["script"]]["owners"] for r in rows+charges), "unreferenced settlement")
    # Only the independent trial with the original 99 units may extend the held ACCEPT.
    fixed, = [r for r in charges if r["index"] == 321 and r["case"] == "baseline"]
    require(fixed["funds"]["initial"] == 99 and fixed["funds"]["change"] == -50 and fixed["inserted"] == [5],
            "wrong baseline")
    marks = [*rows, dict(fixed,prior="charge_preview")]
    after = _coverage(original["entries"], marks)
    require(digest(original["entries"]) == original["sha256"], "altered archived coverage")
    result = dict(credits=rows, controls=contrasts, fees=charges)
    return dict(schema="stoneage.quest.currency-returns.r1", **result, sha256=digest(result),
                sources=dict(credits=CREDIT_PIN, fees=FEE_PIN, owners=ownership["sha256"],
                             original=original["sha256"], job=receipt["job"]),
                summary=_summary(rows, contrasts, charges), coverage_sha256=digest(after),
                coverage=baseline.current.summary(after), entries=after,
                limits=dict(real_wallet=False, player_write=False, all_conditions=False, rollback_proven=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--scan", type=int)
    group.add_argument("--fee", type=int, choices=[111,321])
    args = parser.parse_args()
    doc = report()
    out = {k:v for k,v in doc.items() if k not in ("credits","controls","fees","entries")}
    if args.scan is not None:
        out["trials"] = [r for r in doc["credits"]+doc["controls"] if r["index"] == args.scan]
        if not out["trials"]:
            parser.error("unknown credit scan")
    if args.fee is not None:
        out["trials"] = [r for r in doc["fees"] if r["index"] == args.fee]
    print(serialize(out))
