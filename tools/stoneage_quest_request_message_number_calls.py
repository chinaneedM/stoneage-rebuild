"""Derive positive MESSAGE writes from the actual selected section.

A recorded take is not necessarily a new active flag. Retain all target
comparisons, including stops, with no inferred writes from the event number,
the visible window, or a declaration on another section of the same number.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_message_credit_effects as credits
from tools import stoneage_quest_request_message_credit_neighbors as neighbors
from tools import stoneage_quest_request_message_flag_effects as flags
from tools import stoneage_quest_request_message_station_debits as station
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
LABELS = dict(flags="无物品操作", credits="发物", station="扣物条件")


def _targets(blocks):
    targets, linked = {}, defaultdict(list)
    for i, b in enumerate(blocks):
        n, role = b["event_number"], b["raw_type"]
        if type(n) is not int or n < 1:
            continue
        p, ordinal = b["script_path"], b["script_block_ordinal"]
        ref = dict(script=p, ordinal=ordinal, number=n, section=b[SECTION], catalogue_index=i)
        if role in ("REQUEST", "ACCEPT"):
            linked[n].append(dict(**ref, role=role))
        if role != "MESSAGE":
            continue
        ops = b["source_operations"]
        family = "station" if "DelItem" in ops else "credits" if "GetItem" in ops else "flags"
        require((p,ordinal) not in targets, "duplicate MESSAGE")
        targets[p,ordinal] = dict(**ref, family=family, trials=[])
    require(Counter(r["family"] for r in targets.values()) == dict(flags=34, credits=8, station=1),
            "changed positive MESSAGE partition")
    for r in targets.values():
        r["same_number"] = linked[r["number"]]
    return targets


def _trial(row, owner):
    selected = _same(row["selected"], [row["ordinal"], row["group"]])
    calls = [op for op in row["ops"] if op[0] == "take"]
    n = owner["number"]
    result = "redirected" if row["stop"] == "return" else "stopped"
    if selected:
        require(row["stop"] == "return" and row["selected_section"] == owner["section"]
                and _same(row["selected_number"], n), "wrong actual owner")
        before, after = row["before"], row["post"]
        expected = [] if owner["family"] == "credits" and not row["added"] else [["take",n]]
        require(_same(calls, expected) and _same(before[2:],after[2:])
                and _same(after[1], sorted(set(before[1]) | ({n} if calls else set()))),
                "unexplained flag state or missing write")
        result = ("no_call" if not calls else "reasserted" if n in before[1] else "activated")
    else:
        require(not calls, "write attributed to unselected target")
    return dict(**{k:row[k] for k in ("index","source","blob","position","trace","group","selected",
                                     "header","stop")}, selected_target=selected, result=result,
                input_trace=digest([row["script"], row["before"], row["roster"]]),
                before_active=row["before"][1], calls=calls,
                after_active=row["post"][1] if row["stop"] == "return" else None)


def _credit_links(control, near):
    # A redirect may be cited from several credit targets with the same
    # input. Bind it to the direct target once and keep other pointers out.
    refs = {(r["blob"], serialize(r["position"])):r for r in control}
    fields = ("script","source","position","trace","before","roster","target","target_section",
              "selected","selected_section","selected_type","stop","header","early_change","roster_reads")
    links = []
    for r in near:
        if r["status"] != "selected":
            continue
        for w in r["flags"]:
            key = w["blob"], serialize(w["position"])
            require(key in refs, "missing or reused redirect")
            t = refs.pop(key)
            require(all(_same(w[k],t[k]) for k in fields)
                    and r["section"] == t["selected_section"] and _same(r["selected"],t["selected"])
                    and t["effect"] == "redirect_credit", "different redirected grant")
            links.append(dict(flag_index=t["index"], credit_index=r["index"],
                              same_input=w["same_input"], differences=w["differences"]))
    require(not refs and len(links) == 6, "missing redirected grant")
    return links


def _join(blocks, sources):
    owners = _targets(blocks)
    seen = set()
    for label, observations in sources.items():
        for row in observations:
            key = row["script"], row["ordinal"]
            if key not in owners:
                continue
            owner = owners[key]
            address = row["blob"], serialize(row["position"])
            require(type(key[1]) is int and type(row["group"]) is int and address not in seen
                    and row["section"] == owner["section"] and label == owner["family"],
                    "foreign target or repeated address")
            seen.add(address)
            owner["trials"].append(_trial(row,owner))
    for r in owners.values():
        calls = [t for t in r["trials"] if t["calls"]]
        require(calls, "missing positive MESSAGE write")
        r["activated"] = any(t["result"] == "activated" for t in calls)
        r["silent"] = any(t["header"] is None for t in calls)
        r["counts"] = dict(Counter(t["result"] for t in r["trials"]))
    return list(owners.values())


def _summary(rows):
    trials = [t for r in rows for t in r["trials"]]
    written = [t for t in trials if t["calls"]]
    return dict(sections=len(rows), numbers=len({r["number"] for r in rows}),
                positions=len(trials), selected=sum(t["selected_target"] for t in trials),
                writes=len(written), silent=sum(t["header"] is None for t in written),
                results=dict(Counter(t["result"] for t in trials)),
                activated=sorted({r["number"] for r in rows if r["activated"]}),
                without_request=sorted({r["number"] for r in rows if not any(
                    k["role"] == "REQUEST" for k in r["same_number"])}),
                without_accept=sorted({r["number"] for r in rows if not any(
                    k["role"] == "ACCEPT" for k in r["same_number"])}))


def table(rows):
    yield "| 正编号消息 | 段数 | 对照位置 | 选择目标 | 写入 | 已有标志重写 | 新增标志 | 无窗口写入 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for family, name in [*LABELS.items(), (None,"合计")]:
        s = _summary([r for r in rows if family is None or r["family"] == family])
        values = [name,s["sections"],s["positions"],s["selected"],s["writes"],
                  s["results"].get("reasserted",0),s["results"].get("activated",0),s["silent"]]
        yield "| " + " | ".join(map(str,values)) + " |"


@cache
def _public():
    control, grant, removal = flags.report(), credits.report(), station.report()
    near = neighbors.report()
    require(near["sources"]["credits"] == grant["sha256"], "foreign credit comparisons")
    links = _credit_links(control["credits"], near["entries"])
    rows = _join(frozen_catalogue()["source_event_blocks"],
                 dict(flags=sorted(control["entries"]+control["credits"], key=lambda r:r["index"]),
                      credits=grant["entries"], station=removal["entries"]))
    return serialize(dict(schema="stoneage.quest.request-message-number-calls.r1", entries=rows,
                          credit_links=links, sources=dict(neighbors=near["sha256"], flags=control["sha256"], credits=grant["sha256"], station=removal["sha256"]),
                          summary=_summary(rows), sha256=digest([rows,links]),
                          limits=dict(replies=False, linked_route=False, completion=False, permanent_write=False,
                                      player_write=False, gameplay=False)))


def report(*, number=None):
    doc = json.loads(_public())
    if number is not None:
        rows = [r for r in doc["entries"] if _same(number,r["number"])]
        require(rows, "expected a positive MESSAGE number")
        take = {t["index"] for r in rows if r["family"] == "flags" for t in r["trials"]}
        links = [w for w in doc["credit_links"] if w["flag_index"] in take]
        doc.update(scope_sha256=doc["sha256"], entries=rows, credit_links=links,
                   sha256=digest([rows,links]), summary=_summary(rows))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--number", type=int)
    mode.add_argument("--table", action="store_true")
    args = parser.parse_args()
    try:
        data = report(number=args.number)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(data["entries"]), sep="\n")
    else:
        print(serialize(data if args.number is not None else {k:data[k] for k in ("summary","sha256")}))
