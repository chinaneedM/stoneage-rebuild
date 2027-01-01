"""Read-only QA for the missing single and joint REQUEST replies.

Use the existing isolated observers on the same controlled inputs as the
archived openings. Export no source bytes, message strings or player data.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_condition_coverage as coverage
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

SINGLE = (20, 23, 40, 43, 71, 74, 126, 206, 268, 272)
JOINT = (46, 57, 64, 77, 90, 97, 105, 110, 216, 223, 284)


def targets():
    doc = coverage.load_report()
    refs = coverage.request_index()["requests"]
    groups = coverage._resolve(refs, doc["supplements"])
    by_key = {coverage.anon._key(r): r for r in refs}
    cases = list(coverage._cases(groups))
    require(digest([[k, g, i, coverage.anon._post(s), b] for k, g, i, s, b in cases])
            == doc["inputs_sha256"], "different opening order")
    result = {}
    for pos in sorted(SINGLE + JOINT):
        key, group, inverted, state, bits = cases[pos]
        ref = by_key[key]
        selected, stop, header, read, delta = doc["observations"][pos]
        true_groups = [i for i, terms in enumerate(groups[key], 1)
                       if all(coverage._truth(terms, state, bits))]
        require(not inverted and true_groups == ([1, 2] if pos in JOINT else [group])
                and (group == 0) == (pos in JOINT)
                and selected == [ref["ordinal"], true_groups[0]] and stop == "return"
                and read is bool(bits) and delta is None and header in ([0, 12, 234], [0, 32, 234]),
                "wrong REQUEST input")
        result[pos] = dict(script=ref["path"], ordinal=ref["ordinal"], number=ref["event_number"],
                           section=ref["section_sha256"], closed=ref["closed"], group=group,
                           before=coverage.anon._post(state), field30=bits if read else None,
                           opening=doc["observations"][pos], state=state)
    return result


def _observe(probe, script, target, option):
    probe.field30 = target["field30"]
    bag, work = probe.start(target["state"])
    require(serialize(probe.state(bag)) == serialize(target["before"]), "changed fixture")
    trace, _, _ = talk(probe, script, bag, work, option=option)
    row = compact(trace, reads="pages")
    phases = trace["phases"]
    first = phases[0]
    opening = [row["selected"][0], first["stop"], first["header"], 30 in first["fields"], None]
    require(serialize(opening) == serialize(target["opening"]) and not first["ops"]
            and first["state"] == target["before"], "opening changed")
    require(row["stop"] == "return" and phases[-1]["header"] is None
            and all(not p["prices"] and not p["writes"] for p in phases)
            and probe.gold == probe.fixture_gold, "incomplete or paid observation")
    require(sum(h[0] == 12 for h in row["headers"]) == 1, "ambiguous option")
    if option == 8:
        require(not row["changes"] and not row["requested"] and not row["cleared"]
                and not row["inserted"] and row["post"] == target["before"], "refusal changed state")
    # Keep the numerical result. Retain a digest of the page-level read evidence.
    return [row["selected"], row["headers"], row["replies"], row["changes"], row["cleared"],
            row["requested"], row["inserted"], row["post"], digest(row["read_pages"])]


def verify(root):
    rows = targets()
    raw, scripts = sources(root, [r["script"] for r in rows.values()])
    names = symbols(raw)
    numbered = coverage.sp.BranchProbe(raw, names)
    anonymous = coverage.anon._Probe(raw, names)
    refs = coverage.request_index()["requests"]
    groups = coverage._resolve(refs, coverage.load_report()["supplements"])
    allowed = {n for values in groups.values() for g in values for k, _, n, _, _ in g
               if k in ("NOWEV", "ENDEV")}
    numbered.allowed_flags = frozenset(allowed | {r["event_number"] for r in refs if r["event_number"] > 0}
                                       | {12, 22, 47, 55, 56, 57, 71, 180})
    results = []
    for pos, target in rows.items():
        probe = anonymous if target["number"] == -1 else numbered
        def trial(option):
            return _observe(probe, scripts[target["script"]], target, option)
        print("REQUEST case", pos, flush=True)
        accept, decline = trial(4), trial(8)
        require(serialize([accept, decline]) == serialize([trial(4), trial(8)]), "different repeat")
        ref = {k: v for k, v in target.items() if k != "state"}
        record = [pos, digest(ref), accept, decline]
        print("REQUEST_REPLY " + serialize(record), flush=True)
        results.append(record)
    require(len(results) == 21, "incomplete reply set")
    return dict(conditions=coverage.BLOB, rows=len(results), repeat=2, sha256=digest(results),
                native_services=False, gameplay=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("REQUEST_SUMMARY " + serialize(verify(parser.parse_args().root)))
