"""Look up separately observed declines by profile, contact and reply offset.

The compact observation stores a boolean for the optional button-8 fork.
Step omits it. Only a single ordinary offer in that same observation can
inherit the bit. A cancellation prompt has its own recorded reply sequence.
"""
from collections import Counter
from functools import cache

from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

OFFERS = ((12, 234), (12, 235))
OWNERS = "5ca46f3fad599a7e6a0b2315dc7624560832c71f6777cfedd946f60dddbf9a24"


def _routes(h):
    """Read the same named histories as the public handoff binders."""
    pair = h.pair.branches.load_report()["observations"]["2"]["routes"]
    for field in h.pair.DIRECTIONS:
        yield f"field-{field}", pair[str(field)]
    quartet = h.quartet.quartet.load_report()["observations"]
    for name, group, key, *_ in h.quartet._cases():
        yield name, quartet[group][key]
    origins = h.origin.sequence.load_report()["observation"]["origin"]["results"]
    for key, history in origins.items():
        yield "origin-" + key, history["route"] + history["reopen"]
    jaruga = h.jaruga.source.load_report()["observations"]
    for free in range(3):
        yield f"space-{free}", [jaruga["controls"][f"3_space_{free}"]]
    yield h.jaruga.NAME, jaruga["route"]
    garuna = h.garuna.garuna.load_report()["observations"]
    for key, history in garuna["routes"].items():
        yield "garuna-" + key, history
    for a, b in h.garuna.CONTROLLED:
        yield f"cancel-garuna-{a}-{b}", [garuna["controls"][str(b)]["abandon"]]

    relay = h.linked.relay.load_report()["observation"]
    yield "relay", relay["main"]
    yield "last-slot", [relay["controls"]["last-slot"]]
    linked = h.linked.damage.routes.load_report()["observation"]
    yield "interlock", linked["interlock"]["main"][:len(h.linked.damage.pair.ORDER)]
    yield "transfer", linked["transfer"]["main"]
    yield "early-1", h.early.first.load_report()["observations"]["route"]
    # Page-less reopens and interrupted controls are outside both plans.
    yield "early-3-5", h.early.chain.load_report()["observation"]["main"][:4]
    poru = h.poru.source.load_report()["observations"]["65"]
    yield h.poru.NAME, [poru[k] for k in ("preloaded", "independent", "repeat")]
    supplied = _load(h.supplied.NAME, h.supplied.BLOB)["trials"]
    for name, attempts in supplied.items():
        yield name, [r["result"] for r in attempts["complete"]]
    yield "preloaded-71", h.flag71.collect()["routes"]["normal"]["rows"]
    for name, cases in h.split.report()["rows"].items():
        yield name, cases["normal"]


def _offset(step, row):
    require(type(row.get("decline")) is bool and row["stop"] == "return", "missing decline evidence")
    post = [step.post_slots, step.after.now, step.after.end, step.after.level, step.after.field17]
    observed = [row["headers"], row["replies"], row["post"], row["cleared"],
                row["inserted"], row["requested"], [phase for phase, _ in row["changes"]]]
    expected = [step.headers, step.replies, post, step.cleared, [k for k, _ in step.grants],
                [n for _, n in step.grants], [] if step.commit_index < 0 else [step.commit_index + 1]]
    require(serialize(observed) == serialize(expected), "decline contact mismatch")
    if not row["decline"]:
        return None
    offsets = [i for i, header in enumerate(step.headers) if header[0] == 12]
    require(len(offsets) == 1, "ambiguous decline page")
    offset, = offsets
    require(step.headers[offset] in OFFERS and step.replies[offset] == 4 and
            (step.commit_index < 0 or offset <= step.commit_index), "unverified decline prompt")
    return offset


def _bind(plans, routes):
    seen, confirmed_pages, owners = set(), set(), []
    for name, rows in routes:
        require(name in plans and name not in seen, "wrong or duplicate decline profile")
        seen.add(name)
        for i, (step, row) in enumerate(zip(plans[name], rows, strict=True)):
            offset = _offset(step, row)
            # Identical projections can represent different selections. Retain
            # the source row and its exact actor and physical slots in the pin.
            before = [step.slots, step.before.now, step.before.end, step.before.level, step.before.field17]
            owners.append([name, i, step.site, before, row])
            if offset is not None:
                confirmed_pages.add((name, i, offset))
    require(seen == plans.keys() and len(owners) == 174 and digest(sorted(owners)) == OWNERS,
            "changed decline ownership or source")
    return frozenset(confirmed_pages)


def _plans(handoff):
    # Each route() verifies its own source before projecting away the fork.
    plans = {}
    for source in handoff.SOURCES:
        for name in source.names():
            require(name not in plans, "ambiguous handoff owner")
            plans[name] = source.route(name)
    return plans


@cache
def confirmed():
    """Return immutable zero-based (profile, contact, offset) keys."""
    from tools import stoneage_quest_request_handoff_recovery as handoff

    return _bind(_plans(handoff), _routes(handoff))


def summary():
    from tools import stoneage_quest_request_handoff_recovery as handoff

    pages = confirmed()
    plans = _plans(handoff)
    offers = Counter(plans[n][i].headers[j][1] for n, i, j in pages)
    return dict(profiles=len(plans), contacts=sum(map(len, plans.values())), confirmed=len(pages),
                confirmed_profiles=len({key[0] for key in pages}), by_prompt=dict(offers),
                reply_offsets=dict(Counter(key[2] for key in pages)), owners_sha256=OWNERS)


if __name__ == "__main__":
    print(serialize(summary()))
