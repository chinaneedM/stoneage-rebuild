"""Local steps towards ordinary field returns, separate from reverse events.

The forward transfer and one walking prefix use the same isolated draft.
The reverse event is a different experiment starting at the return marker.
No inferred encounter result, unrequested dispatch, service or live save.
"""
import argparse
import gc
from pathlib import Path

from tools import stoneage_quest_request_gate_exit as walk
from tools import stoneage_quest_request_gate_return_scope as scope
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

t = walk.transit
INPUT = "0a500a891a50567da7739280dce78a60c98a40c4d6f775049f3e673610f615a4"
OBS = "20420952e4c4bf4ad9a14dae3821a745321250108cedac4b6bedbab2fd009f4f"


def _pairs():
    sites, exits, _ = scope._sources()
    _, actors, edges, _ = t.chart.prior.crossing._sources()
    pairs = []
    for e, token, *_ in sites:
        if e.destination[0] != 200:
            continue
        require(token == "NULL" and e == edges[e.ref] and not actors.get(e.destination), "field landing")
        for point in sorted(scope._window(e.destination) & exits.keys()):
            (ref, goal), = exits[point]
            back = edges[ref]
            d, = [i for i in range(8) if walk._point(e.destination, i) == point]
            require(back.source == point and back.destination == goal and back.condition is None
                    and goal != e.source and goal in scope._window(e.source)
                    and not actors.get(goal) and len(actors[point]) == 1, "field return mismatch")
            pairs.append((e, back, d))
    require(len(pairs) == 34 and len({e.ref for e, _, _ in pairs}) == 14
            and len({r.destination for _, r, _ in pairs}) == 14
            and len({r.ref for _, r, _ in pairs}) == sum(d % 2 == 0 for _, _, d in pairs) == 14,
            "incomplete neighbor set")
    return pairs


def _queries(start, dest, d, allowed):
    floor, x, y = start
    points = [dest]
    if allowed(dest) and d % 2:
        points += [(floor, dest[1], y), (floor, x, dest[2])]
    return list(map(list, points)), [int(allowed(p)) for p in points]


def _reference(pairs):
    steps, returns = [], []
    for e, back, d in pairs:
        # Two distinct blocked cells. Query only the destination and, on
        # eligible diagonals, the horizontal and vertical sides in order.
        points, flags = _queries(e.destination, back.source, d,
                                 lambda p: p not in ((200, 588, 318), (200, 587, 318)))
        start, end = list(e.destination), list(back.source)
        if all(flags):
            step = [d, flags, None, end, [], [0, 2], "before_encounter"]
            same, kinds = [1, 0], 4
        else:
            step = [d, flags, 6, start, [2], [0], "return"]
            same, kinds = [], 0
        steps.append(dict(ref=e.ref, neighbor=back.ref, start=start, target=end, step=step,
                          queries=points, occupants=same, kind_reads=kinds, event_code_reads=0))
        if d % 2 == 0:
            returns.append(dict(ref=back.ref, start=end, ordinary=int(back.ref != 1080), village_ordinary=1,
                                reverse=[1, 1, 1, list(back.destination), [0], [2], 1], village_marker=[1]))
    return steps, returns


def _reverse(raw, fn, draft, lines, records, planes):
    # Independent control, including the impassable 1080. Do not resume
    # a character suspended before encounter lookup or after a failed walk.
    m = t._Scene(raw, fn)
    m.start(records, draft, lines, "no_actor", 1)
    m.surfaces(planes)
    edge = records[0][2]
    pos = edge.source
    m.write(t.DRAFT+20, t._words(pos))
    m.write(m.OBJECTS+296*t.SELF+0x118, t._words([*pos[1:], pos[0]]))
    require(m.get(t.APPEND, *pos, t.SELF) == 1 and m.chain(pos) == [0, t.SELF]
            and m.coordinates() == list(pos) and not m.chain(edge.destination), "reverse placement")
    return dict(ref=edge.ref, start=list(pos), ordinary=m.get(t.terrain.POINT, *pos, 0),
                village_ordinary=m.get(t.terrain.POINT, *edge.destination, 0),
                reverse=m.cross(records[0], 0, "normal"), village_marker=m.chain(records[1][2].source))


def _measure(root, pairs):
    raw, fn, drafts, lines = t._inputs(root)
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    src = {tuple(map(int, v[2].split(b","))): n for n, v in enumerate(fields, 1)}
    rows = {r.ref: (src[r.source], "NULL", r, None, None) for e, b, _ in pairs for r in (e, b)}
    t.chart.prior._rows(fields, list(rows.values()))
    planes = t._surfaces(root)
    grid = t.handler._grids(root)[200]
    steps, returns = [], []
    for e, back, d in pairs:
        records = [rows[back.ref], rows[e.ref]]
        require(records[0][0] < records[1][0], "field record order")
        draft = drafts[e.source[0]//1000]
        m = walk._Walk(raw, fn)
        m.start(records, draft, lines, "normal", 1)
        m.surfaces(planes)
        start = list(e.destination)
        require(m.chain(back.source) == [0] and
                m.cross(records[1], 1, "normal") == [1, 1, 1, start, [1], [2], 1], "field arrival")
        step = m.walk(e.destination, d)
        points, flags = _queries(e.destination, back.source, d, lambda p: grid.point(p[1:]))
        require(points == m.points and flags == step[1] and m.chain(e.source) == [1],
                "different cell queries or lost village marker")
        steps.append(dict(ref=e.ref, neighbor=back.ref, start=start, target=list(back.source), step=step,
                          queries=m.points, occupants=m.results[walk.contact.SAME],
                          kind_reads=m.track[t.event.KIND], event_code_reads=m.track[t.event.CODE]))
        del m
        if d % 2 == 0:
            returns.append(_reverse(raw, fn, draft, lines, records, planes))
            gc.collect()
    return steps, returns


def _identity(pairs):
    return digest([pairs, scope.INPUT, scope.OBS, t.INPUT, t.OBS, walk.INPUT, walk.OBS,
                   walk.DIRECTIONS, t.terrain.MAP, t.chart.prior.TABLE])


def report(root=None):
    pairs = _pairs()
    require(_identity(pairs) == INPUT, "different field inputs")
    census = scope.report(root)
    require([(e.ref, b.ref) for e, b, _ in pairs] == [(r["ref"], n["ref"]) for r in census["rows"]
            if not r["same"] for n in r["neighbors"]], "unmatched census")
    expected = _reference(pairs)
    actual = expected if root is None else _measure(Path(root).resolve(), pairs)
    require(digest(actual) == OBS and serialize(actual) == serialize(expected), "different field evidence")
    return dict(schema="stoneage.quest.request-gate-field-return.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                steps=actual[0], independent_returns=actual[1],
                step_columns=["heading", "terrain", "return_if_observed", "role_and_object", "old_list",
                              "new_list", "boundary"],
                limits=dict(automatic_return=False, encounter_result=False, walk_to_event_continuity=False,
                            live_character=False, client_event_source=False, service=False,
                            battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
