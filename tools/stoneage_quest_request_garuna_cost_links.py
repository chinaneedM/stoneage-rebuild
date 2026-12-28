"""Audit four independently funded, two-contact Garuna observations.

The earlier route supplies a matching actor snapshot, not the funding.
Keep the physical positions of identical exact and zero controls separate.
The second contact is a negative-number ACCEPT, outside the numbered returns.
"""
import argparse
from functools import cache
import json

from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_garuna_cost as cost
from tools import stoneage_quest_request_garuna_cost_inputs as trials
from tools.stoneage_quest_exchange_audit import REPORTS, frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_returned_effects import _inventory


def _owners(q11, blocks, sources):
    result = {}
    for site in (7, 8, 3, 6):
        path = cost.PATHS[site]
        src = q11["source_event_scripts"][site-1]
        event = src["events"][0]
        b = blocks[path, 0]
        create = q11["source_creates"][site-1]
        row, = [r for r in sources["rows"] if r[0] == site]
        kind = "REQUEST" if site in (7, 8) else "ACCEPT"
        require(path == src["path"] and src["sha256"] == b["source_file_sha"] == row[6]
                and event["block_sha256"] == row[5] and create["block_sha256"] == row[4]
                and create["file"] == garuna.CREATE and _same(create["ordinal"], site-1)
                and _same(create["parameter_references"], [[path, "EXACT_SAME_NPC_SUBTREE_PATH", row[6]]])
                and event["type"] == b["raw_type"] == kind
                and _same([event["ordinal"], event["event_number"], b["event_number"]], [0, -1, -1]),
                "changed script, owner or original section")
        if kind == "ACCEPT":
            commands = event["commands"]
            require(_same(row[-2:], [0, 2506]) and not event["other_numeric_controls"]
                    and _same(_terms(event["event"]), [[["ITEM", "=", i, None, None] for i in (2503, 2504, 2414)]])
                    and _same([op["name"] for op in commands], ["DelItem", "GetItem"])
                    and _same(commands[0]["operands"], [dict(item_id=i, explicit_quantity=1) for i in (2503, 2504)])
                    and _same(commands[1]["operands"], [dict(item_id=2506, explicit_quantity=None)])
                    and _same(b["item_numeric_refs"], dict(predicate_ITEM=[2414, 2503, 2504],
                                                            DelItem=[2503, 2504], GetItem=[2506]))
                    and not b["end_set_flags"], "wrong ACCEPT item operands")
        result[site] = dict(site=site, script=path, ordinal=0, role=kind, number=-1, section=b[trials.SECTION],
                            q11_position=["source_event_scripts", site-1, "events", 0],
                            q11_block=row[5], create_block=row[4])
    return result


def _contact(i, step, owner, before, raw):
    require(raw["stop"] == "return" and raw["decline"] is True
            and _same(raw["selected"][0][0], owner["ordinal"])
            and _same(raw["post"][1:], before[1:]), "missing return, wrong owner or changed actor")
    return dict(**owner, source=cost.NAME, blob=cost.BLOB, position=["observation", "links", i, step],
                trace=digest(raw), before=before, group=raw["selected"][0][1], selected=raw["selected"][0],
                **{k: raw[k] for k in ("headers", "replies", "stop", "deletion_flags", "cleared")})


def _first(i, before, raw, owner, site, q11, blocks):
    require(all(_same(owner[k], site[k]) for k in ("site", "script", "ordinal", "section", "q11_block"))
            and _same(site["price"], 3000), "unrelated cost section")
    state = garuna.Start(tuple(v for _, v in before[0]), *map(tuple, before[1:3]), *before[3:])
    events = q11["source_event_scripts"][site["site"]-1]["events"]
    kind, section, phase = trials._selection(site, raw, state, events, blocks)
    require(kind == "REQUEST" and section == owner["section"] and phase == 1
            and _same(raw["headers"], [[12, 234], [1, 231]]) and _same(raw["replies"], [4, 1])
            and _same(raw["selected"], [raw["selected"][0], raw["selected"][0], None]),
            "changed cost selection or reply")
    effects = trials._effects(site, before, 3000, raw, phase)
    require(_same(effects["added"], [[7, site["item"]]]) and _same(effects["writes"], [0])
            and effects["charged_amount"] == 3000 and not effects["count_before"], "different first receipt")
    return dict(**_contact(i, 0, owner, before, raw), **effects, sentinel_result_control=1)


def _second(i, first, raw, owner):
    before = first["post"]
    inventory = _inventory(before, raw)
    require(_same(raw["selected"], [[0, 1], None, [0, 1], [0, 1]])
            and _same(raw["headers"], [[32, 235], [12, 235], [1, 430]])
            and _same(raw["replies"], [32, 4, 1]) and _same(raw["changes"], [[3, [["create"], ["insert"]]]])
            and _same(raw["deletion_flags"], [0]) and _same(raw["cleared"], []) and not inventory["removed"]
            and _same(inventory["added"], [[8, 2506]]) and _same(raw["requested"], [2506])
            and _same([first["gold_after"], raw["gold"], raw["reads9"], raw["prices"], raw["writes"]],
                      [0, 0, [], [], []]), "changed second operation, flag or wallet")
    retained = [pair for pair in before[0] if pair[1] in (2503, 2504)]
    require(_same(before[0], [[5, 2414], *retained]) and _same(sorted(v for _, v in retained), [2503, 2504])
            and _same(retained, [first["before"][0][1], *first["added"]])
            and _same(raw["post"][0], [*before[0], [8, 2506]]), "substituted slot origin")
    return dict(**_contact(i, 1, owner, before, raw), gold_before=first["gold_after"], gold_after=raw["gold"],
                declared_debit=[[2503, 1], [2504, 1]], retained=retained, predicate_only=before[0][:1],
                **inventory, **{k: raw[k] for k in ("prices", "writes", "requested", "inserted", "changes", "post")})


def _compare(first, link_raw, control, doc):
    pos = control["index"]
    raw = doc["observation"]["trials"][pos]
    site, tag, gold, ids, flags = doc["inputs"][pos]
    require(tag in ("exact", "zero") and control["source"] == first["source"] == cost.NAME
            and control["blob"] == first["blob"] == cost.BLOB and control["trace"] == digest(raw)
            and _same(control["position"], ["observation", "trials", pos])
            and _same(control["input_position"], ["inputs", pos]) and _same([site, tag], [first["site"], control["case"]])
            and _same(control["before"], garuna._post(garuna.Start(tuple(ids), (), tuple(flags), 31)))
            and _same([control["gold_before"], first["gold_before"]], [gold, gold])
            and all(_same(first[k], control[k]) for k in ("script", "ordinal", "section", "group", "selected"))
            and _same(raw["post"], control["post"]) and first["trace"] == digest(link_raw),
            "wrong exact or zero trial")
    differences = [k for k, x, y in zip(trials.FIELDS, first["before"], control["before"], strict=True)
                   if not _same(x, y)]
    # All archived fields outside the end bits must also agree, including
    # the actual operations and balance writes, even in the two unequal pairs.
    same_output = _same(link_raw, raw)
    projected = [*raw["post"][:2], first["before"][2], *raw["post"][3:]]
    require(differences in ([], ["end"]) and _same(link_raw, dict(raw, post=projected))
            and same_output == (not differences), "unexpected cost control difference")
    return dict(**{k: control[k] for k in ("index", "source", "blob", "position", "trace", "case", "before")},
                sentinel_result_control=int(tag != "zero"), differences=differences, same_actor=not differences,
                same_output=same_output, same_controlled_input=not differences and tag == "exact")


def _join(parent, doc, route, q11, blocks):
    owners = _owners(q11, blocks, doc["sources"])
    sites = {r["site"]: r for r in parent["sites"]}
    require(doc["sources"]["route_blob"] == garuna.BLOB and doc["sources"]["q11"] == REPORTS["11"]
            and digest(parent["entries"]) == parent["sha256"] and digest(parent["sites"]) == parent["sites_sha256"]
            and _same(route["controlled_balance"], 99), "changed cost or route source")
    rows = []
    for i, ((a, b), (buy, hand)) in enumerate(zip(garuna.CASES, doc["observation"]["links"], strict=True)):
        tag = f"{a}-{b}"
        n, dest = (8 if b == 25 else 7), (3 if a == 23 else 6)
        original = route["observations"]["routes"][tag][4]
        before = garuna._post(garuna.states(a, b)[-1])
        require(_same(original["post"], before) and original["stop"] == "return"
                and _same(before[2], [a, b]), "different independently funded start")
        prior = dict(source=garuna.NAME, blob=garuna.BLOB, position=["observations", "routes", tag, 4],
                     trace=digest(original), controlled_balance=route["controlled_balance"])
        first = _first(i, before, buy, owners[n], sites[n], q11, blocks)
        second = _second(i, first, hand, owners[dest])
        controls = [r for r in parent["entries"] if r["site"] == n and r["case"] in ("exact", "zero")]
        require([r["case"] for r in controls] == ["exact", "zero"], "missing or repeated trial")
        comparisons = [_compare(first, buy, control, doc) for control in controls]
        rows.append(dict(index=i, route=tag, prior=prior, joint_index=sites[n]["joint"]["index"],
                         first=first, second=second, comparisons=comparisons))
    return rows


def _summary(rows):
    controls = [c for r in rows for c in r["comparisons"]]
    addresses = {(r[part]["source"], serialize(r[part]["position"])) for r in rows for part in ("first", "second")}
    require(len(addresses) == 2*len(rows) == 8, "repeated link address")
    return dict(links=len(rows), addresses=len(addresses), comparisons=len(controls),
                trial_addresses=len({c["index"] for c in controls}),
                equal_outputs=sum(c["same_output"] for c in controls),
                equal_controlled_inputs=sum(c["same_controlled_input"] for c in controls),
                links_with_equal_output=sum(any(c["same_output"] for c in r["comparisons"]) for r in rows),
                accept_sections=len({r["second"]["section"] for r in rows}),
                retained_debit_slots=sum(len(r["second"]["retained"]) for r in rows),
                cleared_slots=sum(len(r["second"]["cleared"]) for r in rows),
                zero_deletion_flags=sum(_same(r["second"]["deletion_flags"], [0]) for r in rows),
                second_insertions=sum(len(r["second"]["added"]) for r in rows))


@cache
def _public():
    parent = trials.report()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    rows = _join(parent, cost.load_report(), garuna.load_report(), _report("11"), blocks)
    return serialize(dict(schema="stoneage.quest.request-garuna-cost-links.r1", entries=rows,
                          summary=_summary(rows), sha256=digest(rows),
                          sources=dict(cost=cost.BLOB, garuna=garuna.BLOB, q11=REPORTS["11"],
                                       trials=parent["sha256"], sites=parent["sites_sha256"]),
                          limits=dict(funding_earned=False, route_continued=False, numbered_delivery=False,
                                      flag_semantics_inferred=False, joint_confirmation=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
