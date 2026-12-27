"""Compare recorded reply variants only within one opening and one full input.

Only the 23 off-station openings with comparisons are in scope. No calls,
effects, outcomes or read logs are generated for the missing target replies.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_reply_gaps as gaps
from tools import stoneage_quest_request_reply_reads as reads
from tools import stoneage_quest_request_reply_sources as sources
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "59bf228ccf4b136d215b18566a6b7ee5a1426f35acfd986b3b41c487c246799a"


def _source(e, c, sample):
    path, module, pos, before, field, row, label = sample
    require(_same([path, module.NAME, module.BLOB, pos, digest(row), label, gaps._category(label)],
                  [e["script"], c["source"], c["blob"], c["position"], c["trace"], c["control"], c["category"]])
            and _same(row["selected"][0], [e["ordinal"], e["group"]])
            and _same(gaps._header(row), e["header"]) and row["stop"] == "return", "different reply identity")
    delta = gaps._difference(e, before, field)
    require(c["kind"] == "record" and delta["differences"] and _same(delta, {k: c[k] for k in delta}),
            "different input")
    require(set(row) == reads.COMPACT_KEYS and type(row["decline"]) is bool
            and _same([row["selected"], row["headers"], row["replies"]],
                      [c["selections"], c["headers"], c["replies"]]), "different reply sequence")
    return [*before, field], row


def _normal(e, c, state, row, debit):
    if len(row["requested"]) == len(row["inserted"]):
        reads._effects(state[:5], row, debit)
        return "effect" if row["changes"] else "unchanged"
    # The compact list of insertions records successes. In the one-free-slot
    # trial, two insertion calls were made but only the first item was added.
    require(e["index"] == 15 and c["source"] == sources.jaruga.NAME
            and _same(c["position"], ["observations", "controls", "4_space_1"])
            and _same([slot for slot, _ in state[0]], list(range(5, 19)))
            and not row["cleared"] and _same(row["requested"], [2467, 2484])
            and _same(row["inserted"], [19])
            and _same(row["changes"], [[2, [["create"], ["insert"]]*2 + [["clear", 18], ["finish", 18]]]])
            and _same(row["post"], [[*state[0], [19, 2467]], [], [18, 19], *state[3:5]]),
            "unverified capacity shortfall")
    return "one_free_slot"


def _fault(label, state, normal, row):
    kind, _, suffix = label.partition("_")
    require(kind in ("factory", "insert") and label in (kind, kind+"_1", kind+"_2"), "unexpected failed operation")
    attempt = int(suffix or 1)
    require(1 <= attempt <= len(normal["inserted"]) == len(normal["requested"])
            and len(normal["changes"]) == 1
            and all(_same(row[k], normal[k]) for k in ("headers", "replies", "selected", "stop", "cleared"))
            and _same(row["requested"], normal["requested"][:attempt])
            and _same(row["inserted"], normal["inserted"][:attempt-1]), "different failure prefix")
    (phase, normal_ops), = normal["changes"]
    writes = [op for op in normal_ops if op[0] not in ("remove", "create", "insert")]
    prefix = [["remove"]]*len(row["cleared"]) + [["create"], ["insert"]]*(attempt-1) + [["create"]]
    if kind == "insert":
        prefix.append(["insert"])
    require(_same(row["changes"], [[phase, prefix + writes]]), "different failed operation or flag write")
    absent = normal["inserted"][attempt-1:]
    kept = [pair for pair in normal["post"][0] if pair[0] not in absent]
    require(_same(row["post"], [kept, *normal["post"][1:]]), "different result after failed grant")
    return dict(failure=kind, attempt=attempt, phase=phase, missing_slots=absent,
                not_attempted=normal["requested"][attempt:], new_end=sorted(set(row["post"][2])-set(state[2])),
                field17_changed=state[4] != row["post"][4])


def _drift_cases():
    transfer, pair = sources.routes.transfer, sources.routes.interlock
    for check in transfer.checks():
        if check.drift and check.path == transfer.PATHS[2]:
            yield sources.routes.NAME, ("observation", "transfer", "controls", check.tag), check
    for group in pair.checks():
        for check in group:
            if check.drift and check.path == pair.FIRST:
                yield sources.routes.NAME, ("observation", "interlock", "controls", check.tag), check
    for check in sources.relay.controls():
        if check.drift and check.path == sources.relay.TO:
            yield sources.relay.NAME, ("observation", "controls", check.tag), check


def _drift(e, check, state, normal, row, debit):
    phase, ids = check.drift
    if check.tag.startswith(("42-removed-", "42-double-", "2-pass-lost-")):
        require(str(phase) == check.tag.rsplit("-", 1)[1], "wrong reply for tagged replacement")
    require(check.path == e["script"] and not check.fault and _same(state, [*sources._post(check.start), None])
            and type(phase) is int and 1 <= phase <= len(row["replies"])
            and len(row["selected"]) == len(row["replies"]) + 1
            and all(type(item) is int for item in ids)
            and _same(row["replies"], normal["replies"]) and _same(row["headers"], normal["headers"])
            and not row["decline"] and normal["decline"]
            and _same(row["selected"][:phase], normal["selected"][:phase]), "different pre-change history")
    # The replacement is the test input immediately before the named reply.
    # It must not appear in the list of removals attributed to the callback.
    replacement = [[slot, item] for slot, item in enumerate(ids, 5)]
    after = row["selected"][phase]
    require(after is not None, "missing post-change selection")
    changed = not _same(after, row["selected"][0])
    require(all(_same(s, after) for s in row["selected"][phase:])
            and (not row["changes"] if changed else row["changes"] and row["changes"][0][0] == len(row["replies"])),
            "unverified reselection or effect")
    effects = reads._effects([replacement, *state[1:5]], row, debit)
    return dict(replace_before_reply=phase, replacement=replacement, selected=after,
                reselection=changed, lost=_same(after, [-1, -1]), removed=effects["removed"])


def _history(group, controls, row):
    """Bind one uninterrupted 41 failure chain. Never continue a 42 failure."""
    labels = [c.tag for c in group]
    fault = group[0].fault
    require(fault in ("factory", "insert") and labels == [f"{name}-{fault}" for name in
            ("41", "reissue", "retry", "finish")] and [c.fault for c in group] == [fault, fault, None, None],
            "foreign retry group")
    failed = [["create"]] + ([["insert"]] if fault == "insert" else [])
    require(_same(sources._post(group[0].start), [[], [41, 42], [4], 1, 20])
            and _same(controls[labels[0]]["changes"],
                      [[2, failed + [["clear", 41], ["finish", 41], ["field17", 21]]]])
            and _same(controls[labels[1]]["changes"], [[2, failed]])
            and _same(controls[labels[2]]["changes"], [[2, [["create"], ["insert"]]]]),
            "different retry operations")
    evidence = []
    pair = sources.routes.interlock
    for i, check in enumerate(group):
        current = controls[check.tag]
        ordinal = (3, 2, 2, 0)[i]
        require(check.path == (pair.FIRST if i == 3 else pair.THIRD) and check.drift is None
                and _same(check.option, 4) and current["decline"] is False
                and _same(current["selected"], [[ordinal, 1]]*3)
                and _same(current["headers"], [[12, 235], [1, 430]])
                and _same(current["replies"], [4, 1]), "wrong retry branch")
        require(current["stop"] == "return" and _same(current["requested"], [2735 if i == 3 else 2736])
                and _same(current["cleared"], [5] if i == 3 else []) and (not i or _same(
            controls[group[i-1].tag]["post"], sources._post(check.start))), "disconnected retry")
        evidence.append(dict(position=["observation", "interlock", "controls", check.tag],
                             trace=digest(current), before=sources._post(check.start),
                             requested=current["requested"], inserted=current["inserted"], post=current["post"]))
    require(_same(controls[labels[-1]], row) and _same([r["inserted"] for r in evidence], [[], [], [5], [5]])
            and _same(evidence[2]["post"][0], [[5, 2736]]) and _same(evidence[3]["post"][0], [[5, 2735]]),
            "unverified retry handoff")
    return evidence


def _key(c):
    return c["source"], tuple(c["position"])


def _audit(entries):
    selected = [_key(c) for e in entries for c in e["comparisons"]]
    wanted = set(selected)
    require(len(wanted) == len(selected), "duplicate comparison position")
    samples = {}
    for sample in sources.observations():
        key = sample[1].NAME, tuple(sample[2])
        if key in wanted:
            require(key not in samples, "duplicate original position")
            samples[key] = sample
    require(samples.keys() == wanted, "missing source position")
    drifts = {(s, p): check for s, p, check in _drift_cases()}
    controls = sources.routes.load_report()["observation"]["interlock"]["controls"]
    chains = {g[-1].tag: g for g in sources.routes.interlock.checks() if len(g) == 4}
    debits = reads.debit.by_section()
    for e in entries:
        require("site" not in e and not e["witnesses"] and e["status"] == "opening_only",
                "review input status")
        debit = debits.get((e["script"], e["ordinal"]))
        require(not debit or debit["section"] == e["section"], "different debit section")
        records = [(c, *_source(e, c, samples[_key(c)])) for c in e["comparisons"]]
        # Use positions in this opening's array. Equal traces do not imply
        # equal states, and identical observations can have distinct origins.
        groups = defaultdict(list)
        for i, (c, state, row) in enumerate(records):
            if c["category"] == "ordinary":
                groups[serialize(state)].append(i)
        positions = []
        for c, state, row in records:
            kind = c["category"]
            contact = {k: c[k] for k in ("source", "blob", "position", "trace", "category", "control")}
            contact.update(before=state, **{k: row[k] for k in
                           ("decline", "changes", "cleared", "requested", "inserted", "post")})
            if kind == "ordinary":
                contact.update(nearest=len(c["differences"]) == e["min_ordinary_fields"],
                               ordinary_status=_normal(e, c, state, row, debit))
            else:
                indices = groups.get(serialize(state))
                require(indices, "no ordinary reply at same input")
                normal = records[indices[0]][2]
                require(all(_same(normal, records[i][2]) for i in indices), "ambiguous ordinary observation")
                contact.update(baselines=indices, different_decline=row["decline"] != normal["decline"])
                if kind == "fault":
                    contact["detail"] = _fault(c["control"], state, normal, row)
                elif kind == "drift":
                    require(_key(c) in drifts, "missing replacement input")
                    contact["detail"] = _drift(e, drifts[_key(c)], state, normal, row, debit)
                else:
                    tag = c["position"][-1]
                    require(kind == "retry" and c["source"] == sources.routes.NAME and tag in chains
                            and _same(dict(row, decline=normal["decline"]), normal), "unbound retry result")
                    history = _history(chains[tag], controls, row)
                    require(_same(history[-1]["position"], c["position"]), "wrong retry position")
                    contact["history"] = history
            positions.append(contact)
        yield dict(target_before=[*e["before"], e["field30"]], positions=positions, **{k: e[k] for k in
                   ("index", "number", "script", "ordinal", "group", "header", "section", "status")})


def _summary(rows):
    items = [(e, c) for e in rows for c in e["positions"]]
    normal = [c for _, c in items if c["category"] == "ordinary"]
    faults = [(e, c) for e, c in items if c["category"] == "fault"]
    drifts = [c["detail"] for _, c in items if c["category"] == "drift"]
    return dict(inputs=len(rows), positions=len(items), nearest=sum(c["nearest"] for c in normal),
                by_category=dict(Counter(c["category"] for _, c in items)),
                ordinary=dict(Counter(c["ordinary_status"] for c in normal)),
                fault=dict(by_operation=dict(Counter(c["detail"]["failure"] for _, c in faults)),
                           distinct_inputs=len({(e["index"], serialize(c["before"])) for e, c in faults}),
                           matched_positions=len({(e["index"], i) for e, c in faults for i in c["baselines"]}),
                           links=sum(len(c["baselines"]) for _, c in faults),
                           different_decline=sum(c["different_decline"] for _, c in faults),
                           with_removals=sum(bool(c["cleared"]) for _, c in faults),
                           cleared_slots=sum(len(c["cleared"]) for _, c in faults),
                           missing_inserts=sum(len(c["detail"]["missing_slots"]) for _, c in faults),
                           not_attempted=sum(len(c["detail"]["not_attempted"]) for _, c in faults),
                           with_inserts=sum(bool(c["inserted"]) for _, c in faults),
                           own_end_added=sum(e["number"] in c["detail"]["new_end"] for e, c in faults),
                           end_flags_added=sum(len(c["detail"]["new_end"]) for _, c in faults),
                           field17_changed=sum(c["detail"]["field17_changed"] for _, c in faults)),
                drift=dict(by_reply=dict(Counter(str(d["replace_before_reply"]) for d in drifts)),
                           switched=sum(d["reselection"] and not d["lost"] for d in drifts),
                           lost=sum(d["lost"] for d in drifts),
                           with_removals=sum(bool(d["removed"]) for d in drifts)))


@cache
def _public():
    entries = [e for e in gaps.report()["entries"] if "site" not in e and e["comparisons"]]
    rows = list(_audit(entries))
    fingerprint = digest(rows)
    require(fingerprint == ROWS_SHA256, "different reply variants or source bindings")
    return serialize(dict(schema="stoneage.quest.request-reply-variants.r1", entries=rows,
                          sha256=fingerprint, summary=_summary(rows), replies_sha256=gaps.ROWS_SHA256,
                          limits=dict(fresh_calls=False, proves_equivalence=False, player_write=False)))


def report(*, index=None, number=None):
    require(index is None or number is None, "select one scope")
    doc = json.loads(_public())
    if index is None and number is None:
        return doc
    rows = [e for e in doc["entries"] if _same(index, e["index"]) or _same(number, e["number"])]
    require(rows, "no comparable off-station reply")
    doc.update(scope_sha256=doc["sha256"], entries=rows, sha256=digest(rows), summary=_summary(rows))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int, help="zero-based opening index")
    mode.add_argument("--number", type=int, help="request number")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = report(index=args.index, number=args.number)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or args.index is not None or args.number is not None
                    else result["summary"]))
