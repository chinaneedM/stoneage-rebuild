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
