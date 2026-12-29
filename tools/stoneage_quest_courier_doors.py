"""Display the exterior M door for an already bound indoor courier site.

The public client-window evidence describes a local time check. There is
no synchronized clock, admission decision or active route in this lookup.
"""
from dataclasses import dataclass


Location = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class CourierDoor:
    ref: int
    source: Location
    target: Location
    units: tuple[int, int] = (701, 930)
    seconds: int = 1213
    period: int = 5400

    @property
    def hint(self) -> str:
        outside, x, y = self.source
        inside, tx, ty = self.target
        start, end = self.units
        return (f"室外 M 门 {outside} ({x},{y})，室内落点 {inside} ({tx},{ty})。"
                f"客户端参考时段 {start}–{end}，单机暂未启用入室。")


# Sender and recipient in the SAME room, not the endpoints of one parcel.
# Tests join these four records to the two NPC indexes, geometry and client
# event windows. No research files or audit dependencies ship for the lookup.
_ROOMS = (
    ((1011, 14, 17), (1011, 14, 20), CourierDoor(4071, (1000, 63, 117), (1011, 10, 15))),
    ((2011, 15, 16), (2011, 16, 16), CourierDoor(4193, (2000, 103, 80), (2011, 15, 21))),
    ((3011, 14, 16), (3011, 16, 16), CourierDoor(4267, (3000, 105, 66), (3011, 15, 21))),
    ((4011, 17, 19), (4011, 19, 16), CourierDoor(4306, (4000, 55, 93), (4011, 15, 21))),
)


def door_for(location: Location) -> CourierDoor | None:
    """Only an exact indoor site is meaningful, even if two doors are nearby."""
    if type(location) is not tuple or len(location) != 3 or any(type(n) is not int for n in location):
        return None
    for sender, recipient, door in _ROOMS:
        if location == sender or location == recipient:
            return door
    return None
