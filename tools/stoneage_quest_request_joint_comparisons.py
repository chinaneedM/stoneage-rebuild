"""Trace joint REQUEST windows without transferring an individual reply.

Identity is section plus input plus position. Even identical first-window
hashes across two scripts must not allow a receipt from either to move.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_competing_groups as groups
from tools import stoneage_quest_request_garuna_cost_inputs as costs
from tools import stoneage_quest_request_issue_comparisons as issues
from tools import stoneage_quest_request_joint_openings as joints
from tools import stoneage_quest_request_relay as relay
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

OPEN = ("source", "blob", "position", "trace", "before", "header", "selected")
LOCATION = ("source", "blob", "position", "trace")


def _bind(joint, raw):
    require(all(_same(joint[k], raw[k]) for k in (*OPEN, "ordinal", "script", "index"))
            and raw["group"] == raw["inverted"] == 0 and raw["status"] == "REQUEST"
            and _same(joint["field30"], raw["field30"] if raw["field30_read"] else None),
            "joint position, script or field changed")
    parts = [m for m in raw["matches"] if m["ordinal"] == joint["ordinal"]]
    require([m["group"] for m in parts] == [1, 2] and [m["selected"] for m in parts] == [True, False]
            and all(m["section"] == joint["section"] and _same(m["number"], joint["number"]) for m in parts),
            "different joint section or priority")


def _extra(joint, numbered):
    for row in numbered:
        if row["key"] != joint["key"]:
            continue
        s = joint["singles"][row["group"]-1]
        require(all(_same(row[k], s[k]) for k in (*OPEN, "number", "section", "field30")),
                "unrelated positive control")
        for obs in row["additional"]:
            require(row["field30"] is None and obs.get("field30") is None, "unexpected field control")
            diff = joints._differences(joint, dict(before=obs["before"], field30=None))
            require(diff, "review new joint reply")
            yield dict(**{k: obs[k] for k in (*LOCATION, "before", "outcome")},
                       single_index=s["index"], differences=diff)


def _relay(joint, raw):
    spec, = [c for c in relay.controls() if c.tag == "later-branch"]
    before = _post(spec.start)
    second = joint["singles"][1]
    require(joint["script"] == spec.path and _same(raw["post"], before)
            and _same(raw["selected"][0], second["selected"]) and raw["stop"] == "return"
            and _same([0, *raw["headers"][0]], joint["header"]) and _same(raw["replies"], [32,8])
            and not any(raw[k] for k in ("changes","cleared","requested","inserted")), "wrong later branch")
    witness = dict(before=before, field30=None)
    delta = joints._differences(joint, witness)
    require(delta == ["slots", "level"] and joints._differences(second, witness) == ["slots"],
            "different relay input")
    return dict(source=relay.NAME, blob=relay.BLOB, position=["observation","controls","later-branch"],
                trace=digest(raw), before=before, selected=raw["selected"][0], replies=raw["replies"],
                single_index=second["index"], differences=delta)


def _cost(joint, site, trials):
    require(all(_same(joint[k], site[k]) for k in ("key","script","section","ordinal"))
            and len(trials) == 10, "wrong cost owner")
    for source, dest in zip([joint, *joint["singles"]], [site["joint"], *site["singles"]], strict=True):
        require(all(_same(source[k], dest[k]) for k in (*OPEN, "index")), "different station window")
        if source["group"]:
            require(all(_same(source["receipt"][k], dest["receipt"][k]) for k in (*LOCATION, "post"))
                    and dest["receipt"]["wallet_recorded"] is False, "misattributed single receipt")
    for r in trials:
        require(r["script"] == joint["script"] and r["target_section"] == joint["section"]
                and _same(r["price"], site["price"]) and _same(r["item"], site["item"])
                and r["differences"] == joints._differences(joint, dict(before=r["before"], field30=None))
                and r["differences"], "different trial input")
        if r["role"] == "REQUEST":
            require(any(_same([r["selected"], r["single_index"]], [s["selected"], s["index"]])
                        for s in joint["singles"]), "different selected single")
    selected = [r for r in trials if r["role"] == "REQUEST"]
    return dict(site=site["site"], price=site["price"], item=site["item"],
                trials=[r["index"] for r in trials], selected=[r["index"] for r in selected],
                single_indices=sorted({r["single_index"] for r in selected}),
                charged=[r["index"] for r in selected if r["writes"]],
                inserted=[r["index"] for r in selected if r["added"]],
                charged_without_insertion=[r["index"] for r in selected if r["writes"] and not r["added"]])


def _join(joint_rows, all_rows, numbered, fee, later):
    expected = {r["index"]:r for r in all_rows if not r["group"] and not r["inverted"]}
    sites = {s["joint"]["index"]:s for s in fee["sites"]}
    by_index = defaultdict(list)
    for trial in fee["entries"]:
        by_index[trial["joint_index"]].append(trial)
    rows = []
    for joint in joint_rows:
        i = joint["index"]
        require(type(i) is int and i in expected, "missing joint or duplicate")
        raw = expected.pop(i)
        _bind(joint, raw)
        c = _cost(joint, sites.pop(i), by_index.pop(i, [])) if i in sites else None
        rows.append(dict(**joint, competing=raw["matches"], cost=c,
                         additional=list(_extra(joint, numbered)), later=_relay(joint, later) if i == 284 else None))
    require(len(rows) == 11 and not expected and not sites and not by_index, "unused joint or cost trial")
    return rows


def table(rows):
    yield "| 联合位置 | 脚本与段 | 编号 | 两个单组位置 | 单组回复中入格的物品 | 同输入矩阵首窗 | 费用试验选中单组 |"
    yield "| ---: | --- | ---: | --- | --- | --- | --- |"
    for r in rows:
        left, right = r["singles"]
        def items(s):
            return "、".join(map(str, s["receipt"]["requested"])) if s["receipt"]["inserted"] else "无"
        same = [str(m["field30"]) for m in r["matrix"] if m["conditions_index"] == r["index"]]
        fee = str(r["cost"]["single_indices"][0]) if r["cost"] else "—"
        values = [r["index"], f'`{r["key"]}`', r["number"], f'{left["index"]} / {right["index"]}',
                  f'{items(left)} / {items(right)}', "字段 30 = " + ",".join(same) if same else "—", fee]
        yield "| " + " | ".join(map(str, values)) + " |"


@cache
def _public():
    joint, comp, numbered, fee = joints.report(), groups.report(), issues.report(), costs.report()
    receipt = relay.load_report()
    relay.verify(receipt)
    rows = _join(joint["entries"], comp["entries"], numbered["entries"], fee,
                 receipt["observation"]["controls"]["later-branch"])
    extra = [e for r in rows for e in r["additional"]]
    summary = dict(joint=joint["summary"], extra=len(extra), outcomes=dict(Counter(e["outcome"] for e in extra)),
                   paid_groups=[r["index"] for r in rows if r["cost"]],
                   later_controls=sum(bool(r["later"]) for r in rows), joint_replies=0)
    return serialize(dict(schema="stoneage.quest.request-joint-comparisons.r1", entries=rows, summary=summary,
                          sha256=digest(rows), sources=dict(joint=joint["sha256"], comparisons=comp["sha256"],
                          numbered=numbered["sha256"], cost=fee["sha256"], sites=fee["sites_sha256"], relay=relay.BLOB),
                          limits=dict(joint_reply=False, joint_payment=False, official_behavior=False, player_write=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is not None:
        found = [r for r in doc["entries"] if _same(r["index"], index)]
        require(len(found) == 1, "expected a joint CONDITIONS index")
        return found[0]
    return doc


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
        print(serialize(result if args.index is not None else {k: result[k] for k in ("summary", "sha256")}))
