"""Detached event 2 progress and the two witnessed ordinary gate sequences.

The desktop needs neither a geometry index nor live session handles to draw
the page. Tests compare the literals with the four measured placement lists.
"""
from dataclasses import dataclass

from tools.stoneage_quest_ticket_directions import gates as ticket_gates

Point = tuple[int, int, int]
Gate = tuple[Point, Point]
_STARTS = ((1006, 15, 22), (2006, 20, 16))
_CROSSINGS = (
    (((1000, 117, 112), (100, 706, 488)), ((100, 78, 614), (2000, 72, 33))),
    (((2000, 74, 33), (100, 79, 614)), ((100, 706, 487), (1000, 117, 111))),
)
_STATUS = {"available": "可接取", "active": "进行中", "completed": "已完成", None: "条件不齐"}


@dataclass(frozen=True, slots=True)
class Stop:
    site: Point
    stand: Point
    facing: str
    item: int


@dataclass(frozen=True, slots=True)
class Entry:
    home: int
    position: Point
    phase: str | None
    origin: Stop
    target: Stop

    @property
    def status(self):
        return _STATUS[self.phase]

    @property
    def route(self) -> tuple[tuple[Point, tuple[Gate, ...], Stop], ...]:
        if self.phase is None:
            return ()
        onward = (self.origin.stand, _CROSSINGS[self.home-1], self.target)
        if self.phase != "available":
            return (onward,)
        start = (_STARTS[self.home-1], ticket_gates(self.home)[:1], self.origin)
        return start, onward


def _station(pack, runtime, binding, number):
    from tools import stoneage_quest_two_runtime as event
    from tools.stoneage_runtime_occupancy_registry import CHARACTER

    person = binding.people[number]
    site, actor = person.site, person.actor
    key = site.key
    row = pack.exchanges[key]
    stand, pose = event.STANDS[number]
    expected = (2000, 55, 92, 16027) if number == 21 else (1000, 57, 124, 16030)
    if (key != (event.CREATE, number-21) or type(key[1]) is not int or key in runtime._sites
            or (site.floor, site.x, site.y, site.graphic) != expected
            or type(row["key"][1]) is not int or not pack.source_present(key)
            or event.exchange._live_object(runtime._gate, site) != actor
            or any(type(row[k]) is not int for k in ("floor", "x", "y", "graphic"))
            or any(type(s[k]) is not int for s in row["sections"] for k in ("number", "source_line"))
            or event.exchange._row_signature(row, site) != person.signature
            or person.signature[-1] != event.SECTIONS):
        return None
    occupants = runtime._gate.registry_provider().query(actor.position).objects
    if tuple(o for o in occupants if o.kind == CHARACTER) != (actor,):
        return None
    return Stop(expected[:3], stand, {"e": "东", "q": "北"}[pose], event.ITEM[number])


def entry(pack, session) -> Entry | None:
    """Use the runtime's own eligibility gate, without opening a quote or prompt."""
    adapter = getattr(pack, "quest_exchange_transactions", None)
    binding = getattr(adapter, "two", None)
    if binding is None:
        return None
    from tools import stoneage_quest_two_runtime as event
    try:
        if (type(adapter) is not event.exchange.Runtime or adapter._pack is not pack
                or adapter._gate is not pack.live_gate or pack.quest_runtime_enabled is not True
                or type(binding) is not event.Binding or set(binding.people) != {21, 22}
                or set(binding.items) != {2414, 2415}
                or type(session) is not event.exchange.LocalRuntimeSessionState
                or session.contract_id != event.exchange.CONTRACT or session.world_profile != "recovered25"
                or type(session.hometown_ordinal) is not int or session.hometown_ordinal not in event.ORIGIN):
            return None
        home = session.hometown_ordinal
        p = session.player_position
        position = p.floor_id, p.x, p.y
        if any(type(n) is not int for n in position):
            return None
        origin = _station(pack, adapter, binding, event.ORIGIN[home])
        target = _station(pack, adapter, binding, 43-event.ORIGIN[home])
        if not origin or not target:
            return None
        phase = event.stage(binding, session)
        return Entry(home, position, phase, origin, target) if phase in _STATUS else None
    except (AttributeError, KeyError, IndexError, OSError, TypeError, ValueError):
        # A stale or incomplete binding must not prevent access to other pages.
        return None
