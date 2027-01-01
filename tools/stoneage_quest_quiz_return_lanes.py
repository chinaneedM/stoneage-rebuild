"""Audit the two physical lanes after each terminal quiz, without editing maps.

Only reuse the existing exact-budget temporary saves. No placement, rewards,
other interactions or newly enabled route. A landing does not itself trigger
a reverse step, and a reverse step need not lead to the origin.
"""
from hashlib import sha1
import re

from tools import stoneage_quest_event47_evidence as evidence

require = evidence.require
GEOMETRY = ("STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt",
            "41d900714e2b302e4563ed7399fa7b20d7ad9a7b")
ORDER = ("STONEAGE-25-AMBIGUOUS-WARP-CREATE-ORDER-R1.txt",
         "12c5601926c998a67517d67af1140cfc3999408c")
# Last quiz, actual destination, first forward placement, first reverse CREATE block.
BRANCHES = ((809,810,3138,71), (829,810,3196,132), (849,850,3264,None))


def lines(pin):
    raw = (evidence.ROOT / pin[0]).read_bytes()
    require(sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == pin[1], "lane source drift")
    return raw.decode("utf-8").splitlines()


def audit(geometry, order, warp):
    """Cross-check the complete bounded geometry and recorded tie-breaks."""
    rows = [s for s in geometry if s.startswith("MATERIALIZABLE_WARP|")]
    require(len(rows) == 2826, "geometry scope")
    lanes = []
    observed = {}
    for line in rows:
        m = re.fullmatch(r"MATERIALIZABLE_WARP\|source=(\d+),(\d+),(\d+)\|placement=(\d+)"
                         r"\|destination=(\d+),(\d+),(\d+)\|conditional_time=([01])", line)
        require(m is not None, "unparsed geometry row")
        f,x,y,n,t,i,j,clock = map(int, m.groups())
        if {f,t} & {810,812,830,850}:
            require(n not in observed and not clock, "duplicate or timed terminal edge")
            observed[n] = ([f,x,y], [t,i,j])
    expected, ordered = {}, set()
    for floor, target, base, ordinal in BRANCHES:
        for index in range(2):
            start, end = [floor,18+index,13], [target,28+index,27]
            n = base + 2*index
            expected[n] = start, end
            expected[n+1] = end, start
            if ordinal is not None:
                p, q = (",".join(map(str, point)) for point in (end,start))
                ordered.add(f"AMBIGUOUS_CANDIDATE_ORDER|source={p}|placement={n+1}|destination={q}"
                            f"|create_path=genout/quiz.create|block_ordinal={ordinal+2*index}"
                            "|create_num=1|respawn_time=0")
                ordered.add(f"AMBIGUOUS_SOURCE_ORDER|source={p}|classification=SAME_FILE_ORDERED"
                            f"|first_placement={3139+2*index}")
            selected = 3139 + 2*index if target == 810 else n+1
            lanes.append(dict(approach=start, landing=end, forward=n, reciprocal=n+1, selected=selected))
    require(expected == observed, "changed terminal geometry")
    relevant = [s for s in order if s.startswith(("AMBIGUOUS_SOURCE_ORDER|source=810,",
                                                 "AMBIGUOUS_CANDIDATE_ORDER|source=810,"))]
    require(len(relevant) == len(ordered) == 6 and set(relevant) == ordered, "changed 810 order")
    segments = warp["source_control_segments"]
    require(len(segments) == 313 and not any(t[0] in (810,830,850) for s in segments
            for t in s["source_warp_coordinate_triples"]), "different WarpMan terminal targets")
    return [dict(row, returned=observed[row["selected"]][1]) for row in lanes]


def verify(app, facade, pack, workspace, budget):
    from tools import stoneage_quest_quiz_corridor_continuous as route
    from tools import stoneage_quest_quiz_ticket_budget as accepted
    from tools.stoneage_map_world_preserved_corridors import ordinary_routes
    from tools.stoneage_quest_quiz_return_access import restore, encode, xyz
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
    from tools.stoneage_quest_first_counter_walk import readback
    from tools.stoneage_map_world_desktop import SAVE_KEY

    _disposable_only(app, facade, workspace)
    require(budget == accepted.accepted_budget(), "budget predecessor changed")
    lanes = audit(lines(GEOMETRY), lines(ORDER), evidence.pinned(*evidence.PINS["warp"]))
    world = facade.coordinator
    graph = world.topology
    original = dict(world.occupancy_registry.objects)
    player = facade.save_revision(SAVE_KEY)
    rows = []

    def allowed(a,b):
        return route.collision(world,a,b).allowed

    def step(state, source, destination, name):
        cell = route.MapPosition(*source)
        edge = graph.active_warp_at(cell)
        require(edge and edge.active and edge.time_token is None and edge.source == cell
                and xyz(edge.destination) == destination, "unexpected terminal lane selection")
        path = ordinary_routes(graph, state.player_position, allowed).get(cell)
        require(path and path[-1] == cell and all(graph.active_warp_at(p) is None for p in path[:-1]),
                "missing exact lane approach")
        if state.player_position == cell:
            require(len(path) >= 2 and path[0] != cell, "immediate return without stepping off")
        result = route.walk(facade, state, path)
        saved = readback(facade, name, result)
        require(result == saved and xyz(saved.player_position) == destination
                and saved.player_state == state.player_state and saved.world_flags == state.world_flags,
                "lane readback changed session")
        return saved, dict(steps=len(path), command_sha256=route.digest([xyz(p) for p in path]))

    for lane in lanes:
        floor = lane["approach"][0]
        spec, = [s for s in route.BRANCHES if s["first"]+9 == floor]
        first = spec["first"]
        ref = evidence.one(budget["rows"], branch=first, case="exact")
        key = f"quiz-budget-exact-{first}-20-quiz-{floor}"
        state, prior = restore(facade, key, [floor,18,15], spec["level"], ref["gold"], [[5,2754],[17,2479]])
        prefix = f"quiz-lane-{lane['forward']}"
        there, outbound = step(state, lane["approach"], lane["landing"], prefix+"-in")
        back, reverse = step(there, lane["landing"], lane["returned"], prefix+"-out")
        require((facade.save_revision(key), encode(facade.continue_game(key))) == prior
                and dict(world.occupancy_registry.objects) == original
                and facade.save_revision(SAVE_KEY) == player, "lane test touched a predecessor")
        rows.append(dict(**lane, source_save=key, outbound=outbound, reverse=reverse,
                         bag=route.numeric_bag(back), gold=ref["gold"]))
    return dict(verified=True, rows=rows, readbacks=2*len(rows), natural_route_verified=False,
                modified_topology=False, player_save_modified=False, event_triggered=False,
                production_handler_enabled=False, private_text_exported=False)
