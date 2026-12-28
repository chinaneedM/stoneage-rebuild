"""Audit MESSAGE-FLAGS by trial address, including skipped and repeated checks.

The catalogue can omit a number. Negative operands and absent operands
remain distinct. An interrupted snapshot supplies no returned actor. Keep
the six credit redirects separate for comparison to the item archive.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_competing_groups as requests
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_other_cancellations as offers
from tools import stoneage_quest_request_redirect_messages as messages
from tools import stoneage_quest_request_unselected_controls as stops
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
ADDRESS = ("source", "blob", "position", "trace")


def _passes(raw, script, end):
    """Retain the order in each scan. The two recorded lengths can differ."""
    checks, groups = raw["checks"], raw["groups"]
    hits = [i for i, group in enumerate(groups) if group != -1]
    returned = raw["stop"] == "return"
    require(len(checks) == len(groups) and len(hits) == (2 if returned else 0)
            and (returned or raw["stop"] == "_rand" and raw["header"] is None), "different check boundary")
    selected = raw["selected"]
    if returned:
        require(hits[-1] == len(checks)-1 and all(
            type(groups[i]) is int and groups[i] > 0 and _same([checks[i], groups[i]], selected) for i in hits),
            "different selection between scans")
    else:
        require(_same(selected, [-1, -1] if checks else None), "wrong empty or interrupted selection")
    scans, start = [], 0
    for n, last in enumerate(hits or [len(checks)-1]):
        # In this archive only the second scan on garunaev6 includes
        # the missing-number section. Its recorded result remains -1.
        expected = [i for i, b in sorted(script.items()) if (not returned or i <= selected[0])
                    and b["event_number"] not in end and (n == 1 or b["event_number"] is not None)]
        actual = checks[start:last+1]
        results = groups[start:last+1]
        require(_same(expected, actual) and _same(results, [-1]*(len(actual)-int(returned))
                + ([selected[1]] if returned else [])), "wrong ordinal order or group checks")
        if actual:
            scans.append(dict(checks=actual, groups=results))
        start = last+1
    return scans


def _reads(raw, before, chosen):
    reads = raw["reads"]
    for kind, number, value in reads:
        require(kind in ("now", "end") and type(number) is int and (number > 0 or number == -1)
                and _same(value, int(number in before[1 if kind == "now" else 2])), "wrong recorded flag read")
    if not chosen:
        return None
    half = len(reads)//2
    extra = ["now", chosen["event_number"], 0] if chosen["raw_type"] == "REQUEST" else None
    require(_same(reads, reads[:half] + ([extra] if extra else []) + reads[:half]),
            "different repeated reads or middle operand")
    return extra


def _entry(i, trial, raw, effect, table, inputs):
    (path, ordinal), tag, state, party = trial
    script = table[path]
    target = script[ordinal]
    number = target["event_number"]
    before = _post(state)
    require(target["raw_type"] == "MESSAGE" and _same(target["event_number_literals"],
            [] if number is None else [number]) and _same([ordinal, 1], [effect["ordinal"], effect["group"]])
            and effect["section"] == target[SECTION] and effect["script"] == path and effect["case"] == tag
            and all(_same(effect[k], raw[k]) for k in ("selected", "header", "stop")), "wrong MESSAGE target")
    scans = _passes(raw, script, before[2])
    returned = raw["stop"] == "return"
    chosen = script[raw["selected"][0]] if returned else None
    middle = _reads(raw, before, chosen)
    direct = _same(raw["selected"], [ordinal, 1])
    kind = effect["effect"]
    calls = raw["ops"]
    active = [n for n in raw["post"][1] if n not in before[1]]
    if direct:
        require(type(number) is int and number > 0 and _same(calls, [["take", number]])
                and (kind == "activated" if number not in before[1] else kind == "reasserted")
                and (number in before[1] or (path, ordinal) == flags.SEVEN and tag == "base")
                and _same(active, [] if number in before[1] else [number])
                and _same(raw["post"], [before[0], before[1]+active, *before[2:]]), "wrong take or state delta")
    elif kind == "redirect_credit":
        require(returned and chosen["raw_type"] == "MESSAGE" and _same(calls, [["create"], ["insert"]])
                and _same(raw["post"][1:], before[1:]), "different credit redirect")
    else:
        require(kind == ("redirect" if returned else "random_stop") and _same(raw["post"], before)
                and not calls, "unrecorded mutation or return")
    require(kind == "redirect_credit" or not raw["requested"] and not raw["inserted"], "different item source")
    if number is None:
        require((path, ordinal) == flags.index.MISSING and tag == "base" and kind == "random_stop"
                and all(ordinal not in scan["checks"] for scan in scans), "assigned missing number")
    result = dict(**effect, index=i, number=number, target=[ordinal, 1], target_section=target[SECTION],
                  source=flags.NAME, blob=flags.BLOB, position=["observations", i], trace=digest(raw),
                  input_position=["inputs", inputs[path, ordinal]], before=before, roster=party,
                  selected_type=chosen["raw_type"] if chosen else None,
                  selected_number=chosen["event_number"] if chosen else None,
                  selected_section=chosen[SECTION] if chosen else None,
                  passes=scans, reads=raw["reads"], middle_read=middle, roster_reads=raw["roster_reads"],
                  ops=calls, requested=raw["requested"], inserted=raw["inserted"],
                  early_change=[calls, [], raw["requested"], raw["inserted"], raw["post"]] if calls else None,
                  **({"post": raw["post"], "active_added": active} if returned else {"snapshot": raw["post"]}))
    return result


def _rows(doc, refs, catalogue):
    table = defaultdict(dict)
    for b in catalogue:
        table[b["script_path"]][b["script_block_ordinal"]] = b
    inputs = {key: i for i, key in enumerate(refs)}
    require(digest(list(refs)) == doc["keys_sha256"] and all(_same(ref["number"],
            table[p][i]["event_number"]) for (p, i), ref in refs.items()), "changed input order or number")
    trials = flags._cases(refs, doc["inputs"])
    raw = doc["observations"]
    prior = list(flags._entries(refs, doc["inputs"], raw))
    require(len(raw) == 107 and digest(prior) == doc["entries_sha256"], "changed flag trial scope")
    entries, credits = [], []
    for i, (trial, row, effect) in enumerate(zip(trials, raw, prior, strict=True)):
        result = _entry(i, trial, row, effect, table, inputs)
        (credits if result["effect"] == "redirect_credit" else entries).append(result)
    require([r["index"] for r in credits] == [82, 88, 94, 100, 103, 106], "changed credit positions")
    return entries, credits


def _previous(rows, controls):
    """Point to existing control comparisons. Multiple controls can cite the same flag scan."""
    prior = defaultdict(list)
    by_index = {r["index"]: r for r in rows}
    for c in controls:
        for relation in ("matches", "different_roster"):
            for witness in c[relation]:
                if witness["source"] != flags.NAME:
                    continue
                i = witness["position"][1]
                row = by_index[i]
                require(row["effect"] == "random_stop" and row["script"] == c["script"]
                        and _same(c["before"], row["before"]) and bool(row["roster"]) == (relation == "different_roster")
                        and all(_same(witness[k], row[k]) for k in (*ADDRESS, "before", "roster", "reads", "stop")),
                        "different stop comparison")
                prior[i].append(dict(index=c["index"], relation=relation))
    for row in rows:
        if row["effect"] == "random_stop":
            row["prior_controls"] = prior[row["index"]]


def _redirects(rows, ordinary, numbered, cancellations):
    """Compare independent first windows only. A shared pattern is not a shared address."""
    sites = defaultdict(list)
    for kind, collection in (("MESSAGE", ordinary), ("REQUEST", numbered), ("ACCEPT", cancellations)):
        for witness in collection:
            if witness["selected"] is not None:
                sites[kind, witness["script"], *witness["selected"]].append(witness)
    for row in rows:
        if row["effect"] != "redirect":
            continue
        key = row["selected_type"], row["script"], *row["selected"]
        refs = []
        for witness in sites[key]:
            require(_same(row["header"], witness["header"]) and witness["stop"] == "return"
                    and not witness.get("roster") and not row["roster"] and not witness.get("field30_read")
                    and witness.get("early_change") is None, "different independent first window")
            diff = [k for k, a, b in zip(messages.FIELDS, row["before"], witness["before"], strict=True)
                    if not _same(a, b)]
            refs.append(dict(**{k: witness[k] for k in ADDRESS}, differences=diff,
                             **{k: witness[k] for k in ("pattern_position", "target") if k in witness}))
        require(refs, "no comparison at selected section")
        row["comparisons"] = refs


def _summary(entries, credits):
    halted = [r for r in entries if r["effect"] == "random_stop"]
    redirects = [r for r in entries if r["effect"] == "redirect"]
    reads = [read for r in entries for read in r["reads"]]
    return dict(observations=len(entries)+len(credits), reviewed=len(entries), credit_redirects=len(credits),
                effects=dict(Counter(r["effect"] for r in entries)),
                silent_takes=sum(bool(r["ops"]) and r["header"] is None for r in entries),
                reads=len(reads), read_fields=dict(Counter(r[0] for r in reads)), negative_reads=sum(r[1] == -1 for r in reads),
                request_middle_reads=sum(bool(r["middle_read"]) for r in entries),
                two_scans=sum(len(r["passes"]) == 2 for r in entries),
                distinct_stop_inputs=len({digest([r["script"], r["before"], r["roster"]]) for r in halted}),
                distinct_stop_traces=len({r["trace"] for r in halted}),
                stop_reads=sum(len(r["reads"]) for r in halted),
                target_checked_at_stop=sum(any(r["ordinal"] in p["checks"] for p in r["passes"]) for r in halted),
                prior_stop_addresses=sum(bool(r["prior_controls"]) for r in halted),
                redirects=dict(Counter(r["selected_type"] for r in redirects)),
                same_redirect_inputs=sum(any(not c["differences"] for c in r["comparisons"]) for r in redirects))


@cache
def _public():
    entries, credits = _rows(flags.collect(), flags._targets(), frozen_catalogue()["source_event_blocks"])
    controls, request, other = stops.report(), requests.report(), offers.report()
    _previous(entries, controls["entries"])
    ordinary = [r for kind, r in messages._ordinary() if kind == "ordinary"]
    _redirects(entries, ordinary, request["entries"], other["entries"])
    return serialize(dict(schema="stoneage.quest.request-message-flag-effects.r1", entries=entries, credits=credits,
                          summary=_summary(entries, credits), sha256=digest([entries, credits]),
                          sources=dict(flags=flags.BLOB, stops=controls["sha256"], ordinary=messages.ordinary.BLOB,
                                       requests=request["sha256"], cancellations=other["sha256"]),
                          limits=dict(missing_number_repaired=False, stop_return=False, new_replies=False,
                                      continuous_visit=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    hits = [r for r in doc["entries"]+doc["credits"] if _same(r["index"], index)]
    require(len(hits) == 1, "expected a MESSAGE-FLAGS observation index")
    return hits[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k: data[k] for k in ("summary", "sha256")}))
