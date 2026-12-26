"""Align three independent PC observations at four village markers.

Only the numeric NPC clock helper is replayed with --root. Mode zero reads
the original CREATE argument. Its value is supplied to the mode-one field
reader for the same second. The client predicate and supplied-event landing
are separate pinned receipts. No live time, connected session or admission.
"""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_gate_client_window as window
from tools import stoneage_quest_request_gate_phase_transit as phase
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_request_relay import serialize

chart, clock = window.chart, window.clock
REFS = (4267, 4270, 4306, 4309)
HELPER = "6a733ca892258f4518685ee1922e13150e7b7309e082f691fcdd2f258a6eb823"
OBS = "985d0ec950217cfa50daac42051e952ff65a28955ffecf0a9088f28e257d03cb"


def _bind(client, movement):
    require(client["observations_sha256"] == window.OBS and movement["observations_sha256"] == phase.OBS
            and not any(client["limits"].values()) and not any(movement["limits"].values())
            and client["offsets"] == movement["offsets"] == list(chart.OFFSETS)
            and client["comparison_period"] == clock.DAY and client["units_per_site"] == clock.UNITS
            and movement["timed_refs"] == list(REFS) and movement["event_clock_reads"] == 0,
            "changed comparison scope")
    # Recover the individual offset receipts from the compact phase report
    # and verify the entire digest, including both ordinary controls.
    profile = []
    for cell in movement["cells"]:
        landing = [1, 1, 1, cell["target"], *cell["arrival_lists"], 1]
        profile.append([cell["ref"], cell["marker_class"], cell["helper_code"], cell["start"], landing])
    complete = phase._expected(profile, movement)
    require(digest(complete) == phase.OBS, "different event receipts")
    positions = [r for r in client["rows"] if r["ref"] in REFS]
    require([r["ref"] for r in positions] == list(REFS), "missing or duplicate time marker")
    events = {}
    for r in positions:
        ref, code = r["ref"], r["code"]
        cell, = [v for v in movement["cells"] if v["ref"] == ref]
        require(cell["start"] == r["source"] and cell["target"] == r["target"]
                and cell["marker_class"] == code and cell["helper_code"] == clock.LABELS.index(r["marker"])
                and cell["by_phase"] == [movement["phases"].count(i) for i in range(4)],
                "different source, target, phase or class")
        events[ref] = {v[1]: (v[2], v[-1][code]) for v in complete if v[0] == ref}
    return positions, events


def _private(root, positions):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = clock._probe(raw, chart.conversion)
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    records = {e.ref: (e, tag, key, pin) for e, tag, key, pin in chart._sources() if e.ref in REFS}
    files, traces = {}, {}
    for r in positions:
        ref = r["ref"]
        edge, tag, (name, index), _ = records[ref]
        if name not in files:
            checked(root, "data/npc/"+name, pins[name])
            files[name] = list(iter_blocks(root/"data/npc"/name))
        block = files[name][index]
        fields = dict(block)
        kind, _, suffix = fields[b"enemy"].partition(b"|")
        require(len(fields) == len(block) and kind == b"npcgen_warp" and fields[b"time"] == b"0"
                and list(edge.source) == r["source"] and list(edge.destination) == r["target"]
                and int(fields[b"floorid"]) == edge.source[0] and tag == r["marker"]
                and tuple(map(int, fields[b"borncorner"].split(b","))) == edge.source[1:]*2
                and suffix == ("|".join(map(str, edge.destination))+"|"+tag).encode(),
                "different CREATE input")
        argument = suffix.decode("ascii")
        values = []
        for second in range(clock.START, clock.START+clock.DAY):
            decoded, searches = probe(second, argument, -1, 0)
            require(decoded == clock.LABELS.index(tag) and searches == list(range(decoded+1)),
                    "changed helper decoding")
            result, reads = probe(second, argument, decoded, 1)
            require(reads == [76], "different helper field")
            values.append((decoded, result))
        traces[ref] = values
    return traces


def _reference(positions):
    projection = clock._projection()
    traces = {}
    for r in positions:
        code = clock.LABELS.index(r["marker"])
        traces[r["ref"]] = [(code, v[code+1]) for v in projection]
    return traces


def _collect(positions, events, traces):
    require(digest(sorted(traces.items())) == HELPER, "changed helper traces")
    units = [window.client._time(clock.START+i)[2:] for i in range(clock.DAY)]
    rows = []
    for r in positions:
        ref = r["ref"]
        trace = traces[ref]
        flags = [int(any(a <= unit <= b for a, b in r["accepted_units"])) for unit in range(clock.UNITS)]
        require(digest(flags) == r["trace_sha256"], "changed client predicate")
        primary = [flags[unit] for unit, _ in units]
        helper = [int(result >= 0) for _, result in trace]
        extra = [int(a > b) for a, b in zip(primary, helper, strict=True)]
        summary = dict(seconds=sum(primary), helper_seconds=sum(helper), client_only=sum(extra),
                       helper_only=sum(a < b for a, b in zip(primary, helper, strict=True)))
        require(summary == {key: r[key] for key in summary} and r["sampled"] == [primary[i] for i in chart.OFFSETS],
                "different sampled client result")
        samples = []
        for offset in chart.OFFSETS:
            unit, client_phase = units[offset]
            server_phase, outcome = events[ref][offset]
            require(server_phase == clock.phase(unit) and outcome == [1, 1, 1, r["target"], [0], [1, 2], 1],
                    "different sampled time or landing")
            samples.append([offset, unit, client_phase, server_phase, primary[offset], trace[offset][1], *outcome[:3]])
        difference = {unit for (unit, _), v in zip(units, extra, strict=True) if v}
        rows.append(dict(ref=ref, source=r["source"], target=r["target"], marker=r["marker"], code=r["code"],
                         mode_zero=trace[0][0], client_only_offsets=window._runs(extra),
                         client_only_units=window._runs([u in difference for u in range(clock.UNITS)]),
                         samples=samples, **summary))
    require(digest(rows) == OBS, "different joined evidence")
    counts = Counter((point[4], int(point[5] >= 0)) for row in rows for point in row["samples"])
    cases = len(rows)*clock.DAY
    return dict(schema="stoneage.quest.request-gate-time-join.r1", observations_sha256=OBS,
                helper_sha256=HELPER, client_sha256=window.OBS, transit_sha256=phase.OBS,
                seconds_per_site=clock.DAY, mode_zero_calls=cases, mode_one_calls=cases, controlled_field=76,
                sample_columns=["offset", "unit", "client_phase", "server_phase", "client_predicate",
                                "mode_one", "supplied_event", "warp", "object_move"],
                samples=dict(both=counts[1, 1], client_only=counts[1, 0], helper_only=counts[0, 1],
                             neither=counts[0, 0]), rows=rows,
                limits=dict(real_clock=False, field_installed=False, client_server_link=False,
                            queued=False, actual_trigger=False, admission=False, service=False,
                            live_character=False, player_write=False))


def report(root=None):
    positions, events = _bind(window.report(root), phase.report())
    traces = _reference(positions) if root is None else _private(Path(root).resolve(), positions)
    return _collect(positions, events, traces)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
