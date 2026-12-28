"""Locate the original take and the physical sources of delivery inputs.

Follow the recorded prefix of each trial, including contacts before the take.
A slot receives a new origin on every insertion. Do not share a prefix between
trials, even when its entire output compares equal to another receipt.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_finish_calls as finish
from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_item_effects as items
from tools import stoneage_quest_request_multiple_inputs as multi
from tools import stoneage_quest_request_pair_inputs as pairs
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _pairs():
    docs = {}
    for name, blob, links, _ in pairs._traces():
        module, = (m for m in pairs.recovery.SOURCES if name in m.names())
        trace = pairs.Trace(name, module.route(name))
        first = trace.steps[0]
        for n, start, end in links:
            contacts = [pairs._contact(docs, trace, n, step, blob) for step in range(end+1)]
            for step, (_, raw) in zip(trace.steps[1:end+1], contacts[:-1], strict=True):
                require(_same(raw["post"], pairs._actor(step.before, step.slots)), "different pair predecessor")
            yield (n, "pair", name), (pairs._actor(first.before, first.slots), start, contacts)


def _initial(number, name):
    s = multi.multiple.sections
    if number in (2, 4):
        return Start()
    if number == 7:
        return s.routes.transfer.STATES[0]
    if number in (10, 11):
        return s.quartet.ENTRY
    if number == 17:
        return Start(s.branches.MATERIALS)
    if number == 28:
        return Start(level=31)
    require(number in (20, 46), "unreviewed multiple input")
    state, = (state for tag, state, *_ in s.split.cases() if tag == name)
    return state


def _multiple():
    samples = multi.multiple._windows(json.loads(multi.multiple._inputs()))
    addresses = dict(multi._addresses())
    load = cache(_load)
    for number, blob, name, scripts, rows, first, last in samples:
        mod, prefix, _ = addresses.pop((number, name))
        require(mod.BLOB == blob, "wrong multiple receipt")
        contacts = []
        for j in range(last+1):
            position = [*prefix, j]
            raw = multi._at(load(mod.NAME, blob), position)
            require(_same(raw, rows[j]), "different multiple prefix")
            contacts.append((dict(source=mod.NAME, blob=blob, position=position, trace=digest(raw),
                                  script=scripts[j], selected=raw["selected"][0]), raw))
        yield (number, "multiple", name), (_post(_initial(number, name)), first, contacts)
    require(not addresses, "missing multiple trial")


def _issue(n, before, raw, owner):
    post = raw["post"]
    phase = 2 if n in (32, 33, 34) else 1
    expected = [["remove"]] * len(raw["cleared"]) + [["create"], ["insert"]] * len(raw["requested"])
    call = [phase, len(expected), n]
    expected.append(["take", n])
    require(owner["role"] == "REQUEST" and _same(owner["number"], n)
            and n not in before[1]+before[2] and _same(post[1], sorted([*before[1], n]))
            and _same(before[2:], post[2:]) and len(raw["inserted"]) == len(raw["requested"])
            and _same(raw["replies"][phase-1], 4) and _same(raw["selected"][phase], raw["selected"][0])
            and _same(raw["changes"], [[phase, expected]]), "wrong activation, phase or input")
    return dict(**owner, before=before, take_call=call,
                **{k: raw[k] for k in ("headers", "replies", "changes", "requested", "inserted", "cleared", "post")})


def _owner(blocks, ref, raw):
    ordinal, group = raw["selected"][0]
    key = ref["script"], ordinal
    require(type(ordinal) is type(group) is int and key in blocks and group > 0
            and _same(ref["selected"], [ordinal, group]) and digest(raw) == ref["trace"]
            and raw["stop"] == "return", "changed prefix identity")
    b = blocks[key]
    section = b[grants.random.SECTION]
    grants.check_requests(key, section, raw["requested"])
    return dict(script=ref["script"], ordinal=ordinal, group=group, section=section,
                role=b["raw_type"], number=b["event_number"], **{k: ref[k] for k in finish.ADDRESS})


def _lineage(position, target, inventory, trial, blocks):
    initial, start, contacts = trial
    n = target["number"]
    last = len(contacts)-1
    require(type(start) is int and 0 <= start < last and _same(contacts[-1][0]["position"], target["position"])
            and all(ref["source"] == target["source"] and ref["blob"] == target["blob"]
                    for ref, _ in contacts) and len({serialize(r["position"]) for r, _ in contacts}) == last+1,
            "wrong or duplicate interval address")
    held = {s: (v, None) for s, v in initial[0]}
    before, steps = initial, []
    labels = ("initial", "earlier", "issue", "intermediate")

    def origin(slot):
        item, j = held[slot]
        label = 0 if j is None else 1 if j < start else 2 if j == start else 3
        return dict(slot=slot, item=item, step=j, origin=labels[label])

    takes = [i for i, (_, raw) in enumerate(contacts) for _, actions in raw["changes"]
             for action in actions if _same(action, ["take", n])]
    require(takes == [start], "ambiguous activation")
    for i, (ref, raw) in enumerate(contacts):
        owner = _owner(blocks, ref, raw)
        changes = finish.effects._inventory(before, raw)
        removed = [origin(slot) for slot in raw["cleared"]]
        if i == start:
            issue = _issue(n, before, raw, owner)
        if i < last:
            require((n in raw["post"][1]) == (i >= start) and n not in raw["post"][2],
                    "activity missing or already present")
        else:
            require(_same(before, target["before"]) and target["trace"] == owner["trace"]
                    and _same(raw["post"], target["post"]) and owner["role"] == "ACCEPT"
                    and all(_same(inventory[k], target[k]) and _same(owner[k], target[k])
                            for k in (*finish.ADDRESS, "number", "section", "script", "ordinal", "group"))
                    and _same(inventory["removed"], changes["removed"]) and n in target["end_added"]
                    and n not in raw["post"][1], "wrong delivery")
            kept = [origin(s) for s, _ in before[0] if s not in raw["cleared"]]
            declared = inventory["debit"]
            required = {v for v, _ in declared["terms"]} if declared else set()
            retained = [r for r in kept if r["item"] in required]
            require(all(r["item"] in required for r in removed) and not (retained and removed),
                    "unmatched debit origin")
        for slot, value in changes["removed"]:
            require(held.pop(slot)[0] == value, "changed item or slot")
        for slot, value in changes["added"]:
            held[slot] = value, i
        steps.append(dict(**owner, added=changes["added"], removed=removed))
        before = raw["post"]
    return dict(**issue, finish_position=position, profile=target["interval"], opening=target["index"],
                field30=target["field30"], initial=initial, start=start, distance=last-start, steps=steps,
                delivery_removed=removed, delivery_retained=retained,
                delivery_other=[r for r in kept if r["item"] not in required])


def _contacts(rows, archived):
    """Count a shared contact once. Origin labels are relative to each request."""
    recorded = {(e["source"], serialize(e["position"])): i for i, e in enumerate(archived)}
    unique = {}
    for row in rows:
        prefix = []
        for j, step in enumerate(row["steps"]):
            key = step["source"], serialize(step["position"])
            prefix.append([step["position"], step["trace"]])
            index = recorded.get(key)
            if index is not None:
                e = archived[index]
                require(all(_same(e[k], step[k]) for k in (*finish.ADDRESS, "number", "script",
                                                          "ordinal", "group", "section", "added"))
                        and _same(e["removed"], [[v["slot"], v["item"]] for v in step["removed"]]),
                        "different contact at an indexed address")
            contact = dict(step, prefix=digest([row["initial"], row["field30"], prefix]), index=index,
                           removed=[{k: v[k] for k in ("slot", "item", "step")} for v in step["removed"]])
            if key in unique:
                require(_same(unique[key], contact), "different history at the same address")
            unique[key] = contact
    return list(unique.values())


def _summary(rows):
    require(len({(r["source"], serialize(r["position"])) for r in rows}) == len(rows)
            and len({r["finish_position"] for r in rows}) == len(rows), "duplicate issue or delivery")
    def origins(field):
        return dict(Counter(s["origin"] for r in rows for s in r[field]))
    return dict(intervals=len(rows), sections=len({(r["script"], r["ordinal"]) for r in rows}),
                numbers=len({r["number"] for r in rows}), traces=len({r["trace"] for r in rows}),
                condition_groups=len({(r["script"], r["ordinal"], r["group"]) for r in rows}),
                distance=dict(Counter(str(r["distance"]) for r in rows)),
                issue_insertions=sum(len(r["inserted"]) for r in rows),
                issue_removals=sum(len(r["cleared"]) for r in rows),
                removed=origins("delivery_removed"), retained=origins("delivery_retained"),
                other=origins("delivery_other"),
                with_removals=sum(bool(r["delivery_removed"]) for r in rows),
                with_preloaded_removals=sum(any(s["origin"] == "initial" for s in r["delivery_removed"])
                                            for r in rows))


def _match(row, binding):
    script, ordinal, position, trace, field = binding
    require(_same([row["script"], row["ordinal"], row["position"], row["trace"], row["field30"]],
                  [script, ordinal, position, trace, field]), "changed request binding")


def _bindings():
    for pair in pairs.report()["entries"]:
        for ep in pair.get("endpoints", []):
            a = ep["request"]
            yield (pair["number"], "pair", ep["profile"]), (a["script"], a["selected"][0],
                                                            a["position"], a["trace"], None)
    for e in multi.report()["entries"]:
        yield (e["number"], "multiple", e["name"]), (*e["request"], e["request_position"],
                                                     e["request_trace"], e["field30"])


@cache
def _public():
    parent, inventory = finish.report(), items.report()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    bindings = dict(_bindings())
    trials = dict([*_pairs(), *_multiple()])
    require(len(bindings) == 48 and bindings.keys() == trials.keys(), "different interval scope")
    rows = []
    for pos, (target, item) in enumerate(zip(parent["entries"], inventory["entries"], strict=True)):
        if not target["interval"]:
            continue
        key = target["number"], target["interval"]["kind"], target["interval"]["name"]
        require(key in trials, "missing or repeated profile")
        row = _lineage(pos, target, item, trials.pop(key), blocks)
        _match(row, bindings[key])
        rows.append(row)
    require(not trials, "unused profile")
    contacts = _contacts(rows, parent["entries"])
    counts = dict(references=sum(len(r["steps"]) for r in rows), distinct=len(contacts),
                  indexed=sum(r["index"] is not None for r in contacts),
                  roles=dict(Counter(r["role"] for r in contacts)),
                  removed=sum(len(r["removed"]) for r in contacts),
                  inserted=sum(len(r["added"]) for r in contacts))
    return serialize(dict(schema="stoneage.quest.request-interval-issues.r1", entries=rows,
                          contact_summary=counts, contacts=contacts, contacts_sha256=digest(contacts),
                          sources=dict(finishes=parent["sha256"], items=inventory["sha256"]),
                          summary=_summary(rows), sha256=digest(rows),
                          limits=dict(initial_items_earned=False, field30_in_post=False, intervals_joined=False,
                                      actual_travel=False, player_write=False, gameplay_enabled=False)))


def report(*, number=None):
    doc = json.loads(_public())
    if number is not None:
        rows = [r for r in doc["entries"] if _same(r["number"], number)]
        require(rows, "no returned interval for this number")
        return dict(number=number, entries=rows, summary=_summary(rows), scope_sha256=doc["sha256"],
                    sha256=digest(rows), limits=doc["limits"])
    return doc


def table(entries):
    """Group by task number while preserving independent slot counts."""
    yield "| 编号 | 交付记录 | 起始已有 | 更早步骤 | 本次接取 | 中间步骤 | 实扣合计 | 声明但未扣 |"
    yield "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for number in sorted({r["number"] for r in entries}):
        summary = _summary([r for r in entries if r["number"] == number])
        origins = summary["removed"]
        counts = [number, summary["intervals"],
                  *(origins.get(k, 0) for k in ("initial", "earlier", "issue", "intermediate")),
                  sum(origins.values()), sum(summary["retained"].values())]
        yield "| " + " | ".join(map(str, counts)) + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--number", type=int)
    mode.add_argument("--table", action="store_true")
    args = parser.parse_args()
    try:
        result = report(number=args.number)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(result["entries"]), sep="\n")
    elif args.number is not None:
        print(serialize(result))
    else:
        print(serialize({k: result[k] for k in ("summary", "sha256", "contact_summary", "contacts_sha256")}))
