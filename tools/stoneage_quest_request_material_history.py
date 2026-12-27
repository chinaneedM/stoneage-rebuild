"""Follow physical slots only within the same pinned conversation sample.

Step numbers start at zero. Origin -1 means present in that sample's input.
Equal numeric states elsewhere are comparisons and never extend a sample.
Filtered reports keep complete samples. The summary covers those samples,
item_balance counts the queried ID only within histories. Independent
comparisons are counted separately. equal_inputs references the full report.
Stopped snapshots may match but are never predecessors.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_opening_outcomes as windows
from tools import stoneage_quest_request_unnumbered as unnumbered
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SOURCES = {m.NAME: m.BLOB for m in (split, garuna, unnumbered, credits, flags, windows.openings)}
SCRIPTS = frozenset((*split.PATHS.values(), *garuna.PATHS.values()))
ROWS_SHA256 = "7bc6bc0ca6868a4bf4cbe67b356643813dcd4af40805dad60a9c9a20ec60d8fe"


def _state(state):
    require(type(state) is list and len(state) == 5 and all(type(x) is list for x in state[:3])
            and all(type(n) is int for n in [*state[1], *state[2], *state[3:]]), "invalid actor fields")
    last = 4
    for pair in state[0]:
        require(type(pair) is list and len(pair) == 2 and all(type(n) is int for n in pair)
                and last < pair[0] <= 19 and pair[1] > 0, "invalid physical slot")
        last = pair[0]


def _moves(bag, step, row, fault):
    removed, issued = [], []
    for slot in row["cleared"]:
        require(type(slot) is int and slot in bag, "clearing an absent slot")
        removed.append([slot, *bag.pop(slot)])
    requested, inserted = row["requested"], row["inserted"]
    require(len(requested) <= 1 and all(type(i) is int and i > 0 for i in requested), "unexpected request")
    if fault is not None:
        require(fault in ("factory", "insert") and requested and not inserted, "different failure")
    else:
        for slot, item in zip(inserted, requested, strict=True):
            require(type(slot) is int and slot == next((i for i in range(5, 20) if i not in bag), None),
                    "invalid insertion")
            bag[slot] = (item, step)
            issued.append([slot, item])
    _state(row["post"])
    require(_same(row["post"][0], [[k, bag[k][0]] for k in sorted(bag)]), "unexplained inventory change")
    return removed, issued


def _history(source, case, start, contacts, fault=None, sentinel=None):
    _state(start)
    bag = {slot: (item, -1) for slot, item in start[0]}
    visits, steps = {}, []
    before = start
    for n, (script, position, row) in enumerate(contacts):
        require(script in SCRIPTS and (not n or steps[-1]["stop"] == "return"), "continued after stop")
        stop = row["stop"]
        current = dict(step=n, script=script, position=position, trace=digest(row), before=before,
                       previous_visit=visits.get(script), stop=stop, headers=row["headers"], replies=row["replies"])
        if stop == "_NPC_RandItemGet":
            require(set(row) == {"calls", "headers", "replies", "stop"} and not row["calls"]
                    and fault is None, "unsupported service result")
        else:
            require(stop in ("return", "_rand") and (stop == "return" or
                    (_same(before, row["post"]) and not any(row[k] for k in ("cleared", "requested", "inserted")))),
                    "unreturned change")
            removed, issued = _moves(bag, n, row, fault)
            current.update(selected=row["selected"][0], removed=removed, requested=row["requested"],
                           inserted=issued, held=[[k, *bag[k]] for k in sorted(bag)], post=row["post"])
            before = row["post"]
        visits[script] = n
        steps.append(current)
    require(steps and (fault is None or len(steps) == 1), "unexpected trial length")
    return dict(source=source.NAME, case=case, initial=start, fault=fault, sentinel=sentinel, steps=steps)


def _sequence(paths, order, rows, position):
    for i, (site, row) in enumerate(zip(order, rows, strict=True)):
        yield paths[site], [*position, i], row


def _histories():
    data = split.load_report()["observations"]
    for case, start, order, sentinel, fault in split.cases():
        # Only the initial sample has a final service call at event20_4.
        sites = (*order, 4) if case == "initial" else order
        contacts = _sequence(split.PATHS, sites, data[case], ["observations", case])
        yield _history(split, case, _post(start), contacts, fault, sentinel)
    data = garuna.load_report()["observations"]
    for a, b in garuna.CASES:
        case = f"{a}-{b}"
        contacts = _sequence(garuna.PATHS, garuna.sequence(a, b), data["routes"][case],
                             ["observations", "routes", case])
        yield _history(garuna, case, _post(garuna.ENTRY), contacts)
    for a, b in garuna.CONTROLLED:
        for key, site, start, fault in garuna._controls(a, b):
            position = ["observations", "controls", str(b), key]
            contact = garuna.PATHS[site], position, data["controls"][str(b)][key]
            yield _history(garuna, f"{b}.{key}", _post(start), [contact], fault)


def _comparisons():
    """Each row has its own input. A page observation supplies no reply."""
    doc = unnumbered.load_report()
    for section in doc["sections"]:
        key = section["key"]
        script = key.split("#")[0]
        if script in SCRIPTS:
            before = _post(unnumbered._inputs(unnumbered._terms(section["condition"])))
            row = doc["observations"][key]
            yield dict(id="single:"+key, source=unnumbered.NAME, position=["observations", key],
                       script=script, before=before, post=row["post"], selected=row["selected"][0],
                       stop=row["stop"], trace=digest(row), headers=row["headers"], replies=row["replies"],
                       requested=row["requested"], inserted=row["inserted"])
    for i, row in enumerate(credits.load_report()["entries"]):
        if row["script"] in SCRIPTS:
            require(not row["roster"], "untracked roster")
            yield dict(id=f"credit:{i}", source=credits.NAME, position=["entries", i], script=row["script"],
                       before=row["input"], post=row["post"], selected=row["selected"], stop=row["stop"],
                       declared=row["declared"], requested=row["requested"], inserted=row["inserted"],
                       header=row["header"], trace=digest(row))
    doc, targets = flags.collect(), flags._targets()
    cases = flags._cases(targets, doc["inputs"])
    for i, ((key, tag, start, roster), row) in enumerate(zip(cases, doc["observations"], strict=True)):
        if key[0] in SCRIPTS:
            require(not roster, "untracked roster")
            effect = flags._classify(key, tag, start, targets[key]["number"], row)
            yield dict(id=f"flag:{i}", source=flags.NAME, position=["observations", i], script=key[0],
                       target=[key[1], 1], variant=tag, before=_post(start), post=row["post"],
                       selected=row["selected"], stop=row["stop"], header=row["header"], effect=effect,
                       requested=row["requested"], inserted=row["inserted"], trace=digest(row))
    for row in windows._windows():
        if row["script"] in SCRIPTS:
            require(row["field30"] is None, "untracked opening field")
            yield dict(id=f"opening:{row['index']}", source=windows.openings.NAME,
                       position=["openings", row["index"]], script=row["script"], before=row["before"],
                       selected=[row["ordinal"], row["group"]], header=row["header"])


def _equal_inputs(histories, comparisons):
    """Find other *initial* states matching the result of an actual insertion."""
    inputs = defaultdict(list)
    for h in histories:
        inputs[serialize(h["initial"])].append(h["case"])
    for r in comparisons:
        _state(r["before"])
        inputs[serialize(r["before"])].append(r["id"])
    for h in histories:
        for step in h["steps"]:
            if step["stop"] == "return" and step["inserted"]:
                step["equal_inputs"] = [k for k in inputs[serialize(step["post"])] if k != h["case"]]
    for r in comparisons:
        if r.get("stop") == "return" and r["before"][0] != r["post"][0]:
            r["equal_inputs"] = [k for k in inputs[serialize(r["post"])] if k != r["id"]]


def _matches(histories):
    """Classify all ordered matches, including unchanged rows and stopped snapshots."""
    index, matches = defaultdict(list), defaultdict(list)
    for h in histories:
        for step in h["steps"]:
            index[serialize(step["before"])].append((h["case"], step["step"]))
    for h in histories:
        case = h["case"]
        for step in h["steps"]:
            if "post" not in step:
                continue
            n = step["step"]
            for other, m in index[serialize(step["post"])]:
                if case != other:
                    kind = "other_sample"
                elif m == n:
                    kind = "self"
                elif m == n + 1 and step["stop"] == "return":
                    kind = "adjacent"
                else:
                    kind = "nonadjacent"
                matches[kind].append([case, n, other, m])
    return dict(matches)


def _summary(histories, comparisons, matches):
    rows = [s for h in histories for s in h["steps"]]
    origins = [origin for s in rows for _, _, origin in s.get("removed", [])]
    return dict(histories=len(histories), contacts=len(rows), stops=dict(Counter(s["stop"] for s in rows)),
                matching_states={k: len(v) for k, v in matches.items()},
                requests=sum(len(s.get("requested", [])) for s in rows),
                reused_slots=sum(k == slot for s in rows for k, _ in s.get("inserted", [])
                                 for slot, _, _ in s["removed"]),
                revisits=sum(s["previous_visit"] is not None for s in rows),
                removed_input=origins.count(-1), removed_earlier=len(origins)-origins.count(-1),
                inserted=sum(len(s.get("inserted", [])) for s in rows),
                failed_requests=sum(h["fault"] is not None for h in histories),
                independent=dict(Counter(r["id"].split(":")[0] for r in comparisons)))


def _validate(histories, comparisons, matches):
    names = [h["case"] for h in histories] + [r["id"] for r in comparisons]
    require(len(set(names)) == len(names) and digest([histories, comparisons, matches]) == ROWS_SHA256,
            "different history, comparison or provenance")
    return _summary(histories, comparisons, matches)


@cache
def _public():
    histories, comparisons = list(_histories()), list(_comparisons())
    _equal_inputs(histories, comparisons)
    matches = _matches(histories)
    return serialize(dict(schema="stoneage.quest.request-material-history.r1", sources=SOURCES,
                          histories=histories, comparisons=comparisons, matches=matches,
                          sha256=ROWS_SHA256,
                          summary=_validate(histories, comparisons, matches),
                          limits=dict(trials_joined=False, movement=False, service_return=False,
                                      player_write=False, gameplay=False)))


def _item_balance(histories, item):
    """Count only the queried ID, including repeated copies in different slots."""
    initial = sum(v == item for h in histories for _, v in h["initial"][0])
    seen = [s for h in histories for s in h["steps"] if "post" in s]
    requested = sum(item in s["requested"] for s in seen)
    issued = sum(v == item for s in seen for _, v in s["inserted"])
    spent = [origin for s in seen for _, v, origin in s["removed"] if v == item]
    last = [next(s for s in reversed(h["steps"]) if "post" in s) for h in histories]
    held = [origin for s in last for _, v, origin in s["held"] if v == item]
    supplied, earned = spent.count(-1), len(spent) - spent.count(-1)
    require(initial - supplied == held.count(-1) and issued - earned == len(held) - held.count(-1),
            "unbalanced material origin")
    return dict(item=item, initial=initial, requested=requested, inserted=issued, failed=requested-issued,
                removed_input=supplied, removed_earlier=earned, last_visible=len(held))


def report(*, case=None, item=None):
    doc = json.loads(_public())
    if case is None and item is None:
        return doc
    require(case is None or item is None, "choose case or item")
    histories, comparisons = doc["histories"], doc["comparisons"]
    if case is not None:
        histories = [h for h in histories if h["case"] == case]
        comparisons = []
    else:
        require(type(item) is int and item > 0, "item number")
        histories = [h for h in histories if any(v == item for _, v in h["initial"][0])
                     or any(item in s.get("requested", []) for s in h["steps"])]
        comparisons = [r for r in comparisons if item in r.get("declared", []) or item in r.get("requested", [])
                       or any(v == item for state in (r["before"], r.get("post")) if state for _, v in state[0])]
    require(histories or comparisons, "unknown history or item")
    if item is not None:
        doc["item_balance"] = _item_balance(histories, item)
        doc["comparison_item"] = dict(
            item=item, inputs=sum(v == item for r in comparisons for _, v in r["before"][0]),
            credit_declarations=sum(item in r.get("declared", []) for r in comparisons),
            requested=sum(r.get("requested", []).count(item) for r in comparisons),
            inserted=sum(dict(r["post"][0])[slot] == item for r in comparisons for slot in r.get("inserted", [])))
    matches = _matches(histories)
    doc.update(scope_sha256=doc["sha256"], scope_summary=doc["summary"], histories=histories,
               comparisons=comparisons, matches=matches,
               sha256=digest([histories, comparisons, matches]),
               summary=_summary(histories, comparisons, matches))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details", action="store_true")
    mode.add_argument("--case")
    mode.add_argument("--item", type=int)
    args = parser.parse_args()
    result = report(case=args.case, item=args.item)
    print(serialize(result if args.details or args.case is not None or args.item is not None else result["summary"]))
