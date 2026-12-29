"""Detached, read-only comparisons for the already bound exchange sites.

The guide never supplies a visible key or a fabricated position. An input
match says nothing about range, facing, keywords or permission to transact.
"""
from dataclasses import dataclass, field, replace
from itertools import groupby
from types import MappingProxyType

from tools import stoneage_quest_exchange_runtime as runtime
from tools import stoneage_quest_ticket_directions as directions
from tools.stoneage_quest_station_directions import StationRoute, for_site
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState


@dataclass(frozen=True, slots=True)
class Item:
    number: int
    name: str = field(repr=False)
    count: int


@dataclass(frozen=True, slots=True)
class Offer:
    inputs: tuple[Item, ...]
    outputs: tuple[Item, ...]
    keyword: bool
    matches: bool


@dataclass(frozen=True, slots=True)
class TicketLeg:
    """Display-only path to a counter and its matching whole-bag offer."""
    gates: tuple[tuple[tuple[int, int, int], tuple[int, int, int]], ...]
    site: tuple[int, int, int]
    counter: tuple[int, int, int]
    offer: Offer


@dataclass(frozen=True, slots=True)
class GuideEntry:
    site: tuple[int, int, int]
    ticket: bool
    counter: tuple[int, int, int] | None
    offers: tuple[Offer, ...]
    issue: Offer | None
    matches: bool
    status: str
    reason: str
    route: tuple[TicketLeg, ...] = ()
    station: StationRoute | None = None

    @property
    def has_directions(self):
        return bool(self.route) or self.station is not None


def _items(adapter, ids):
    # A run count preserves order. A multiset could hide a differently
    # ordered bag or a pair of separated occurrences of the same item.
    if type(ids) is not tuple or any(type(n) is not int for n in ids):
        raise ValueError("invalid ordered item identifiers")
    result = []
    for number, run in groupby(ids):
        view = adapter._views[number]
        runtime._view_identity(number, view)
        result.append(Item(number, view["name"], sum(1 for _ in run)))
    return tuple(result)


def _entry(pack, adapter, key, session, tickets):
    site = adapter._bound_site(pack, key)
    if site is None:
        return None
    plans = adapter._options(key, site)
    if not plans:
        return None
    point, issue = tickets.get(key, (None, None))
    if issue is not None and issue.site != site:
        return None
    if key in runtime.mine_counters():
        point, expected = runtime.mine_counters()[key]
        if expected != site:
            return None
    matches, reason = adapter._matching_inputs(key, site, session, desk=issue is not None)

    def offer(plan):
        return Offer(_items(adapter, plan.ids), _items(adapter, plan.requested),
                     bool(plan.keyword), plan in matches)

    offers = tuple(offer(p) for p in sorted(plans, key=lambda p: (len(p.ids), p.ids, p.requested)))
    if matches:
        status = "角色与背包相符"
        reason = "仅核对角色与完整背包。位置、朝向及现场条件仍需在交谈时确认。"
        if any(p.keyword for p in matches):
            reason += "还需输入对应原词。"
    else:
        status = "条件不符"
    source = plans[0].site
    return GuideEntry((source.floor, source.x, source.y), issue is not None,
                      (point.floor_id, point.x, point.y) if point else None,
                      offers, offer(issue) if issue else None, bool(matches), status, reason)


def _gates(home, *, crossing=False):
    """Only the shared directed records can supply coordinates."""
    village = 1000 * home
    other = 1000 * (3 - home)
    floors = ((village + 12, village, 100, other, other + 12) if crossing
              else (village + 6, village, village + 12))
    try:
        steps = directions.gates(home, crossing=crossing)
    except ValueError:
        return ()
    if (type(steps) is not tuple or len(steps) != len(floors) - 1
            or any(type(pair) is not tuple or len(pair) != 2 for pair in steps)
            or any(type(p) is not tuple or len(p) != 3 or any(type(n) is not int or n < 0 for n in p)
                   for pair in steps for p in pair)
            or any(a[0] != floors[i] or b[0] != floors[i+1] for i, (a, b) in enumerate(steps))):
        return ()
    return steps


def _birth_leg(row):
    if not row.ticket or not row.issue or row.issue.inputs or row.issue.keyword:
        return ()
    home = row.site[0] // 1000
    floor = home * 1000 + 12
    ticket = row.issue.outputs
    if (home not in (1, 2, 3, 4) or row.site != (floor, *directions.ISSUER)
            or row.counter != (floor, *directions.COUNTER)
            or len(ticket) != 1 or ticket[0].number != 2520 + home or ticket[0].count != 1
            or not row.offers or any(o.outputs != ticket for o in row.offers)):
        return ()
    gates = _gates(home)
    return (TicketLeg(gates, row.site, row.counter, row.issue),) if gates else ()


def _onward(row, rows):
    # Compare the whole output to one unambiguous whole input in this
    # snapshot, before UI filters. An item appearing in a larger bag or at
    # another village without a walked crossing cannot identify a next stop.
    home = row.site[0] // 1000
    if not row.route or home not in (1, 2):
        return row
    peers = [r for r in rows if r.route and r.site[0] == (3 - home) * 1000 + 12]
    if len(peers) != 1:
        return row
    peer = peers[0]
    matches = [o for o in peer.offers if o.inputs == row.issue.outputs]
    if len(matches) != 1 or matches[0].keyword or matches[0].outputs != peer.issue.outputs:
        return row
    gates = _gates(home, crossing=True)
    if not gates or gates[-1] != peer.route[0].gates[-1]:
        return row
    leg = TicketLeg(gates, peer.site, peer.counter, matches[0])
    return replace(row, route=(*row.route, leg))


def _directions(row, hometown):
    if row.ticket:
        return replace(row, route=_birth_leg(row))
    path = for_site(row.site, hometown)
    if (path is None or row.issue is not None or len(row.offers) != 6
            or any(not offer.inputs or offer.keyword for offer in row.offers)
            or row.counter != (path.stand if row.site[0] == 10605 else None)):
        return row
    return replace(row, station=path)


def entries(pack, session) -> tuple[GuideEntry, ...]:
    """One row per live bound source. Return only immutable display values."""
    adapter = getattr(pack, "quest_exchange_transactions", None)
    if (type(adapter) is not runtime.Runtime or getattr(adapter, "_pack", None) is not pack
            or getattr(pack, "live_gate", None) is None or pack.live_gate is not getattr(adapter, "_gate", None)
            or not isinstance(getattr(adapter, "_sites", None), MappingProxyType)
            or getattr(pack, "quest_runtime_enabled", False) is not True
            or not isinstance(session, LocalRuntimeSessionState)
            or session.contract_id != runtime.CONTRACT or session.world_profile != "recovered25"):
        return ()
    try:
        tickets = runtime.ticket_issues()
    except (KeyError, OSError, TypeError, ValueError):
        return ()
    result = []
    for key in adapter._sites:
        try:
            row = _entry(pack, adapter, key, session, tickets)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            # A stale site, missing item or malformed binding cannot supply
            # a trusted label. Never put private details in an error string.
            continue
        if row is not None:
            result.append(row)
    hometown = getattr(session, "hometown_ordinal", None)
    rows = tuple(_directions(r, hometown) for r in sorted(result, key=lambda r: r.site))
    return tuple(_onward(row, rows) for row in rows)


def search(rows, text, matches_only=False):
    """Search display fields only. Numeric queries are exact, not substrings."""
    question = text.strip().casefold()
    def contains(row):
        if not question or question == str(row.site[0]):
            return True
        choices = (row.issue, *row.offers) if row.issue else row.offers
        return any(question == str(item.number) if question.isdecimal() else question in item.name.casefold()
                   for plan in choices for item in (*plan.inputs, *plan.outputs))
    return tuple(row for row in rows if (row.matches or not matches_only) and contains(row))


def item_list(items):
    return "、".join(f"{i.name}（{i.number}）×{i.count}" for i in items)
