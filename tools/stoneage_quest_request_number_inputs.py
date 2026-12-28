"""Find the independent ACCEPT observations behind each numbered REQUEST review.

The status column concerns an interval or attribution, not an individual
opening. No isolated opening can replace that review or create an interval.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_multiple_inputs as multiple
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_request_other_inputs as other
from tools import stoneage_quest_request_pair_inputs as pairs
from tools import stoneage_quest_request_returned_effects as effects
from tools import stoneage_quest_request_roster_inputs as teams
from tools import stoneage_quest_request_section_owners as provenance
from tools import stoneage_quest_request_service_openings as services
from tools import stoneage_quest_request_status as status
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _addresses(rows, returned, stopped):
    # Bind by address and owner. Trace alone collides for some alternative inputs.
    by_address = {}
    for stopped_channel, observations in ((False, returned), (True, stopped)):
        for r in observations:
            address = (r["source"], serialize(r["position"]))
            require(address not in by_address, "repeated observation address")
            by_address[address] = (stopped_channel, r)
    bindings = defaultdict(list)
    for row in rows:
        for w in row["witnesses"]:
            channel, r = by_address.pop((w["source"], serialize(w["position"])), (None, None))
            require(channel is (w["status"] == "service_stop") and all(_same(row[k], r[k]) for k in
                    ("index", "number", "script", "ordinal", "group", "section", "before", "header", "field30"))
                    and all(_same(w[k], r[k]) for k in ("blob", "trace", "replies")),
                    "different opening or trace at address")
            ref = {k: w[k] for k in ("source", "position", "status", "trace")}
            if w["status"] == "service_stop":
                require(row["status"] == "service_stop" and r["stop"] == w["stop"]
                        and r["post_observed"] is False and r["service_return_observed"] is False
                        and "post" not in r, "inferred service return")
                ref.update(stop=w["stop"])
            else:
                require(_same(w["post"], r["post"]) and w["status"] == r["status"]
                        and row["status"] == r["primary_status"], "different returned state")
                inserted = [[slot, w["requested"][j]] for j, slot in enumerate(w["inserted"])]
                ends = sorted(set(w["post"][2]) - set(row["before"][2]))
                require(_same(r["added"], inserted) and _same(r["end_added"], ends), "wrong return delta")
                ref.update(control=r["control"], added=inserted, end_added=ends)
            bindings[row["index"]].append(ref)
    require(not by_address and sum(map(len, bindings.values())) == 109, "unbound witness")
    return bindings


def _owners(numbers, targets):
    owners = {}
    for entry in numbers:
        n = entry["number"]
        for path, ordinal in entry["same_number_accepts"]:
            key = path, ordinal
            require(type(ordinal) is int and key in targets and key not in owners
                    and _same(targets[key]["number"], n), "wrong or duplicate endpoint")
            owners[key] = n
    require(owners.keys() == targets.keys(), "unassigned ACCEPT section")
    return owners


def _assign(groups, r, channel, index):
    key = r["script"], r["ordinal"], r["group"]
    require(type(key[1]) is type(key[2]) is int and key in groups, "unknown condition group")
    group = groups[key]
    require(_same(group["number"], r["number"]) and group["section"] == r["section"]
            and group["coverage"] in (None, channel), "different section or overlapping evidence")
    group["coverage"] = channel
    group["positions"].append(index)


def _groups(numbers, targets, windows, rows, rosters):
    owners = _owners(numbers, targets)
    groups = {(p, i, j): dict(number=n, key=[p, i, j], section=targets[p, i]["section"],
                              coverage=None, positions=[])
              for (p, i), n in owners.items() for j in range(1, len(targets[p, i]["group_sizes"])+1)}
    for i, row in enumerate(rows):
        require(_same(row["index"], i), "changed array position")
        _assign(groups, row, "array", i)
    for i, row in enumerate(rosters):
        _assign(groups, row, "roster", i)
    measured = sorted(k for k, g in groups.items() if g["coverage"])
    masked = sorted(k for k, g in groups.items() if not g["coverage"])
    require(digest(measured) == windows["groups_sha256"], "different measured groups")
    # collect() reconstructs tuples. The pinned JSON serializes each key as
    # an array. Preserve order and distinguish booleans from numeric fields.
    require(serialize(masked) == serialize(windows["masked"]), "different masked groups")
    for k in masked:
        groups[k]["coverage"] = "masked"
    counts = Counter(r["coverage"] for r in groups.values())
    require(counts == dict(array=132, roster=3, masked=23), "condition group scope")
    result = defaultdict(list)
    for key in sorted(groups):
        g = groups[key]
        result[g["number"]].append(g)
    return result, dict(counts)


def _number(entry, groups, rows, bindings, rosters):
    positions = sorted(i for g in groups if g["coverage"] == "array" for i in g["positions"])
    ordered = sorted(i for g in groups if g["coverage"] == "roster" for i in g["positions"])
    openings = [dict(index=i, status=rows[i]["status"], witnesses=bindings.get(i, [])) for i in positions]
    teams_here = [dict(position=i, coverage=rosters[i]["coverage"], roster=rosters[i]["roster"])
                  for i in ordered]
    require(sum(map(bool, (positions, ordered, not entry["same_number_accepts"]))) == 1,
            "ambiguous number scope")
    bucket = "array" if positions else "roster" if ordered else "no_same_number_accept"
    changes = [e["index"] for e in openings if any(w.get("end_added") for w in e["witnesses"])]
    return dict(number=entry["number"], request_class=entry["group"], request_status=entry["status"],
                requests=entry["requests"], review_sha256=digest(entry["review"]), scope=bucket,
                accept_sections=len(entry["same_number_accepts"]), groups=groups, openings=openings,
                outcomes=dict(Counter(e["status"] for e in openings)),
                returned=sum(e["status"] in outcomes.RETURNS for e in openings),
                end_flag_indices=changes, team_inputs=teams_here)


def _comparisons(entries, pair_doc, multi_doc, other_doc):
    """Index the independent endpoints by number, never by the last state alone."""
    owners = {e["number"]: e for e in entries}
    seen, profiles, addresses = set(), set(), set()

    def check_endpoint(e, index, name, ref, selected, section, same_address):
        groups = [g for g in e["groups"] if g["coverage"] == "array" and index in g["positions"]]
        require(type(index) is int and len(groups) == 1
                and _same(groups[0]["key"], [ref["script"], *selected])
                and groups[0]["section"] == section, "wrong interval endpoint")
        profile = e["number"], name
        address = ref["source"], serialize(ref["position"])
        require(profile not in profiles and address not in addresses, "duplicate profile or endpoint")
        profiles.add(profile)
        addresses.add(address)
        opening, = (r for r in e["openings"] if r["index"] == index)
        hits = [w for w in opening["witnesses"] if (w["source"], serialize(w["position"])) == address]
        require(_same(bool(hits), same_address) and (not hits or hits[0]["trace"] == ref["trace"]),
                "wrong original witness")

    for e in entries:
        e["intervals"] = []
        e["other_sources"] = []
    for r in pair_doc["entries"]:
        n = r["number"]
        e = owners[n]
        require(e["request_class"] == "one_each" and e["request_status"] == r["status"]
                and n not in seen, "different single-pair review")
        seen.add(n)
        for end in r.get("endpoints", []):
            i = r["opening_index"]
            require(_same([w["index"] for w in e["openings"]], [i]), "different pair opening")
            w = end["witness"]
            check_endpoint(e, i, end["profile"], end["delivery"], end["delivery"]["selected"],
                           r["accept"]["section"], bool(w and w["same_address"]))
            e["intervals"].append(dict(index=i, name=end["profile"], terminal=end["delivery"],
                                       differing_fields=end["differences"],
                                       same_address=bool(w and w["same_address"])))
    for r in multi_doc["entries"]:
        e = owners[r["number"]]
        require(e["request_class"] == "multiple" and e["request_status"] == r["owner_status"]
                and any(_same(w["index"], r["index"]) for w in e["openings"]), "different multi endpoint")
        check_endpoint(e, r["index"], r["name"], r, [r["ordinal"], r["group"]], r["section"],
                       any(w["same_address"] for w in r["comparisons"]))
        terminal = {k: r[k] for k in ("script", "source", "blob", "position", "trace")}
        e["intervals"].append(dict(index=r["index"], name=r["name"], terminal=terminal,
                                   differing_fields=sorted(r["differs"]),
                                   same_address=any(w["same_address"] for w in r["comparisons"])))
    for r in other_doc["entries"]:
        if r["kind"] == "anonymous":
            continue
        # The writer can have a foreign EventNo. Attribute a comparison to
        # the flag being reviewed, with the original number still visible.
        n = r["flag"] if r["kind"] == "writer" else r["number"]
        e = owners[n]
        require(e["scope"] == "no_same_number_accept", "foreign flag comparison")
        e["other_sources"].append({k: r[k] for k in ("kind", "source", "position", "number", "script",
                                                       "ordinal", "section", "overlap", "comparisons")})
    intervals = [r for e in entries for r in e["intervals"]]
    require(len(seen) == 28 and len(intervals) == 48
            and all((e["scope"] == "no_same_number_accept") == bool(e["other_sources"]) for e in entries)
            and all(not r["differing_fields"] or not r["same_address"] for r in intervals),
            "incomplete interval comparison")
    return dict(intervals=len(intervals), same_input=sum(not r["differing_fields"] for r in intervals),
                same_address=sum(r["same_address"] for r in intervals),
                other_sources=sum(len(e["other_sources"]) for e in entries))


def _attach_sources(entries, anonymous, catalogue):
    sources = {(r["script"], r["ordinal"]): r for r in catalogue["entries"]}
    locations = {tuple(o["key"]): o for o in catalogue["owners"]}

    def take(key, number, role, section):
        r = sources.pop(tuple(key), None)
        require(r is not None and _same([r["number"], r["role"], r["section"]], [number, role, section]),
                "different source identity")
        return dict(key=key, role=role, closed=r["closed"], owners=[locations[tuple(k)] for k in r["owners"]])

    for e in entries:
        n = e["number"]
        refs = [take(r["key"], n, "REQUEST", r["section"]) for r in e["requests"]]
        accepts = {}
        for g in e["groups"]:
            key = tuple(g["key"][:2])
            require(accepts.setdefault(key, g["section"]) == g["section"], "ambiguous group owner")
        refs.extend(take(list(key), n, "ACCEPT", section) for key, section in accepts.items())
        e["source_sections"] = refs
    for r in anonymous:
        take(r["key"], -1, "REQUEST", r["section"])
    require(not sources, "unassigned section owner")


@cache
def _verified():
    request = status.report()
    numbers = request["entries"]
    baseline = outcomes.report()
    rows = baseline["entries"]
    ret, stops, roster = effects.report(), services.report(), teams.report()
    bindings = _addresses(rows, ret["entries"], stops["entries"])
    targets = outcomes.openings._targets(outcomes.openings.index.collect()[1])
    windows = outcomes.openings.collect()
    groups, counts = _groups(numbers, targets, windows, rows, roster["entries"])
    entries = [_number(e, groups[e["number"]], rows, bindings, roster["entries"]) for e in numbers]
    catalogue = provenance.report()
    _attach_sources(entries, request["anonymous"], catalogue)
    pair_doc, multi_doc, other_doc = pairs.report(), multiple.report(), other.report()
    comparisons = _comparisons(entries, pair_doc, multi_doc, other_doc)
    pending = [e for e in entries if e["outcomes"].get("opening_only")]
    summary = dict(comparisons=comparisons, request_sections=request["sections"], unnumbered_sections=len(request["anonymous"]),
                   numbers=len(entries), number_scope=dict(Counter(e["scope"] for e in entries)),
                   accept_sections=len(targets), condition_groups=counts, opening_inputs=len(rows),
                   team_inputs=len(roster["entries"]), witness_addresses=sum(map(len, bindings.values())),
                   numbers_with_returns=sum(bool(r["returned"]) for r in entries),
                   numbers_with_end_flag=sum(bool(r["end_flag_indices"]) for r in entries),
                   numbers_with_pending=len(pending),
                   pending_and_returned=[e["number"] for e in pending if e["returned"]])
    sources = dict(owners=catalogue["sha256"], pairs=pair_doc["sha256"], multiple=multi_doc["sha256"], other=other_doc["sha256"],
                   catalogue=request["catalogue"], requests=digest(request), outcomes=baseline["sha256"],
                   effects=ret["sha256"], services=stops["sha256"], roster=roster["sha256"])
    return serialize(dict(schema="stoneage.quest.request-number-inputs.r1", sources=sources, summary=summary,
                          entries=entries, sha256=digest(entries), shared_conflict=request["shared_conflict"],
                          limits=dict(unnumbered_joined=False, continuous_history_inferred=False,
                                      all_rewards=False, all_routes=False, gameplay_enabled=False,
                                      player_write=False)))


def report(number=None):
    doc = json.loads(_verified())
    if number is None:
        return doc
    entries = [e for e in doc["entries"] if _same(e["number"], number)]
    require(len(entries) == 1, "unknown REQUEST number")
    return entries[0]


STATUS = dict(same_sequence="同一序列", materials_preloaded="预置材料", service_stops="服务停点",
              flag_conflict="标志冲突", returned="有返回区间", missing_reward="发物未入格",
              retained_inputs="保留原物品", unverified_exchange="中间交换待证", declined="拒绝",
              random_stop="随机服务停点", independent_material="独立材料条件",
              declined_or_reissued="拒绝或重发", same_sequence_conflict="同序列冲突",
              reused_conflict="共用冲突", independent_mixed="独立对照结果不同",
              same_sequence_decline="同序列拒绝", different_request_conflict="其他请求冲突",
              independent_decline="独立拒绝", missing_writer="未找到写入段")


def table(entries):
    yield "| 编号 | 接取段 | 同号交付段 | 开窗 | 返回 | 停点 | 拒绝 | 待核 | 队伍输入 | 未选条件组 | 既有区间或来源结论 |"
    yield "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |"
    for e in entries:
        counts = e["outcomes"]
        cells = [e["number"], len(e["requests"]), e["accept_sections"], len(e["openings"]), e["returned"],
                 *(counts.get(k, 0) for k in ("service_stop", "declined", "opening_only")),
                 len(e["team_inputs"]), sum(g["coverage"] == "masked" for g in e["groups"]),
                 STATUS[e["request_status"]]]
        yield "| " + " | ".join(map(str, cells)) + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--number", type=int)
    parser.add_argument("--table", action="store_true")
    args = parser.parse_args()
    try:
        data = report(args.number)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print("\n".join(table(data["entries"] if args.number is None else [data])))
    else:
        print(serialize(data if args.number is not None else {k: data[k] for k in ("summary", "sha256")}))
