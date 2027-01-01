"""Check the unresolved empty offer independently of the four supplied controls."""
import argparse
from pathlib import Path

from tools import stoneage_quest_station_accept_replies as accept
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

POSITIONS = (162, 163, 164, 165, 166)


def targets():
    archive = accept.outcomes.report()["entries"]
    base = accept.openings.collect()
    table = accept.openings._targets(accept.openings.index.collect()[1])
    vectors = list(accept.openings._vectors(table, base["inputs"]))
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in frozen_catalogue()["source_event_blocks"]}
    path = accept.openings.stations.PATHS[21]
    rows = {}
    for i, ordinal, status in zip(POSITIONS, (2, 0, 1, 0, 0),
                                  ("declined", "inserted", "inserted", "opening_only", "opening_only"), strict=True):
        row = archive[i]
        p, section, group, actor = vectors[i]
        block = blocks[path, ordinal]
        require((p, section, group) == (path, ordinal, 1) == (row["script"], row["ordinal"], row["group"])
                and row["index"] == i and row["number"] == 28 and row["site"] == 21
                and row["status"] == status and row["before"] == accept.openings._post(actor)
                and row["section"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and row["header"] == [0, 12, 235], "wrong station or opening")
        if i == 162:
            require(not actor.ids and "GetItem" not in block["source_operations"]
                    and not block["item_numeric_refs"].get("GetItem"), "different empty declaration")
        rows[i] = row, actor, base["openings"][i]
    require([list(state.ids) for _, state, _ in rows.values()]
            == [[], [2515], [2516], [2515, 2516], [2516, 2515]], "different physical slots")
    return rows


def _empty(raw, names, script, target):
    """Keep the exact rejected input and last returned page. Never infer a final actor."""
    ref, state, scan = target
    station = accept.openings.stations.StationProbe
    decline = accept._observe(station(raw, names), script, target, 8)
    probe = station(raw, names)
    bag, work = probe.start(state)
    completed = []
    header = reply = None
    for _ in range(12):
        try:
            row, bag, work = probe.stage(script, bag, work, header, reply)
        except ValueError as exc:
            if str(exc) != "unexpected nonnumeric operand" or not completed:
                raise
            require(any(step[1] == [0, 12, 235] for step in completed) and reply in (4, 1, 32),
                    "unrelated boundary")
            return [162, digest([ref, scan]), dict(stop="nonnumeric_operand", pages=completed,
                                                   pending=[header, reply]), decline]
        selection = accept.openings._selected(row)
        if not completed:
            opening = [selection, row["header"], row["checks"], row["returns"]["ExChangeManEventCheck"]]
            require(serialize(opening) == serialize(scan), "empty scan changed")
        require(not row["ops"] and row["state"] == ref["before"]
                and row["header"] in ([0, 12, 235], [0, 32, 430], [0, 1, 430]), "review new returned page")
        header = row["header"]
        completed.append([selection, header, reply])
        reply = 4 if header[1] == 12 else header[1]
    raise ValueError("missing empty boundary")


def verify(root):
    inputs = targets()
    path = inputs[162][0]["script"]
    raw, scripts = sources(root, [path])
    names = symbols(raw)
    records = []
    for i, target in inputs.items():
        ref, _, scan = target
        repeats = []
        for _ in range(2):
            if i == 162:
                repeats.append(_empty(raw, names, scripts[path], target))
                continue
            probe = accept.openings.stations.StationProbe(raw, names)
            pair = [accept._observe(probe, scripts[path], target, option) for option in (4, 8)]
            repeats.append([i, digest([ref, scan]), *pair])
        require(serialize(repeats[0]) == serialize(repeats[1]), "different station repeat")
        records.append(repeats[0])
    return dict(schema="stoneage.quest.station-empty.r1", openings=accept.openings.BLOB,
                outcomes=accept.outcomes.ROWS_SHA256, repeat=2, records=records, sha256=digest(records),
                live_route=False, gameplay=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("EMPTY_OFFER " + serialize(verify(parser.parse_args().root)))
