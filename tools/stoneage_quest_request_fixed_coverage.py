"""Cross-check the unique fixed pairs of the existing request-site index.

The denominator is the 28 unambiguous section pairs, not the full quest
catalogue. Returned windows never imply a traversable route.
"""
from collections import Counter
import json

from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_collections as materials
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_sink as sink
from tools import stoneage_quest_request_sites as sites
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest

# Groups classify *window state continuity only*. A group is not a release grade.
WINDOWS = (1, 3, 5, 8, 9, 18, 19, 23, 24, 25, 26, 41, 42)
SEPARATE = (13, 39, 40)
OFFER = (15, 16)
STOPPED = (45,)
OTHERS = {"multiple_fixed": [32, 33, 34, 44], "random_region": [35],
          "shared_cell": [38], "center_missing_time": [63, 64, 65]}


def _cases():
    def pair(n, mod, rows, i, j):
        return n, mod.BLOB, rows[i], rows[j]

    one = first.load_report()["observations"]["route"]
    yield pair(1, first, one, 0, 2)
    early = chain.load_report()
    chain.verify(early)
    for n, i in ((3, 0), (5, 2)):
        yield pair(n, chain, early["observation"]["main"], i, i+1)
    joined = routes.load_report()
    routes.verify(joined)
    for n, group, i, j in ((8, "transfer", 3, 4), (41, "interlock", 0, 2), (42, "interlock", 1, 3)):
        yield pair(n, routes, joined["observation"][group]["main"], i, j)
    for rows in quartet.load_report()["observations"]["routes"].values():
        yield pair(9, quartet, rows, 0, 6)
    source = materials.load_report()["observations"]
    for n in (13, 45):
        row = source[str(n)]
        for mask in ((14, 15) if n == 13 else (31,)):
            yield n, materials.BLOB, row["request"], row["matrix"][str(mask)]
    for name, record in roster.load_report()["observations"].items():
        for pos in ("above", "fifth"):
            yield int(name), roster.BLOB, record["request"], record["offers"][pos]
    loop = jaruga.load_report()["observations"]["route"]
    yield pair(18, jaruga, loop, 0, 4)
    yield pair(19, jaruga, loop, 1, 3)
    for name, rows in garuna.load_report()["observations"]["routes"].items():
        a, b = map(int, name.split("-"))
        yield pair(a, garuna, rows, 0, 1)
        yield pair(b, garuna, rows, 2, 4)
    for n, module in ((39, ruri), (40, sink)):
        d = module.load_report()["observations"]
        require("post" not in d["boundary"] and d["boundary"]["stop"] == ruri.SERVICE, "service changed")
        yield n, module.BLOB, d["route"][0], d["independent"]


def _record(pair, blob, start, end):
    n = pair["number"]
    request, accept = pair["request"], pair["accept"]
    require(start["selected"][0][0] == request["ordinal"] and start["stop"] == "return"
            and n in start["post"][1] and n not in start["post"][2]
            and any(["take", n] in ops for _,ops in start["changes"]), "missing active state")
    kind = "same_sequence" if n in WINDOWS else "independent_input"
    if n in OFFER:
        require(end["section"] == [accept["ordinal"],1] and end["header"] == [0,12,235]
                and end["post"] == start["post"] and end["declined_header"] is None, "unverified hand-in")
        kind = "offer_declined"
    else:
        require(end["selected"][0][0] == accept["ordinal"], "wrong section")
        if n in STOPPED:
            require(end["stop"] == ruri.SERVICE and "post" not in end, "unknown service result")
            kind = "service_stop"
        else:
            require(end["stop"] == "return" and n not in end["post"][1] and n in end["post"][2]
                    and any(["finish", n] in ops for _,ops in end["changes"]), "missing finish")
    return dict(number=n, blob=blob, kind=kind, request=request["keys"][0], accept=accept["keys"][0],
                identity=digest([request, accept]))


def _build(index, cases):
    fixed = {}
    other = {}
    for p in index["pairs"]:
        n = p["number"]
        require(type(n) is int and p["qualification"] in {"unique_fixed", *OTHERS}, "unknown qualification")
        if p["qualification"] == "unique_fixed":
            require(n not in fixed and all(len(p[k]["keys"]) == 1 for k in ("request","accept")), "owner drift")
            fixed[n] = p
        else:
            other.setdefault(p["qualification"], []).append(n)
    require(other == OTHERS and sorted(fixed) == sorted(WINDOWS + SEPARATE + OFFER + STOPPED)
            and len(index["pairs"]) == 28, "site census")
    output, counts = {}, Counter()
    for n, blob, start, end in cases:
        require(type(n) is int and n in fixed, "case outside fixed set")
        row = _record(fixed[n], blob, start, end)
        require(output.setdefault(n, row) == row, "inconsistent repeated pair")
        counts[n] += 1
    require(set(output) == set(fixed) and all(
        count == (2 if n in (9,13,15,16,23,24,25,26) else 1) for n,count in counts.items()),
        "missing or repeated evidence")
    rows = [dict(output[n], witnesses=counts[n]) for n in sorted(output)]
    return dict(schema="stoneage.quest.request-fixed-coverage.r1", site_sha256=digest(index), rows=rows,
                classes=dict(Counter(r["kind"] for r in rows)), other_pairs=other,
                limits=dict(full_catalogue=False, all_traversable=False, all_handoffs=False,
                            native_runtime=False, player_write=False, stage_frozen=False))


def report():
    return _build(sites.site_report(), _cases())


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
