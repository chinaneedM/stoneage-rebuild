"""Compare archived LONG scans to redirected keyword choices and bait controls.

Five equal actor fields do not identify the keyword. Keep a single LONG
address for matching PATHS and HANDOFFS observations. The two other series
have different inputs and do not supply a reply to any of these windows.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_keyword_handoffs as handoffs
from tools import stoneage_quest_request_keyword_paths as paths
from tools import stoneage_quest_request_message_keyword_links as links
from tools import stoneage_quest_request_message_keywords as keywords
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_message_priority as priority
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _direct(scripts, blocks):
    result = {}
    for w in links._inputs(long, scripts):
        if w["selected"] not in w["targets"]:
            continue
        p = w["script"]
        i, j = w["selected"]
        require((p, i, j) not in result and blocks[p, i]["raw_type"] == "MESSAGE"
                and _same(w["header"], [0, 4, 231]), "ambiguous LONG owner")
        result[p, i, j] = dict(w, index=w["position"][1], ordinal=i, group=j, section=blocks[p, i][links.SECTION])
    return result


def _sources(path_doc, histories, adjacent):
    for module, doc, records in ((paths, path_doc, histories), (handoffs, adjacent, adjacent["entries"])):
        require(git_blob((serialize(doc)+"\n").encode()) == module.BLOB and digest(records) == doc["entries_sha256"],
                "changed path or handoff address")
    for i, path in enumerate(histories):
        for j, step in enumerate(path["steps"]):
            for k, choice in enumerate(step["choices"]):
                if choice["status"] == "redirected":
                    raw = path_doc["runs"][i][j][k]
                    require(_same(raw, [choice[c] for c in keywords.COLUMNS]), "wrong path choice")
                    # The enclosing post belongs to the other arm.
                    yield "path", links._ref(paths, ["runs", i, j, k], raw), step["before"], choice
    for n, row in enumerate(adjacent["entries"]):
        if row["status"] == "redirected":
            yield "handoff", links._ref(handoffs, ["entries", n], row), row["before"], row


def _compare(base, target, before, row):
    require(row["script"] == target["script"] == base["script"] and row["status"] == "redirected"
            and _same([row[k] for k in ("ordinal", "group", "section")],
                      [target[k] for k in ("ordinal", "group", "section")])
            and _same(base["selected"], row["selected"]) and row["selected"] != [row["ordinal"], row["group"]]
            and _same(before, base["before"]), "wrong target, selected owner or actor")
    checks, groups = row["checks"], row["groups"]
    extra = None
    if not _same([checks, groups], [base["checks"], base["groups"]]):
        extra = [row["ordinal"], -1]
        require(_same(extra, [0, -1]) and _same(checks, [0, *base["checks"]])
                and _same(groups, [-1, *base["groups"]]), "unexpected keyword scan order")
    require(_same([row[k] for k in ("header", "stop", "ops", "cleared", "credit", "inserted", "post",
                                  "grant", "outer")], [base["header"], "return", [], [], [], [], before, None, 1]),
            "wrong opening effect or post-state")
    return extra


def _controls(target, base, path):
    matches = {}
    for tag, trial in {"primary": target, **target["controls"]}.items():
        if _same(trial["before"], base["before"]):
            ref = target["trials"][tag]
            require(ref["trace"] == path["trace"] and ref["selected_section"] == base["section"]
                    and _same(ref["selected"], base["selected"]), "inconsistent keyword control")
            matches[tag] = ref
    require(set(matches) == ({"with17", "with17_empty"} if path["extra_check"] is None else set()),
            "wrong prior observation overlap")
    return matches


def _join(direct, targets, sources):
    rows = {}
    for kind, address, before, row in sources:
        p = row["script"]
        key = (p, *row["selected"])
        require(p in targets and key in direct, "unverified LONG selection")
        base, target = direct[key], targets[p]
        extra = _compare(base, target, before, row)
        values = [row[c] for c in keywords.COLUMNS]
        ref = dict(address, observation_trace=digest(values), before=before, extra_check=extra,
                   **dict(zip(keywords.COLUMNS, values, strict=True)))
        item = rows.setdefault(key, dict(base, keyword_target=[target["ordinal"], target["group"]],
                                         keyword_section=target["section"], path=None, handoff=None))
        require(item[kind] is None, "repeated source for one LONG selection")
        if kind == "path":
            require(ref["trace"] == ref["observation_trace"], "wrong path trace")
            ref["prior_exact"] = row["prior_exact"]
            item["controls"] = _controls(target, base, ref)
        else:
            require(ref["trace"] == digest(row)
                    and row["relation"] == ("without_17" if extra else "carried_17"), "wrong adjacent origin")
            ref.update(relation=row["relation"], upstream=row["upstream"], upstream_section=row["upstream_section"])
        item[kind] = ref
    ordered = sorted(rows.values(), key=lambda r: r["index"])
    for r in ordered:
        path, handoff = r["path"], r["handoff"]
        require(path and path["prior_exact"] is bool(handoff) and
                (not handoff or path["observation_trace"] == handoff["observation_trace"]), "wrong reused observation")
    require(len(ordered) == 25 and len({r["index"] for r in ordered}) == 25
            and [r["index"] for r in ordered if not r["handoff"]] == [133, 454, 467], "partial path coverage")
    return ordered


def _repeats(doc, base):
    states = [_post(s) for s in conditions.visits()]
    require(digest(states) == doc["repeat_inputs"] and conditions.BAIT.rsplit("#", 1)[0] == base["script"],
            "wrong repeat inputs")
    conditions._verify_visits(doc["repeat_openings"])
    result = []
    for n, (state, raw) in enumerate(zip(states, doc["repeat_openings"], strict=True)):
        selected, stop, header, _, delta = raw
        if selected != base["selected"]:
            continue
        require(delta is None and header == base["header"] and stop == base["stop"], "unrelated repeat")
        result.append(dict(**links._ref(conditions, ["repeat_openings", n], raw), before=state,
                           selected=selected, stop=stop, header=header, long=base,
                           differences=links._differences(state, base["before"])))
    require([(r["position"][1], r["differences"]) for r in result] ==
            [(22, ["level"]), (23, ["slots", "level"])], "repeat level or slot order")
    return result


def _masks(direct, offers, doc, controls):
    _, prior = long.index._sources(frozen_catalogue())
    cases = [[j, m, _post(s), g] for j, m, s, g in priority._cases(priority._groups(prior))]
    require(digest(cases) == doc["inputs_sha256"] and digest(controls) == doc["controls_sha256"],
            "changed priority ordering")
    minus = links._load(positions.openings.NAME, positions.openings.BLOB)
    script, ordinal = priority.BAIT
    selected = [r for r in offers if r["script"] == script and r["status"] == "selected"]
    by_group = {tuple(r["selected"]): r for r in selected}
    require(len(by_group) == len(selected) == 21, "ambiguous MINUS target")
    results, baselines = [], {}
    for n, (case, control, raw) in enumerate(zip(cases, controls, doc["observations"], strict=True)):
        j, mask, state, matches = case
        base = direct[script, ordinal, j]
        checks, groups, header = raw
        address = links._ref(priority, ["observations", n], raw)
        require(_same([control["base_group"], control["mask"], control["matching_groups"]], [j, mask, matches])
                and _same([checks[-1], groups[-1]], control["selected"]) and control["section"] == base["section"]
                and _same(header, control["header"]), "priority selection mismatch")
        if not mask:
            require(_same(state, base["before"]) and _same(raw, [base["checks"], base["groups"], base["header"]]),
                    "priority baseline mismatch")
            baselines[j] = dict(address, long=base)
            continue
        offer = by_group[tuple(control["selected"])]
        scan = minus["scans"][offer["index"]]
        # MINUS stores one ordinal sequence and the final group only.
        require(digest(scan) == offer["trace"] and _same(checks, scan[0]*2)
                and _same([groups[-1], header], scan[1:3]), "different MINUS scan")
        diff = links._differences(state, offer["before"])
        require(diff == ["slots"] and offer["selected_type"] == "ACCEPT" and offer["selected_number"] == -1
                and offer["section"] == control["selected_section"] and _same(offer["header"], header)
                and _same([offer["ordinal"], offer["group"]], control["selected"]), "different MINUS selection")
        results.append(dict(control, **address, before=state, differences=diff, baseline=baselines[j], minus=offer))
    require(len(baselines) == 4 and len(results) == 12 and len({r["minus"]["index"] for r in results}) == 8,
            "priority control coverage")
    return results


@cache
def _public():
    previous, offers = links.report(), positions.report()
    targets = {r["script"]: r for r in previous["entries"]}
    blocks, _ = long.index._sources(frozen_catalogue())
    direct = _direct(set(targets) | {priority.BAIT[0]}, blocks)
    rows = _join(direct, targets, _sources(*paths.collect(), handoffs.report()))
    repeats = _repeats(conditions.load_report(), direct[priority.BAIT + (1,)])
    doc, _, controls = priority.collect()
    masks = _masks(direct, offers["entries"], doc, controls)
    observations = [(kind, r[kind]) for r in rows for kind in ("path", "handoff") if r[kind]]
    extra = Counter(k for k, w in observations if w["extra_check"])
    require(extra == dict(path=13, handoff=11), "unexpected scan coverage")
    summary = dict(long_addresses=len(rows), keyword_addresses=len(observations),
                   paired=sum(bool(r["handoff"]) for r in rows), prior_controls=sum(bool(r["controls"]) for r in rows),
                   extra_by_source=dict(extra), extra_checks=sum(extra.values()), equal_scans=len(observations)-sum(extra.values()),
                   repeat_addresses=len(repeats), masks=len(masks), minus_addresses=len({r["minus"]["index"] for r in masks}))
    return serialize(dict(schema="stoneage.quest.request-long-message-checks.r1", entries=rows, repeats=repeats,
                          masks=masks, summary=summary, sha256=digest([rows, repeats, masks]),
                          sources=dict(long=long.BLOB, paths=paths.BLOB, handoffs=handoffs.BLOB,
                                       links=previous["sha256"], conditions=conditions.BLOB,
                                       priority=priority.BLOB, minus=offers["sha256"]),
                          limits=dict(new_long_hits=False, same_trigger=False, reply=False, continuous_visit=False,
                                      keyword_export=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    for r in doc["entries"]:
        if type(index) is int and index == r["index"]:
            return r
    raise ValueError("expected a LONG index with a redirected keyword observation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.index is not None else {k: result[k] for k in ("summary", "sha256")}))
