"""Event 40 item references and directed floor bounds, without running a service.

The amounts are positive MONEY literals on unavoidable sets of references.
They do not establish a price, an executable route or a wallet transaction.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_item05_shop_stock as stock
from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_funding as funding
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_jaruga_sources import STOCK

SEEK, HAND, START = ("giiru/event/sink/sink0" + n for n in "127")
ALT = "my/zhuansheng/zhuans2.arg"
LEGS = ((5106, 20309), (20309, 30016))
TESTS = {
    START: (2, "ENDEV=4"), SEEK: (1, "NOWEV=40&ITEM!=2706"),
    HAND: (0, "LV>0&NOWEV=40&ENDEV=4&ITEM=2706"), ALT: (0, "LV>139"),
}
SITES = {START: [5106, 26, 15], SEEK: [20309, 46, 45], HAND: [30016, 26, 30]}
SPECIAL = {
    "genout/wpm_20301_200_39": ([20301, 200, 39], [20301, 200, 41], "LV>0&ENDEV=4&ENDEV=40,LV>0&ENDEV=4&NOWEV=40"),
    "genout/wpm_30502_45_41": ([30502, 45, 41], [30001, 29, 14], "LV>64&ENDEV=4"),
    "genout/wpm_30503_26_5": ([30503, 26, 5], [30015, 70, 95], "LV>64&ENDEV=4"),
}
HIGH = {k for k, (src, dst, _) in SPECIAL.items() if src[0] != dst[0]}


def _special(doc, rows):
    result = []
    for name, (src, dst, condition) in SPECIAL.items():
        segment, = [r for r in doc["source_control_segments"] if r["script_path"] == name]
        row, = [r for r in rows.values() if any(x[0] == name for x in r[15])]
        require(row[5] == src[0] and row[7] == src[1:] * 2 and row[11] == "npcgen_warpman"
                and row[15][0][2] == segment["original_file_sha256"] and segment["original_FREE_line_count"] == 1
                and segment["original_FREE_decoded_cp950_utf8_sha256"] == sha256(condition.encode()).hexdigest()
                and segment["source_misc_numeric_fields"] == {"MONEY": -1}
                and segment["source_warp_coordinate_triples"] == [dst]
                and not segment["source_unparsed_numeric_fields"], "special service identity")
        result.append(dict(source=src, target=dst, money=-1, level_gt=64 if name in HIGH else 0,
                           required_end=[4], required_now_or_end=[] if name in HIGH else [40]))
    return result


def _matrix(base, services, leg):
    start, end = leg
    paid = sorted((e for e in services if (e.condition or 0) > 0), key=lambda e: e.destination)
    require([(e.destination[0], e.condition) for e in paid] ==
            [(110, 1), (31301, 300), (31401, 300), (31501, 300)], "positive service set")
    unpriced = base + [e for e in services if (e.condition or 0) <= 0]
    reach = funding._reachable(unpriced, start)
    require(end not in reach, "path without a positive literal")
    # A subset enables its selected services in addition to all unpriced edges.
    passing = []
    for mask in range(16):
        enabled = [e for i, e in enumerate(paid) if mask & (1 << i)]
        if end in funding._reachable(unpriced + enabled, start):
            passing.append(mask)
    singles = [i for i in range(4) if 1 << i in passing]
    require(passing == [m for m in range(16) if any(m & (1 << i) for i in singles)],
            "additional multi-service alternative")
    return dict(no_positive_floors=len(reach), masks_checked=16, passing_masks=passing,
                single_service_targets=[paid[i].destination[0] for i in singles],
                lower_bound=min((paid[i].condition for i in singles), default=None))


def _bounds(services):
    ordinary, timed = access._classic()
    ordinary += access._extension()
    base = ordinary + timed
    require(len(ordinary) == 2814 and len(timed) == 14 and len(services) == 209, "floor scope")
    # Check only event69 alternatives and the two level gates against
    # supplied flags ENDEV 4 and NOWEV 40. All other tests are relaxed.
    fixed = [e for e in services if e.ref[0] != funding.EVENT
             or funding._accepts(funding.RULES[e.ref[1]-1], {4}, {40})]
    low = [e for e in fixed if e.ref[0] not in HIGH]
    require(len(fixed) == 207 and len(low) == 205, "flag or level filters")
    results = []
    for leg, expected in zip(LEGS, (([110, 31401, 31501], [31401, 31501], [31401, 31501]),
                                    ([31301], [], [31301])), strict=True):
        modes = [_matrix(base, group, leg) for group in (services, low, fixed)]
        require(tuple(v["single_service_targets"] for v in modes) == expected, "fee alternatives")
        results.append(dict(start=leg[0], goal=leg[1], relaxed=modes[0], fixed_64=modes[1], fixed_65=modes[2]))
    # Allow even unrelated flag alternatives and all paid links. Neither
    # high-level service is individually mandatory, but the pair forms a cut.
    other = base + [e for e in services if e.ref[0] not in HIGH]
    alternatives = [e for e in services if e.ref[0] in HIGH]
    require(30016 not in funding._reachable(other, 20309) and
            all(30016 in funding._reachable(other + [e], 20309) for e in alternatives), "service cut")
    return dict(ordinary=len(ordinary), timed=len(timed), services=len(services), omitted_zero_targets=94,
                required_alternative_sources=sorted(e.source[0] for e in alternatives),
                mask_targets=[110, 31301, 31401, 31501], fixed_flags=dict(end=[4], now=[40]), legs=results)


def _references(blocks, q, rows):
    selected = {}
    for name, (i, condition) in TESTS.items():
        b, = [r for r in blocks if r["script_path"] == name and r["script_block_ordinal"] == i]
        owner, = [r for r in rows.values() if any(v[0] == name for v in r[15])]
        require(b["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(condition.encode()).hexdigest()
                and owner[11] == "changeevent" and owner[15][0][2] == b["source_file_sha"], "event condition")
        if name in SITES:
            point, = [r for r in q["active_changeevent_npc_rows"] if r["script"] == name]
            require([point["floor"], *point["xy"]] == [owner[5], *owner[7][:2]] == SITES[name],
                    "event position")
        selected[name] = b
    setters = {(b["script_path"], b["script_block_ordinal"]) for b in blocks if 40 in b["end_set_flags"]}
    prior = _report("22")["prerequisites"]["all_existing_catalog_flag_setter_occurrences"]["40"]
    require(setters == {(HAND, 0), (ALT, 0)} and selected[ALT]["event_number"] == -1
            and selected[HAND]["event_number"] == selected[START]["event_number"] == 40
            and selected[ALT]["item_numeric_refs"] == {"predicate_ITEM": []}
            and {(x["script"], x["ordinal"], x["section_sha256"]) for x in prior} ==
            {(p, i, selected[p]["source_section_decoded_cp950_normalized_UTF8_sha256"]) for p, i in setters},
            "alternate setter")
    grants = [(item, b["script_path"], b["script_block_ordinal"], op) for b in blocks
              for op in ("GetItem", "GetRandItem") for item in b["item_numeric_refs"].get(op, [])
              if item in (2706, 2707)]
    unknown = [[b["script_path"], b["script_block_ordinal"], op] for b in blocks
               for op in b["has_noninteger_operation_arguments"] if op in ("GetItem", "GetRandItem")]
    require(len(blocks) == 1349 and sorted(grants) == [(2706, SEEK, 1, "GetItem"), (2707, HAND, 0, "GetItem")]
            and unknown == [["quiz/equiz_03", 0, "GetRandItem"]]
            and selected[HAND]["item_numeric_refs"]["DelItem"] == [2706], "material references")
    npc, = [r for r in q["repeated_NpcWarp_lists"] if r["script"] == SEEK]
    targets = npc["one_verified_repeated_candidate_list"]
    require(npc["literal_NpcWarp_count"] == selected[SEEK]["source_operations"]["NpcWarp"] == 1
            and targets == [[20309, 18, 13], [20309, 55, 49], [20309, 32, 28], SITES[SEEK]],
            "relocation references")
    return dict(sites=SITES, explicit_grants=[list(g) for g in sorted(grants)], unparsed_grants=unknown,
                flag_40_setters=[list(s) for s in sorted(setters)], alternate_min_level=140,
                npcwarp_targets=targets)


def _inventory(doc):
    args = doc["ordered_argument_tokens"]
    items = [(name, n) for name, row in args.items() for _, n, _ in stock.occurrences(row["tokens"])]
    require(doc["source_archive_sha256"] == CARRIER and len(args) == 224 and len(items) == 2385
            and not any(n in (2706, 2707) for _, n in items), "unexpected material stock")
    return dict(lists=len(args), occurrences=len(items), hits=0)


def source_scope():
    doc = _load(access.WARP, access.WARP_PIN)
    rows = indexed(read(NPC)["create_rows"])
    return dict(schema="stoneage.quest.request-sink-gate.r1", warp_blob=access.WARP_PIN, stock_blob=STOCK,
                quest_blobs=[REPORTS["18"], REPORTS["22"]], special=_special(doc, rows),
                graph=_bounds(funding._services(doc)), inventory=_inventory(_load(stock.REPORT.name, STOCK)),
                references=_references(frozen_catalogue()["source_event_blocks"], _report("18"), rows),
                limits=dict(actual_cost=False, service_used=False, level_reached=False, grant_executed=False,
                            exhaustive_supply=False, npc_moved=False, live_travel=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    report = source_scope()
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    def raw(name):
        return checked(root, "data/npc/" + name, pins[name])
    doc = _load(access.WARP, access.WARP_PIN)
    for name, sha in {(r["script_path"], r["original_file_sha256"]) for r in doc["source_control_segments"]}:
        require(sha256(raw(name)).hexdigest() == sha, "service source")
    for name, (ordinal, condition) in TESTS.items():
        lines = raw(name).splitlines()
        tests = [v[6:] for v in lines if v.startswith(b"EVENT:")]
        require(tests[ordinal] == condition.encode(), "event condition source")
        if name in (HAND, ALT):
            require(lines.count(b"EndSetFlg:40") == 1, "setter field")
    targets = report["references"]["npcwarp_targets"]
    expected = ",".join(".".join(map(str, t)) for t in targets)
    require([v for v in raw(SEEK).splitlines() if v.startswith(b"NpcWarp:")] ==
            [b"NpcWarp:" + expected.encode()], "numeric relocation source")
    for name, record in _load(stock.REPORT.name, STOCK)["ordered_argument_tokens"].items():
        require(stock.parse_argument(raw(name)) == record, "item list source")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
