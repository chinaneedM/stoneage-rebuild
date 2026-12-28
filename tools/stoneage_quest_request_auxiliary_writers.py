"""Audit eight EndSetFlg sections outside the 52 numbered REQUEST targets.

Count only addressable raw traces that finish the declared operands and
return a post-state. Expanded masks, expected rows and service entries
do not add addresses. Returned overlap remains a conflict.
"""
import argparse
from collections import Counter

from tools import stoneage_quest_request_flag_71 as flag
from tools import stoneage_quest_request_flag_masks as masks
from tools import stoneage_quest_request_other_debits as materials
from tools import stoneage_quest_request_team_checks as checks
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

service, offers = flag.service, materials.openings
POSITIONS = (330, 575, 807, 818, 1011, 1018, 1025, 1053)


def _owners():
    blocks = frozen_catalogue()["source_event_blocks"]
    targets = {b["event_number"] for b in blocks if b["raw_type"] == "REQUEST" and b["event_number"] > 0}
    multi = _load(flag.prior.NAME, flag.prior.BLOB)["sources"]["multi_setters"]
    overrides = {(p, i): values for p, i, values in multi}
    require(len(targets) == 52 and _same(multi, [[p, i, flags] for (p, i), flags in flag.prior.MULTI.items()]),
            "changed flag operands")
    owners = {}
    for index, block in enumerate(blocks):
        if "EndSetFlg" not in block["source_operations"]:
            continue
        path, i = block["script_path"], block["script_block_ordinal"]
        flags = overrides.get((path, i), block["end_set_flags"])
        if targets.isdisjoint(flags):
            require(flags and block["raw_type"] == "ACCEPT", "unbound auxiliary setter")
            owners[index] = dict(index=index, script=path, ordinal=i, section=block[service.SECTION],
                                 flags=flags, observed_returns=[], controls=[])
    require(tuple(owners) == POSITIONS, "different auxiliary writer scope")
    return owners


def _location(module, position, row):
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(row))


def _returned(owner, module, path, row):
    ops = row["ops"] if "ops" in row else [op for _, actions in row["changes"] for op in actions]
    finish = [op[1] for op in ops if op[0] == "finish"]
    require(_same(finish, owner["flags"]) and _same(row["selected"], [[owner["ordinal"], 1]]*3)
            and row["stop"] == "return" and "post" in row, "unconfirmed writer or wrong selection")
    post = row["post"]
    require(all(n in post[2] for n in finish) and
            (owner["index"] != 807 or (71 in post[1] and 71 not in post[2])), "wrong finished state")
    ref = _location(module, path, row)
    ref.update(finish=finish, post=post, cleared=row["cleared"], inserted=row["inserted"],
               conflict=sorted(set(post[1]) & set(post[2])))
    owner["observed_returns"].append(ref)


def _returns(owners):
    material, king = owners[330], owners[807]
    require(material["script"] == materials.PATH and king["script"] == flag.A, "different writer")
    for tag, row in _load(materials.NAME, materials.BLOB)["observations"].items():
        if row["changes"]:
            _returned(material, materials, ["observations", tag], row)

    debit = flag.exceptions
    doc = _load(debit.NAME, debit.BLOB)
    require(any(_same([r[0], r[1], r[3]], [king["script"], king["ordinal"], king["section"]])
                for r in doc["lines"]), "unrelated debit section")
    for i, (script, _, row) in enumerate(doc["trials"]):
        if script == king["script"]:
            _returned(king, debit, ["trials", i, 2], row)

    doc = _load(flag.NAME, flag.BLOB)
    require(flag._check_owners(doc["flag_positions"]) == doc["owner_sections"]
            and doc["owner_sections"][1:] == [king["section"], owners[818]["section"]]
            and doc["order"][2] == king["script"], "wrong flag history")
    flag._contrast(doc["independent"])
    for tag, route in doc["routes"].items():
        _returned(king, flag, ["routes", tag, "rows", 2], route["rows"][2])
    matrix = _load(masks.NAME, masks.BLOB)
    require(matrix["script"] == king["script"] and matrix["sections"][king["ordinal"]] == king["section"],
            "unrelated mask section")
    for i, witness in enumerate(matrix["witnesses"]):
        if _same(witness["trace"]["selected"][-1], [king["ordinal"], 1]):
            _returned(king, masks, ["witnesses", i, "trace"], witness["trace"])
    return doc["routes"]


def _controls(owners, routes):
    targets = {(r["script"], r["ordinal"]): r for r in owners.values()}
    doc = _load(offers.NAME, offers.BLOB)
    for i, ((p, ordinal, group, tag), row) in enumerate(zip(doc["cases"], doc["observations"], strict=True)):
        if (p, ordinal) not in targets:
            continue
        owner = targets[p, ordinal]
        if row.get("declined"):
            require(_same(row["selected"], [ordinal, group]) and row["stop"] == "return", "wrong refusal")
            kind = "decline"
        elif row["stop"] == "early_write_guard":
            require(_same(row["ops"], [["take", owner["flags"][0]]]), "unrelated active-flag guard")
            kind = "early_write_guard"
        else:
            continue
        owner["controls"].append(dict(_location(offers, ["observations", i], row), case=tag, kind=kind))

    trials = _load(service.NAME, service.BLOB)["trials"]
    for index, pos, stop in ((575, 28, service.RANDOM), (818, 34, service.RANDOM),
                             (1025, 46, service.TEAM), (1053, 51, service.PET)):
        owner = owners[index]
        row = service.verified_row(dict(owner, group=1))
        service.check_observation(row, position=pos)
        require(row["section"] == owner["section"] and row["stop"] == stop and "post" not in row
                and _same(trials[pos], [row["scans"], row["reads_sha256"]]), "incorrect service boundary")
        owner["controls"].append(dict(_location(service, ["trials", pos], trials[pos]), kind=stop))
        if index == 818:
            for tag, route in routes.items():
                edge = route["boundary"]
                require(_same([edge["scans"], edge["reads_sha256"]], trials[pos]) and "post" not in edge
                        and _same(edge["before"], route["rows"][-1]["post"])
                        and 71 in edge["before"][1] and 71 not in edge["before"][2], "inferred finish 71")
                owner["controls"].append(dict(_location(flag, ["routes", tag, "boundary"], edge), kind=stop))
        if index == 1025:
            i = sum(scan[-1][4] == service.TEAM for scan, _ in trials[:pos])
            group = _load(checks.NAME, checks.BLOB)["observations"][i]
            require(i == 2 and len(group) == 6, "changed team control group")
            for j, scan in enumerate(group):
                require(_same(scan[:2], row["scans"][-1][1:3]) and scan[2] == checks.TRANSFER
                        and scan[3] == ["_NPC_AcceptDel"], "unobserved transfer")
                ref = _location(checks, ["observations", i, j], scan)
                owner["controls"].append(dict(ref, kind=checks.TRANSFER))


def report():
    owners = _owners()
    _controls(owners, _returns(owners))
    rows = list(owners.values())
    returns = [ref for r in rows for ref in r["observed_returns"]]
    conflicts = sum(bool(ref["conflict"]) for ref in returns)
    require([len(r["observed_returns"]) for r in rows] == [38, 0, 18, 0, 0, 0, 0, 0]
            and conflicts == 9 and all(r["controls"] or r["observed_returns"] for r in rows),
            "changed auxiliary writer evidence")
    summary = dict(sections=len(rows), returned_sections=sum(bool(r["observed_returns"]) for r in rows),
                   observed_returns=len(returns), conflicts=conflicts,
                   finish_calls=sum(len(ref["finish"]) for ref in returns),
                   controls=dict(Counter(ref["kind"] for r in rows for ref in r["controls"])))
    result = dict(schema="stoneage.quest.request-auxiliary-writers.r1", entries=rows, summary=summary,
                  limits=dict(expanded_rows_counted=False, service_return=False, conflict_repaired=False,
                              earned_inputs=False, transfer=False, player_write=False, gameplay_enabled=False))
    result["sha256"] = digest(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else
                    {k: data[k] for k in ("schema", "summary", "sha256")}))
