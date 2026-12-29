"""Ordinary ticket crossings as directed (floor, x, y) source / landing pairs.

The direction matters. The reverse trip can use another doorway or another
field entrance. These coordinates provide directions, never movement authority.
"""

COUNTER = (16, 16)
ISSUER = (18, 16)

_BIRTH = (
    (((1006, 10, 20), (1000, 98, 44)), ((1000, 112, 37), (1012, 15, 21))),
    (((2006, 20, 21), (2000, 56, 48)), ((2000, 51, 71), (2012, 16, 21))),
    (((3006, 20, 21), (3000, 90, 60)), ((3000, 83, 72), (3012, 16, 21))),
    (((4006, 10, 20), (4000, 80, 90)), ((4000, 82, 48), (4012, 15, 21))),
)

_CROSSINGS = (
    (((1012, 15, 21), (1000, 112, 37)),
     ((1000, 117, 112), (100, 706, 488)),
     ((100, 113, 660), (2000, 107, 79)),
     _BIRTH[1][1]),
    (((2012, 15, 21), (2000, 50, 71)),
     ((2000, 74, 36), (100, 79, 617)),
     ((100, 638, 494), (1000, 50, 119)),
     _BIRTH[0][1]),
)


def gates(hometown, *, crossing=False):
    """Return two gates from birth, or four from counter to counter via 100."""
    routes = _CROSSINGS if crossing else _BIRTH
    if type(crossing) is not bool or type(hometown) is not int or not 1 <= hometown <= len(routes):
        raise ValueError("unverified ticket direction")
    return routes[hometown - 1]
