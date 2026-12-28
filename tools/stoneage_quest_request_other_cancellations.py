"""Address the fourteen recorded refusals at ten positive, unpaired ACCEPTs.

A refusal closes that observation. Other replies are independent comparisons.
The same source address may inform several comparisons but occurs only once
in evidence. A pet or random service stop supplies no post state.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_batch_deliveries as batch
from tools import stoneage_quest_request_delivery_revisits as revisits
from tools import stoneage_quest_request_other_accept as offers
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_team_checks as teams
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FIELDS = ["slots", "now", "end", "level", "field17", "roster"]


def _location(module, position, row):
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(row))


def _entries(doc, cases, blocks):
    require(digest([[p, tag, _post(s), pets] for p, tag, s, pets in cases]) == doc["inputs_sha256"],
            "changed offer input or roster")
    entries = []
    for i, ((path, tag, state, pets), key, raw) in enumerate(zip(
            cases, doc["cases"], doc["observations"], strict=True)):
        ordinal, n = offers.EXPECTED[path]
        require(_same(key, [path, ordinal, 1, tag]), "shifted offer or case")
        if not raw.get("declined"):
            continue
        index, block = blocks[path, ordinal]
        require(raw["declined"] is True and raw["stop"] == "return" and tag in ("full", "union", "fifth")
                and _same(raw["selected"], [ordinal, 1]) and _same(raw["headers"], [decisions.OFFER])
                and block["raw_type"] == "ACCEPT" and _same(block["event_number"], n)
                and _same(block["end_set_flags"], [] if n == 12 else [offers.CROSS.get(path, n)]),
                "changed refusal, number or completion operand")
        entries.append(dict(**_location(offers, ["observations", i], raw), index=i, case=tag,
                            case_position=["cases", i], case_trace=digest(key), script=path, ordinal=ordinal,
                            group=1, section=block[decisions.SECTION], catalogue_index=index, number=n,
                            end_flags=block["end_set_flags"], before=_post(state), roster=list(map(list, pets)),
                            selected=raw["selected"], header=raw["headers"][0], reads=raw["reads"],
                            declined=True, stop=raw["stop"]))
    require(len(entries) == 14 and Counter(r["case"] for r in entries) == dict(full=10, union=1, fifth=3),
            "missing cancellation address")
    return entries


def _ref(owner, module, position, raw, before, kind, *, roster=None, **details):
    return dict(**_location(module, position, raw), script=owner["script"], ordinal=owner["ordinal"],
                group=owner["group"], section=owner["section"], number=owner["number"], kind=kind,
                before=before, roster=roster if roster is not None else [], **details)


def _revisit(refs, tag, raw):
    i, check = refs["53-"+tag]
    first = [raw[k] for k in ("requested", "inserted", "post")]
    require(_same(check[2:], [first, [[], [], raw["post"]]]), "revisit with a different first outcome")
    return _location(revisits, ["checks", i], check)


def _batches(owners):
    # Use the established source iterator. Its opening comparison covers
    # the principal input only. Here the union refusal has its own address.
    repeat = _load(revisits.NAME, revisits.BLOB)
    refs = {c[0]: (i, c) for i, c in enumerate(repeat["checks"]) if c[0].startswith("53-")}
    modules = {m.NAME: m for m in (batch.quartet, batch.routes, batch.other)}
    used = set()
    for meta, raw in batch._samples():
        path = meta["script"]
        if path not in (offers.MATERIAL, offers.quartet.PATHS[12]):
            continue
        op = owners[path]
        source = modules[meta["source"]]
        require(_same(raw["selected"][0], op["selected"]) and _same([0, *raw["headers"][0]], op["header"])
                and _same(raw["replies"][:2], [4, 1]) and raw["stop"] == "return"
                and (source is batch.other) == (path == offers.MATERIAL), "different batch opening or source")
        stable = _same(raw["selected"][2], op["selected"])
        written = [a[1] for _, steps in raw["changes"] for a in steps if a[0] == "finish"]
        require(_same(written, op["end_flags"] if stable else [])
                and all(flag in raw["post"][2] for flag in written)
                and (stable or not raw["changes"]), "changed selection or flag return")
        revisit = None
        if source is batch.other:
            require(_same(raw["cancel_post"], meta["before"]), "changed cancellation snapshot")
            if written:
                revisit = _revisit(refs, meta["position"][-1], raw)
                used.add(revisit["position"][-1])
        yield _ref(op, source, meta["position"], raw, meta["before"], "returned" if stable else "redirected",
                   fault=meta["fault"], target=meta["target"], drift=meta["drift_phase"], effective=meta["effective"],
                   post=raw["post"], selected=raw["selected"], replies=raw["replies"], stop=raw["stop"],
                   requested=raw["requested"], inserted=raw["inserted"], cleared=raw["cleared"],
                   finish=written, revisit=revisit)
    require(len(used) == len(refs) == 38, "unbound or duplicated revisit")


def _stops(owners):
    data, rows = decisions.collect()
    review = _load(teams.NAME, teams.BLOB)
    require(review["previous"][0] == decisions.BLOB, "unbound team comparisons")
    t = -1
    for i, (r, trial) in enumerate(zip(rows, data["trials"], strict=True)):
        if r["stop"] == decisions.TEAM:
            t += 1
        if r["source"] != "other_number":
            continue
        op = owners[r["script"]]
        scans = r["scans"]
        last = scans[-1]
        require(all(_same(r[k], op[k]) for k in ("script", "ordinal", "group", "section", "before", "roster", "header"))
                and _same(trial, [scans, r["reads_sha256"]]) and _same([s[0] for s in scans], [None, 8, 4, 1])
                and _same([last[1][-1], last[2]["ExChangeManEventCheck"][-1]], op["selected"])
                and _same(last[3:], [None, r["stop"], [], [], []]) and "post" not in r,
                "foreign decision, roster or unsupported return")
        yield _ref(op, decisions, ["trials", i], trial, r["before"], "service_stop",
                   roster=r["roster"], stop=r["stop"], replies=[4, 1], selected=op["selected"])
        if r["stop"] != decisions.TEAM:
            continue
        # The full roster was used for the opening and decision. These
        # permutations replace only the roster checked at the final reply.
        for j, ((tag, final), observation) in enumerate(zip(
                teams._orders(r["roster"]), review["observations"][t], strict=True)):
            record = teams._verify(r, tag, r["before"], r["roster"], scans[-2][1:3], final,
                                   last[1:3], op["selected"], observation)
            require(record["stop"] == teams.TRANSFER and _same(record["decision_selected"], op["selected"]),
                    "incorrect transfer boundary")
            yield _ref(op, teams, ["observations", t, j], observation, record["before"], "transfer_stop",
                       roster=record["initial"], final_roster=record["final"], stop=record["stop"],
                       trial=tag, decision_position=["trials", i], selected=record["selected"])


def _earlier(owners):
    lone = offers.unpaired
    doc = _load(lone.NAME, lone.BLOB)
    for path, flag in offers.CROSS.items():
        op = owners[path]
        key = f"{flag}/{op['ordinal']}"
        source = doc["sources"]["events"][str(flag)]["setters"]
        raw = doc["observations"]["writers"][key]
        earlier = doc["observations"]["requests"][str(flag)]
        require(len(source) == 1 and source[0]["script"] == path and source[0]["event_no"] == op["number"] != flag
                and _same([source[0]["ordinal"], raw["section"]], [op["ordinal"]]*2)
                and _same(doc["writer_prefixes"][key], [flag]) and raw["decline"] is True
                and _same(raw["headers"], [op["header"]]) and _same(earlier["post"], raw["post"])
                and _same(raw["post"], op["before"]), "wrong cross-number refusal or request input")
        yield _ref(op, lone, ["observations", "writers", key], raw, earlier["post"], "earlier_decline",
                   request_position=["observations", "requests", str(flag)], target_flag=flag)
    split = offers.divergent
    doc = _load(split.NAME, split.BLOB)
    op = owners[split.PATHS[4]]
    route = doc["observations"]["initial"]
    prior, boundary = route[-2:]
    require(doc["cases"][0][0] == "initial" and doc["cases"][0][2][-1] == 5
            and _same(prior["post"], op["before"]) and boundary["stop"] == decisions.RANDOM
            and _same(boundary["headers"], [op["header"], decisions.FINAL])
            and _same(boundary["replies"], [4, 1]) and not boundary["calls"] and "post" not in boundary,
            "wrong carried input or random service boundary")
    # The preceding return belongs to script 5. The boundary in script
    # 4 retained headers, but no independent selection or final state.
    yield _ref(op, split, ["observations", "initial", len(route)-1], boundary, prior["post"],
               "earlier_stop", stop=boundary["stop"], replies=boundary["replies"],
               previous_position=["observations", "initial", len(route)-2], previous_script=split.PATHS[5])


def _links(op, evidence):
    refs = []
    for i, w in enumerate(evidence):
        if w["script"] != op["script"]:
            continue
        require(all(_same(w[k], op[k]) for k in ("ordinal", "group", "section", "number")),
                "foreign comparison group")
        prior = [*op["before"], op["roster"]]
        other = [*w["before"], w["roster"]]
        differences = [f for f, a, b in zip(FIELDS, prior, other, strict=True) if not _same(a, b)]
        changed = bool(w.get("drift")) or ("final_roster" in w and not _same(w["roster"], w["final_roster"]))
        refs.append(dict(evidence_index=i, differences=differences, changed=changed, fault=w.get("fault")))
    kinds = {evidence[r["evidence_index"]]["kind"] for r in refs
             if not r["differences"] and not r["changed"] and not r["fault"]}
    return refs, ("returned" if "returned" in kinds else
                  "stopped" if "service_stop" in kinds else "decline_only")


def _join(entries, evidence):
    addresses = {(w["source"], tuple(w["position"])) for w in evidence}
    require(len(addresses) == len(evidence) and len({r["index"] for r in entries}) == len(entries),
            "reused address counted twice")
    for op in entries:
        op["comparisons"], op["status"] = _links(op, evidence)
    full = [r for r in entries if r["case"] == "full"]
    require(len({r["script"] for r in full}) == len(full) == 10
            and len({r["evidence_index"] for op in full for r in op["comparisons"]}) == len(evidence),
            "evidence outside the ten groups")
    return dict(cancellations=len(entries), groups=len(full), numbers=len({r["number"] for r in full}),
                cross_number=sum(r["script"] in offers.CROSS for r in full),
                full=dict(Counter(r["status"] for r in full)), all_cases=dict(Counter(r["status"] for r in entries)),
                evidence_addresses=len(evidence), evidence_traces=len({w["trace"] for w in evidence}),
                kinds=dict(Counter(w["kind"] for w in evidence)), revisits=sum(bool(w.get("revisit")) for w in evidence),
                comparison_links=sum(len(r["comparisons"]) for r in entries))


@cache
def _public():
    doc = offers.collect()
    terms = offers._terms_for(offers._targets(offers.index.collect()[1]), doc["supplements"])
    blocks = {(b["script_path"], b["script_block_ordinal"]): (i, b)
              for i, b in enumerate(frozen_catalogue()["source_event_blocks"])}
    entries = _entries(doc, list(offers._cases(terms)), blocks)
    owners = {r["script"]: r for r in entries if r["case"] == "full"}
    evidence = [*_batches(owners), *_stops(owners), *_earlier(owners)]
    summary = _join(entries, evidence)
    return serialize(dict(schema="stoneage.quest.request-other-cancellations.r1", entries=entries,
                          evidence=evidence, summary=summary, sha256=digest([entries, evidence]),
                          limits=dict(shared_trial=False, service_return=False, receipt_is_successor=False,
                                      new_confirmation=False, gameplay=False, player_write=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
