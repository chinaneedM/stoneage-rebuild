"""Check the 40 independent Garuna cost trials against Q11 and its openings.

Inputs with both conditions true have only a first-window record. Preserve
the two individual receipts, the distinct cost fixtures and their addresses.
A zero balance write and a missing write are different observations.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_garuna_cost as cost
from tools import stoneage_quest_request_unnumbered_issues as anonymous
from tools.stoneage_quest_exchange_audit import REPORTS, frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_returned_effects import _inventory


INDICES = {2: [58, 61, 64], 5: [91, 94, 97], 7: [101, 103, 105], 8: [106, 108, 110]}
FIELDS = ("slots", "now", "end", "level", "field17")
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _declarations(q11, cost_doc, refs):
    require(cost_doc["sources"]["q11"] == REPORTS["11"], "different Q11 archive")
    result = {}
    for i, src in enumerate(q11["source_event_scripts"]):
        for j, event in enumerate(src["events"]):
            commands = event["other_numeric_controls"]
            if not any(c["name"] == "DelStone" for c in commands):
                continue
            site = i+1
            script = src["path"]
            require(site in INDICES and site not in result and cost.PATHS[site] == script
                    and j == 0 and _same(event["ordinal"], 0), "unknown fee declaration")
            key = script+"#0"
            ref = refs[key]
            quoted, = [row for row in cost_doc["sources"]["rows"] if row[0] == site]
            price, item = quoted[-2:]
            require(event["type"] == ref["type"] == "REQUEST" and ref["condition_report"] == "11"
                    and _same([event["event_number"], ref["event_number"]], [-1, -1])
                    and event["block_sha256"] == quoted[5] and src["sha256"] == quoted[6] == ref["script_sha256"]
                    and _same(_terms(event["event"]), ref["conditions"])
                    and _same(commands, [dict(name="DelStone", value=price)])
                    and _same([price, item], list(cost.PRICES[site]))
                    and _same(ref["item_refs"]["GetItem"], [item]) and len(event["commands"]) == 1
                    and event["commands"][0]["name"] == "GetItem"
                    and _same(event["commands"][0]["operands"], [dict(item_id=item, explicit_quantity=None)]),
                    "different raw block, conditions, fee or item")
            result[site] = dict(key=key, site=site, script=script, ordinal=0, section=ref["section_sha256"],
                                q11_position=["source_event_scripts", i, "events", j],
                                q11_block=event["block_sha256"], price=price, item=item, quantity=None)
    require(result.keys() == INDICES.keys(), "missing Q11 fee declaration")
    return result


def _openings(sites, groups, doc, first):
    cases = list(conditions._cases(groups))
    inputs = [[k, g, inv, _post(s), bits] for k, g, inv, s, bits in cases]
    require(digest(inputs) == doc["inputs_sha256"] and digest(groups) == doc["groups_sha256"]
            and sum(g == 0 for _, g, *_ in cases) == 11, "changed joint denominator")
    scans = anonymous._openings({v["key"]: v for v in sites.values()}, cases, doc["observations"])
    for n, site in sites.items():
        key = site["key"]
        singles = []
        for g, module, field, source in ((1, conditions.anon, "observations", first),
                                         (2, conditions, "second_unnumbered", doc)):
            opening = scans.pop((key, g))
            raw = source[field][key]
            require(key in first["no_grant"] and _same(opening["before"], [[], [], [24+g], 1, 20])
                    and _same(opening["selected"], raw["selected"][0])
                    and _same(opening["header"], [0, *raw["headers"][0]])
                    and _same(raw["post"], opening["before"]) and raw["stop"] == "return"
                    and not any(raw[k] for k in ("requested", "inserted", "cleared", "changes"))
                    and {"gold", "prices", "writes", "reads9"}.isdisjoint(raw), "wrong single-group receipt")
            receipt = dict(source=module.NAME, blob=module.BLOB, position=[field, key], trace=digest(raw),
                           wallet_recorded=False, post=raw["post"])
            singles.append(dict(**opening, index=opening["position"][1], receipt=receipt))
        joint = scans.pop((key, 0))
        require(_same([s["index"] for s in singles]+[joint["position"][1]], INDICES[n])
                and _same(joint["before"], [[], [], [25, 26], 1, 20])
                and _same(joint["selected"], [0, 1]) and joint["trace"] == singles[0]["trace"]
                and all(_same(w["header"], joint["header"]) for w in singles), "changed joint control")
        site.update(joint=dict(**joint, index=joint["position"][1]), singles=singles)
    require(not scans, "unused opening")


def _selection(site, raw, state, events, blocks):
    script = site["script"]
    selected = raw["selected"][0]
    ordinal, group = selected
    require(type(ordinal) is type(group) is int, "untyped selection")
    def true_groups(i):
        return [j for j, terms in enumerate(_terms(events[i]["event"]), 1)
                if all(conditions._truth(terms, state, 0))]
    hits = true_groups(0)
    require(_same(hits, [group] if ordinal == 0 else []), "different fee condition group")
    if _same(selected, [-1, -1]):
        require(raw["stop"] == "_rand" and not raw["headers"] and not raw["replies"]
                and _same(raw["selected"], [selected]), "unverified selection at stop")
        return "unselected", None, None
    require(0 <= ordinal < len(events) and raw["stop"] == "return"
            and (script, ordinal) in blocks and _same(true_groups(ordinal), [group]), "unknown selected section")
    owner = blocks[script, ordinal]
    kind = "REQUEST" if ordinal == 0 else "MESSAGE"
    require(owner["raw_type"] == events[ordinal]["type"] == kind
            and _same(events[ordinal]["ordinal"], ordinal) and len(raw["headers"]) == len(raw["replies"]),
            "different selected owner")
    if ordinal:
        require(_same(raw["selected"], [selected, None]) and _same(raw["headers"], [[4, 231]]),
                "unexpected MESSAGE redirect")
        return kind, owner[SECTION], None
    op = site["singles"][group-1]
    phase, = [j for j, h in enumerate(raw["headers"], 1) if _same(h, [12, 234])]
    require(_same(raw["replies"][phase-1], 4) and _same(raw["selected"][phase], selected)
            and _same(op["selected"], selected) and _same(op["header"], [0, *raw["headers"][0]])
            and site["section"] == owner[SECTION], "unconfirmed cost or wrong window")
    return kind, owner[SECTION], phase


def _effects(site, before, gold, raw, phase):
    item, price = site["item"], site["price"]
    writes, prices = raw["writes"], raw["prices"]
    require(type(gold) is type(raw["gold"]) is int and gold >= 0 and raw["gold"] >= 0,
            "invalid recorded balance")
    paid = gold - raw["gold"]
    if writes:
        require(phase is not None and _same(raw["reads9"], [phase]) and _same(prices, [price])
                and _same(writes, [raw["gold"]]) and _same(paid, price), "wrong debit or balance write")
    else:
        require(_same(writes, []) and _same(prices, []) and paid == 0
                and (_same(raw["reads9"], []) or (phase is not None and _same(raw["reads9"], [phase]))),
                "unexplained wallet change")
    inventory = _inventory(before, raw)
    added = inventory["added"]
    require(not inventory["removed"] and _same(raw["deletion_flags"], [])
            and _same(raw["post"][1:], before[1:]) and _same(raw["requested"], [item] if writes else []),
            "unexpected item request, debit or flag")
    if added:
        require(_same(raw["changes"], [[phase, [["create"], ["insert"], ["take", -1]]]]),
                "missing insert or take call")
        outcome = "inserted"
    elif writes:
        factory = _same(raw["changes"], [[phase, [["create"]]]])
        require(factory or _same(raw["changes"], [[phase, [["create"], ["insert"]]]]),
                "unexplained paid failure")
        outcome = "factory" if factory else "insert"
    else:
        require(_same(raw["changes"], []), "unexplained unpaid call")
        outcome = "no_write"
    def count(slots):
        return sum(v == item for _, v in slots)
    return dict(gold_before=gold, gold_after=raw["gold"], charged_amount=paid if writes else None,
                outcome=outcome, added=added, count_before=count(before[0]), count_after=count(raw["post"][0]),
                **{k: raw[k] for k in ("reads9", "prices", "writes", "changes", "requested", "inserted", "post")})


def _trial(index, site, spec, raw, src, blocks):
    n, tag, gold, ids, flags = spec
    require(_same([n, src["path"]], [site["site"], site["script"]]), "different cost source")
    state = Start(tuple(ids), (), tuple(flags), 31)
    before = _post(state)
    kind, section, phase = _selection(site, raw, state, src["events"], blocks)
    selected = raw["selected"][0]
    ordinal, group = selected
    joint = site["joint"]
    def differences(op):
        return [f for f, x, y in zip(FIELDS, before, op["before"], strict=True) if not _same(x, y)]
    require(all(differences(op) == ["slots", "end", "level"] for op in [joint, *site["singles"]]),
            "recheck overlapping trial input")
    single = site["singles"][group-1] if kind == "REQUEST" else None
    return dict(index=index, source=cost.NAME, blob=cost.BLOB, position=["observation", "trials", index],
                trace=digest(raw), input_position=["inputs", index], site=n, case=tag, script=site["script"],
                ordinal=ordinal, group=group, selected=selected, role=kind, section=section,
                target_ordinal=site["ordinal"], target_section=site["section"], price=site["price"], item=site["item"],
                header=[0, *raw["headers"][0]] if raw["headers"] else None, stop=raw["stop"], phase=phase,
                joint_index=joint["index"], same_joint_selection=_same(selected, joint["selected"]),
                single_index=single["index"] if single else None, differences=differences(joint), before=before,
                **_effects(site, before, gold, raw, phase))


def _join(sites, doc, q11, blocks):
    trials, inputs = doc["observation"]["trials"], doc["inputs"]
    require(len(inputs) == 40 and digest(inputs) == digest(list(cost.inputs())), "different indexed inputs")
    rows = []
    for i, (spec, raw) in enumerate(zip(inputs, trials, strict=True)):
        site = sites[spec[0]]
        src = q11["source_event_scripts"][site["q11_position"][1]]
        rows.append(_trial(i, site, spec, raw, src, blocks))
    # The label alone does not describe a zero price, a zero starting
    # balance or the meaning of a negative setter result.
    for r in rows:
        if r["case"] != "zero":
            continue
        other, = [s for s in rows if s["site"] == r["site"] and s["case"] == "exact"]
        require(r["gold_before"] == r["price"] > 0 and _same(r["before"], other["before"])
                and r["trace"] == other["trace"] and r["index"] != other["index"], "changed zero comparison")
        r["same_output_as"] = other["index"]
    return rows


def _summary(rows):
    requests = [r for r in rows if r["role"] == "REQUEST"]
    return dict(trials=len(rows), sites=len({r["site"] for r in rows}), traces=len({r["trace"] for r in rows}),
                roles=dict(Counter(r["role"] for r in rows)),
                request_groups=dict(Counter(str(r["group"]) for r in requests)),
                compared_singles=len({r["single_index"] for r in requests}),
                same_joint_selection=sum(r["same_joint_selection"] for r in rows),
                same_joint_input=sum(not r["differences"] for r in rows),
                with_read=sum(bool(r["reads9"]) for r in rows), with_write=sum(bool(r["writes"]) for r in rows),
                outcomes=dict(Counter(r["outcome"] for r in rows)),
                charged_without_insertion=sum(bool(r["writes"]) and not r["added"] for r in rows),
                added_to_existing=sum(bool(r["added"]) and r["count_before"] > 0 for r in rows),
                zero_pairs=sum("same_output_as" in r for r in rows))


@cache
def _public():
    doc, q11 = cost.load_report(), _report("11")
    a, b = conditions.anon.load_report(), conditions.load_report()
    refs = conditions.request_index()["requests"]
    sites = _declarations(q11, doc, {conditions.anon._key(r): r for r in refs})
    _openings(sites, conditions._resolve(refs, b["supplements"]), b, a)
    blocks = {(r["script_path"], r["script_block_ordinal"]): r for r in frozen_catalogue()["source_event_blocks"]}
    rows = _join(sites, doc, q11, blocks)
    return serialize(dict(schema="stoneage.quest.request-garuna-cost-inputs.r1", entries=rows, sites=list(sites.values()),
                          summary=_summary(rows), sha256=digest(rows), sites_sha256=digest(list(sites.values())),
                          sources=dict(cost=cost.BLOB, q11=REPORTS["11"], conditions=conditions.BLOB,
                                       unnumbered=conditions.anon.BLOB, inputs=b["inputs_sha256"]),
                          limits=dict(joint_reply=False, joint_debit=False, unrecorded_balance_inferred=False,
                                      zero_semantics_inferred=False, handoffs_in_trials=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
