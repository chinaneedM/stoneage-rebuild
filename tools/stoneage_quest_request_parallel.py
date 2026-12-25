"""Carry the alternate entry through every ordering of three requests.

All calls are isolated. The unlocated alternate is never substituted for the
retained full bag. Zero path assertions and no subsequent service invocation.
"""
import argparse
from dataclasses import replace
from itertools import permutations
from pathlib import Path

from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_ruri as a
from tools import stoneage_quest_request_ruri_conditions as conditions
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_sink as b
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import RequestProbe, Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-PARALLEL-20261226.json"
BLOB = "f13bda9c717ef4bead6158ebf8bd3d274b62b647"
PATHS = {4: entrance.ALTERNATE, 9: "sainasu/event/event09", 39: a.PATHS[2], 40: b.PATHS[7]}
TASKS = (9, 39, 40)
TRIALS = tuple((30, order) for order in permutations(TASKS)) + ((64, TASKS), (65, TASKS))


class _Probe(RequestProbe):
    allowed_flags = (a.RuriProbe.allowed_flags | b.SinkProbe.allowed_flags |
                     entrance.EntranceProbe.allowed_flags | frozenset((9, 10, 11, 12)))


def private_check(root):
    raw, scripts = sources(Path(root), PATHS.values())
    probe = _Probe(raw, symbols(raw))
    runs = []
    for level, order in TRIALS:
        rows = []
        bag, work = probe.start(Start(level=level))
        for task in (4, *order):
            trace, bag, work = talk(probe, scripts[PATHS[task]], bag, work, decline=True)
            rows.append(compact(trace))
            require(not probe.prices and not probe.writes and probe.gold == 99, "unexpected charge")
        runs.append(dict(level=level, order=list(order), rows=rows))
    retained = conditions.full.lab._windows()[-1].leg.before
    blocked = [compact(talk(probe, scripts[PATHS[k]], *probe.start(retained))[0]) for k in TASKS]
    return _package(runs, blocked)


def _templates():
    source = sequence.load_report()
    sequence.verify(source)
    alternate = source["observation"]["entrance"]["chains"]["interlock_first"][0]
    left = a.load_report()["observations"]
    right = b.load_report()["observations"]
    retained = conditions._retained(left)
    site, receiver = paired_sites(9)
    require(site == receiver and site["path"] == PATHS[9] and site["floor"] == 1200, "event 9 owner")
    ninth = dict(selected=[[1, 1], [1, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
                 decline=True, stop="return", changes=[[1, [["take", 9]]]],
                 cleared=[], requested=[], inserted=[])
    rows = {4: alternate, 9: ninth, 39: left["route"][0], 40: right["route"][0]}
    blocked = right["controls"]["retained_4"]
    require(blocked["selected"] == [[-1,-1]] and blocked["stop"] == "_rand"
            and not blocked["changes"] and blocked["post"] == a._post(retained), "fixed state changed")
    no_match = dict(selected=[[-1, -1]], headers=[], replies=[], decline=False, stop="_rand", changes=[],
                    cleared=[], requested=[], inserted=[], post=a._post(retained))
    return rows, [no_match, left["controls"]["retained_4"], blocked], site["script_sha256"]


def _expected(level, order, templates):
    state = Start(level=level)
    rows = []
    for task in (4, *order):
        if task == 4:
            state = replace(state, end=(4,))
        else:
            state = replace(state, now=tuple(sorted((*state.now, task))),
                            ids=(2699,) if task == 39 else state.ids)
        rows.append(dict(templates[task], post=a._post(state)))
    return dict(level=level, order=list(order), rows=rows)


def _package(runs, blocked):
    templates, refused, script = _templates()
    expected = [_expected(level, order, templates) for level, order in TRIALS]
    require(serialize(runs) == serialize(expected) and serialize(blocked) == serialize(refused),
            "interaction between coexisting tasks")
    return dict(schema="stoneage.quest.request-parallel.r1", carrier=CARRIER,
                parents=[sequence.BLOB, a.BLOB, b.BLOB, conditions.full.BLOB], event9_script_sha256=script,
                runs=runs, retained_four=blocked,
                limits=dict(earned_level=False, fixed_four_replaced=False, travel=False, actual_presence=False,
                            delivery=False, service=False, player_write=False))


def verify(data):
    require(serialize(_package(data["runs"], data["retained_four"])) == serialize(data)
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "parallel receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
