#!/usr/bin/env python3
"""Engine-neutral application facade for the local StoneAge runtime.

Presentation/input adapters should depend on this boundary rather than on
recovered25-specific composition modules. Historical/recovered semantics remain
behind LocalRuntimeSessionCoordinator.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from typing import Iterator

from tools.stoneage_local_runtime_core import (
    LocalRuntimeSessionState,
    MaterializedWorldRegion,
)
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot,
    build_local_runtime_occupancy_delta,
    encode_local_runtime_save,
)
from tools.stoneage_local_runtime_session_coordinator import (
    LocalRuntimeInteraction,
    LocalRuntimeSessionCoordinator,
    LocalRuntimeTransitionResult,
    LocalRuntimeWalkResult,
)
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject


LOCAL_APPLICATION_FACADE_PROFILE = "STONEAGE_LOCAL_APPLICATION_FACADE_R1"


@dataclass(frozen=True)
class LocalApplicationView:
    """Read-side state useful to a future renderer without recovered bindings."""

    session: LocalRuntimeSessionState
    region: MaterializedWorldRegion
    interactions: tuple[LocalRuntimeInteraction, ...]


@dataclass
class LocalApplicationFacade:
    """Minimal command/read facade over one authoritative local coordinator."""

    coordinator: LocalRuntimeSessionCoordinator
    initial_reference_objects: tuple[LiveRuntimeObject, ...] = ()

    profile_id = LOCAL_APPLICATION_FACADE_PROFILE

    def __post_init__(self) -> None:
        if not isinstance(self.coordinator, LocalRuntimeSessionCoordinator):
            raise TypeError(
                "local application facade requires LocalRuntimeSessionCoordinator"
            )

    def _admit_reference_objects(self):
        """Add source-qualified static references to the existing live registry.

        Keep the historical initial-occupancy profile intact. New objects are
        ordinary additive save deltas; an older save without them may load.
        Validate every reference before writing any, and never overwrite a
        conflicting saved object or a frozen baseline object.
        """
        rows=tuple(self.initial_reference_objects)
        if any(not isinstance(row,LiveRuntimeObject) for row in rows):
            raise TypeError("reference occupancy requires live objects")
        if len({row.object_id for row in rows})!=len(rows):
            raise ValueError("duplicate reference occupancy id")
        registry=self.coordinator.occupancy_registry
        live=registry.objects
        for row in rows:
            if not self.coordinator.topology.is_valid_position(row.position):
                raise ValueError("reference occupancy outside topology")
            if row.object_id in live and live[row.object_id]!=row:
                raise ValueError("reference occupancy conflicts with live object")
        for row in rows:
            if row.object_id not in live:
                registry.upsert(row)

    def reference_present(self, object_id: str, position: MapPosition, *,
                          expected: LiveRuntimeObject | None = None) -> bool:
        """A source reference must still occupy its declared live cell."""
        return any(row.object_id==object_id and (expected is None or row == expected)
                   for row in self.coordinator.occupancy_registry.query(position).objects)

    def new_game(self, hometown_ordinal: int) -> LocalRuntimeSessionState:
        with self.switching_game():
            session=self.coordinator.new_game(int(hometown_ordinal))
            self._admit_reference_objects()
            return session

    def continue_game(self, save_key: str) -> LocalRuntimeSessionState:
        with self.switching_game():
            session=self.coordinator.continue_game(str(save_key))
            self._admit_reference_objects()
            return session

    def save_revision(self, save_key: str) -> str | None:
        """Identify an existing save without switching the live session."""
        text = self.coordinator.persistence.load(str(save_key))
        return None if text is None else sha256(text.encode("utf-8")).hexdigest()

    def pending_save_revision(self, session: LocalRuntimeSessionState) -> str:
        """Fingerprint the intended R2 bytes without writing or loading a game.

        Session-only checks miss changes to live occupancy. Use the same
        baseline and canonical encoding as the coordinator's actual save.
        """
        occupancy = build_local_runtime_occupancy_delta(
            registry=self.coordinator.occupancy_registry,
            initial_occupancy=getattr(self.coordinator.stack, "npc_initial_occupancy", None),
        )
        payload = encode_local_runtime_save(LocalRuntimeSaveSnapshot(session, occupancy))
        return sha256(payload.encode("utf-8")).hexdigest()

    @contextmanager
    def switching_game(self) -> Iterator[None]:
        """Roll back a new/load if the presentation cannot accept its first frame.

        Both lifecycle commands replace these two objects. Keep the originals
        until the caller accepts the candidate. No stack copy or disk write.
        This boundary is for new/load only, never for in-place world commands.
        """
        coordinator = self.coordinator
        previous = coordinator.occupancy_registry, coordinator.encounter_frequency
        try:
            yield
        except Exception:
            coordinator.occupancy_registry, coordinator.encounter_frequency = previous
            raise

    def save_game(
        self,
        save_key: str,
        session: LocalRuntimeSessionState,
    ) -> None:
        self.coordinator.save_game(str(save_key), session)

    def read_current_region(
        self,
        session: LocalRuntimeSessionState,
    ) -> MaterializedWorldRegion:
        return self.coordinator.materialize_current_region(session)

    def read_viewport(
        self, session: LocalRuntimeSessionState, *, radius: int = 8
    ) -> MaterializedWorldRegion:
        return self.coordinator.materialize_viewport(session, radius=radius)

    def discover_interactions(
        self,
        session: LocalRuntimeSessionState,
    ) -> tuple[LocalRuntimeInteraction, ...]:
        return self.coordinator.discover_state_gated_interactions(session)

    def read_view(
        self,
        session: LocalRuntimeSessionState,
    ) -> LocalApplicationView:
        return LocalApplicationView(
            session=session,
            region=self.read_current_region(session),
            interactions=self.discover_interactions(session),
        )

    def move_one_cell(
        self,
        session: LocalRuntimeSessionState,
        *,
        destination: MapPosition,
        map_objmove_ok: bool = True,
    ) -> LocalRuntimeWalkResult:
        """Move only through the coordinator's canonical unified collision path."""

        return self.coordinator.walk_one_cell_with_runtime_collision(
            session,
            destination=destination,
            map_objmove_ok=bool(map_objmove_ok),
        )

    def purchase_reference_offer(self, session, offer):
        """Reuse the existing deterministic normal purchase adapter; no disk writes."""
        from tools.stoneage_rules01_shop_gate_reference import apply_normal_single_item_purchase
        return apply_normal_single_item_purchase(session, offer)

    def dispatch_interaction(
        self,
        session: LocalRuntimeSessionState,
        transition_id: str,
    ) -> LocalRuntimeTransitionResult:
        return self.coordinator.dispatch_state_gated_interaction(
            session,
            str(transition_id),
        )
