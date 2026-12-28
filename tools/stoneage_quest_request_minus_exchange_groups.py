"""Resolve one ordinary slot comparison for each of 60 historical groups.

The comparison is intentionally narrower than actor equivalence. A batch
projection, a compact trial and a changed selection have different scopes.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_minus_handoff as handoff
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_remaining as remaining
from tools import stoneage_quest_request_minus_reselections as changed
from tools import stoneage_quest_request_minus_site_checks as sites
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

LABELS = {"site":"早期站点", "remaining":"后续交换", "handoff":"物品交接"}
RESULTS = {"complete":"全数入格", "partial":"部分入格", "no_call":"未调用发放"}


def _selected(row, kind):
    if kind == "site":
        expected = row["baseline"]
        require(set(expected) == {"position","bag_index","effect_index"}, "missing batch offset")
        selected = [v for v in row["witnesses"] if all(_same(v[k], val) for k,val in expected.items())]
    else:
        position = row["slot_match" if kind == "handoff" else "baseline"]
        selected = [v for v in row["witnesses"] if _same(v["position"], position)]
    require(len(selected) == 1, "missing or duplicate ordinary comparison")
    return selected[0]


def _compare(row, kind):
    w = _selected(row, kind)
    pos = {k:w[k] for k in ("source","blob","position","trace")}
    diff = []
    if kind == "site":
        pos.update({k:w[k] for k in ("bag_index","effect_index","projection_trace","original_effects_sha256")})
        require(_same(w["selection"], row["selected"]) and not w["differences"], "different batch group")
        detail = "batch"
    elif kind == "remaining":
        require(w["trial"] == "ordinary" and w["same_selection"] is True
                and _same(w["selection"][:3], [row["selected"]]*3)
                and _same(w["confirmation_slots"], row["before"][0]), "changed confirmation input")
        diff = w["differences"]
        require(diff in ([], ["gold"]) and _same(diff, row["baseline_differences"]), "different known fields")
        detail = "compact"
    else:
        require(kind == "handoff" and w["starts_at_target"] and w["ends_at_target"]
                and not w["modified_break"] and w["change_at"] is w["fault"] is None
                and _same(w["supplied_slots"], w["input_slots"]), "altered handoff")
        detail = "full_baseline" if _same(w["position"], row["baseline"]["compact"]) else "order_variant"
    slots = w["input_slots"] if kind == "handoff" else w["input"]["slots"]
    require(_same(slots, row["before"][0]) and {"field17","now","end"}.issubset(row["unknown"]),
            "wrong slots or overstated input")
    result = w["result"] if kind != "handoff" else "complete"
    require(result in RESULTS and _same(w["inserted"], [slot for slot, item in w["added"]])
            and _same(w["cleared"], [slot for slot, item in w["removed"]])
            and _same(w["requested"][:len(w["added"])], [item for slot, item in w["added"]]),
            "slot projection mismatch")
    if result == "no_call":
        require(w["outer"] is w["grant"] is None and not w["requested"] and not w["added"],
                "grant in no-call row")
    else:
        require(_same(w["outer"], 1) and _same(w["grant"], int(result == "complete"))
                and w["added"] and (len(w["added"]) == len(w["requested"])) == (result == "complete"),
                "inner grant differs from observed inserts")
    return dict(**pos, format=detail, differences=diff, unknown=row["unknown"], result=result,
                kind=w.get("kind"), **{k:w[k] for k in ("removed","requested","added","outer","grant")})


def _join(base, archives, changes):
    refs = {r["index"]:r for r in base if r["category"] == "prior_exchange"}
    require(len(refs) == 60, "wrong historical population")
    records, addresses = {}, set()
    for kind, subset in archives.items():
        for r in subset:
            i = r["index"]
            require(type(i) is int and i in refs and all(_same(r[k],v) for k,v in refs[i].items()),
                    "different original position")
            selected = _compare(r, kind)
            key = selected["source"], serialize(selected["position"]), selected.get("effect_index")
            require(key not in addresses, "reused comparison address")
            addresses.add(key)
            records[i] = dict(**refs.pop(i), archive=kind, comparison=selected, trials=len(r["witnesses"]),
                              reselections=[])
    require(not refs, "missing group")
    used = set()
    for change in changes:
        i, key = change["index"], (change["source"],serialize(change["position"]))
        require(type(i) is int and i in records and key not in used and (*key,None) not in addresses,
                "foreign or repeated reselection")
        r = records[i]
        require(r["script"] == change["script"] and r["section"] == change["first_section"]
                and r["archive"] == change["archive"] and _same(change["initial"], r["selected"]),
                "different initial group")
        used.add(key)
        r["reselections"].append(change)
    return [records[i] for i in sorted(records)]


def _summary(rows):
    comp = [r["comparison"] for r in rows]
    return dict(groups=len(rows), sections=len({r["catalogue_index"] for r in rows}),
                scripts=len({r["script"] for r in rows}), cohorts=dict(Counter(r["archive"] for r in rows)),
                formats=dict(Counter(c["format"] for c in comp)), results=dict(Counter(c["result"] for c in comp)),
                different_balance=[r["index"] for r in rows if r["comparison"]["differences"]],
                partial=[r["index"] for r in rows if r["comparison"]["result"] == "partial"],
                no_call=[r["index"] for r in rows if r["comparison"]["result"] == "no_call"],
                removed=sum(len(c["removed"]) for c in comp), requested=sum(len(c["requested"]) for c in comp),
                added=sum(len(c["added"]) for c in comp), reselections=sum(len(r["reselections"]) for r in rows))


def table(rows):
    yield "| 来源 | 同格位标准组 | 全数入格 | 部分入格 | 未调用发放 | 清格数 | 请求数 | 入格数 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for key, name in [*LABELS.items(), (None,"合计")]:
        s = _summary([r for r in rows if key is None or key == r["archive"]])
        cells = [name, s["groups"], *(s["results"].get(r,0) for r in RESULTS), s["removed"], s["requested"], s["added"]]
        yield "| " + " | ".join(map(str,cells)) + " |"


@cache
def _public():
    source = positions.report()
    archive = dict(site=sites.report(), remaining=remaining.report(), handoff=handoff.report())
    moves = changed.report()
    rows = _join(source["entries"], {k:v["entries"] for k,v in archive.items()}, moves["entries"])
    return serialize(dict(schema="stoneage.quest.request-minus-exchange-groups.r1", summary=_summary(rows),
                          sources=dict(positions=source["sha256"], moves=moves["sha256"],
                                       **{k:v["sha256"] for k,v in archive.items()}),
                          entries=rows, sha256=digest(rows), limits=dict(same_actor=False, player_write=False,
                          full_state=False, gameplay=False)))


def report(*, index=None):
    data = json.loads(_public())
    if index is not None:
        found = [r for r in data["entries"] if _same(index,r["index"])]
        require(len(found) == 1, "expected a historical MINUS scan index")
        return found[0]
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int)
    mode.add_argument("--table", action="store_true")
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(result["entries"]), sep="\n")
    else:
        print(serialize(result if args.index is not None else {k: result[k] for k in ("summary","sha256")}))
