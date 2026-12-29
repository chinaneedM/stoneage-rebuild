"""Directed records for the four walked non-ticket stations.

No topology, session, planner or interaction handles. The joint desktop
walk checks each source, landing, level reference and final stand.
"""
from dataclasses import dataclass

from tools.stoneage_quest_ticket_directions import gates as ticket_gates


Point = tuple[int, int, int]
Gate = tuple[Point, Point]


@dataclass(frozen=True, slots=True)
class StationRoute:
    origins: tuple[int, int]
    stand: Point
    final_steps: int
    approach: tuple[Gate, ...] = ()
    level: Gate | None = None
    interior: tuple[Gate, ...] = ()


# The house exits agree with the ticket walks. Leaving the village from
# that landing can use a different gate than leaving from the ticket desk.
_HOUSES = tuple(ticket_gates(i)[0] for i in range(1, 5))
_FIELDS = (
    ((1000, 117, 112), (100, 706, 488)),
    ((2000, 74, 33), (100, 79, 614)),
    ((3000, 73, 58), (200, 587, 317)),
    ((4000, 101, 96), (200, 301, 640)),
)
_MINE_LEVEL = ((100, 412, 339), (10601, 28, 49))
_MINE_FLOORS = (
    ((10601, 45, 43), (10602, 7, 41)),
    ((10602, 5, 4), (10603, 7, 3)),
    ((10603, 7, 45), (10604, 4, 3)),
    ((10604, 4, 34), (10605, 11, 4)),
)
_STANDS = {
    (3105, 14, 15): ((3105, 13, 15), 3),
    (3305, 12, 14): ((3305, 11, 15), 0),
    (10605, 42, 32): ((10605, 40, 32), 48),
    (10605, 42, 34): ((10605, 40, 34), 50),
}


def for_site(site, hometown) -> StationRoute | None:
    """Unknown origin or unsupported pairing gives indoor information only."""
    if (type(site) is not tuple or any(type(n) is not int for n in site) or site not in _STANDS):
        return None
    stand, steps = _STANDS[site]
    origins = (1, 2) if site[0] == 10605 else (3, 4)
    if type(hometown) is not int or hometown not in origins:
        return StationRoute(origins, stand, steps)
    approach = (_HOUSES[hometown-1], _FIELDS[hometown-1])
    if site[0] == 10605:
        return StationRoute(origins, stand, steps, approach, _MINE_LEVEL, _MINE_FLOORS)
    if site[0] == 3105:
        entrance = (((200, 480, 95), (3100, 84, 80)) if hometown == 3
                    else ((200, 427, 94), (3100, 33, 79)))
        room = ((3100, 61, 72), (3105, 10, 15))
    else:
        entrance = ((200, 548, 745), (3300, 72, 45))
        room = ((3300, 59, 45), (3305, 11, 15))
    return StationRoute(origins, stand, steps, (*approach, entrance, room))
