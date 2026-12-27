"""Audit recorded room contacts against approach, projection and heading evidence.

The unit for a callback outcome is one input under one registration order.
Order effects use matched pairs instead. No new speech, movement or window
results are generated. All inputs are public derived records.
"""
from collections import Counter, defaultdict

from tools import stoneage_quest_request_room_client as client
from tools import stoneage_quest_request_room_contact as contact
from tools import stoneage_quest_request_room_heading as heading
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

approach = contact.approach
NO_READ = ("no_callback", "other_only", "target_without_read")
READERS = {1: "transfer", 2: "receiver", 3: "issuer"}
STOPS = {1: "before_window", 2: "before_connection", 3: "before_connection"}


def _setups(walk, mouse, steps, speech):
    """Only near poses with both a landing path and a target ray have aligned evidence."""
    require(mouse["observations_sha256"] == client.OBS and steps["observations_sha256"] == heading.OBS
            and steps["approach_sha256"] == walk["observations_sha256"] == approach.OBS
            and mouse["clients"] == steps["clients"] == 2
            and walk["carrier_sha256"] == speech["exe_sha256"], "unrelated room sources")
    projected = iter(mouse["poses"])
    result = {}
    for room, check in zip(walk["rooms"], steps["rooms"], strict=True):
        floor = room["floor"]
        require(floor == check["floor"] and floor not in result and check["landing"] == room["landing"],
                "wrong room or landing")
        paths = [(j, path) for i, j, path in check["paths"] if i is None]
        rays = check["rays"]
        aligned = [i for i, p in enumerate(room["poses"]) if p["moves"]]
        require([j for j, _ in paths] == [r[0] for r in rays] == aligned, "missing or duplicate path")
        arrivals = {j: (path, ray) for (j, path), ray in zip(paths, rays, strict=True)}
        targets = {role: xy for xy, _, role, _ in room["objects"] if role in (1, 2, 3)}
        require(targets[1] == targets[2] != targets[3], "unbound shared target")
        expected = [[p[k] for k in ("role", "xy", "look", "distance", "moves")] for p in room["poses"]]
        poses = speech["poses"][floor]
        require(serialize(expected + contact.FAR[floor]) == serialize(poses), "changed contact pose")
        setups = []
        for i, (role, xy, look, distance, moves) in enumerate(expected):
            view = next(projected, None)
            labels = [3] if role == "issuer" else [1, 2]
            goal = targets[labels[0]]
            direction = steps["client_heading_by_room_heading"][look]
            require(view is not None and serialize(view[:6]) == serialize([floor, i, xy, look, distance, bool(moves)])
                    and serialize(view[7:]) == serialize([goal, direction]), "different mouse target or heading")
            if moves:
                path, (_, origin, actors, _, ray) = arrivals[i]
                require([s[0] for s in path] == moves and path[-1][:4] == [look, direction, *xy]
                        and origin == xy and actors == labels and len(ray) == distance
                        and all(s[:2] == [look, direction] for s in ray) and ray[-1][2:4] == goal,
                        "different arrival or line of sight")
                setups.append("aligned")
            else:
                require(room["poses"][i]["blocked"] is not None, "missing last-step constraint")
                setups.append("supplied_heading")
        result[floor] = setups + ["distant"] * len(contact.FAR[floor])
    require(next(projected, None) is None and set(result) == set(speech["poses"]), "extra projection or room")
    return result


def _classify(scan, shared, first):
    calls, reads, stop = scan[1], scan[2], scan[-1]
    targets = (first, 3-first) if shared else (3,)
    visited = [r for r in calls if r in targets]
    if reads:
        require(reads == visited == [targets[0]] and calls[-1:] == reads and stop == STOPS[reads[0]],
                "read not attributable to the first target or wrong stop")
        return READERS[reads[0]]
    require(stop == "return" and (not visited or visited == list(targets)), "incomplete callback evidence")
    if visited:
        return "target_without_read"
    return "other_only" if calls else "no_callback"


def _effect(left, right):
    if left[2] != right[2]:
        require(left[2] == [1] and right[2] == [2] and left[1][:-1] == right[1][:-1],
                "unmatched change of reader")
        return "reader_changed"
    if left[1] != right[1]:
        swapped = [3-r if r in (1, 2) else r for r in left[1]]
        require(not left[2] and right == [left[0], swapped, *left[2:]], "unmatched callback change")
        return "callbacks_only"
    require(left == right, "unmatched order controls")
    return "same_reader" if left[2] else "same_no_read"


def _join(walk, mouse, steps, speech):
    sources = (walk, mouse, steps, speech)
    require(all(p["limits"] and all(v is False for v in p["limits"].values()) for p in sources)
            and walk["selected"] is speech["selected"] is None, "expanded observation scope")
    setups = _setups(*sources)
    require(digest(speech["rows"]) == speech["observations_sha256"] == contact.OBS
            and speech["labels"] == walk["labels"] == ["transfer", "receiver", "issuer", "shop"]
            and speech["labels_start"] == 1, "different callbacks or labels")
    histogram = Counter(r or 0 for _, _, _, r, _ in contact._samples())
    weights = [histogram[k] for k in contact.GROUPS]
    require(serialize(weights) == serialize(speech["trials_per_pose"])
            and speech["group_radius"] == list(contact.GROUPS), "different input weights")
    ordered = {}
    for row in speech["rows"]:
        first, second = [link[2] for link in row["chain"]]
        key = row["floor"], first
        require({first, second} == {1, 2} and key not in ordered, "duplicate or foreign order")
        ordered[key] = row["scans"]

    by_distance, by_setup, paired = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    details = []
    for floor, groups in setups.items():
        for index, (pose, setup, left, right) in enumerate(zip(
                speech["poses"][floor], groups, ordered.pop((floor, 1)), ordered.pop((floor, 2)), strict=True)):
            role, xy, look, distance, _ = pose
            counts, effects = Counter(), Counter()
            for a, b, weight in zip(left, right, weights, strict=True):
                counts[_classify(a, role == "shared", 1)] += weight
                counts[_classify(b, role == "shared", 2)] += weight
                effects[_effect(a, b)] += weight
            by_distance[distance].update(counts)
            by_setup[setup].update(counts)
            paired[setup].update(effects)
            details.append(dict(floor=floor, pose=index, role=role, xy=xy, look=look, distance=distance,
                                setup=setup, outcomes=dict(counts), order_pairs=dict(effects)))

    original = [[d, sum(c[k] for k in NO_READ), *(c[k] for k in READERS.values())]
                for d, c in sorted(by_distance.items())]
    trials = sum(c.total() for c in by_distance.values())
    pairs = sum(c.total() for c in paired.values())
    require(not ordered and serialize(original) == serialize(speech["result_counts"])
            and trials == speech["trials"] == 2*pairs, "contact totals do not reconcile")
    return dict(schema="stoneage.quest.request-room-review.r1",
                sources={p["schema"]: p["observations_sha256"] for p in sources},
                trials=trials, pairs=pairs, by_distance=dict(by_distance), by_setup=dict(by_setup),
                order_pairs=dict(paired), poses=details, selected=None,
                limits=dict(live_order=False, applied_turn=False, continuous_walk=False, submitted_input=False,
                            client_volume_bound=False, window=False, connection=False, delivery=False, player_write=False))


def report():
    return _join(approach.report(), client.report(), heading.report(), contact.report())


if __name__ == "__main__":
    print(serialize(report()))
