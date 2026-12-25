"""Directed floor witnesses for the retained task sequences, with no world mutation.

Reconstruct the 1,067-floor profile's ordinary edges from public receipts. A
floor path does not prove a walk between its landing and next departure. The
separate timed, dialogue and paid references are never added to that profile.
"""
import argparse
from collections import Counter, defaultdict, deque
from itertools import product
import json
from typing import NamedTuple

from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_transfer as transfer
from tools.stoneage_materializable_world_topology import GEOMETRY_REPORT_REF, _fields, _position
from tools.stoneage_ordered_runtime_world_topology import CREATE_ORDER_REPORT_REF, parse_create_order_audit
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, ROOT, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_sites import site_report

PINS = {
    "1067-WARP-CENSUS-CI-20261220": "9a2485eb8907297a3b7cb40d4fa094b638024dff",
    "1067-OWNER-JOINT-ACCEPTANCE-20261222": "f3879825291f1c538733b69d2cbfcda13e7bea9c",
    "FLOOR40-INGRESS-WARPMAN-CI-20261220": "0c92655e7c553ba485cfd0807406cf023b7b7cfe",
    "PRESERVED-CORRIDORS-20261221": "c37381be84c679114287b3420347f22a5db36e37",
    "103-CORRIDOR-REPLAY-CI-20261221": "8d91d439463d88f126485b60d275e1612ab7cb77",
    "5107-30607-REPLAY-CI-20261221": "520f6f96a42875393cda97951dd362228b2b2589",
    "30607-RETURN-CI-20261221": "7178bd3d5b9a40cd2dd9121e0672ca2fbf4d5491",
    "TABLE-ONLY-REPLAY-CI-20261221": "0d2013b66f309b14ae0c04f79f1b11e942268a78",
    "TABLE-ONLY-CONTINUATION-CI-20261221": "4eac984143b4651fc791e4d0e9b5b4254adc98ad",
}
WARP = "STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json"
WARP_PIN = "006f47a7aed7a565a643d6bf0d1f477a584d63db"
# RequestProbe.start sets a fresh synthetic balance for the callback fixture.
FIXTURE_STONE = 99


class Edge(NamedTuple):
    ref: int | str
    source: tuple
    destination: tuple
    condition: str | None = None


def _receipt(key):
    name, = [n for n in PINS if n.startswith(key)]
    return _load("STONEAGE-MAP-WORLD-" + name + ".json", PINS[name])


def _text(path, pin):
    raw = (ROOT / path).read_bytes()
    require(git_blob(raw) == pin, "warp evidence drift")
    return raw.decode()


def _point(p):
    return p.floor_id, p.x, p.y


def _classic():
    rows = _text(GEOMETRY_REPORT_REF, "41d900714e2b302e4563ed7399fa7b20d7ad9a7b")
    order = parse_create_order_audit(_text(CREATE_ORDER_REPORT_REF, "12c5601926c998a67517d67af1140cfc3999408c"))
    choices = {_point(r.source): r for r in order.sources}
    groups = defaultdict(list)
    for line in rows.splitlines():
        if line.startswith("MATERIALIZABLE_WARP|"):
            f = _fields(line, "MATERIALIZABLE_WARP")
            start, end = (_point(_position(f[k])) for k in ("source", "destination"))
            groups[start].append(Edge(int(f["placement"]), start, end, "clock" if int(f["conditional_time"]) else None))
    ordinary, timed = [], []
    for source, group in groups.items():
        chosen = group[0]
        if len({(e.destination, e.condition) for e in group}) > 1:
            owner = choices.pop(source)
            require({e.ref: e.destination for e in group} ==
                    {c.placement_id: _point(c.destination) for c in owner.candidates}, "competing Warp records")
            chosen, = [e for e in group if e.ref == owner.first_placement_id]
        (timed if chosen.condition else ordinary).append(chosen)
    require(len(ordinary) == 2724 and len(timed) == 14 and not choices, "ordered base")
    return ordinary, timed


def _extension():
    # Mirror only the directions already admitted by the five expansion
    # batches. A test-only direction or a return witness cannot add its reverse.
    census = _receipt("1067-WARP")["result"]
    extra = []
    for r in census["rows"]:
        if 40 not in (r["source"][0], r["destination"][0]):
            continue
        require(r["status"] == "ORDINARY_GEOMETRY_CANDIDATE" and not r["timed"]
                and r["competing_signatures"] == 1 and r["static_allowed_approaches"] > 0
                and r["source"][1:3] == r["source"][3:], "floor 40 references")
        extra.append(Edge(r["scan_placement"], tuple(r["source"][:3]), tuple(r["destination"])))
    require([r.ref for r in extra] == [2177, 2180, 2183, 2186, 2187], "floor 40 edge identity")
    kept = [r for r in _receipt("PRESERVED")["rows"] if r["terminal"] in (1000, 5106, 30016)]
    corridor = _receipt("103-CORRIDOR")["result"]
    require(Counter(r["terminal"] for r in kept) == {1000: 2, 5106: 3, 30016: 37}
            and len(corridor["records"]) == 34 and corridor["source_census_equal"], "corridor admissions")
    for r in kept + corridor["records"]:
        extra.append(Edge("corridor/" + str(r["line"]), tuple(r["origin"]), tuple(r["landing"])))
    for prefix, origin, count in (("5107-", 5107, 2), ("30607-", 30607, 1)):
        rows = [r for r in _receipt(prefix)["result"]["rows"] if r["origin"][0] == origin]
        require(len(rows) == count, "return admissions")
        for r in rows:
            line, = r["original_table_lines"]
            require(r["exact_plain"] and not r["conflicting"] and r["landing"] == r["destination"]
                    and r["continuation"]["end"][0] == 300, "return direction")
            extra.append(Edge(f"table/{line}", tuple(r["origin"]), tuple(r["destination"])))
    onward = {r["line"]: r for r in _receipt("TABLE-ONLY-CONTINUATION")["result"]["rows"]}
    require(set(onward) == {537, 538, 1661, 1662, 2940, 2941}, "table admissions")
    for r in _receipt("TABLE-ONLY-REPLAY")["result"]["rows"]:
        if r["line"] in onward:
            step = onward[r["line"]]
            require(step["status"] == "REACHED" and r["landing_verified"]
                    and r["destination"] == step["arrival"], "table direction")
            extra.append(Edge("table/" + str(r["line"]), tuple(r["origin"]), tuple(r["destination"])))
    return extra


def _references(timed):
    doc = _load(WARP, WARP_PIN)
    require(doc["source"]["parent_RAR_sha256"] == CARRIER, "WarpMan carrier")
    scripts = {r["script_path"]: r for r in doc["source_control_segments"] if r["source_segment_ordinal"] == 0}
    records = indexed(read(NPC)["create_rows"])
    paid = [r for r in _receipt("FLOOR40")["warpman"]["result"]["rows"] if r.get("fixed_fee_source")]
    refs = [e for e in timed if e.source[0] == 400 and e.destination[0] in (41, 42)]
    require(len(paid) == 3 and [e.ref for e in refs] == [2786, 2788, 2789, 2791, 2843], "conditional sources")
    for row in paid:
        script = scripts[row["script"]]
        require(row["source_floor"] == 40 and row["source_hashes_verified"] and row["bounds_verified"]
                and row["fixed_fee_source"]["confirmation_required_for_candidate"]
                and row["script_sha256"] == script["original_file_sha256"]
                and row["source_money"] == row["fixed_fee_source"]["stone_fee"] ==
                script["source_misc_numeric_fields"]["MONEY"] == 300
                and script["source_warp_coordinate_triples"] == [row["target"]], "paid return terms")
        refs.append(Edge(row["script"], (40, *row["source_rect"][:2]), tuple(row["target"]), "fee_300"))
    path = "genout/wpm_100_443_127"
    gate = scripts[path]
    src = records["genout/11100npc.create", 6]
    require(src[5] == 100 and src[7] == [443, 127] * 2 and src[15] ==
            [[path, "EXACT_SAME_NPC_SUBTREE_PATH", gate["original_file_sha256"]]]
            and gate["source_condition_keywords"] == {"LV": 1}
            and gate["source_warp_coordinate_triples"] == [[11101, 33, 29]], "conditional Lv reference")
    refs.append(Edge(path, (100, 443, 127), (11101, 33, 29), "level_unverified"))
    return refs


def _graph(edges):
    out = defaultdict(list)
    for edge in edges:
        out[edge.source[0]].append(edge)
    return out


def _path(graph, start, goal):
    queue, seen = deque([(start, [])]), {start}
    while queue:
        floor, path = queue.popleft()
        if floor == goal:
            return path
        for edge in graph.get(floor, ()):
            nxt = edge.destination[0]
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [edge]))
    return None


def _leg(ordinary, references, start, goal):
    path = _path(ordinary, start, goal)
    if path is None:
        path = _path(references, start, goal)
    gates = [e.condition for e in path or [] if e.condition]
    status = ("unresolved" if path is None else "same_floor" if not path else
              "conditional" if gates else "ordinary")
    return dict(start=start, goal=goal, status=status, conditions=gates,
                fee_shortfall=max(0, gates.count("fee_300") * 300 - FIXTURE_STONE),
                floors=[start] + [e.destination[0] for e in path] if path is not None else [],
                references=[e.ref for e in path or []])


def _sequences():
    # The three deliveries can independently use either source occurrence.
    plans = sequence.verify(sequence.load_report())
    floors = defaultdict(set)
    for r in site_report()["sites"]:
        if r["qualification"] == "fixed_reference":
            floors[r["path"]].add(r["floor"])
    for npc, _, floor, *_ in transfer.source_scope()["owners"]:
        floors[transfer.PATHS[npc]].add(floor)
    alternate, = [s for s in entrance.source_scope()["sites"] if s["path"] == entrance.ALTERNATE]
    require(alternate["qualification"] == "short_center" and alternate["floor"] == 2000, "alternate scope")
    floors[entrance.ALTERNATE].add(alternate["floor"])
    for name, steps in plans.items():
        choices = [sorted(floors[s["path"]]) for s in steps]
        require(all(choices) and all(f == [41, 42] for f in choices if len(f) > 1), "sequence site choices")
        for route in product(*choices):
            yield name, list(route)


def access_report():
    active, timed = _classic()
    active.extend(_extension())
    accepted = _receipt("1067-OWNER")["report"]
    require(len(active) == len({e.source for e in active}) == accepted["runtime_warp_count"] == 2814
            and accepted["passed_floor_count"] == 1067 and not accepted["all_floor_walkability_verified"],
            "desktop profile")
    conditional = _references(timed)
    ordinary, references = _graph(active), _graph(active + conditional)
    scenarios = [dict(name=name, floors=route) for name, route in _sequences()]
    pairs = sorted({p for s in scenarios for p in zip(s["floors"], s["floors"][1:])})
    legs = {(a, b): _leg(ordinary, references, a, b) for a, b in pairs}
    for s in scenarios:
        s["states"] = [legs[p]["status"] for p in zip(s["floors"], s["floors"][1:])]
    summary = dict(ordinary_edges=len(active), conditional_references=len(conditional),
                   scenarios=len(scenarios), unique_legs=len(legs),
                   states=dict(Counter(r["status"] for r in legs.values())),
                   all_ordinary=sum(set(s["states"]) <= {"ordinary", "same_floor"} for s in scenarios))
    return dict(schema="stoneage.quest.request-access.r1", sequence_blob=sequence.BLOB,
                summary=summary, callback_stone=FIXTURE_STONE, legs=list(legs.values()), scenarios=scenarios,
                limits=dict(alternate_position_verified=False, intrafloor_walk_verified=False,
                            reference_conditions_executed=False, live_route=False, topology_changed=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    report = access_report()
    print(json.dumps(report if parser.parse_args().details else report["summary"], sort_keys=True))
