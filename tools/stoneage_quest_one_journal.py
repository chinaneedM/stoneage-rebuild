"""Detached event 1 progress and the ordinary gates of both measured round trips.

The portable page never reads the source catalogue or geometry. Runtime
eligibility comes from the bound event, independently of these directions.
"""
from dataclasses import dataclass

from tools.stoneage_quest_station_directions import Point, Gate
from tools.stoneage_quest_ticket_directions import gates as ticket_gates

_STATUS = {"ready": "可接取", "active": "待取件", "carrying": "待交付",
           "completed": "已完成", None: "条件不齐"}
_STARTS = {3: (3006, 21, 16), 4: (4006, 14, 20)}
_STANDS = {1: (3110, 15, 15), 2: (20105, 15, 20)}
_SITES = {1: (3110, 16, 15), 2: (20105, 16, 20)}
# The village and field entrances are different for each direction.
_LEAVE = {3: ((3000, 56, 117), (200, 570, 376)),
          4: ((4000, 104, 55), (200, 304, 599))}
_HOME = {
    3: (((200, 571, 376), (3000, 57, 117)), ((3000, 90, 60), (3006, 20, 21))),
    4: (((200, 303, 599), (4000, 103, 55)), ((4000, 80, 90), (4006, 10, 20))),
}
_TO_FIRST = (((200, 480, 92), (3100, 84, 77)), ((3100, 44, 55), (3110, 15, 21)))
_FROM_FIRST = (((3110, 15, 21), (3100, 44, 55)), ((3100, 85, 77), (200, 481, 92)))
_OUT = (
    ((200, 452, 162), (20101, 29, 69)),
    ((20101, 13, 4), (20102, 12, 49)),
    ((20102, 20, 8), (20103, 20, 7)),
    ((20103, 14, 32), (20104, 32, 23)),
    ((20104, 23, 19), (20105, 25, 33)),
)
# Only these five pairs are reciprocal. Tests check both placement lists.
_BACK = tuple((b, a) for a, b in reversed(_OUT))


@dataclass(frozen=True, slots=True)
class Leg:
    title: str
    start: Point
    gates: tuple[Gate, ...]
    end: Point
    speaker: Point | None


@dataclass(frozen=True, slots=True)
class Entry:
    home: int
    position: Point
    phase: str | None

    @property
    def status(self):
        return _STATUS[self.phase]

    @property
    def route(self) -> tuple[Leg, ...]:
        if self.phase is None:
            return ()
        birth = _STARTS[self.home]
        first, second = _STANDS[1], _STANDS[2]
        leave = (ticket_gates(self.home)[0], _LEAVE[self.home])
        legs = (
            Leg("接取", birth, leave + _TO_FIRST, first, _SITES[1]),
            Leg("取件", first, _FROM_FIRST + _OUT, second, _SITES[2]),
            Leg("交付", second, _BACK + _TO_FIRST, first, _SITES[1]),
            Leg("回家", first, _FROM_FIRST + _HOME[self.home], birth, None),
        )
        return legs[("ready", "active", "carrying", "completed").index(self.phase):]


def entry(pack, session) -> Entry | None:
    """Make one read-only snapshot. A stale binding cannot enable a route."""
    adapter = getattr(pack, "quest_exchange_transactions", None)
    binding = getattr(adapter, "one", None)
    if binding is None or getattr(session, "hometown_ordinal", None) not in (3, 4):
        return None
    from tools import stoneage_quest_exchange_runtime as exchange
    from tools import stoneage_quest_one_runtime as event
    from tools.stoneage_runtime_occupancy_registry import CHARACTER
    try:
        if (type(adapter) is not exchange.Runtime or adapter._pack is not pack
                or adapter._gate is not pack.live_gate or pack.quest_runtime_enabled is not True
                or type(binding) is not event.Binding or set(binding.people) != {1, 2}
                or set(binding.items) != {2401, 2427}
                or any(type(k) is not int for k in (*binding.people, *binding.items))
                or type(session) is not exchange.LocalRuntimeSessionState
                or session.contract_id != exchange.CONTRACT or session.world_profile != "recovered25"
                or type(session.hometown_ordinal) is not int):
            return None
        p = session.player_position
        position = p.floor_id, p.x, p.y
        if any(type(n) is not int for n in position):
            return None
        registry = adapter._gate.registry_provider()
        for number, graphic in ((1, 16065), (2, 16024)):
            contact = binding.people[number]
            site, actor = contact.site, contact.actor
            key = site.key
            if (key != (event.CREATE, number-1) or type(key[1]) is not int or key in adapter._sites
                    or (site.floor, site.x, site.y, site.graphic) != (*_SITES[number], graphic)
                    or event.STANDS[number] != (_STANDS[number], "e") or event.SPEAKERS[number] != _SITES[number]
                    or not pack.source_present(key) or exchange._live_object(adapter._gate, site) != actor
                    or exchange._row_signature(pack.exchanges[key], site) != contact.signature
                    or contact.signature[-1] != event.SECTIONS[number]):
                return None
            occupants = registry.query(actor.position).objects
            if tuple(o for o in occupants if o.kind == CHARACTER) != (actor,):
                return None
        phase = event.stage(binding, session)
        return Entry(session.hometown_ordinal, position, phase) if phase in _STATUS else None
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return None
