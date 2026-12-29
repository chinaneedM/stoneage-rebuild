"""Detached, read-only comparisons for the already bound exchange sites.

The guide never supplies a visible key or a fabricated position. An input
match says nothing about range, facing, keywords or permission to transact.
"""
from dataclasses import dataclass, field
from itertools import groupby
from types import MappingProxyType

from tools import stoneage_quest_exchange_runtime as runtime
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
class GuideEntry:
    site: tuple[int, int, int]
    ticket: bool
    counter: tuple[int, int, int] | None
    offers: tuple[Offer, ...]
    issue: Offer | None
    matches: bool
    status: str
    reason: str


def _items(adapter, ids):
    # A run count preserves order. A multiset could hide a differently
    # ordered bag or a pair of separated occurrences of the same item.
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
    return tuple(sorted(result, key=lambda r: r.site))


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
