"""Read back the existing temporary pet-boundary fixtures without a service result.

An independent cancellation or confirmation has only its initial disk image.
The 16 trips from event 1 have a distinct final image per itinerary. None of
the fixtures may derive a saved pet, a cleared slot or a completed request.
"""
import argparse
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_service_decisions_lab as lab
from tools import stoneage_quest_request_six_roundtrip_lab as trips
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

travel = trips.travel
seq = trips.seq


@cache
def _branches():
    """Use the lab's original profile IDs. The trial position is not an actor ID."""
    plans = {}
    originals = lab.audit.report()["entries"]
    for index, row in enumerate(originals):
        if row["stop"] != lab.audit.PET:
            continue
        lab.audit.check_observation(row, position=index)
        state, identity = lab._inputs()[lab._owner(row)]
        for record in lab._split(row):
            name = digest(identity) + "-" + record["branch"]
            expected = "cancelled" if record["branch"] == "cancel" else "service_refused"
            text = serialize(record)
            require(name not in plans and lab._plans()[name] == (state, ((text, expected),))
                    and _same(lab.audit._post(state), row["before"]), "different recorded profile")
            plans[name] = (index, text, expected)
    require(len(plans) == 34, "missing pet branches")
    return MappingProxyType(plans)


@cache
def _images():
    """Regenerate the expected bytes from the plans, never from a supplied save."""
    images = {}
    for name, (_, text, _) in _branches().items():
        row = json.loads(text)
        state = lab.audit._start(row["before"])
        profile = "other-" + lab._Trial.prefix + name
        snapshot = seq._fixture(profile, state, tuple(map(tuple, row["before"][0])))
        images[name] = (lab.SLOT, profile, travel.encode(snapshot))
    for name, plan in trips._plans().items():
        profile = trips._Trial.family + "-" + name
        checkpoints = travel._images(profile, plan, trips._Trial.paths, trips._Trial.hometowns[name])
        require(len(checkpoints) == 13, "incomplete event 6 trip")
        images[name] = (travel.SLOT, profile, checkpoints[-1])
    require(len(images) == len({r[2] for r in images.values()}) == 50, "indistinguishable saves")
    return MappingProxyType(images)


def inspect_image(name, raw):
    """Read-only, independent of a live trial, its pending prompt or its cursor."""
    require(type(name) is str and name in _images(), "unknown boundary profile")
    _, profile, expected = _images()[name]
    require(type(raw) is str and raw == expected, "missing, altered or unrelated boundary image")
    snapshot = seq._decode(profile, raw)
    require(travel.encode(snapshot) == raw, "different serialized checkpoint")
    session = snapshot.session
    player = session.player_state
    slots = sorted([[k.value + 5, item.template_id.value] for k, item in player.inventory.items()])
    if name in _branches():
        index, text, _ = _branches()[name]
        target = json.loads(text)["before"]
    else:
        index, target = None, trips.evidence.FULL
    state = lab.audit._start(target)
    require(_same(slots, target[0]) and session.world_flags == seq.KEEP | seq.base._flags(state)
            and _same([player.character.fields[k] for k in ("level", "field17")], target[3:]),
            "unrelated inventory, flags or actor")
    return dict(trial=index, actor=target, image_sha256=digest(raw))


def _independent():
    records = {name: json.loads(text) for name, (_, text, _) in _branches().items()}
    for name, row in records.items():
        with lab._Trial(name) as fixture:
            fixture.reopen()
            before = fixture.store.load(lab.SLOT)
            saved = inspect_image(name, before)
            rejected = 0
            for other, record in records.items():
                if other != name:
                    require(fixture.apply(record) == "unexpected" and fixture.index == 0,
                            "wrong trial or opposite reply accepted")
                    rejected += 1
            outcome = fixture.apply(row)
            fixture.reopen()
            require(outcome == _branches()[name][2] and fixture.apply(row) == "closed"
                    and before == fixture.store.load(lab.SLOT) == fixture.last, "replayed or saved a decision")
            yield dict(**saved, branch=row["branch"], outcome=outcome, rejected=rejected)


def _trips():
    saved = []

    def capture(trial):
        raw = trial.store.load(travel.SLOT)
        require(trial.index == 12 and trial.clean() and trial.next is None, "unverified trip endpoint")
        saved.append(dict(name=trial.name, **inspect_image(trial.name, raw)))

    for name in trips.NAMES:
        result = trips._exercise(name, inspect_saved=capture)
        require(saved[-1]["name"] == name and result["saved"] == 12
                and result["stop"] == "service_stop", "different trip at readback")
    require(len(saved) == 16, "missing trip readback")
    return saved


def report():
    decisions, routes = list(_independent()), _trips()
    counts = dict(Counter(r["outcome"] for r in decisions))
    images = {r["image_sha256"] for r in decisions + routes}
    rejected = sum(r["rejected"] for r in decisions)
    require(counts == {"cancelled": 17, "service_refused": 17} and len(images) == 50
            and rejected == 34 * 33, "wrong profile coverage")
    return dict(schema="stoneage.quest.request-pet-recovery.r1", service=lab.audit.BLOB, trips=trips.RECEIPT,
                summary=dict(**counts, trips=len(routes), distinct_saves=len(images), rejected=rejected),
                decisions=decisions, routes=routes,
                limits=dict(player_write=False, service_return=False, pet_added=False, completion=False,
                            saved_dialogue=False, native_rollback=False, gameplay_enabled=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    data = report()
    print(serialize(data if args.details else data["summary"]))
