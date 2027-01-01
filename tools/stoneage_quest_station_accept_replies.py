"""Measure the same initial conditions as the 72 unresolved ACCEPT windows.

Existing isolated fixtures only. Both responses start from a fresh actor.
Do not treat a service stop as a return or dispatch external services.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_accept_openings as openings
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize


INPUTS_SHA = "cd5813c28c9ef4203255eff24f8b5af5906e88e36da008fd3f8ee4b81a33888e"
FIELDS = ("index", "script", "ordinal", "group", "number", "section", "before", "field30", "header")


def absent_debits(refs):
    """Distinct referenced IDs absent at the opening. No assumed quantity or debit."""
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in frozen_catalogue()["source_event_blocks"]}
    result = []
    for ref in refs:
        block = blocks[ref["script"], ref["ordinal"]]
        require(block["raw_type"] == "ACCEPT"
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == ref["section"],
                "unrelated debit reference")
        ids = set(block["item_numeric_refs"].get("DelItem", []))
        missing = ids - {item for slot, item in ref["before"][0]}
        if missing:
            result.append([ref["index"], sorted(missing)])
    return result


def targets():
    table = openings._targets(openings.index.collect()[1])
    base = openings.collect()
    vectors = list(openings._vectors(table, base["inputs"]))
    prior = outcomes.report()
    result = {}
    for i, (row, vector, scan) in enumerate(zip(prior["entries"], vectors, base["openings"], strict=True)):
        if row["status"] != "opening_only":
            continue
        path, ordinal, group, state = vector
        require(i == row["index"] and (path, ordinal, group) == (row["script"], row["ordinal"], row["group"])
                and row["header"] == scan[1] and scan[0] == [ordinal, group]
                and not row["witnesses"] and row["before"] == openings._post(state)
                and row["section"] == table[path, ordinal]["section"], "unresolved input changed")
        result[i] = (row, state, scan)
    require(len(result) == 72 and sum(r["number"] == 28 for r, _, _ in result.values()) == 45,
            "different unresolved set")
    ordered = [[row[k] for k in FIELDS] + [scan] for row, _, scan in result.values()]
    require(digest(ordered) == INPUTS_SHA, "input order or initial scan changed")
    require(absent_debits(r for r, _, _ in result.values()) == [
        [12, [2536]], [14, [2463]], [40, [2767, 2768]], [57, [2431]]], "different initial debit comparison")
    return result, vectors


def _observe(probe, script, target, option):
    ref, state, scan = target
    probe.field30 = ref["field30"]
    trace, _, _ = talk(probe, script, *probe.start(state), option=option)
    phases = trace["phases"]
    first = phases[0]
    row = compact(trace, reads="pages")
    opening = [row["selected"][0], first["header"], first["checks"], first["returns"]["ExChangeManEventCheck"]]
    require(serialize(opening) == serialize(scan) and not first["ops"] and first["state"] == ref["before"]
            and row["stop"] == "return" and phases[-1]["header"] is None, "different initial scan or incomplete return")
    require(row["headers"].count([12, 235]) == 1 and row["replies"][row["headers"].index([12, 235])] == option,
            "wrong response")
    if option == 8:
        require(not any(row[k] for k in ("changes", "cleared", "requested", "inserted"))
                and row["post"] == ref["before"], "decline changed state")
    return [row["selected"], row["headers"], row["replies"], row["changes"], row["cleared"],
            row["requested"], row["inserted"], row["post"], digest(row["read_pages"])]


def verify(root):
    rows, vectors = targets()
    raw, scripts = sources(root, [r["script"] for r, _, _ in rows.values()])
    names = symbols(raw)
    flags = {n for _, _, _, s in vectors for n in s.now + s.end}
    previous = {r["event_number"] for r in openings.qa.request_index()["requests"] if r["event_number"] > 0}
    allowed_flags = frozenset(flags | previous | {12, 22, 47, 55, 56, 57, 71, 105, 165, 172, 177, 180})
    results, failed = [], []
    for pos, target in rows.items():
        ref, _, scan = target
        probe = openings.qa.sp.BranchProbe(raw, names)
        probe.allowed_flags = allowed_flags

        def trial():
            return [_observe(probe, scripts[ref["script"]], target, option) for option in (4, 8)]
        print("ACCEPT case", pos, flush=True)
        try:
            pair = trial()
            require(serialize(pair) == serialize(trial()), "different repeat")
        except ValueError as exc:
            # Continue only on a fresh observer. Any missing row fails the job.
            failed.append(pos)
            known = ("unreviewed task flag", "wallet effect", "unreviewed boundary", "wrong response",
                     "different repeat", "decline changed state", "unexpected early mutation")
            print("ACCEPT unresolved", pos, str(exc) if str(exc) in known else "unverified", flush=True)
            continue
        record = [pos, digest([ref, scan]), *pair]
        print("ACCEPT_REPLY " + serialize(record), flush=True)
        results.append(record)
    require(not failed and len(results) == len(rows), f"unverified ACCEPT positions {failed}")
    return dict(openings=openings.BLOB, outcomes=outcomes.ROWS_SHA256, inputs=INPUTS_SHA, rows=len(results),
                repeat=2, sha256=digest(results), native_services=False, gameplay=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("ACCEPT_SUMMARY " + serialize(verify(parser.parse_args().root)))
