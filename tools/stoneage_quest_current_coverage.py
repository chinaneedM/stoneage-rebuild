"""An additive REQUEST/ACCEPT view. Keep the archived lifecycle digest intact."""
from collections import Counter
import argparse

from tools import stoneage_quest_accept_evidence as delivery
from tools import stoneage_quest_issue_evidence as issue
from tools import stoneage_quest_lifecycle_frontier as archive
from tools import stoneage_quest_ordinary_evidence as ordinary
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _key(row):
    return row["script"], row["ordinal"], row["group"]


def _accept_index(groups, observations, extra):
    """Bind each physical position once, even where one group has three positions."""
    current = {r["index"]: r for r in extra["entries"]}
    empty = extra["station_controls"][0]
    require(len(current) == len(extra["entries"]) == 72 and empty["index"] == 162
            and empty["confirm"]["stop"] == "nonnumeric_operand", "unexpected supplement")
    pending = {r["index"]: r for r in observations}
    require(len(pending) == len(observations) == 178, "duplicate opening")
    bound = {}
    for offset, row in enumerate(groups):
        links = []
        for ref in row["references"]:
            if ref["source"] != "outcomes":
                continue
            pos = ref["index"]
            require(pos in pending and type(pos) is int and ref["offset"] == pos, "reused opening")
            old = pending.pop(pos)
            require(_key(old) == _key(row) and ref["trace"] == digest(old)
                    and old["section"] == row["section"], "foreign input")
            status, source, trace = old["status"], "opening_outcomes", ref["trace"]
            if status == "opening_only":
                require(pos in current, "missing return")
                new = current.pop(pos)
                require(all(serialize(new[k]) == serialize(old[k]) for k in delivery.source.FIELDS)
                        and new["result"] in delivery.outcomes.RETURNS, "changed input")
                status, source, trace = new["result"], "accept_replies", digest(new)
            elif pos == 162:
                require(status == "declined" and empty["before"] == old["before"], "unrelated empty actor")
                status, source, trace = "observer_stop", "station_controls", digest(empty)
            links.append(dict(index=pos, earlier=old["status"], status=status, source=source, trace=trace))
        if links:
            states = {"returned" if e["status"] in delivery.outcomes.RETURNS else e["status"] for e in links}
            require(len(states) == 1 and _key(row) not in bound, "inconsistent result group")
            bound[_key(row)] = dict(offset=offset, trace=digest(row), status=states.pop(), links=links)
    require(not pending and not current and len(bound) == 132, "unlinked openings")
    return bound


def _ordinary_index(groups, extra):
    links = {}
    table = {_key(r): (i, r) for i, r in enumerate(groups) if r["source"] == "ordinary"}
    for observation in extra["entries"]:
        key = _key(observation)
        require(key in table and key not in links, "duplicate or foreign ordinary condition")
        offset, old = table[key]
        anchor = old["references"][0]
        require(old["section"] == observation["section"] and old["result"] == observation["earlier"]
                and anchor["source"] == "minus" and anchor["index"] == observation["index"],
                "different ordinary scan owner")
        links[key] = dict(offset=offset, trace=digest(old), status=observation["status"],
                          scan=observation["index"], evidence=digest(observation))
    require(len(links) == 124, "missing ordinary input")
    return links


def report():
    base = archive.report()
    before = base["sha256"]
    req = issue.report(base)
    acc = delivery.report()
    groups = archive.accepts.report()
    require(groups["sha256"] == base["sources"]["accept_group_outcomes"], "different ACCEPT baseline")
    updates = _accept_index(groups["entries"], delivery.outcomes.report()["entries"], acc)
    extra = ordinary.report()
    scans = _ordinary_index(groups["entries"], extra)
    answers = {_key(r): r for r in req["entries"]}
    require(len(answers) == 21, "duplicate REQUEST answer")
    entries = []
    for index, row in enumerate(base["entries"]):
        role = row["role"]
        if role not in ("REQUEST", "ACCEPT"):
            continue
        key = row["script"], row["ordinal"]
        item = {k:row[k] for k in ("script", "ordinal", "role", "number", "section", "closed")}
        item.update(archive_index=index, earlier_frontier=row["next"], groups=[], joint=None,
                    holds=[v["status"] for v in row["holds"]])
        for group in row["groups"]:
            k = (*key, group["group"])
            old = group["status"]
            view = dict(group=group["group"], earlier=old, status=old, inputs=[])
            if role == "ACCEPT" and k in updates:
                addition = updates.pop(k)
                anchor, = group["observations"]
                require(anchor["offset"] == addition["offset"] and anchor["trace"] == addition["trace"],
                        "different group anchor")
                view.update(status=addition["status"], inputs=addition["links"])
            if role == "ACCEPT" and k in scans:
                mark = scans.pop(k)
                anchor, = group["observations"]
                require(not view["inputs"] and anchor["offset"] == mark["offset"] and anchor["trace"] == mark["trace"],
                        "different unnumbered group")
                view.update(status=mark["status"], ordinary_scan=mark["scan"], evidence=mark["evidence"])
            if role == "REQUEST" and k in answers:
                result = answers.pop(k)
                require(old == "different_input_only" and result["status"] == "positive_take"
                        and result["lifecycle_index"] == index, "different supply anchor")
                view.update(status="same_input_take", inputs=[dict(index=result["index"], trace=digest(result))])
            item["groups"].append(view)
        if role == "REQUEST" and row["joint"]:
            result = answers.pop((*key, 0))
            require(result["lifecycle_index"] == index, "different joint anchor")
            item["joint"] = dict(index=result["index"], status=result["status"], trace=digest(result))
        entries.append(item)
    require(not scans and not updates and not answers and len(entries) == 575 and
            digest([base[k] for k in ("entries", "source_only", "runtime")]) == before, "altered source set")
    return dict(schema="stoneage.quest.current-coverage.r1", entries=entries, sha256=digest(entries),
                summary=summary(entries), sources=dict(frontier=before, request=req["sha256"], accept=acc["sha256"],
                                                      ordinary=extra["sha256"]),
                limits=dict(all_inputs=False, player_progress=False, live_route=False, service_return=False))


def summary(rows):
    result = {}
    for role in ("REQUEST", "ACCEPT"):
        items = [r for r in rows if r["role"] == role]
        groups = [g for r in items for g in r["groups"]]
        result[role] = dict(sections=len(items), groups=len(groups), holds=sum(bool(r["holds"]) for r in items),
                            earlier=dict(Counter(g["earlier"] for g in groups)),
                            current=dict(Counter(g["status"] for g in groups)),
                            changed=sum(g["earlier"] != g["status"] for g in groups),
                            joint=dict(Counter(r["joint"]["status"] for r in items if r["joint"])))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--script")
    group.add_argument("--number", type=int)
    args = parser.parse_args()
    result = report()
    out = {k:v for k,v in result.items() if k != "entries"}
    if args.script is not None or args.number is not None:
        key, value = ("script", args.script) if args.script is not None else ("number", args.number)
        selected = [r for r in result["entries"] if r[key] == value]
        if not selected:
            parser.error("no matching section")
        out.update(scope_sha256=result["sha256"], sha256=digest(selected), entries=selected, summary=summary(selected))
    print(serialize(out))
