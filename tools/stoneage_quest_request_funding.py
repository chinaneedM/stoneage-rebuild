"""Upper bounds on floor access with the supplied level-31 quest state.

The generous graphs ignore distance, presence, inventory and almost all
predicates. Negative results are scoped to this catalogue and unchanged flags.
A positive path is only a counterexample to relying on a floor graph alone.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_journey as journey
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest

EVENT = "king/event69_9"
FOCUS = {
    "genout/wpm_40_1_8": (40, 300, (31401, 92, 27)),
    "genout/wpm_40_13_1": (40, 300, (31301, 10, 104)),
    "genout/wpm_40_12_18": (40, 300, (31501, 32, 2)),
    "genout/wpm_117_6_5": (117, 1, (110, 23, 27)),
}
# Each alternative lists required completed flags followed by required active flags.
RULES = (
    (((4, 69, 70), (71,)), ((4, 69, 70), (71, 72))),
    (((4, 69, 70, 71), (72,)), ((4, 69, 70, 71, 72), ())),
)
ORIGINS = (31103, 31003)
SIZES = {"ordinary": 86, "timed": 88, "no_positive_amount": 155,
         "unfiltered_under_300": 545, "fixed_flags_under_300": 135}
GOALS = {200, 20401}


def _free(rules):
    return ",".join("&".join([*(f"ENDEV={n}" for n in done), *(f"NOWEV={n}" for n in active)])
                    for done, active in rules)


def _accepts(rules, done, active):
    return any(set(completed) <= set(done) and set(ongoing) <= set(active)
               for completed, ongoing in rules)


def _validate(rows):
    """Bind each expression and target to a specific segment, including NOFREE."""
    expected = [(EVENT, 0, "NOFREE", "LV>0", None, [])]
    expected.extend((EVENT, i, "TALKEVENT" + str(i), _free(terms), None, [[30621, 25, 22]])
                    for i, terms in enumerate(RULES, 1))
    expected.extend((p, 0, "PLAIN", "", fee, [list(target)]) for p, (_, fee, target) in FOCUS.items())
    require({k for k in rows if k[0] in (EVENT, *FOCUS)} == {(e[0], e[1]) for e in expected},
            "unexpected service sections")
    for path, index, marker, free, amount, targets in expected:
        r = rows[path, index]
        require(r["source_header_marker"] == marker and r["original_FREE_line_count"] == 1
                and r["original_FREE_decoded_cp950_utf8_sha256"] == sha256(free.encode("ascii")).hexdigest()
                and r["source_misc_numeric_fields"] == ({} if amount is None else {"MONEY": amount})
                and r["source_warp_coordinate_triples"] == targets
                and not r["source_unparsed_numeric_fields"], "wrong service terms")


def _services(doc):
    segments = doc["source_control_segments"]
    rows = {(s["script_path"], s["source_segment_ordinal"]): s for s in segments}
    require(doc["source"]["parent_RAR_sha256"] == CARRIER and len(rows) == len(segments) == 313,
            "condition carrier")
    _validate(rows)
    grouped = defaultdict(list)
    for (path, i), row in rows.items():
        grouped[path].append((i, row))
    placements = doc["source_create_references"]
    require(len(grouped) == 188 and len(placements) == 202, "service coverage")
    links, empty = [], 0
    for r in placements:
        name = r["original_source_script_path"]
        floor = r["floor_id"]
        require(name in grouped and type(floor) is int and floor > 0, "service floor")
        if name in FOCUS or name == EVENT:
            require(floor == (40 if name == EVENT else FOCUS[name][0]), "wrong fare origin")
        for i, row in grouped[name]:
            require(row["original_file_sha256"] == r["original_source_script_sha256"], "parameter identity")
            fee = row["source_misc_numeric_fields"].get("MONEY")
            key = (name, i, r["source_create_path"], r["source_create_brace_ordinal"])
            for target in row["source_warp_coordinate_triples"]:
                if target == [0, 0, 0]:
                    empty += 1
                    continue
                require(len(target) == 3 and all(type(n) is int and n >= 0 for n in target)
                        and target[0] > 0 and (fee is None or type(fee) is int), "service tuple")
                # These are floor-only edges. Never turn a synthetic origin into a map coordinate.
                links.append(access.Edge(key, (floor,), tuple(target), fee))
    require(len(links) == len({e.ref for e in links}) == 209 and empty == 94
            and Counter(e.condition for e in links) == {-1: 137, None: 68, 300: 3, 1: 1}
            and {e.ref[0] for e in links if (e.condition or 0) > 0} == set(FOCUS), "numeric coverage")
    return links


def _reachable(edges, start):
    graph = access._graph(edges)
    seen, stack = {start}, [start]
    while stack:
        for e in graph.get(stack.pop(), []):
            nxt = e.destination[0]
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _both(edges):
    a, b = (_reachable(edges, f) for f in ORIGINS)
    require(a == b, "asymmetric origin sets")
    return a


def _filter(links, done, active):
    return [e for e in links if (e.condition or 0) < 300 and
            (e.ref[0] != EVENT or _accepts(RULES[e.ref[1] - 1], done, active))]


def _case_flags():
    receipt = journey.load_report()
    journey.verify(receipt)
    states = set()
    for trial in receipt["balances"]["trials"]:
        items, now, end, level, field = trial["boundary"]
        require(items == [[5, 2414]] and now == [trial["origin"]] and not end and (level, field) == (31, 20),
                "unexpected state before fee")
        states.add((tuple(end), tuple(now)))
    require(states == {((), (23,)), ((), (24,))}, "origin flags")
    return sorted(states)


def _matrix():
    names = (4, 69, 70, 71, 72)
    counts = Counter()
    for status in product(range(3), repeat=len(names)):
        done = {n for n, v in zip(names, status) if v == 2}
        active = {n for n, v in zip(names, status) if v == 1}
        matches = tuple(_accepts(rule, done, active) for rule in RULES)
        require(matches == ({4, 69, 70} <= done and 71 in active,
                            {4, 69, 70, 71} <= done and 72 in done | active), "flag alternatives")
        counts[matches] += 1
    require(counts == {(False, False): 238, (True, False): 3, (False, True): 2}, "flag controls")
    return dict(distinct_states=sum(counts.values()), neither=238, first_only=3, second_only=2, both=0)


def _summary(floors):
    return dict(count=len(floors), sha256=digest(sorted(floors)), goals=sorted(GOALS & floors))


def _graph_report(links):
    ordinary, clock = access._classic()
    ordinary += access._extension()
    base = ordinary + clock
    require(len(ordinary) == 2814 and len(clock) == 14, "map scope")
    no_positive = [e for e in links if (e.condition or 0) <= 0]
    cheap = [e for e in links if (e.condition or 0) < 300]
    states = _case_flags()
    filtered, control = (_filter(links, done, now) for done, now in states)
    require(filtered == control and [(e.ref[0], e.ref[1]) for e in cheap if e not in filtered]
            == [(EVENT, 1), (EVENT, 2)], "different event gates")
    sets = dict(ordinary=_both(ordinary), timed=_both(base), no_positive_amount=_both(base + no_positive),
                unfiltered_under_300=_both(base + cheap), fixed_flags_under_300=_both(base + filtered))
    require({k: len(v) for k, v in sets.items()} == SIZES and sets["timed"] - sets["ordinary"] == {41, 42}
            and sets["timed"] < sets["fixed_flags_under_300"] < sets["no_positive_amount"]
            and not GOALS & sets["no_positive_amount"] and GOALS <= sets["unfiltered_under_300"]
            and 117 in sets["no_positive_amount"] - sets["fixed_flags_under_300"], "reachability boundary")
    inside = sets["no_positive_amount"]
    cut = [e for e in links if e.source[0] in inside and e.destination[0] not in inside]
    require(sorted((e.source[0], e.destination[0], e.condition) for e in cut)
            == [(40, 31401, 300), (40, 31501, 300), (117, 110, 1)], "unexpected outgoing service")
    individual = {}
    for edge in links:
        if edge.ref[0] in FOCUS:
            floors = _both(base + [edge])
            target = edge.destination[0]
            expands = target in (31401, 31501)
            require((floors & GOALS) == (GOALS if expands else set())
                    and len(floors) == (321 if expands else 88), "individual service trial")
            individual[str(target)] = dict(source=edge.source[0], amount=edge.condition, **_summary(floors))
    # Record the one-unit counterexample as an intentionally over-permissive graph.
    path = access._path(access._graph(base + cheap), 31103, 20401)
    require(path and any(e.ref[0] == EVENT for e in path if isinstance(e.ref, tuple))
            and sum(e.condition == 1 for e in path) == 1, "missing relaxed counterexample")
    example = [31103] + [e.destination[0] for e in path]
    return dict(floors={k: _summary(v) for k, v in sets.items()}, services=len(links),
                omitted_zero_targets=94, positive_amounts=individual,
                counterexample_only=example, flags=_matrix(), existing_state_matches=0), sets


def source_scope():
    doc = access._load(access.WARP, access.WARP_PIN)
    graph, sets = _graph_report(_services(doc))
    return dict(schema="stoneage.quest.request-funding.r1", source=access.WARP_PIN,
                journey=journey.BLOB, graph=graph,
                limits=dict(live_travel=False, earned_stone=False, waived_fee=False,
                            all_other_services_covered=False, event_state_changed=False,
                            original_condition_execution=False, production_write=False)), sets


def private_check(root):
    root = Path(root).resolve()
    doc = access._load(access.WARP, access.WARP_PIN)
    pins = {r[0]: (r[1], r[2]) for r in access.read(access.NPC)["source_files"]}
    require(all(pins[r["script_path"]][1] == r["original_file_sha256"]
                for r in doc["source_control_segments"]), "source pins")
    for name in (EVENT, *FOCUS):
        raw = checked(root, "data/npc/" + name, pins[name])
        records = [line for line in raw.splitlines() if line.startswith(
            (b"NOFREE", b"TALKEVENT", b"FREE:", b"WARP:", b"MONEY:"))]
        if name == EVENT:
            expected = ["NOFREE", "FREE:LV>0"]
            for i, terms in enumerate(RULES, 1):
                expected.extend([f"TALKEVENT{i}", "WARP:30621,25,22", "FREE:" + _free(terms)])
        else:
            _, fee, target = FOCUS[name]
            expected = ["WARP:" + ",".join(map(str, target)), "FREE:", f"MONEY:{fee}"]
        require(records == [line.encode("ascii") for line in expected], "private service fields")
    return source_scope()[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope()[0], sort_keys=True))
