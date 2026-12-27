"""Disposable two-cell saves for six isolated PC map event controls.

The only role data is a position and a synthetic object marker. The test
envelope counts explicit requests separately from the position so returning
to the same coordinates cannot make an earlier request valid again.
"""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from tools import stoneage_quest_request_gate_guard as guard
from tools import stoneage_quest_request_gate_transit as transit
from tools.stoneage_map_collision_model import CHARACTER, OTHER
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject

seq = guard.seq
SLOT = "isolated-transit"
MARKERS = ("marker-0", "marker-1", "marker-2")
ORDINARY = (1086, 4256, 4302, 4304)
TIMED = (4270, 4309)


@dataclass(frozen=True)
class _Control:
    ref: int
    birth: int
    mode: str
    start: tuple
    target: tuple
    opposite: int | None
    timed: bool

    @property
    def profile(self):
        return f"isolated-transit-{self.birth}-{self.ref}-{self.mode}"

    @property
    def denied(self):
        if self.mode != "normal":
            return self.mode
        return "timed" if self.timed else None

    def receipt(self):
        start, target = list(self.start), list(self.target)
        triggers = [1] if self.opposite else []
        reverse = None
        if self.mode == "normal":
            forward = [1, 1, 1, target, [0], triggers+[2], 1]
            if self.opposite:
                reverse = [1, 1, 1, start, [1], [0, 2], 1]
        elif self.mode == "no_actor":
            forward = [1, 1, 0, target, [0], triggers, 1]
        else:
            forward = [1, None, None, start, [0, 2], triggers, 1]
        return dict(ref=self.ref, birth=self.birth, mode=self.mode, start=start, target=target,
                    forward=forward, reverse=reverse)


def _bind(evidence, handler):
    rows = evidence["rows"]
    require(evidence["inputs_sha256"] == transit.INPUT and digest(rows) == evidence["observations_sha256"]
            == transit.OBS and evidence["handler_sha256"] == handler["observations_sha256"] == transit.handler.OBS
            and not any(evidence["limits"].values()) and not any(handler["limits"].values())
            and guard._same(rows, transit._expected(transit.chart._sources())), "different transit evidence")
    selected = {}
    for site in handler["rows"]:
        ref = site["ref"]
        if ref not in ORDINARY + TIMED:
            continue
        source, target = tuple(site["source"]), tuple(site["target"])
        require(site["category"] == (7 if ref in TIMED else 3)
                and site["opposite"] == transit.handler.BACK.get(ref)
                and site["terrain_free"] is (ref != 1086) and source[0] in (3000, 4000)
                and source[0] != target[0], "different event classification")
        for mode in ("normal", "no_actor", "no_map"):
            c = _Control(ref, source[0]//1000, mode, source, target, site["opposite"], ref in TIMED)
            matches = [r for r in rows if r["ref"] == ref and r["mode"] == mode]
            require(len(matches) == 1 and (ref, mode) not in selected
                    and guard._same(matches[0], c.receipt()), "unbound transit row")
            selected[ref, mode] = (c, matches[0])
    require(set(transit.CONTROL) == set(ORDINARY + TIMED) and len(selected) == 18, "missing transit control")
    return selected


def _fixture(c, revision):
    require(revision == 0 or (not c.denied and (revision == 1 or revision == 2 and c.opposite)),
            "unsupported transit revision")
    position = seq.MapPosition(*(c.target if revision == 1 else c.start))
    session = seq.LocalRuntimeSessionState(seq.base.CONTRACT, seq._profile(c.profile), c.birth,
                                           position, seq.PersistentPlayerState())
    registry = seq.RuntimeDynamicOccupancyRegistry()
    for n, point in enumerate((c.start, c.target)):
        if n == 0 or c.opposite:
            registry.upsert(LiveRuntimeObject(MARKERS[n], OTHER, seq.MapPosition(*point), False, c.profile))
    if c.mode != "no_actor":
        registry.register_character(object_id=MARKERS[2], position=position, overable=False, provenance=c.profile)
    return seq.LocalRuntimeSaveSnapshot(session, guard._delta(registry))


def _pack(snapshot, revision):
    return serialize(dict(revision=revision, snapshot=seq.encode_local_runtime_save(snapshot)))


def _open(c, revision, raw):
    expected = _fixture(c, revision)
    require(raw == _pack(expected, revision), "different disposable save")
    snapshot = seq._decode(c.profile, json.loads(raw)["snapshot"])
    require(snapshot == expected and snapshot.session.player_state == seq.PersistentPlayerState()
            and not snapshot.session.world_flags, "changed empty role")
    registry = guard._registry(snapshot)
    chains = [registry.query(seq.MapPosition(*pos)).object_ids for pos in (c.start, c.target)]
    before, after = [MARKERS[0]], [MARKERS[1]] if c.opposite else []
    if c.mode != "no_actor":
        (after if revision == 1 else before).append(MARKERS[2])
        require(registry.objects[MARKERS[2]].kind == CHARACTER, "different actor kind")
    require(chains == [tuple(before), tuple(after)] and len(registry.objects) == len(before)+len(after),
            "changed two-cell occupancy")
    return snapshot


def _stage(snapshot, leg):
    point = seq.MapPosition(*leg[3])
    registry = guard._registry(snapshot)
    registry.move(MARKERS[2], point)
    return replace(snapshot, session=replace(snapshot.session, player_position=point), occupancy=guard._delta(registry))


def _try(store, c, row, event=None):
    if not guard._same(row, c.receipt()):
        return "unverified"
    if c.denied:
        return c.denied
    if type(event) is not int or event not in (c.ref, c.opposite):
        return "no_event"
    revision = int(event == c.opposite)
    leg = row["reverse" if revision else "forward"]
    original = _pack(_fixture(c, revision), revision)
    try:
        raw = store.load(SLOT)
        if raw != original:
            return "stale"
        snapshot = _open(c, revision, raw)
        staged = _stage(snapshot, leg)
        payload = _pack(staged, revision+1)
        if _pack(snapshot, revision) != original or payload != _pack(_fixture(c, revision+1), revision+1):
            return "draft_mismatch"
        _open(c, revision+1, payload)
        if store.load(SLOT) != original:
            return "stale"
    except (OSError, ValueError):
        return "read_failed"
    try:
        save_verified(store, SLOT, payload)
    except OSError:
        return "write_failed"
    return "reverse_saved" if revision else "forward_saved"


def _faults(store, c, row, event, revision):
    original = store.load(SLOT)
    snapshot = _open(c, revision, original)
    faults = Counter()
    for label, values in (("first_read", [OSError()]), ("second_read", [original, OSError()]),
                          ("missing", [None]), ("changed_before_save", [original, original+" "])):
        trial = Mock(wraps=store)
        trial.load.side_effect = values
        require(_try(trial, c, row, event) == ("read_failed" if label.endswith("read") else "stale")
                and not trial.save.called, "read fault accepted")
        faults[label] += 1
    for marker in guard._registry(snapshot).objects:
        registry = guard._registry(snapshot)
        registry.remove(marker)
        damaged = _pack(replace(snapshot, occupancy=guard._delta(registry)), revision)
        store.save(SLOT, damaged)
        require(_try(store, c, row, event) == "stale" and store.load(SLOT) == damaged,
                "replaced altered occupancy")
        faults["missing_marker"] += 1
    store.save(SLOT, original)
    for field, value in ((0, True), (1, None), (2, 0), (3, list(c.start if not revision else c.target)),
                         (4, []), (5, []), (6, 2)):
        changed = deepcopy(row)
        changed["reverse" if revision else "forward"][field] = value
        require(_try(store, c, changed, event) == "unverified", "changed evidence accepted")
        faults["changed_result"] += 1
    trial = Mock(wraps=store)
    trial.save.side_effect = OSError("disposable store fault")
    require(_try(trial, c, row, event) == "write_failed" and trial.save.call_count == 1
            and store.load(SLOT) == original, "write fault changed control")
    faults["write_failed"] += 1
    return faults


def _exercise(c, row):
    counts, faults = Counter(), Counter()
    with TemporaryDirectory(prefix="isolated-transit-") as tmp:
        store = seq.LocalFilesystemPersistenceStore(Path(tmp))
        store.save(SLOT, _pack(_fixture(c, 0), 0))
        for revision, event in enumerate((c.ref, c.opposite)):
            if revision and (c.denied or event is None):
                break
            if not c.denied:
                faults.update(_faults(store, c, row, event, revision))
            result = _try(store, c, row, event)
            require(result == (c.denied or ("reverse_saved" if revision else "forward_saved")),
                    "different control decision")
            counts[result] += 1
            store = seq.LocalFilesystemPersistenceStore(Path(tmp))
            saved = store.load(SLOT)
            _open(c, 0 if c.denied else revision+1, saved)
            counts["reopened"] += 1
            if c.denied:
                continue
            trial = Mock(wraps=store)
            require(_try(trial, c, row) == "no_event" and _try(trial, c, row, event) == "stale",
                    "implicit event or repeated write")
            faults["no_event"] += 1
            faults["repeat"] += 1
            if revision:
                require(_try(trial, c, row, c.ref) == "stale", "replayed first event after return")
                faults["repeat_after_return"] += 1
            require(not trial.save.called and store.load(SLOT) == saved, "unexpected automatic movement")
    return counts, faults


def report():
    controls = _bind(transit.report(), transit.handler.report())
    counts, faults = Counter(), Counter()
    for c, row in controls.values():
        completed, rejected = _exercise(c, row)
        counts.update(completed)
        faults.update(rejected)
    require(counts == dict(forward_saved=4, reverse_saved=3, timed=2, no_actor=6, no_map=6, reopened=21),
            "unexpected guard coverage")
    return dict(schema="stoneage.quest.request-gate-transit-guard.r1", transit_sha256=transit.OBS,
                controls=len(controls), saved_forward=list(ORDINARY), timed_excluded=list(TIMED),
                saved_reverse=[c.opposite for c, _ in controls.values() if c.opposite and not c.denied],
                decisions=counts, rejected_controls=faults,
                limits=dict(real_character=False, quest_progress=False, automatic_return=False, player_write=False,
                            actual_journey=False, production_access=False, live_occupancy=False,
                            admission=False, service=False, native_rollback=False))


if __name__ == "__main__":
    print(serialize(report()))
