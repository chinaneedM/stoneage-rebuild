"""Compare returned REQUEST -1 states with independent CONDITIONS inputs.

Index denotes the standard first window in CONDITIONS.observations. A match
compares five recorded actor fields at two positions. It establishes neither
a continuous visit nor a reply to the independent window.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_competing_groups as competing
from tools import stoneage_quest_request_condition_inversions as controls
from tools import stoneage_quest_request_unnumbered_issues as issues
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


ADDRESS = ("source", "blob", "position", "trace")
OWNER = ("script", "ordinal", "group")
WINDOW = ("selected", "header", "stop", "early_change", "status")


def _equal(a, b, keys):
    return all(_same(a[k], b[k]) for k in keys)


def _bind(row, standard):
    opening = row["opening"]
    selected = [m for m in standard["matches"] if m["selected"]]
    require(_equal(row, standard, (*OWNER,"before","header"))
            and _equal(opening, standard, (*ADDRESS,"selected","before","header"))
            and _same(standard["selected"], [row["ordinal"],row["group"]])
            and _same(standard["inverted"], 0) and standard["status"] == "REQUEST"
            and len(selected) == 1 and _equal(selected[0],row,("section","ordinal","group","number"))
            and _same(row["number"], -1), "different standard REQUEST opening")
    # Reconstruct slots using only the receipt. In particular an unissued
    # declaration does not supply a missing item to a comparison.
    slots = dict(row["before"][0])
    for slot, item in row["removed"]:
        require(_same(slots.pop(slot,None),item), "different removed item")
    for slot, item in row["added"]:
        require(slot not in slots and _same([item],row["declared_issue"]), "different inserted item")
        slots[slot] = item
    require(_same(row["post"], [[list(pair) for pair in sorted(slots.items())],*row["before"][1:]])
            and _same(row["requested"], [item for _,item in row["added"]])
            and _same(row["inserted"], [slot for slot,_ in row["added"]]), "different returned slots")


def _variant(row, standard, scan, control):
    require(_equal(control, scan, (*ADDRESS,*OWNER,*WINDOW,"index","inverted","before","field30","field30_read"))
            and _equal(control, row, (*OWNER,"section","number"))
            and _equal(control["reference"], standard, (*ADDRESS,"index","before","header","field30"))
            and _same(scan["index"], standard["index"] + control["inverted"])
            and _same(scan["field30"], 0) and scan["field30_read"] is False, "different inversion or source")
    if control["changed_field"] != "slots":
        return None
    _, op, item, _, _ = control["term"]
    require(_same(control["term"], ["ITEM",op,item,None,None]) and op in ("=", "!=") and type(item) is int
            and _same(scan["before"][1:],row["before"][1:]), "invalid item contrast")
    matches = _same(row["post"],scan["before"])
    if op == "!=" and _same([item],row["declared_issue"]):
        relation = "issue_exclusion"
        require(scan["status"] == "MESSAGE" and matches == bool(row["added"])
                and _same(scan["before"][0], [*row["before"][0],[5+len(row["before"][0]),item]]),
                "declaration substituted for returned inventory")
    elif op == "=" and item in row["declared_debit"]:
        relation = "debit_requirement"
    else:
        relation = "other_item"
    early = scan["early_change"]
    if early is not None:
        if matches:
            require(_same(early, [[["remove"]],row["inserted"],[],[],row["before"]])
                    and _same(row["added"], [[5,item]]), "different early slot removal")
        else:
            require(relation == "debit_requirement" and len(scan["before"][1]) == 1
                    and _same(row["removed"], [[5,item]])
                    and _same(early, [[["take",scan["before"][1][0]]],[],[],[],scan["before"]]),
                    "unexpected early change")
    return dict(**{k:control[k] for k in (*ADDRESS,*WINDOW,"index","term","inverted","before","target")},
                relation=relation, matches_post=matches)


def _join(receipts, scans, inversions):
    require(len(scans) == 296 and all(_same(r["index"],i) and _same(r["position"],["observations",i])
                                      for i,r in enumerate(scans)), "changed CONDITIONS positions")
    variants = defaultdict(list)
    for control in inversions:
        if control["number"] == -1:
            variants[control["reference"]["index"]].append(control)
    entries = []
    for row in receipts:
        index = row["opening"]["position"][1]
        require(type(index) is int and index in variants, "missing or repeated standard input")
        standard = scans[index]
        _bind(row,standard)
        cases = variants.pop(index)
        require(_same([r["inverted"] for r in cases],list(range(1,len(cases)+1))), "unordered inversions")
        items = []
        for r in cases:
            test = _variant(row,standard,scans[r["index"]],r)
            if test:
                items.append(test)
        targets = [r for r in items if r["relation"] == "issue_exclusion"]
        require(len(targets) <= 1, "ambiguous exclusion")
        # Exclude a receipt's own opening, including the nine unchanged
        # returns. Keep cross-script coincidences as separate controls.
        same, other = [], []
        for scan in scans:
            if scan["index"] == index or not _same(row["post"],scan["before"]):
                continue
            require(scan["field30_read"] is False and _same(scan["field30"],0), "additional actor input")
            (same if scan["script"] == row["script"] else other).append(scan["index"])
        require(same == [r["index"] for r in targets if r["matches_post"]],
                "unreviewed same-script input")
        entries.append(dict(row, index=index, inversion_indices=[r["index"] for r in cases],
                            recheck=targets[0] if targets else None,
                            other_item_controls=[r for r in items if r["relation"] != "issue_exclusion"],
                            same_script_matches=same, other_script_matches=other))
    require(not variants and len(entries) == 30 and sum(len(r["inversion_indices"]) for r in entries) == 64,
            "missing anonymous group or inversion")
    return entries


def _summary(rows):
    checks = [r["recheck"] for r in rows if r["recheck"]]
    items = checks + [c for r in rows for c in r["other_item_controls"]]
    return dict(groups=len(rows), sections=len({r["key"] for r in rows}), compared_inputs=296,
                inversions=sum(len(r["inversion_indices"]) for r in rows), item_controls=len(items),
                relations=dict(Counter(c["relation"] for c in items)),
                same_script=sum(len(r["same_script_matches"]) for r in rows),
                different_slots=sum(not c["matches_post"] for c in checks),
                other_script=sum(len(r["other_script_matches"]) for r in rows),
                other_script_after_issue=sum(len(r["other_script_matches"]) for r in rows if r["added"]),
                early_changes=sorted(c["index"] for c in items if c["early_change"] is not None))


@cache
def _public():
    source, scan, comparisons = issues.report(), competing.report(), controls.report()
    require(digest([source["entries"],source["joint"]]) == source["sha256"]
            and digest(scan["entries"]) == scan["sha256"]
            and digest([comparisons[k] for k in ("entries","equal_inputs","joint_indices")]) == comparisons["sha256"]
            and scan["sources"]["inversions"] == comparisons["sha256"], "different parent ledger")
    entries = _join(source["entries"],scan["entries"],comparisons["entries"])
    return serialize(dict(schema="stoneage.quest.request-unnumbered-rechecks.r1", entries=entries,
                          summary=_summary(entries), sha256=digest(entries),
                          sources=dict(issues=source["sha256"],conditions=scan["sources"]["conditions"],
                                       competing=scan["sha256"], inversions=comparisons["sha256"]),
                          limits=dict(continuous_visit=False, new_replies=False, natural_inventory=False,
                                      player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    matches = [r for r in doc["entries"] if _same(r["index"],index)]
    require(len(matches) == 1, "expected a standard REQUEST -1 CONDITIONS index")
    return matches[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k:data[k] for k in ("summary","sha256")}))
