"""Compare independent reply evidence for each parsed PC ACCEPT group.

Use the existing section ledger as the denominator. Never move a result
between input variants, count a shadowed group as selected or add a group
for an unparsed section. A return alone makes no claim about item effects.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_accept_coverage as coverage
from tools import stoneage_quest_request_minus_evidence as minus
from tools import stoneage_quest_request_minus_exception_links as exceptions
from tools import stoneage_quest_request_minus_exchange_groups as legacy
from tools import stoneage_quest_request_minus_other_evidence as others
from tools import stoneage_quest_request_minus_roster_comparisons as rosters
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_request_other_cancellations as nonpairs
from tools import stoneage_quest_request_paired_supplements as supplements
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

LABELS = dict(paired="正编号有接取段", other_number="正编号无同号接取段",
              ordinary="无编号普通条件", roster="无编号队伍条件")
SELECTED = ("returned", "service_stop", "declined", "comparison_only", "opening_only")
UNSELECTED = ("masked", "redirected", "before_open")


def _key(r):
    require(type(r["ordinal"]) is int and type(r["group"]) is int and r["group"] > 0, "group key")
    return r["script"], r["ordinal"], r["group"]


def _ref(source, i, row, result):
    # Index in the derived, digest-bound entries array. Preserve any
    # differing physical address in the source, e.g. cancellation index 51.
    return dict(source=source, offset=i, index=row.get("index"), trace=digest(row), result=result)


def _paired(records, additional):
    groups = defaultdict(list)
    for i, r in enumerate(records):
        require(_same(r["index"], i), "opening order")
        result = "returned" if r["status"] in outcomes.RETURNS else r["status"]
        require(result in ("returned", "service_stop", "declined", "opening_only"), "unclassified opening")
        groups[_key(r)].append((r, _ref("outcomes", i, r, result)))
    require(len(groups) == 132 and len(records) == 178, "paired input population")
    for group in groups.values():
        op = group[0][0]
        require(all(r["section"] == op["section"] and _same(r["number"], op["number"]) for r,_ in group)
                and len({digest([r["before"],r["field30"]]) for r,_ in group}) == len(group)
                and (len(group) == 1 or (len(group) == 3 and op["number"] == 28)), "mixed input group")
        states = {ref["result"] for _,ref in group}
        require(len(states) == 1 or states == {"returned", "opening_only"}, "ambiguous input group")
        yield op, "paired", "returned" if "returned" in states else next(iter(states)), [ref for _,ref in group]
    for i, r in enumerate(additional):
        yield r, "paired", r["result"], [_ref("supplements", i, r, r["result"])]


def _ordinary(docs):
    extras = {}
    for name, category in (("legacy", "prior_exchange"), ("others", "other")):
        require(docs[name]["sources"]["positions"] == docs["minus"]["sources"]["positions"], "MINUS scope")
        for i, r in enumerate(docs[name]["entries"]):
            key = _key(r)
            require(key not in extras and r["category"] == category, "repeated MINUS target")
            extras[key] = name, i, r
    for i, r in enumerate(docs["minus"]["entries"]):
        if r["case"] != "standard":
            continue
        require(_same(r["index"], i), "wrong scan")
        extra = extras.pop(_key(r), None)
        category = r["category"]
        refs = [_ref("minus", i, r, r["evidence_status"])]
        if extra:
            name, j, sample = extra
            fields = ("section", "category", "index", "input_index", "input_trace", "trace", "before", "header")
            require(all(_same(r[k], sample[k]) for k in fields) and r["evidence_status"] == "opening_only",
                    "different standard input")
            if name == "legacy":
                require(sample["comparison"]["unknown"], "unexpected complete historical input")
                result = "comparison_only"
            else:
                result = {"stopped":"service_stop"}.get(sample["result"], sample["result"])
            refs.append(_ref(name, j, sample, result))
        elif category == "redirected":
            require(r["status"] == "redirected", "promotion of redirect")
            result = "redirected"
        else:
            require(category in ("service_decisions", "keyword_competing")
                    and r["evidence_status"] in ("returned_debit", "service_stop"), "missing confirmation")
            result = "service_stop" if r["evidence_status"] == "service_stop" else "returned"
        yield r, "ordinary", result, refs
    require(not extras, "unattached comparison")


def _groups(docs):
    yield from _paired(docs["outcomes"]["entries"], docs["supplements"]["entries"])
    yield from _ordinary(docs)
    for i, r in enumerate(docs["rosters"]["entries"]):
        reply = r["reply_reference"]
        if r["status"] == "service_stop":
            require(reply is None, "reply before opening")
            result = "before_open"
        elif reply is None:
            result = "opening_only"
        else:
            result = {"decline_only":"declined", "confirmation_stop":"service_stop"}[reply["scope"]]
        yield r, "roster", result, [_ref("rosters", i, r, result)]
    for i, r in enumerate(docs["nonpairs"]["entries"]):
        if r["case"] == "full":
            result = {"decline_only":"declined", "returned":"returned", "stopped":"service_stop"}[r["status"]]
            yield r, "other_number", result, [_ref("nonpairs", i, r, result)]


def _join(base, records, exceptions):
    require(digest(base["entries"]) == base["sections_sha256"] == coverage.SECTIONS_SHA256,
            "changed ACCEPT coverage")
    pending, holds = {}, {}
    for i, r in enumerate(base["entries"]):
        key = r["script"], r["ordinal"]
        for j, status in enumerate(r["groups"], 1):
            pending[(*key, j)] = i, r, status
        if r["hold"]:
            holds[key] = i, r
    output, excluded = [], []
    for op, source, result, refs in records:
        key = _key(op)
        require(key in pending, "missing, duplicate or unparsed group")
        i, r, status = pending.pop(key)
        require(source == r["source"] and op["section"] == r["section"]
                and _same(op.get("number", -1), r["number"]), "foreign group")
        allowed = dict(selected=SELECTED, redirected=("redirected",), masked=("masked",),
                       service_stop=("before_open",))
        require(refs and result in allowed[status], "incompatible opening and reply")
        output.append(dict(section_index=i, script=key[0], ordinal=key[1], group=key[2], number=r["number"],
                           section=r["section"], source=source, opening=status, result=result, references=refs))
    for j, op in enumerate(exceptions):
        key = op["script"], op["ordinal"]
        require(type(key[1]) is int and key in holds, "duplicate or foreign exception")
        i, r = holds.pop(key)
        require(r["section"] == op["section"] and op["status"] == r["hold"], "changed exception")
        excluded.append(dict(**r, section_index=i, reference=_ref("exceptions",j,op,r["hold"])))
    require(not pending and not holds and len(output) == 654 and len(excluded) == 15, "incomplete coverage")
    return sorted(output, key=lambda r:(r["section_index"], r["group"])), excluded


def _summary(rows):
    variants = [r for r in rows if len(r["references"]) > 1 and r["source"] == "paired"]
    paired_refs = [w for r in variants for w in r["references"]]
    counts = Counter(r["result"] for r in rows)
    return dict(groups=len(rows), parsed_sections=len({r["section_index"] for r in rows}),
                selected=counts.total()-sum(counts[k] for k in UNSELECTED),
                results=dict(counts), variant_groups=len(variants), variant_inputs=len(paired_refs),
                variant_pending=sorted(w["index"] for w in paired_refs if w["result"] == "opening_only"),
                with_return=len({r["section_index"] for r in rows if r["result"] == "returned"}))


def table(rows):
    yield "| 交付条件 | 组数 | 返回 | 确认后中断 | 仅拒绝 | 异输入或缺字段 | 仅首窗 | 遮蔽 | 转选 | 开窗前中断 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for key, name in [*LABELS.items(), (None, "合计")]:
        s = _summary([r for r in rows if key is None or key == r["source"]])
        cells = [name, s["groups"], *(s["results"].get(k,0) for k in (*SELECTED,*UNSELECTED))]
        yield "| " + " | ".join(map(str,cells)) + " |"


def _sources():
    return dict(outcomes=outcomes.report(), supplements=supplements.report(), nonpairs=nonpairs.report(),
                minus=minus.report(), legacy=legacy.report(), others=others.report(), rosters=rosters.report(),
                exceptions=exceptions.report())


@cache
def _public():
    base, docs = coverage.report(), _sources()
    rows, held = _join(base, _groups(docs), docs["exceptions"]["entries"])
    summary = _summary(rows)
    require(summary["selected"] == 613 and summary["parsed_sections"] == 479
            and len(summary["variant_pending"]) == 45, "different opening populations")
    return serialize(dict(schema="stoneage.quest.request-accept-group-outcomes.r1",
                          sources=dict(coverage=base["sections_sha256"], **{k:d["sha256"] for k,d in docs.items()}),
                          entries=rows, exceptions=held, sha256=digest([rows, held]), summary=summary,
                          limits=dict(all_inputs=False, guaranteed_reward=False, inferred_completion=False,
                                      same_run=False, native_services=False, player_write=False, gameplay=False)))


def report(*, section_index=None):
    doc = json.loads(_public())
    if section_index is None:
        return doc
    require(type(section_index) is int and 0 <= section_index < 494, "expected an ACCEPT section index")
    return dict(section_index=section_index, scope_sha256=doc["sha256"], sources=doc["sources"],
                **{k:[r for r in doc[k] if r["section_index"] == section_index] for k in ("entries","exceptions")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--section-index", type=int)
    mode.add_argument("--table", action="store_true")
    mode.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        data = report(section_index=args.section_index)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(data["entries"]), sep="\n")
    else:
        print(serialize(data if args.details or args.section_index is not None else
                        {k:data[k] for k in ("summary","sha256")}))
