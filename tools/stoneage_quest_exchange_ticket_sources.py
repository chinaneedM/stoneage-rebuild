"""Check the nine ticket parameter bindings against the public #1340 receipt.

The 110 paid observation is an adjacent control. It never enters the thirteen
target sections or their replay set. Prices, writes and inserted slots below
are measurements of the recorded inputs, not a live purse or a new rule.
"""
from collections import Counter
from hashlib import sha256
import json

from tools import stoneage_quest_exchange_remaining as remaining
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_reconcile import REPLAY
from tools.stoneage_quest_exchange_remaining_probe import TICKETS, vectors
from tools.stoneage_quest_exchange_remaining_sources import source_report as prior_sources

CONTROL = "chatroom/ticket110"
REWARDS = {
    "chatroom/ticket1012": 2521, "chatroom/ticket2012": 2522,
    "chatroom/ticket3012": 2523, "chatroom/ticket4012": 2524,
    "chatroom/ticket1000": 2597, "chatroom/ticket2000": 2598,
    "chatroom/ticket3000": 2599, "chatroom/ticket4000": 2600, CONTROL: 2601,
}


def _key(row):
    return row["path"], row["ordinal"]


def _target(source, record):
    path, i = _key(source)
    reward = REWARDS[path]
    site, = source["sites"]
    decision = REPLAY if reward <= 2524 else ("currency" if i == 2 else "unresolved_dr")
    remaining._check_ticket(source)
    # The low-level 110 branch lists four IDs. It must not inherit the
    # nine-ID exclusion list of a city or the empty list of its neighbour.
    deleted = TICKETS[:4] if path == CONTROL else tuple(n for n in TICKETS if n != reward)
    require(source["DelItem"] == [[n, None] for n in deleted] and not source["predicate_ITEM"]
            and source["extra_condition_keys"] == (["DR"] if decision == "unresolved_dr" else [])
            and source["extra_fields"] == (["DelStone"] if decision == "currency" else [])
            and source["center_only"] is None and not source["unparsed_lines"], "ticket operands")
    require(record["decision"] == decision and record["section_sha256"] == source["section_sha256"]
            and record["sites"] == [site["key"]] and site["floor"] == int(path.split("ticket")[1])
            and site["time"] == 0 and site["population_cap"] == 1, "ticket placement or decision")
    return dict(record, script_sha256=source["script_sha256"], condition_sha256=source["condition_sha256"],
                DelItem=source["DelItem"], GetItem=source["GetItem"],
                sites=[{k: site[k] for k in ("key", "floor", "x", "y")}])


def _neighbour(other, opening):
    require(_key(other) == (CONTROL, 2) and other["type"] == "ACCEPT"
            and other["condition_sha256"] == sha256(b"LV>10").hexdigest()
            and other["item_numeric_refs"] == {"predicate_ITEM": [], "GetItem": [2601]}
            and _key(opening) == (CONTROL, 0), "110 neighbouring section")
    # The earlier catalogue provides the reward ID only. Do not assert
    # whether the amount was written explicitly or omitted on this branch.
    return dict(other, script_sha256=opening["script_sha256"], sites=opening["sites"],
                decision="adjacent_control", replay_inputs=0, requested=[2601], DelItem=[])


def _prices(path, observed):
    """Reduce only the common, directly observed money fields of five scripts."""
    require(observed["ten"][1]["selection"][0] == [0, 1]
            and observed["eleven-own"][1]["selection"] == [[1, 1]]
            and not observed["eleven-own"][1]["prices"], "ticket prompt precedence")
    prices = []
    for tag in ("balance-32", "balance-33", "balance-34", "twelve", "paid-empty",
                "paid-factory", "paid-insert", "arrives"):
        inp, row = observed[tag]
        fee = {11: 33, 12: 36}[inp.level]
        changed = tag == "arrives"
        charged = inp.gold >= fee and not changed
        success = charged and inp.failure is None
        clear = charged and path != CONTROL and bool(inp.ids)
        require(row["selection"][0] == [2, 1] and row["prices"] == [fee] * (1 + int(charged))
                and row["writes"] == ([inp.gold - fee] if charged else [])
                and row["gold"] == inp.gold - fee * int(charged), "quote or balance change")
        require(row["cleared"] == ([5] if clear else [])
                and row["requested"] == ([REWARDS[path]] if charged else [])
                and row["inserted"] == ([6 if inp.ids and not clear else 5] if success else [])
                and row["grant"] == (int(success) if charged else None)
                and row["outer"] == (None if changed else int(charged)), "charged item effect")
        if changed:
            require(row["selection"][-1] == [1, 1] and inp.changed == (REWARDS[path],),
                    "late ticket did not switch to prompt")
        prices.append(dict(tag=tag, level=inp.level, initial=inp.gold, quote=row["prices"][0],
                           writes=row["writes"], final=row["gold"], grant=row["grant"], outer=row["outer"]))
    return prices


def _replays(pairs, windows, sites):
    replays = []
    for index, (sample, keyword) in enumerate(pairs):
        path = sample.path
        if path not in REWARDS:
            continue
        result = sample.outcome
        require(REWARDS[path] <= 2524 and result.ordinal == keyword == 0 and sample.decision == REPLAY
                and list(sample.site.key) == sites[path]["key"] and result.kind == "accepted",
                "ticket replay identity")
        (inp, row), = [(v, r) for v, r in windows[path].values() if v.ids == sample.ids
                       and v.failure is None and v.changed is None and v.level == 1 and v.gold == 99]
        require(row["cleared"] == list(result.cleared) == list(range(5, 5 + len(inp.ids)))
                and row["requested"] == list(result.requested) == [REWARDS[path]]
                and row["inserted"] == list(result.inserted) == [5] and not row["writes"]
                and row["post"] == [[5, REWARDS[path]]], "ticket replay projection")
        replays.append(dict(index=index, path=path, tag=inp.tag, ids=list(inp.ids), key=sites[path]["key"]))
    expected = {(p, tag) for p, item in REWARDS.items() if item <= 2524
                for tag in ("other", "all-other", "duplicates", "other-ticket")}
    require(len(replays) == len(expected) and {(r["path"], r["tag"]) for r in replays} == expected,
            "ticket replay coverage")
    return replays


def source_report():
    data = remaining.load_report()
    pairs = remaining.replay_candidates()
    public = prior_sources()
    require(data["carrier_sha256"] == public["carrier_sha256"] == CARRIER
            and data["sources_sha256"] == digest(public) and data["inputs"] == remaining.RULES,
            "ticket receipt chain")
    sources = {_key(s): s for s in public["sections"] if s["path"].startswith("chatroom/ticket")}
    other = {_key(s): s for s in public["other_sections"] if s["path"] in REWARDS}
    records = {_key(s): s for s in data["sections"] if s["path"] in REWARDS}
    expected = {(p, 0) for p in REWARDS} | {(p, 2) for p, n in REWARDS.items() if 2597 <= n <= 2600}
    require(sources.keys() == records.keys() == expected
            and other.keys() == {(p, 1) for p in REWARDS} | {(CONTROL, 2)}, "ticket section coverage")
    sections = [_target(sources[k], records[k]) for k in sorted(sources)]
    neighbor = _neighbour(other[CONTROL, 2], next(s for s in sections if s["path"] == CONTROL))
    sites = {p: sources[p, 0]["sites"][0] for p in REWARDS}
    require(len({tuple(site["key"]) for site in sites.values()}) == 9
            and all(s["sites"] == [sites[p]] and s["script_sha256"] == sources[p, 0]["script_sha256"]
                    for (p, _), s in sources.items()), "ambiguous ticket binding")
    scripts, windows, quotes = [], {}, {}
    for w in data["windows"]:
        path = w["path"]
        if path not in REWARDS:
            continue
        message, reward = other[path, 1], REWARDS[path]
        require(message["type"] == "MESSAGE" and message["item_numeric_refs"] == {"predicate_ITEM": [reward]}
                and message["condition_sha256"] == sha256(f"ITEM={reward}".encode()).hexdigest(),
                "ticket prompt identity")
        rows = {v.tag: (v, remaining._fields(raw)) for v, raw in zip(vectors(path), w["rows"], strict=True)}
        require(path not in windows and len(rows) == len(w["rows"])
                and all(t == r["tag"] for t, (_, r) in rows.items()), "ticket input order")
        windows[path] = rows
        if reward > 2524:
            quotes[path] = _prices(path, rows)
        scripts.append(dict(path=path, reward=reward, site=sites[path], inputs=len(rows),
                            script_sha256=sources[path, 0]["script_sha256"],
                            message_section_sha256=message["section_sha256"],
                            trace_sha256=w["trace_sha256"]))
    require(windows.keys() == REWARDS.keys() and len(quotes) == 5
            and all(q == quotes[CONTROL] for q in quotes.values()), "ticket price coverage")
    replay = _replays(pairs, windows, sites)
    rows = [(p, row) for p, group in windows.items() for _, row in group.values()]
    initial = Counter((p, row["selection"][0][0]) for p, row in rows)
    require(all(s["initial"] == initial[_key(s)] for s in sections), "initial ticket choices")
    neighbor["initial"] = initial[CONTROL, 2]
    paid = [(p, r) for p, r in rows if r["writes"]]
    failed = [(p, r) for p, r in paid if r["grant"] == 0]
    summary = dict(scripts=len(scripts), sections=len(sections), fixed_sites=len(sites),
                   decisions=dict(Counter(s["decision"] for s in sections)), inputs=len(rows),
                   target_initial=sum(s["initial"] for s in sections), adjacent_initial=neighbor["initial"],
                   message_initial=sum(initial[p, 1] for p in sites), unmatched=sum(initial[p, -1] for p in sites),
                   quoted=sum(bool(r["prices"]) for _, r in rows), charged=len(paid),
                   failed_after_charge=len(failed), target_failed_after_charge=sum(p != CONTROL for p, _ in failed),
                   replay_inputs=len(replay))
    return dict(schema="stoneage.quest.exchange.ticket-sources.r1", carrier_sha256=CARRIER,
                prior_blob=remaining.BLOB, sources_sha256=data["sources_sha256"],
                sections=sections, neighbor=neighbor, scripts=scripts, prices=quotes[CONTROL],
                dr_source=data["inputs"]["dr_source"], price_level_multiplier=data["inputs"]["price_level_multiplier"],
                replays=replay, summary=summary, limits=dict(dr_verified=False, native_purse=False,
                native_item_insertion=False, live_presence=False, adjacent_quantity_literal_verified=False,
                newly_admitted_replays=False, production_write=False))


if __name__ == "__main__":
    print(json.dumps(source_report(), sort_keys=True, indent=1))
