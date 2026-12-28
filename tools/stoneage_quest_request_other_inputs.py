"""Compare REQUEST and flag-writer receipts outside the paired opening index.

A matching five-field image is a comparison between two addresses. A refusal
can retain that image and a conflicting writer can never supply a successor.
"""
import argparse
from collections import defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_pending_services as services
from tools import stoneage_quest_request_unnumbered as anon
from tools import stoneage_quest_request_unpaired as lone
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _source(blocks, module, position, kind, spec, group, before, obs):
    path, ordinal = spec["script"], spec["ordinal"]
    block = blocks[path, ordinal]
    require(_same([block["raw_type"], block["event_number"]], [spec["role"], spec["event_no"]])
            and type(ordinal) is int, "wrong source owner")
    if "section" in obs:
        require(kind == "writer" and obs["decline"] is True and _same(obs["section"], ordinal)
                and _same(before, obs["post"]), "changed refusal")
    else:
        require(obs["stop"] == "return" and _same(obs["selected"][0], [ordinal, group]),
                "wrong returned selection")
    post = obs["post"]
    overlap = sorted(set(post[1]) & set(post[2]))
    require(not overlap or kind == "writer", "conflicting request image")
    return dict(kind=kind, source=module.NAME, position=position, trace=digest(obs),
                script=path, ordinal=ordinal, group=group, section=block[services.decisions.SECTION],
                role=spec["role"], number=spec["event_no"], before=before, post=post, overlap=overlap)


def _anonymous(blocks, first, second):
    require(second["unnumbered_blob"] == anon.BLOB, "unbound second groups")
    result = []
    for section in first["sections"]:
        key = section["key"]
        path, ordinal = key.rsplit("#", 1)
        spec = dict(script=path, ordinal=int(ordinal), role="REQUEST", event_no=-1)
        groups = anon._terms(section["condition"])
        for j, terms in enumerate(groups, 1):
            module, name, data = ((anon, "observations", first) if j == 1 else
                                  (conditions, "second_unnumbered", second))
            state = anon._inputs(groups) if j == 1 else conditions._input(terms)[0]
            obs = data[name][key]
            row = _source(blocks, module, [name, key], "anonymous", spec, j, anon._post(state), obs)
            require(row["section"] == section["section"] and _same(row["post"][1:], row["before"][1:]),
                    "different unnumbered request")
            row.update(owner=section["owner"], create_block=section["block"],
                       inserted=obs["inserted"], cleared=obs["cleared"], requested=obs["requested"])
            result.append(row)
    require(len(result) == 30 and len({r["section"] for r in result}) == 23
            and {r["position"][1] for r in result if r["group"] == 2} == set(second["second_unnumbered"])
            and len({r["trace"] for r in result}) == 26 and len({digest(r["post"]) for r in result}) == 24,
            "unnumbered receipt scope")
    return result


def _unpaired(blocks, doc):
    obs = doc["observations"]
    events = doc["sources"]["events"]
    requests, writers = [], []
    for key, info in sorted(events.items(), key=lambda kv: int(kv[0])):
        request = obs["requests"][key]
        requests.append(_source(blocks, lone, ["observations", "requests", key], "unpaired",
                                info["request"], 1, info["start"], request))
        if key == "54":
            requests.append(_source(blocks, lone, ["observations", "carried_54"], "carried",
                                    info["request"], 1, obs["requests"]["30"]["post"], obs["carried_54"]))
        for spec in info["setters"]:
            address = f"{key}/{spec['ordinal']}"
            prefix = doc["writer_prefixes"].get(address, [])
            if prefix:
                previous = obs["carried_54"] if prefix == [30, 54] else obs["requests"][str(prefix[0])]
                before = previous["post"]
            else:
                before = doc["independent_inputs"][address]
            record = obs["writers"][address]
            row = _source(blocks, lone, ["observations", "writers", address], "writer",
                          spec, 1, before, record)
            require(int(key) in blocks[row["script"], row["ordinal"]]["end_set_flags"]
                    and _same(row["overlap"], [] if "section" in record else [int(key)]),
                    "different writer target or outcome")
            row.update(flag=int(key), prefix=prefix, refusal="section" in record)
            writers.append(row)
    require(len(requests) == 12 and len(writers) == 11
            and {w["position"][-1] for w in writers} == set(obs["writers"])
            and sum(r["refusal"] for r in writers) == 6, "unpaired source scope")
    return requests, writers


def _link(row, trial, blocks, pending):
    require(_same(trial["before"], row["post"]) and not row["overlap"]
            and _same(trial["roster"], []) and trial["field30"] is None
            and "post" not in trial, "ineligible service input")
    block = services._owner(blocks, trial)
    same_owner = all(_same(row[k], trial[k]) for k in ("script", "ordinal", "section", "group"))
    require(same_owner == (row["kind"] == "writer"), "refusal owner or request section changed")
    # A trial position and an opening index belong to different arrays.
    pairs = [pair for pair in pending if pair["source"] == trial["source"]
             and _same(pair["position"], trial["position"])]
    require(all(not pair["equal"]["section"] and not pair["equal"]["ordinal"]
                and not pair["exact_input"] for pair in pairs), "review possible opening match")
    keys = ("source", "position", "script", "ordinal", "group", "section", "number", "stop", "trace_sha256")
    return dict(**{k: trial[k] for k in keys}, end_flags=block["end_set_flags"], same_owner=same_owner,
                wrong_section_openings=[p["target_index"] for p in pairs])


def _join(requests, writers, evidence, blocks):
    by_state = defaultdict(list)
    excluded, variants = [], 0
    for trial in evidence["trials"]:
        require(trial["field30"] is None and "post" not in trial, "unreviewed service scope")
        if trial["roster"]:
            excluded.append(trial["position"])
            continue
        variants += trial["source"] == services.variants.NAME
        by_state[serialize(trial["before"])].append(trial)
    eligible = sum(map(len, by_state.values()))
    require(len(excluded) == 12 and eligible == 162 and variants == 111, "service input count")
    result = []
    for row in [*requests, *writers]:
        links = [_link(row, trial, blocks, evidence["same_script_pairs"])
                 for trial in by_state.get(serialize(row["post"]), [])]
        result.append(dict(row, comparisons=links))
    # Review each direction separately. The two 2603 requests have reversed
    # group numbers at the independent service. Request 72 reaches a state
    # equal to the input of a section declaring flag 71, not its own writer.
    actual = [(r["kind"], r["position"][-1], r["group"], t["position"], t["group"],
               t["end_flags"], t["wrong_section_openings"]) for r in result for t in r["comparisons"]]
    expected = [("anonymous", "seimu/event/event01_1#4", 1, ["trials", 59], 2, [], [59, 60]),
                ("anonymous", "seimu/event/event01_1#4", 2, ["trials", 58], 1, [], [59, 60])]
    expected += [("unpaired", str(n), 1, ["trials", i], 1, [flag], [])
                 for n, i, flag in ((66, 43, 66), (67, 45, 67), (68, 44, 68), (72, 34, 71))]
    expected += [("writer", key, 1, ["trials", i], 1, [int(key.split("/")[0])], [])
                 for key, i in (("54/2", 33), ("66/4", 43), ("67/4", 45), ("68/4", 44),
                                ("70/12", 40), ("72/1", 35))]
    require(_same([list(x) for x in actual], [list(x) for x in expected])
            and all(t["source"] == services.decisions.NAME for r in result for t in r["comparisons"]),
            "review changed service comparisons")
    summary = dict(request_inputs=len(requests), unnumbered_inputs=sum(r["kind"] == "anonymous" for r in requests),
                   writer_inputs=len(writers), writer_conflicts=sum(bool(w["overlap"]) for w in writers),
                   service_inputs=eligible, variants=variants, excluded_rosters=len(excluded),
                   request_matches=sum(x[0] != "writer" for x in actual),
                   writer_matches=sum(x[0] == "writer" for x in actual),
                   distinct_decision_positions=len({x[3][1] for x in actual}),
                   variant_matches=sum(x[3][0] == "indices" for x in actual))
    return result, excluded, summary


@cache
def _verified():
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    first, second, doc = anon.load_report(), conditions.load_report(), lone.load_report()
    anonymous = _anonymous(blocks, first, second)
    requests, writers = _unpaired(blocks, doc)
    evidence = services.report()
    entries, excluded, summary = _join(anonymous + requests, writers, evidence, blocks)
    sources = dict(catalogue=services.CATALOGUE_BLOB, pending_services_sha256=evidence["sha256"],
                   receipts={m.NAME: m.BLOB for m in
                             (anon, conditions, lone, lone.previous, services.decisions, services.variants)})
    result = dict(schema="stoneage.quest.request-other-inputs.r1", sources=sources, summary=summary,
                  entries=entries, excluded_roster_positions=excluded,
                  limits=dict(continuous_contact=False, service_return=False, writer_conflict_reused=False,
                              new_opening_reply=False, gameplay_enabled=False, player_write=False))
    result["sha256"] = digest(result)
    return serialize(result)


def report():
    return json.loads(_verified())


def verify(document=None):
    expected = report()
    require(document is None or _same(expected, document), "other input evidence drift")
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = verify()
    print(serialize(result if parser.parse_args().details else
                    {k: result[k] for k in ("summary", "sources", "sha256")}))
