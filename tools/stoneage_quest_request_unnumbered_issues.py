"""Connect independent REQUEST -1 opening trials to archived item receipts.

The first-window comparison uses the exact script, ordinal, group and actor.
Joint-condition openings have their own addresses and no attached reply.
Only the physical slot observations support an insertion or removal.
"""
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_section_owners as owners
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

anon = conditions.anon
PAGES = {
    (4, 1): [[12, 234], [1, 231]],
    (32, 4, 1): [[32, 234], [12, 234], [1, 231]],
    (32, 4, 32, 1): [[32, 234], [12, 234], [32, 238], [1, 238]],
}


def _sections(index, first, places):
    refs = {anon._key(r): r for r in index["requests"] if r["event_number"] == -1}
    linked = {(r["script"], r["ordinal"]): r for r in places["entries"]
              if r["role"] == "REQUEST" and r["number"] == -1}
    blocks = {tuple(r["key"]): r for r in places["owners"]}
    result = {}
    for s in first["sections"]:
        key = s["key"]
        require(key in refs and key not in result, "unknown or repeated anonymous receipt")
        ref = refs[key]
        p, i = ref["path"], ref["ordinal"]
        site = blocks.get(tuple(s["owner"]))
        source = linked.get((p, i))
        require(type(i) is int and _same(i, s["ordinal"]) and ref["type"] == "REQUEST"
                and ref["closed"] is True and source and site and source["closed"] is True
                and _same(source["owners"], [s["owner"]]) and site["script"] == p
                and s["block"] == site["block"] and s["section"] == ref["section_sha256"] == source["section"],
                "different REQUEST or CREATE owner")
        require(_same(s["issued"], ref["item_refs"].get("GetItem", [])) and len(s["issued"]) == 1
                and _same(s["debit"], ref["item_refs"].get("DelItem", [])) and not ref["end_flags"],
                "different source item declarations or flags")
        result[key] = dict(key=key, number=-1, script=p, ordinal=i, section=s["section"],
                           owner=s["owner"], create_block=s["block"],
                           declared_issue=s["issued"], declared_debit=s["debit"])
    require(len(result) == len(linked) == len(refs) == 23 and result.keys() == first["observations"].keys(),
            "changed anonymous section scope")
    return result


def _openings(sections, cases, scans):
    """Keep the absolute CONDITIONS index, including preceding, unrelated trials."""
    result = {}
    for pos, ((key, group, inverted, state, bits), raw) in enumerate(zip(cases, scans, strict=True)):
        if key not in sections or inverted:
            continue
        require(type(group) is int and group in (0, 1, 2) and (key, group) not in result
                and _same(bits, 0), "duplicate or foreign opening input")
        selected, stop, header, read, early = raw
        require(_same(selected, [sections[key]["ordinal"], group or 1]) and stop == "return"
                and read is False and early is None
                and (_same(header, [0, 12, 234]) or _same(header, [0, 32, 234])), "wrong opening or early change")
        result[key, group] = dict(key=key, source=conditions.NAME, blob=conditions.BLOB,
                                  position=["observations", pos], trace=digest(raw),
                                  selected=selected, header=header, before=anon._post(state))
    return result


def _effect(section, before, raw, phase):
    """Account for reused physical slots and declared items still present after return."""
    require(raw["stop"] == "return" and "post" in raw and _same(raw["post"][1:], before[1:])
            and -1 not in before[1] + before[2], "unreturned or changed actor")
    requested, inserted = raw["requested"], raw["inserted"]
    require(type(requested) is type(inserted) is type(raw["cleared"]) is list, "invalid slot arrays")
    bag = dict(before[0])
    require(_same(before[0], [list(p) for p in sorted(bag.items())])
            and all(type(s) is type(v) is int and 5 <= s <= 19 and v > 0 for s, v in bag.items()),
            "invalid starting slots")
    declared = [[s, v] for s, v in before[0] if v in section["declared_debit"]]
    require(_same(sorted(v for _, v in declared), sorted(section["declared_debit"])),
            "missing declared debit input")
    removed, added = [], []
    for slot in raw["cleared"]:
        require(type(slot) is int and slot in bag, "wrong removal slot")
        removed.append([slot, bag.pop(slot)])
    require(not removed or _same(removed, declared), "unrelated or partial debit")
    retained = [] if removed else declared
    require((not requested or _same(requested, section["declared_issue"]))
            and len(requested) == len(inserted), "wrong requested item or insertion count")
    for slot, item in zip(inserted, requested, strict=True):
        require(type(slot) is int and slot == next((s for s in range(5, 20) if s not in bag), None),
                "unexpected insertion slot")
        added.append([slot, item])
        bag[slot] = item
    require(_same(raw["post"][0], [list(p) for p in sorted(bag.items())]), "unexplained post inventory")
    # The numeric take call and the flags in the returned actor are distinct evidence.
    calls = [["remove"] for _ in removed] + ([["create"], ["insert"], ["take", -1]] if added else [])
    require(_same(raw["changes"], [[phase, calls]] if calls else []), "different action phase or calls")
    return dict(added=added, removed=removed, retained=retained, take_phase=phase if added else None,
                status="issued" if added else "no_issue",
                debit="cleared" if removed else "retained" if retained else "none")


def _receipt(section, group, opening, before, first, second):
    key = section["key"]
    if group == 1:
        source, field, doc = anon, "observations", first
    else:
        source, field, doc = conditions, "second_unnumbered", second
    require(type(group) is int and group in (1, 2) and key in doc[field] and opening["key"] == key
            and _same(opening["before"], before)
            and _same(opening["selected"], [section["ordinal"], group]), "different source input")
    raw = doc[field][key]
    replies = raw["replies"]
    require(all(type(n) is int for n in replies) and tuple(replies) in PAGES
            and _same(PAGES[tuple(replies)], raw["headers"])
            and _same(opening["header"], [0, *raw["headers"][0]]) and raw["decline"] is False,
            "wrong confirmation headers")
    phase = replies.index(4)+1
    selected = [opening["selected"], *[opening["selected"] if r == 4 else None for r in replies]]
    require(_same(raw["selected"], selected), "different selection at issue")
    detail = _effect(section, before, raw, phase)
    status = "no_issue" if key in first["no_grant"] else "issued"
    debit = "cleared" if key in first["cleared_debit"] else "retained" if key in first["held_debit"] else "none"
    require((detail["status"], detail["debit"]) == (status, debit), "different archived issue or debit")
    fields = ("replies", "requested", "cleared", "inserted", "changes", "post")
    return dict(**section, group=group, opening=opening, before=before, header=opening["header"],
                source=source.NAME, blob=source.BLOB, position=[field, key], trace=digest(raw),
                **{k: raw[k] for k in fields}, **detail)


def _join(sections, groups, scans, first, second):
    rows, joint = [], []
    for key, section in sections.items():
        terms = groups[key]
        require(len(terms) in (1, 2), "unexpected anonymous group count")
        for group, terms_here in enumerate(terms, 1):
            require((key, group) in scans, "missing individual opening")
            opening = scans.pop((key, group))
            state = anon._inputs(terms) if group == 1 else conditions._input(terms_here)[0]
            rows.append(_receipt(section, group, opening, anon._post(state), first, second))
        if len(terms) == 2:
            require((key, 0) in scans, "missing joint opening")
            opening = scans.pop((key, 0))
            both = anon._post(conditions._input(terms[0]+terms[1])[0])
            require(opening["key"] == key and _same(opening["before"], both)
                    and _same(opening["selected"], [section["ordinal"], 1])
                    and _same(opening["header"], rows[-2]["header"]), "different joint opening")
            joint.append(dict(key=key, script=section["script"], ordinal=section["ordinal"],
                              section=section["section"], groups=[1, 2], opening=opening))
    require(not scans and {r["key"] for r in joint} == set(second["second_unnumbered"])
            and len({(r["source"], tuple(r["position"])) for r in rows}) == len(rows) == 30
            and len({r["opening"]["position"][1] for r in rows+joint}) == 37, "changed receipt positions")
    return rows, joint


def _summary(rows, joint):
    first = [r for r in rows if r["group"] == 1]
    return dict(sections=len(first), scripts=len({r["script"] for r in first}),
                owners=len({tuple(r["owner"]) for r in first}), groups=len(rows), joint_openings=len(joint),
                section_results=dict(Counter(r["status"] for r in first)),
                group_results=dict(Counter(r["status"] for r in rows)),
                group_debits=dict(Counter(r["debit"] for r in rows)),
                issued_phases=dict(Counter(str(r["take_phase"]) for r in rows if r["added"])),
                retained_slots=sum(len(r["retained"]) for r in rows),
                reused_slots=sum(len(set(r["cleared"]) & set(r["inserted"])) for r in rows),
                first_traces=len({r["opening"]["trace"] for r in rows}),
                receipt_traces=len({r["trace"] for r in rows}), distinct_posts=len({digest(r["post"]) for r in rows}))


@cache
def _public():
    index = conditions.request_index()
    first, second, places = anon.load_report(), conditions.load_report(), owners.report()
    require(second["unnumbered_blob"] == anon.BLOB and second["catalogue_blob"] == index["catalogue_blob"],
            "changed input anchors")
    sections = _sections(index, first, places)
    groups = conditions._resolve(index["requests"], second["supplements"])
    scans = _openings(sections, conditions._cases(groups), second["observations"])
    rows, joint = _join(sections, groups, scans, first, second)
    return serialize(dict(schema="stoneage.quest.request-unnumbered-issues.r1",
                          sources=dict(conditions=conditions.BLOB, unnumbered=anon.BLOB,
                                       catalogue=index["catalogue_blob"], owners=places["sha256"]),
                          summary=_summary(rows, joint), entries=rows, joint=joint, sha256=digest([rows, joint]),
                          limits=dict(joint_replies=False, negative_flag_persisted=False, service_return=False,
                                      linked_delivery=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
