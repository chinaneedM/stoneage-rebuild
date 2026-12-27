"""Compare task contacts by punctuation, distance and actual list order.

Only controlled ordinary input reaches the local talk routines. Rebuild the
same separate speaker and room copies as the dispatch checks. Never enter
the window or connection dependencies or a real conversation.
"""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_room_dispatch as dispatch
from tools import stoneage_quest_request_room_text as text
from tools import stoneage_quest_request_room_volume as volume_scan
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

approach, occupants = dispatch.approach, dispatch.occupants
# Shortest final-heading approach to each more distant line of sight,
# measured with the same static exclusions as the prior two-step poses.
FAR = {
    3014: [["issuer", [14, 19], 0, 3, [0, 6, 6, 0]], ["shared", [16, 19], 0, 3, [0, 0]],
           ["shared", [16, 20], 0, 4, [0]]],
    4014: [["issuer", [14, 19], 2, 3, [0, 6, 6, 7, 2]], ["issuer", [13, 19], 2, 4, [0, 6, 6, 6, 7, 2]],
           ["issuer", [12, 19], 2, 5, [0, 6, 6, 6, 6, 7, 2]], ["shared", [16, 19], 1, 3, [0, 6, 1]]],
}
# Group by visited area, retaining separate checks for each actual text.
SINGLE = "好".encode("cp950")
GROUPS = tuple(range(8))
INPUT = "e66336067dfaa1c96364fe12b34db65f1f808ae0faa4b555fa866e2fcb18ee1c"
OBS = "f8f102661b444466ebe78739ed5143575df15dea5e7ab9011e4762ace2b10177"


def _far(root):
    footprint, specs = approach._sources()[2:4]
    home = approach.home
    images = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET))).images
    result = {}
    for room, _, entry, *_ in specs:
        f = room["floor"]
        grid = home.path._Grid(root, f, images, {p for p, _ in footprint}, spec=approach.stands.crossing.MAPS[f])
        result[f] = []
        for role, target in (("issuer", "issuer"), ("shared", "site")):
            _, u, v = room[target]
            for distance in range(3, 8):
                options = []
                for look, (dx, dy) in enumerate(approach.directions):
                    pos = u-distance*dx, v-distance*dy
                    if not grid.free(pos):
                        continue
                    moves = approach._walk(grid, entry.destination[1:], pos, look)
                    if moves:
                        options.append((len(moves), list(pos), look, moves))
                if options:
                    _, pos, look, moves = min(options)
                    result[f].append([role, pos, look, distance, moves])
    require(result == FAR, "different distant controls")
    return result


def _poses(room):
    loc = dispatch._sites(room)
    result = [[p["role"], p["xy"], p["look"], p["distance"], p["moves"]] for p in room["poses"]]
    for role, pos, look, distance, moves in FAR[room["floor"]]:
        require(moves[-1] == look and approach._end(room["landing"], moves) == pos
                and approach._end(pos, [look]*distance) == list(loc[3 if role == "issuer" else 1][:2]),
                "unbound distant pose")
        result.append([role, pos, look, distance, moves])
    return result


def _samples():
    for name, (body, mode, radius) in text.SAMPLES.items():
        yield name, body, mode, radius, 0
    for value in volume_scan.VALUES:
        radius = -volume_scan._scan("chinese", value, 0)[0][0]
        yield "one_character_"+str(value), SINGLE, "area", radius, value


def _row(room, chain, speech=None, data=None):
    groups = []
    for role, point, look, distance, moves in _poses(room):
        trials = {}
        for name, body, mode, radius, volume in _samples():
            key = radius or 0
            scan = dispatch._trial(room, chain, True, (*point, look), mode, probe=speech, data=data,
                                   listed=True, text=body, radius=radius, volume=volume)
            # Check JSON types before discarding repeated observations (True == 1 in Python).
            require(serialize(trials.setdefault(key, scan)) == serialize(scan), "text outcome changed in same group")
        groups.append([trials[k] for k in GROUPS])
    return dict(floor=room["floor"], chain=chain, scans=groups)


def _expected(rooms):
    return [_row(rooms[r["floor"]], r["states"][0][2]) for r in occupants._check(occupants._expected())]


def _measure(root, rooms):
    _far(root)
    records, issuers, shops, args, _, _ = dispatch._participants(root, rooms)
    output = []
    speech = None

    def inspect(probe, floor, labels, raw, functions, stage):
        nonlocal speech
        if stage != "initial":
            return
        if speech is None:
            speech = dispatch._Speech(raw, functions)
        chain = [list(row) for row in occupants._chain(probe)]
        require([r[2] for r in chain] == labels, "different initial roles")
        room = rooms[floor]
        speech.bind(probe, chain, args[floor], room, (issuers[floor], shops[floor]))
        output.append(_row(room, chain, speech, records[floor//1000-1][2]))

    occupants._check(occupants._measure(root, inspect))
    return output


def _identity(rooms):
    return digest([dispatch.OBS, dispatch.INPUT, text.INPUTS, text.OBS, volume_scan.OBS, FAR, GROUPS, rooms,
                   [[k, b.hex(), m, r, v] for k, b, m, r, v in _samples()]])


def _check(rows, rooms):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected(rooms)), "changed contact evidence")
    return rows


def report(root=None):
    rooms = {room["floor"]: room for room in approach.report()["rooms"]}
    require(volume_scan.report()["observations_sha256"] == volume_scan.OBS
            and dispatch._identity(rooms) == dispatch.INPUT
            and _identity(rooms) == INPUT, "changed pose, message or chain")
    rows = _check(_expected(rooms) if root is None else _measure(Path(root).resolve(), rooms), rooms)
    poses = {f: _poses(room) for f, room in rooms.items()}
    samples = list(_samples())
    histogram = Counter(radius or 0 for _, _, _, radius, _ in samples)
    outcomes = Counter()
    for row in rows:
        for pose, trials in zip(poses[row["floor"]], row["scans"], strict=True):
            for k, seen in zip(GROUPS, trials, strict=True):
                # 0 is the two-cell branch. A radius change affects range
                # admission, but does not replace the callback's facing check.
                passed = pose[3] <= min(2, k or 1)
                target = 3 if pose[0] == "issuer" else row["chain"][0][2]
                require(seen[2] == ([target] if passed else []), "unexpected task argument owner")
                outcomes[(pose[3], target if passed else 0)] += histogram[k]
    return dict(schema="stoneage.quest.request-room-contact.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                dispatch_sha256=dispatch.OBS, text_sha256=text.OBS, volume_sha256=volume_scan.OBS,
                exe_sha256=dispatch.EXE_EXPECTED_SHA,
                group_zero="facing", group_radius=list(GROUPS), trials_per_pose=[histogram[i] for i in GROUPS],
                extra_message="one_cp950_character", extra_fifth_arguments=list(range(6)),
                labels=["transfer", "receiver", "issuer", "shop"], labels_start=1, selected=None,
                pose_columns=["role", "xy", "look", "distance", "aligned_moves"], poses=poses,
                chain_columns=["object", "actor", "role"], rows=rows,
                scan_columns=["cells", "callbacks", "read_by", "work_resets", "message_results",
                              "integer_writes", "stop"], trials=sum(outcomes.values()),
                result_columns=["distance", "no_argument", "transfer", "receiver", "issuer"],
                result_counts=[[n, *[outcomes[n, i] for i in range(4)]] for n in range(1, 6)],
                limits=dict(client_setting_bound=False, live_order=False, real_input=False, delivery=False,
                            whole_room=False, login=False, connection=False, window=False, transfer=False,
                            movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
