"""Two distinct event 44 pairs. Local walks, landings and approach cuts only.

The direct movement records connect floors in the abstract. The entries
and exits on the preceding floors touch disjoint walkable components.
No service, quiz, dialogue, award or live movement is assumed.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_jaruga_walk as base
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-QUIZ-WALK-20261226.json"
BLOB = "5ec93a53188c218651e87b1ddcd57acd3e1310ec"
SAMPLE_HASH = "e68785d5d06203aec2ad4937964c20a44f0b47cae65995019bc6af6e76fe7fdc"
CREATE = "quiz/quiz.create"
GATES = "genout/quizman.create"
PAIRS = ((1, 2), (4, 5))
STANDS = {1: ((810, 29, 17), 0), 2: ((810, 28, 17), 0),
          4: ((850, 29, 17), 0), 5: ((850, 28, 17), 0)}
# Preceding floor, service ordinal, arrivals from below, exits to the pair.
CUTS = ((809, 6, (3134, 3136), (3138, 3140)),
        (829, 13, (3192, 3194), (3196, 3198)),
        (849, 20, (3260, 3262), (3264, 3266)))
REFS = {810: (3138, 3140, 3196, 3198), 850: (3264, 3266)}
MAPS = {
    809: ("quiz/quiz10", 50, 50, (0, 0, 49, 49), "b03de613985bebdb6725d7287c7eea2443d02ee73180c3a4c1df061fda8847e4"),
    829: ("quiz/quiz10a", 50, 50, (0, 0, 49, 49), "1ca3aedce757aa3dc1b5a017cc3906ba8cc9d7d10681ffbd2d6ef8eeb8c3f2f9"),
    849: ("quiz/quiz10b", 50, 50, (0, 0, 49, 49), "90694b71fa90c902e359627e3e9ce9ee7e1ea04c70ddb1281cefbff3c06fdf00"),
    810: ("quiz/quiz11", 50, 50, (0, 0, 49, 49), "7bcdbe9997aabc422262ce041ba1df612dc512e7f710c2ee23921faf06e34120"),
    850: ("quiz/quiz11b", 50, 50, (0, 0, 49, 49), "be6a0c15e9e6073172e13cf7fa2485f40efe2357ff872c177203a3ac1b5940e6"),
}


def _sites(rows, actors):
    sites = []
    for pair in PAIRS:
        for i, n in enumerate(pair):
            key = (CREATE, n)
            row = rows[key]
            stand, facing = STANDS[n]
            target = (stand[0], *base.walk.front_cell(dict(xy=stand[1:], direction=facing), 1))
            require(actors.get(target) == [key] and stand not in actors and row[5] == stand[0]
                    and row[7] == list(target[1:])*2 and row[10:12] == [(facing+4) % 8, "changeevent"]
                    and row[15][0][0] == f"quiz/equiz_0{i+1}", "station or facing mismatch")
            sites.append(dict(number=n, key=list(key), site=list(target), stand=list(stand), facing=facing,
                              block_sha256=row[4], script_sha256=row[15][0][2]))
    require(len({s["block_sha256"] for s in sites}) == 4 and
            [s["script_sha256"] for s in sites[:2]] == [s["script_sha256"] for s in sites[2:]],
            "distinct placements with shared scripts")
    return sites


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    owners = defaultdict(list)
    for k, r in rows.items():
        box = r[7]
        if r[5] in MAPS:
            require(box and box[:2] == box[2:] and not r[8] and r[9] == 1, "unknown footprint")
            actors[r[5], *box[:2]].append(k)
        if box and box[:2] == box[2:] and r[11] == "npcgen_warp":
            owners[r[5], *box[:2]].append(k)
    overlaps = {(810, 28, 27), (810, 29, 27)}
    require(len(actors) == 34 and all(len(v) == (2 if p in overlaps else 1) for p, v in actors.items()),
            "ambiguous occupants")
    sites = _sites(rows, actors)
    for f, ordinal, _, _ in CUTS:
        key = (GATES, ordinal)
        require(actors.get((f, 18, 19)) == [key] and rows[key][10:12] == [4, "npcgen_quiz"]
                and (f, 18, 20) not in actors, "service mismatch")
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    def relevant(e):
        return e.source[0] in MAPS or e.destination[0] in MAPS
    selected = [e for e in ordinary if relevant(e)]
    edges = {e.ref: e for e in selected}
    require(len(edges) == len(selected) == 22 and not any(map(relevant, timed))
            and all(not e.condition and len(owners[e.source]) == (2 if e.source in overlaps else 1)
                    for e in selected),
            "edge coverage")
    triggers = {e.source: e.ref for e in selected if e.source[0] in MAPS}
    require(len(triggers) == 16 and set(triggers) == set(actors).intersection(owners)
            and all(e.destination in triggers for e in selected if e.destination[0] in MAPS),
            "trigger coverage")
    for floor, refs in REFS.items():
        require(set(refs) == {e.ref for e in selected if e.destination[0] == floor}, "pair entrances")
    for f, _, arrivals, exits in CUTS:
        require(all(edges[r].destination[0] == f and edges[r].source[0] == f-1 for r in arrivals)
                and all(edges[r].source[0] == f for r in exits), "wrong side of cut")
    # The ordered set keeps one owner at each of the two shared cells.
    # Pin both rejected candidates to the original CREATE blocks as well.
    order = base.access.parse_create_order_audit(base.access._text(
        base.access.CREATE_ORDER_REPORT_REF, "12c5601926c998a67517d67af1140cfc3999408c"))
    others = {}
    for record in order.sources:
        p = base.access._point(record.source)
        if p not in overlaps:
            continue
        require(record.first_placement_id == triggers[p], "changed order")
        for c in record.candidates:
            if c.placement_id != triggers[p]:
                others[c.placement_id] = base.access.Edge(c.placement_id, p, base.access._point(c.destination))
    require(set(others) == {3197, 3199} and all(edges[r-1].source == e.destination and
            edges[r-1].destination == e.source for r, e in others.items()), "competing returns")
    keys = {r: owners[e.source][0] for r, e in edges.items()}
    keys.update({r: owners[e.source][1] for r, e in others.items()})
    return rows, actors, sites, edges, triggers, keys, others


def _check_files(root, sources):
    rows, _, _, edges, _, keys, others = sources
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {keys[r]: e for r, e in (edges | others).items()}
    grouped = defaultdict(list)
    for name, i in (*targets, *((CREATE, n) for n in STANDS), *((GATES, n) for _, n, _, _ in CUTS)):
        grouped[name].append(i)
    for name, indices in grouped.items():
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for i in indices:
            row, v = rows[name, i], dict(blocks[i])
            require(len(v) == len(blocks[i]) and int(v[b"floorid"]) == row[5] and v[b"time"] == b"0"
                    and v[b"createnum"] == b"1" and list(map(int, v[b"borncorner"].split(b","))) == row[7]
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "fixed placement")
            if (name, i) in targets:
                e = targets[name, i]
                require(e.source == (row[5], *row[7][:2]), "wrong direction")
                expected = "npcgen_warp|" + "|".join(map(str, e.destination))
            else:
                require(int(v[b"dir"]) == row[10], "actor direction")
                expected = row[11] + "|file:" + row[15][0][0]
            require(v[b"enemy"] == expected.encode(), "wrong target")


def _plans(edges):
    for a, b in (*PAIRS, *((b, a) for a, b in PAIRS)):
        yield "routes", a, b, None, STANDS[a][0], STANDS[b][0]
    for n, (end, _) in STANDS.items():
        for ref in REFS[end[0]]:
            start = edges[ref].destination
            require(start[0] == end[0], "wrong arrival floor")
            yield "approaches", None, n, ref, start, end
    for f, _, arrivals, _ in CUTS:
        for ref in arrivals:
            yield "prefixes", None, None, ref, edges[ref].destination, (f, 18, 20)


def _measure(root, sources):
    _check_files(root, sources)
    _, actors, sites, edges, triggers, _, _ = sources
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "mapset")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=s) for f, s in MAPS.items()}
    adjacency, regions = [], []
    for site in sites:
        f, x, y = site["site"]
        grid = grids[f]
        area = base.home._fill(grid, tuple(site["stand"][1:]))
        free = [[x-dx, y-dy, d] for d, (dx, dy) in enumerate(base.walk.DIRECTIONS) if (x-dx, y-dy) in area]
        adjacency.append(dict(number=site["number"], free_and_facing=free, cells=len(area)))
    for f, grid in grids.items():
        # Both orthogonal neighbors must be free on each diagonal.
        # All free exits around a landing must belong to one component.
        parts = []
        for p, ref in sorted(triggers.items()):
            if p[0] != f:
                continue
            adjacent = {q for q in base.home._neighbors(p[1:]) if grid.free(q)}
            require(grid.point(p[1:]) and adjacent, "impassable landing")
            area = base.home._fill(grid, min(adjacent))
            require(adjacent <= area, "ambiguous landing")
            for domain, refs in parts:
                if domain == area:
                    refs.append(ref)
                    break
            else:
                parts.append((area, [ref]))
        for area, refs in parts:
            regions.append(dict(floor=f, cells=len(area), cells_sha256=digest(sorted(area)), exits=sorted(refs)))
    walks = [base._sample(grids[start[0]], (start, end, None, None)) for *_, start, end in _plans(edges)]
    return dict(adjacency=adjacency, regions=regions, walks=walks)


def _closure(samples, edges, triggers):
    group = {r: i for i, part in enumerate(samples["regions"]) for r in part["exits"]}
    require(set(group) == set(triggers.values()), "missing region")
    cuts = []
    for f, n, arrivals, exits in CUTS:
        entry = {group[triggers[edges[r].destination]] for r in arrivals}
        exit_side = {group[r] for r in exits}
        require(len(entry) == len(exit_side) == 1 and entry.isdisjoint(exit_side), "lost partition")
        cuts.append(dict(floor=f, key=[GATES, n], arrivals=list(arrivals), unreachable_exits=list(exits),
                         site=[f, 18, 19], stand=[f, 18, 20], facing=0))
    # Close over all ordinary outgoing edges, including reverse triggers.
    # The ordered projection excludes the competing returns to 829.
    closed = []
    for f, refs in REFS.items():
        seen = {group[triggers[edges[r].destination]] for r in refs}
        todo = list(seen)
        while todo:
            for ref in samples["regions"][todo.pop()]["exits"]:
                target = edges[ref].destination
                require(target in triggers, "unbounded exit")
                nxt = group[triggers[target]]
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        floors = sorted(samples["regions"][i]["floor"] for i in seen)
        require(floors == [f-1, f], "unexpected cross-floor route")
        closed.append(dict(origin=f, floors=floors, ordinary_exits=sorted(r for r, i in group.items() if i in seen)))
    return cuts, closed


def _collect(samples, sources):
    require(digest(samples) == SAMPLE_HASH, "quiz measurements")
    rows, actors, sites, edges, triggers, keys, others = sources
    cuts, closed = _closure(samples, edges, triggers)
    transfers = [dict(ref=r, source=list(e.source), landing=list(e.destination), key=list(keys[r]),
                      landing_trigger=triggers.get(e.destination), block_sha256=rows[keys[r]][4],
                      selected=r in edges)
                 for r, e in (edges | others).items()]
    plans = dict(routes=[], approaches=[], prefixes=[])
    for plan, walks in zip(_plans(edges), samples["walks"], strict=True):
        kind, a, b, ref, start, end = plan
        (steps, path_hash), (axis, axis_hash) = walks
        require(0 < steps <= axis and start[0] == end[0] and end not in actors, "walk continuity")
        plans[kind].append(dict(from_site=a, to_site=b, arrival=ref, start=list(start), stand=list(end),
                                facing_start=STANDS[a][1] if a else None, facing=STANDS[b][1] if b else 0,
                                placements=[], complete=b is not None, steps=steps, cardinal_steps=axis,
                                walk_sha256=digest([plan, path_hash]), cardinal_sha256=digest([plan, axis_hash])))
    return dict(schema="stoneage.quest.request-quiz-walk.r1", sites=sites, **plans, transfers=transfers,
                cuts=cuts, closed=closed, samples=samples, mapset_sha256=base.walk.MAPSET,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), STANDS]),
                summary=dict(local_routes=len(plans["routes"]), controlled_approaches=len(plans["approaches"]),
                             service_prefixes=len(plans["prefixes"]), disconnected_floors=[c["floor"] for c in cuts],
                             adjacent_counts=[len(r["free_and_facing"]) for r in samples["adjacency"]]),
                limits=dict(geographic_script_rule=False, cross_pair_travel=False, upstream_access=False,
                            runtime_order_inferred=False, transfer_executed=False,
                            service=False, dialogue=False, award=False, combat=False, payment=False,
                            player_write=False, live_travel=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "quiz walk receipt")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
