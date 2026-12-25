"""Public numeric evidence for the balance gap before the 23/24 transfer.

Floor sets are directed upper bounds within two named edge collections.
An item reference alone does not establish a positive condition, a grant,
an unobstructed walk, or an income source for a level-31 actor.
"""
import argparse
from collections import defaultdict
from functools import cache
import json

from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_journey as journey
from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, bindings, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import RequestProbe

ORIGINS = (31003, 31103)
FLOOR_PINS = {
    88: "49d654e888b111cafa8b0fdd1b5f65ac78126fe4cbd22e21cc4996b32a877f9e",
    155: "27a8ae7af5a17f9339e388502860929928feb2d46ddad01d91894ac6fddae3a0",
}
VESSELS = set(range(2708, 2719))


def _reach(arcs, start):
    graph = defaultdict(set)
    for src, dst in arcs:
        graph[src].add(dst)
    seen, todo = {start}, [start]
    while todo:
        following = graph[todo.pop()] - seen
        todo.extend(following)
        seen.update(following)
    return seen


def _relaxed_warps():
    """Allow every referenced WarpMan destination without a positive MONEY literal.

    This deliberately ignores all other conditions. In particular, a missing
    operand or -1 is not evidence that an actual service would be free.
    """
    doc, npc = _load(access.WARP, access.WARP_PIN), read(NPC)
    require(doc["source"]["parent_RAR_sha256"] == npc["original_rar_sha256"] == CARRIER, "WarpMan carrier")
    scripts = {r["script_path"]: r["original_file_sha256"] for r in doc["source_control_segments"]}
    owners, templates = defaultdict(set), indexed(npc["template_rows"])
    for row in npc["create_rows"]:
        if not any(r[0] in scripts for r in row[15]):
            continue
        (path, resolution, sha), = row[15]
        require(len(row[13]) == 1 and templates[tuple(row[13][0])][4] == "WarpMan"
                and resolution == "EXACT_SAME_NPC_SUBTREE_PATH" and scripts[path] == sha, "WarpMan owner")
        owners[path].add(row[5])
    arcs = []
    for r in doc["source_control_segments"]:
        if r["source_misc_numeric_fields"].get("MONEY", 0) <= 0:
            arcs.extend((f, dest[0]) for f in owners[r["script_path"]] for dest in r["source_warp_coordinate_triples"])
    require(len(arcs) == 299 and len(set(arcs)) == 161, "relaxed WarpMan references")
    return arcs


def floor_sets():
    ordinary, timed = access._classic()
    active = ordinary + access._extension()
    refs = [e for e in access._references(timed) if type(e.ref) is int]
    require((len(active), len(timed), len(refs)) == (2814, 14, 5), "floor evidence scope")
    base = [(e.source[0], e.destination[0]) for e in active]
    all_timed = base + [(e.source[0], e.destination[0]) for e in timed]
    subset = base + [(e.source[0], e.destination[0]) for e in refs]
    relaxed = all_timed + _relaxed_warps()
    output = {}
    for start in ORIGINS:
        plain, bounded, broad = (_reach(edges, start) for edges in (base, all_timed, relaxed))
        require(len(plain) == 86 and bounded == plain | {41, 42} == _reach(subset, start), "timed floor set")
        for count, floors in ((88, bounded), (155, broad)):
            require(len(floors) == count and digest(sorted(floors)) == FLOOR_PINS[count]
                    and not {200, 20401}.intersection(floors), "income floor identity")
            output[count] = floors
    return output


def _inputs():
    data = journey.load_report()
    plans = journey.verify(data)
    fee, = {row["price"] for row in plans}
    seed = RequestProbe.fixture_gold
    require(seed == access.FIXTURE_STONE == 99 and fee == 300 and not data["limits"]["earned_funds"]
            and not data["limits"]["native_payment"], "fee or fixture scope")
    trials = data["balances"]["trials"]
    require([(r["origin"], r["before"], r["after"]) for r in trials] ==
            [(n, gold, gold - fee) for n in (23, 24) for gold in (300, 301)]
            and all(r["boundary"] == [[[5, 2414]], [r["origin"]], [], 31, 20] and not r["writes"]
                    and not r["field9_read_phases"] and not r["prices"] for r in trials), "external balance controls")
    return dict(journey_blob=journey.BLOB, level=31, active_alternatives=[23, 24], after_origin=[2414],
                fixture_gold=seed, fee=fee, shortfall=fee - seed, supplied_pairs=[[300, 0], [301, 1]],
                quest_window_writes=0, journey_funds_earned=False)


def _positive_control():
    data = remaining.load_report()
    remaining.verify(data)
    window, = [w for w in data["windows"] if w["path"] == remaining.SINK]
    rows = {v[0]: remaining._fields(v) for v in window["rows"]}
    cases = {v.tag: v for v in remaining.vectors(remaining.SINK)}
    require(data["carrier_sha256"] == CARRIER and data["inputs"]["sink_prior_credit"] == 1149
            and not rows["empty"]["writes"] and not rows["empty"]["requested"], "empty control")
    for item in range(2709, 2719):
        tag = f"excluded-{item}"
        case, row = cases[tag], rows[tag]
        require((case.level, case.gold, case.ids, case.keyword) == (1, 99, (2708, item), 1)
                and row["selection"] == [[0, item - 2708]] * 3 and row["prices"] == [1149]
                and row["writes"] == [1248] and row["gold"] == 1248 and row["cleared"] == [5]
                and row["post"] == [[6, item]] and not row["requested"], "preloaded credit control")
    for i in (1, 2, 3):
        row = rows[f"single-{i}"]
        require(cases[f"single-{i}"].ids == (2708,) and not row["writes"] and row["gold"] == 99
                and row["post"] == [[5, 2708 + i]], "one-unit control")
    return dict(blob=remaining.BLOB, trace_sha256=window["trace_sha256"], level=1, preloaded=2708,
                extra_one_of=list(range(2709, 2719)), trials=10, before=99, after=1248, delta=1149,
                empty_writes=0, single_item_writes=0, single_trials=3)


def _catalogue():
    cat, npc, q = frozen_catalogue(), read(NPC), _report("18")
    bindings(cat, npc)
    scripts = {r["path"]: r["original_sha256"] for r in cat["source_scripts"]}
    owners = defaultdict(set)
    # Include every exact CREATE association, even when a fixed position
    # cannot be established or a script has multiple owners.
    for row in npc["create_rows"]:
        if row[11] == "changeevent":
            (path, resolution, sha), = row[15]
            require(resolution == "EXACT_SAME_NPC_SUBTREE_PATH" and sha == scripts[path], "exchange identity")
            owners[path].add(row[5])
    blocks = cat["source_event_blocks"]
    require(len(blocks) == 1349 and len(owners) == 295 and owners.keys() == scripts.keys()
            and all(b["source_file_sha"] == scripts[b["script_path"]] for b in blocks)
            and sum("GetStone" in b["source_operations"] for b in blocks) == 99, "exchange extent")
    require(q["existing_source_index"]["git_blob"] == CATALOGUE_BLOB
            and q["original_numerical_events"]["GetStone_literal_value"] == 1149
            and all(s["original_sha256"] == scripts[s["path"]] for s in q["original_script_rows"]),
            "Q18 source identity")
    loc, = [s for s in q["active_changeevent_npc_rows"] if s["script"] == remaining.SINK]
    require([loc["floor"], *loc["xy"]] == [300, 407, 298], "credit source point")
    return owners, blocks


def _scan(floors, owners, blocks):
    scoped = [b for b in blocks if owners[b["script_path"]] & floors]
    credits = [b for b in scoped if "GetStone" in b["source_operations"]]
    require(len(credits) == 1, "unreviewed credit sections")
    credit = credits[0]
    require((credit["script_path"], credit["script_block_ordinal"]) == (remaining.SINK, 0)
            and credit["item_numeric_refs"] == dict(GetStone=[1149], DelItem=[2708], predicate_ITEM=sorted(VESSELS)),
            "credit operands")
    producers, related = [], []
    for b in blocks:
        refs = b["item_numeric_refs"]
        grants = set(refs.get("GetItem", [])) | set(refs.get("GetRandItem", []))
        if not VESSELS.intersection(grants):
            continue
        path, ordinal = b["script_path"], b["script_block_ordinal"]
        # References do not resolve operand polarity or actual debit behavior.
        require(VESSELS.intersection(refs["predicate_ITEM"]) and VESSELS.intersection(refs.get("DelItem", []))
                and not VESSELS.intersection(refs.get("GetRandItem", [])), "new vessel source")
        if owners[path] & floors:
            related.append(b["source_section_decoded_cp950_normalized_UTF8_sha256"])
        if 2708 in grants:
            producers.append(dict(path=path, ordinal=ordinal, floors=sorted(owners[path]), in_scope=bool(owners[path] & floors),
                                  predicate_refs=refs["predicate_ITEM"], debit_refs=refs["DelItem"],
                                  section_sha256=b["source_section_decoded_cp950_normalized_UTF8_sha256"]))
    require(len(producers) == 6 and not any(set(b["has_noninteger_operation_arguments"]) &
            {"GetItem", "GetRandItem", "GetStone"} for b in scoped), "unreviewed numeric sources")
    counts = dict(floors=len(floors), scripts=len({b["script_path"] for b in scoped}), sections=len(scoped),
                  getstone=len(credits), producers_2708=sum(p["in_scope"] for p in producers),
                  vessel_grant_sections=len(related))
    return counts, sorted(producers, key=lambda r: (r["path"], r["ordinal"])), credit, digest(sorted(related))


@cache
def _shared():
    return _inputs(), _positive_control(), _catalogue()


def income_report(floors):
    require(type(floors) in (set, frozenset) and len(floors) in FLOOR_PINS and all(type(i) is int for i in floors)
            and digest(sorted(floors)) == FLOOR_PINS[len(floors)], "unknown income floor set")
    inputs, controls, (owners, blocks) = _shared()
    counts, producers, source, related = _scan(floors, owners, blocks)
    summary = dict(counts, fixture_gold=inputs["fixture_gold"], fee=inputs["fee"], shortfall=inputs["shortfall"])
    report = dict(schema="stoneage.quest.request-income.r1", floors_sha256=FLOOR_PINS[len(floors)],
                  summary=summary, inputs=inputs, catalogue_blob=CATALOGUE_BLOB, quest18_blob=REPORTS["18"],
                  producers_2708=producers, vessel_sections_sha256=related,
                  credit=dict(path=remaining.SINK, ordinal=0, point=[300, 407, 298], control=controls,
                              section_sha256=source["source_section_decoded_cp950_normalized_UTF8_sha256"]),
                  limits=dict(level31_credit_verified=False, acquisition_2708_verified=False,
                              fixture_gold_earned=False, fee_bypass_verified=False, all_services_covered=False,
                              item_polarity_inferred=False, actual_travel=False, production_write=False))
    return json.loads(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    details = parser.parse_args().details
    reports = {str(n): income_report(floors) for n, floors in floor_sets().items()}
    print(json.dumps(reports if details else {k: r["summary"] for k, r in reports.items()}, sort_keys=True))
