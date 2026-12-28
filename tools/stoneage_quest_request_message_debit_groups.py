"""Partition the 95 debit openings and bind the repeated blank controls.

The original selection remains visible. Use the addressed keyword primary
separately for its own outcome. Count slots only when callbacks are known.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_message_debits as archive
from tools import stoneage_quest_request_message_debit_details as details
from tools import stoneage_quest_request_message_keyword_inventory as inventory
from tools import stoneage_quest_request_message_keyword_links as links
from tools import stoneage_quest_request_message_station_debits as station
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

LABELS = dict(station="编号 28", ordinary="其他无编号", keyword="关键词")
KEYS = ("script","ordinal","group","section")
ADDRESS = ("source","blob","position","trace")


def _keyword_pairs(items, neighbors):
    for a,b in zip(items,neighbors,strict=True):
        require(all(_same(a[k],b[k]) for k in (*KEYS,"index","credit_id","debit_id"))
                and a["effects"].keys() == b["trials"].keys(), "different keyword group")
        for tag,w in a["effects"].items():
            require(all(_same(w[k],b["trials"][tag][k]) for k in (*ADDRESS,"selected")),
                    "different keyword trial or selection")
        for tag, refs in (("empty",b["empty_links"]), ("with17_empty",b["with17_links"])):
            if not refs:
                require(tag not in a["effects"], "missing blank comparison")
                continue
            w, = [v for v in refs if v["kind"] == "debit"]
            trial = a["effects"][tag]
            require(_same(w["target"],[a["ordinal"],a["group"]]) and w["target_section"] == a["section"]
                    and w["script"] == a["script"] and _same(w["selected"],trial["selected"])
                    and digest(w["before"]) == trial["input_trace"] and digest(w["post"]) == trial["post_trace"]
                    and w["case"] == ("primary" if tag == "empty" else "with17"),
                    "wrong original blank input")
            yield dict(**{k:a[k] for k in KEYS}, **{k:w[k] for k in ADDRESS},
                       index=w["position"][1], case=w["case"], selected=w["selected"],
                       status="skipped" if tag == "empty" else "alternate",
                       keyword_index=a["index"], repeat={k:trial[k] for k in ADDRESS},
                       primary=a["effects"]["primary"] if tag=="empty" else None)


def _position(row, family, raw):
    i = row["index"]
    require(type(i) is int and 0 <= i < len(raw) and _same(row["position"],["openings",i])
            and row["source"] == archive.NAME and row["blob"] == archive.BLOB and row["trace"] == digest(raw[i]),
            "different debit source")
    obs = raw[i]
    require(_same(row["selected"],[obs["checks"][-1],obs["groups"][-1]]), "changed selection")
    stop = row["status"] == "service"
    require(stop == (obs["stop"] != "return") and (not stop or set(obs) == {"checks","groups","stop"}),
            "wrong service evidence")
    primary = "primary" if family == "station" else row["case"]
    return dict(**{k:row[k] for k in ADDRESS}, index=i, case=primary, selected=row["selected"],
                result="reasserted" if family == "station" else row["status"], stop=obs["stop"],
                removed=None if stop else len(obs["cleared"]), requested=None if stop else len(obs["credit"]),
                inserted=None if stop else len(obs["inserted"]), repeated_at=row.get("repeat"))


def _join(doc, numbered, other, keywords, neighbors):
    seen, groups = set(), {}
    for family, records in (("station",numbered),("ordinary",other),
                            ("keyword",_keyword_pairs(keywords,neighbors))):
        for row in records:
            require(type(row["ordinal"]) is type(row["group"]) is int, "bad group address")
            r = dict(row,status="reasserted") if family == "station" else row
            ref = _position(r,family,doc["openings"])
            key = tuple(row[k] for k in KEYS[:3])
            require(ref["index"] not in seen, "duplicate opening")
            seen.add(ref["index"])
            if ref["case"] == "primary":
                require(key not in groups, "duplicate primary")
                groups[key] = dict(**{k:row[k] for k in KEYS}, family=family, baseline=ref,
                                   keyword_index=row.get("keyword_index"), keyword_primary=row.get("primary"),
                                   controls=[])
            else:
                require(key in groups and groups[key]["section"] == row["section"]
                        and groups[key]["family"] == family, "unowned control")
                groups[key]["controls"].append(ref)
    required = {(label, j) for label, terms in doc["conditions"].items() for j in range(1,len(terms)+1)}
    require(seen == set(range(95)) and len(groups) == len(required) == 62
            and {(p+"#"+str(i),j) for p,i,j in groups} == required, "changed declaration scope")
    rows = sorted(groups.values(),key=lambda r:r["baseline"]["index"])
    for r in rows:
        p = r["baseline"]
        if r["family"] == "keyword":
            k = r["keyword_primary"]
            require(p["result"] == "skipped" and k["target"] and _same(k["selected"],[r["ordinal"],r["group"]])
                    and len(k["removed"]) == len(k["added"]) == 1, "invalid alternate primary")
            r["result"] = "removed_and_inserted"
        else:
            require(_same(p["selected"],[r["ordinal"],r["group"]]), "unselected primary")
            r["result"] = p["result"]
    return rows


def _summary(rows):
    base = [r["baseline"] for r in rows]
    positions = base+[w for r in rows for w in r["controls"]]
    return dict(sections=len({(r["script"], r["ordinal"]) for r in rows}), groups=len(base),
                positions=len(positions), repeated=sum(bool(w["repeated_at"]) for w in positions),
                primary=dict(Counter(p["result"] for p in base)), results=dict(Counter(r["result"] for r in rows)),
                with_removal=sum(r["result"] in ("removed","removed_and_inserted") for r in rows),
                no_removal=sum(r["result"] in ("reasserted","retained") for r in rows),
                unknown=sum(r["result"] == "service" for r in rows),
                recorded_slots={k:sum(w[k] for w in positions if w[k] is not None)
                                for k in ("removed","requested","inserted")})


def table(rows):
    yield "| 声明范围 | 段 | 组 | 旧档位置 | 空输入复用 | 有清格记录 | 选中未清格 | 停点缺回调 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for family, name in [*LABELS.items(),(None,"合计")]:
        s = _summary([r for r in rows if family is None or r["family"] == family])
        cells = [name,*(s[k] for k in ("sections","groups","positions","repeated","with_removal","no_removal","unknown"))]
        yield "| " + " | ".join(map(str,cells)) + " |"


@cache
def _public():
    old, direct, controls, nested = station.report(), details.report(), inventory.report(), links.report()
    rows = _join(archive.load_report(), old["entries"], direct["entries"], controls["entries"], nested["entries"])
    return serialize(dict(schema="stoneage.quest.request-message-debit-groups.r1", entries=rows, summary=_summary(rows),
                          sha256=digest(rows), sources=dict(archive=archive.BLOB, station=old["sha256"],
                          details=direct["sha256"], inventory=controls["sha256"], links=nested["sha256"]),
                          limits=dict(automatic_debit=False, inferred_quantity=False, service_return=False,
                                      continuous_visit=False, player_write=False, gameplay=False)))


def report(*, position=None):
    doc = json.loads(_public())
    if position is not None:
        found = [r for r in doc["entries"] if any(_same(w["index"],position) for w in [r["baseline"],*r["controls"]])]
        require(len(found)==1, "expected a MESSAGE-DEBITS opening index")
        return found[0]
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--table",action="store_true")
    mode.add_argument("--position",type=int)
    args = parser.parse_args()
    try:
        result = report(position=args.position)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(result["entries"]), sep="\n")
    else:
        print(serialize(result if args.position is not None else {k:result[k] for k in ("summary","sha256")}))
