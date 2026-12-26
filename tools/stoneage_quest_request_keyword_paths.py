"""Carry observed PC inventory and task fields through the keyword choices.

Inputs to the first step are recorded REQUEST outputs. Each following edge
uses the complete returned state, not an independently provisioned fixture.
NPC work is reset for each call. No service returns or paths are inferred.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from tools import stoneage_quest_request_keyword_handoffs as adjacent
from tools import stoneage_quest_request_keyword_endpoints as endpoints
from tools import stoneage_quest_request_message_keywords as kw
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-KEYWORD-PATHS-20261226.json"
BLOB = "28112c7e08c910b05e0e4640fbea11e56f770147"


def _observer(root, entries):
    root = Path(root).resolve()
    _, targets = kw._scope()
    raw, scripts = sources(root, [r["script"] for r in entries])
    probe = kw.old._Opening(raw, symbols(raw))
    pins = {r["path"]: (r["original_size"], r["original_sha256"]) for r in frozen_catalogue()["source_scripts"]}
    words = {}
    for ref, block, _ in targets:
        p = ref["script"]
        data = checked(root, "data/npc/"+p, pins[p])
        words[p], _ = kw._binding(data, scripts[p], block)

    def call(target, before):
        p = target["script"]
        return kw._call(probe, scripts[p], adjacent._start(before), words[p])

    return call


def _follow(starts, entries, call):
    choices = defaultdict(list)
    for r in entries:
        choices[r["debit_id"]].append(r)
    require(len(choices) == 24 and all(len(rs) == 2 for rs in choices.values()), "two choices expected")
    runs = []
    for start in starts:
        state = start["post"]
        require(not start["before"][0] and state[0] == [[5,start["credit_id"]]], "initial inventory")
        item = start["credit_id"]
        seen, path = set(), []
        while item in choices:
            require(item not in seen and len(path) < 12, "cycle or unexpected path length")
            seen.add(item)
            candidates = sorted(choices[item], key=adjacent._key)
            outgoing, observations = [], []
            for r in candidates:
                result = call(r, state)
                row = dict(zip(kw.COLUMNS, result, strict=True))
                observations.append(result)
                checks, groups = row["checks"],row["groups"]
                require(checks and len(checks) == len(groups), "missing check")
                selected = [checks[-1], groups[-1]]
                if selected == [r["ordinal"],r["group"]]:
                    require(row["post"] == [[[5,r["credit_id"]]], *state[1:]] and
                            row["ops"] == [["remove"],["create"],["insert"]] and row["cleared"] == [5]
                            and row["inserted"] == [5] and row["credit"] == [r["credit_id"]]
                            and row["grant"] == row["outer"] == 1 and row["stop"] == "return",
                            "unverified transition")
                    outgoing.append(row["post"])
                else:
                    require(not any(row[x] for x in ("ops","credit","cleared","inserted"))
                            and row["post"] == state, "redirect side effect")
            path.append(observations)
            if not outgoing:
                break
            require(all(s == outgoing[0] for s in outgoing), "divergent next state")
            state = outgoing[0]
            item = state[0][0][1]
        runs.append(path)
    return runs


def _traces(stations, entries, runs):
    """Join by the complete state. A common output item alone is insufficient."""
    by_item = defaultdict(list)
    for r in entries:
        by_item[r["debit_id"]].append(r)
    known = {}
    for r in [*entries, *adjacent.report()["entries"]]:
        key = adjacent._key(r), digest(r["before"])
        trace = digest([r[c] for c in kw.COLUMNS])
        require(known.setdefault(key,trace) == trace, "branch evidence disagreement")

    sources, reached = set(), set()
    paths = []
    for start, stages in zip(stations["starts"], runs, strict=True):
        state = start["post"]
        steps = []
        require(len(stages) == 12, "partial chain")
        for pair in stages:
            options = sorted(by_item[state[0][0][1]], key=adjacent._key)
            require(len(options) == len(pair) == 2, "missing choice")
            choices, next_states = [], []
            for ref, values in zip(options,pair,strict=True):
                p, i, j = adjacent._key(ref)
                row = dict(zip(kw.COLUMNS,values,strict=True))
                previous = known.get(((p,i,j),digest(state)))
                require(previous is None or digest(values) == previous, "earlier observation changed")
                selected = [row["checks"][-1],row["groups"][-1]]
                match = selected == [i,j]
                require(row["header"] == [0,4,231] and row["stop"] == "return" and
                        row["checks"].count(selected[0]) == 2, "changed opening")
                if match:
                    next_states.append(row["post"])
                    sources.add((p,i,j))
                else:
                    require(row["post"] == state and not any(row[k] for k in
                            ("ops","cleared","credit","inserted")), "redirect wrote state")
                choices.append(dict(script=p,ordinal=i,group=j,section=ref["section"],
                                    site=stations["sites"][p],status="selected" if match else "redirected",
                                    selected=selected,prior_exact=previous is not None,**row))
            require(next_states and all(post == next_states[0] for post in next_states), "ambiguous handoff")
            steps.append(dict(before=state, post=next_states[0], choices=choices))
            state = next_states[0]
        terminals = [r for r in stations["ends"] if r["before"] == state]
        require(len(terminals) == 1 and terminals[0]["status"] == "service_stop"
                and terminals[0]["stop"] == "_NPC_EventAddPet" and "post" not in terminals[0], "terminal evidence")
        terminal = terminals[0]
        reached.add(adjacent._key(terminal))
        paths.append(dict(start=list(adjacent._key(start)), start_section=start["section"], site=start["site"],
                          before=start["before"], initial=start["post"], steps=steps, terminal=terminal))
    require(len(paths) == len(reached) == 4 and len(sources) == 48, "path coverage")
    return paths


def _package(stations, entries, runs):
    stream = iter(v for path in runs for pair in path for v in pair)
    replayed = _follow(stations["starts"], entries, lambda target, before: next(stream))
    require(next(stream,None) is None and serialize(replayed) == serialize(runs), "different call order")
    paths = _traces(stations,entries,runs)
    steps = [step for p in paths for step in p["steps"]]
    choices = [r for step in steps for r in step["choices"]]
    counts = Counter(r["status"] for r in choices)
    require(counts == dict(selected=71,redirected=25) and len(steps) == 48, "observation counts")
    summary = dict(starts=len(paths), empty_without_flags=sum(not any(p["before"][:3]) for p in paths),
                   stages=len(steps), attempts=len(choices), outcomes=dict(counts),
                   repeated_inputs=sum(r["prior_exact"] for r in choices),
                   exact_terminal_states=len(paths), terminal_services_run=0)
    return dict(schema="stoneage.quest.request-keyword-paths.r1",carrier=CARRIER,
                keywords_blob=kw.BLOB,handoffs_blob=adjacent.BLOB,starts_sha256=digest(stations["starts"]),
                ends_sha256=digest(stations["ends"]), entries_sha256=digest(paths),summary=summary,runs=runs,
                limits=dict(natural_route=False, parallel_rewards=False, npc_work_continuity=False,
                            transfers=False, service_returns=False, player_write=False, release=False)), paths


def collect(root=None):
    stations = endpoints.report()
    entries = kw.report()["entries"]
    if root is not None:
        runs = _follow(stations["starts"],entries,_observer(root,entries))
    else:
        source = _load(NAME,BLOB)
        runs = source["runs"]
    doc, paths = _package(stations,entries,runs)
    require((root is not None or serialize(source) == serialize(doc))
            and git_blob((serialize(doc)+"\n").encode()) == BLOB, "chain evidence changed")
    return doc, paths


def report(root=None):
    doc, entries = collect(root)
    return dict(summary=doc["summary"], entries=entries, limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc, _ = collect(args.root)
    print(serialize(doc if args.root or args.details else doc["summary"]))
