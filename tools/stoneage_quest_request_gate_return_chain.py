"""Register the selected markers in file order and test two explicit events.

32 village entries reach 31 ordinary markers. Preserve both village objects
in the shared-target case. Each second event is a new input on the same
draft after the first call returned. No walk, live clock, player or service.
"""
import argparse
import gc
from pathlib import Path

from tools import stoneage_quest_request_gate_return_scope as scope
from tools import stoneage_quest_request_gate_transit as t
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

SHARED = (4259, 4261)
INPUT = "ddce739207c8893bc80be7f92cd7d7f0dab392fc80f1e88b7f3f6999b4909493"
OBS = "583f4f31ac257b957bbf5755f8e5268ca1f7d4f19e1f7e5bc9b3ce60baaa41a1"


class _Shared(t._Scene):
    role_object = 3


def _plans(sites, exits):
    by_cell = {e.source: e.ref for e, *_ in sites}
    table = {e.ref: (tag, e, key, pin) for e, tag, key, pin in sites}
    plans = []
    for e, *_ in sites:
        if e.destination not in exits:
            require(e.destination[0] == 200, "missing room exit")
            continue
        (back, end), = exits[e.destination]
        reverse = type(e)(back, e.destination, end, None)
        record = ("NULL", reverse, None, None)
        require(table.setdefault(back, record) == record, "inconsistent exit")
        group = tuple(sorted(v.ref for v, *_ in sites if v.destination == e.destination))
        require((group == (e.ref,) or group == SHARED) and end in by_cell and by_cell[end] == group[0],
                "changed landing or ambiguous village marker")
        ids = (group[0], back, *group[1:])
        plans.append((e.ref, ids, ids.index(e.ref)))
    require(len(plans) == 32 and len(table) == 46+31 and len(by_cell) == 46,
            "changed selected table")
    return table, plans


def _expected(table, plans):
    rows = []
    for ref, ids, origin in plans:
        role = len(ids)
        e, r = table[ref][1], table[ids[1]][1]
        first = [1, 1, 1, list(e.destination), [origin], [1, role], 1]
        second = [1, 1, 1, list(r.destination), [1], [0, role], 1]
        rows.append(dict(ref=ref, markers=list(ids), role=role, start=list(e.source),
                         forward=first, reverse=second, exact=r.destination == e.source,
                         arrival_lists=[[0], [1, role]]+([[2]] if role == 3 else []),
                         return_lists=[[0, role], [1]]+([[2]] if role == 3 else [])))
    return rows


def _measure(root, table, plans):
    raw, fn, drafts, lines = t._inputs(root)
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    src = {tuple(map(int, v[2].split(b","))): n for n, v in enumerate(fields, 1)}
    bound = {ref: (src[r[1].source], *r) for ref, r in table.items()}
    t.chart.prior._rows(fields, list(bound.values()))
    planes = t._surfaces(root)
    rows = []
    for ref, ids, origin in plans:
        records = [bound[i] for i in ids]
        require([r[0] for r in records] == sorted(r[0] for r in records), "source order")
        m = (_Shared if len(ids) == 3 else t._Scene)(raw, fn)
        source = records[origin][2].source
        m.start(records, drafts[source[0]//1000], lines, "normal", origin)
        m.surfaces(planes)
        require([m.chain(r[2].source) for r in records] ==
                [[i, m.role_object] if i == origin else [i] for i in range(len(records))],
                "marker overwritten")
        first = m.cross(records[origin], origin, "normal")
        arrival = [m.chain(r[2].source) for r in records]
        require(first[3] == list(records[1][2].source) and first[5] == [1, m.role_object],
                "unoccupied return point")
        second = m.cross(records[1], 1, "normal")
        restored = [m.chain(r[2].source) for r in records]
        rows.append(dict(ref=ref, markers=list(ids), role=m.role_object, start=list(source),
                         forward=first, reverse=second, exact=second[3] == list(source),
                         arrival_lists=arrival, return_lists=restored))
        del m
        if len(rows) % 4 == 0:
            gc.collect()
    return rows


def _identity(table, plans):
    return digest([scope.INPUT, scope.OBS, t.INPUT, t.OBS, sorted(table.items()), plans, SHARED])


def report(root=None):
    census = scope.report(root)
    sites, exits, _ = scope._sources()
    table, plans = _plans(sites, exits)
    require(_identity(table, plans) == INPUT, "changed event inputs")
    reference = _expected(table, plans)
    rows = reference if root is None else _measure(Path(root).resolve(), table, plans)
    require(digest(rows) == OBS and serialize(rows) == serialize(reference), "different paired moves")
    require([(r["ref"], r["markers"][1], r["exact"]) for r in rows] ==
            [(r["ref"], r["same"]["ref"], r["same"]["exact"]) for r in census["rows"] if r["same"]],
            "census disagreement")
    return dict(schema="stoneage.quest.request-gate-return-chain.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                rows=rows, census_sha256=scope.OBS, independent_event_inputs=2*len(rows),
                columns=["event", "warp", "object_move", "role_and_object", "old_list", "new_list", "events"],
                limits=dict(live_character=False, admission=False, client_event_source=False, elapsed_time=False,
                            automatic_return=False, service=False, battle=False, actual_save=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
