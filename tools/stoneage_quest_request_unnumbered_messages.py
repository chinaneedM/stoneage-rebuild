"""Compare archived REQUEST -1 returns to independent MESSAGE first calls.

An exact comparison requires the same script and all five recorded actor
fields, including physical slot order. A MESSAGE target can select REQUEST.
Joint openings have no return. No interaction or continuous visit is inferred.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_redirect_messages as messages
from tools import stoneage_quest_request_unnumbered_issues as issues
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

PRIMARY = dict(ordinary=1046, alternate=49, flag=107, debit=95)
PRIMARY_SHA256 = "0003309b2bcadcf3e7f77e9153f9ef2c63d442dff02ca476760836b1e9327bfe"


def _credit_inputs(paths):
    for n, r in enumerate(credits.load_report()["entries"]):
        if r["script"] not in paths:
            continue
        require(not r["roster"] and r["preloaded"] is None and r["two_free"] is None,
                "new credit control on REQUEST script")
        state = credits._state(r["input"])
        for tag, free in (("primary", None), ("one_free", 1), ("full", 0)):
            row = r if free is None else r[tag]
            before = _post(state if free is None else credits._pad(state, free))
            delta = [row["ops"], [], row["requested"], row["inserted"], row["post"]]
            if not row["ops"]:
                require(_same(before, row["post"]), "unexplained credit slot change")
                delta = None
            yield "credit", dict(source=credits.NAME, blob=credits.BLOB, trace=digest(row),
                position=["entries", n] if free is None else ["entries", n, tag],
                script=r["script"], target=[r["ordinal"], r["group"]], case=tag, before=before,
                roster=[], selected=row["selected"], physical_selected=row["selected"],
                header=row["header"], stop=row["stop"], early_change=delta)


def _long_inputs(paths):
    # Twelve target groups share four measured addresses on this script.
    doc = _load(long.NAME, long.BLOB)
    _, table = long.index.collect()
    vectors = list(long._vectors(long._targets(table), doc["supplement"]))
    require(digest([[p, i, j, _post(s), m] for p, i, j, s, m in vectors]) == doc["vectors_sha256"],
            "different long MESSAGE trial order")
    for n, ((path, state), raw) in enumerate(zip(long._unique(vectors), long._expand(doc), strict=True)):
        if path not in paths:
            continue
        targets = [[i, j] for p, i, j, s, _ in vectors if p == path and s == state]
        selected, status, _ = long._classify(raw, *targets[0])
        require(len(targets) == 3 and status == "selected", "different overlapping target groups")
        yield "long", dict(source=long.NAME, blob=long.BLOB, trace=digest(raw), position=["indices", n],
            pattern_position=["patterns", doc["indices"][n]], script=path, target=targets[0],
            targets=targets, case="shared", before=_post(state), roster=[], selected=selected,
            physical_selected=selected, header=raw[2], stop=raw[3], early_change=raw[4])


def _owner(w, blocks):
    script = w["script"]
    target = blocks[script, w["target"][0]]
    chosen = w["selected"]
    require(target["raw_type"] == "MESSAGE" and _same(chosen, w["physical_selected"])
            and _same(w["roster"], []) and len(w["before"]) == 5, "different target or actor context")
    actual = None if chosen == [-1, -1] else blocks[script, chosen[0]]
    require((actual is None and w["stop"] == "_rand" and w["header"] is None)
            or (actual is not None and w["stop"] == "return"), "different control boundary")
    return dict(w, target_section=target[messages.SECTION], selected_type=actual["raw_type"] if actual else None,
                selected_section=actual[messages.SECTION] if actual else None,
                selected_number=actual["event_number"] if actual else None)


def _match(r, w):
    require(w["script"] == r["script"] and w["source"] != r["source"] and _same(w["before"], r["post"])
            and w["stop"] == "return" and not w["roster"], "different script, input or boundary")
    if w["selected_type"] == "REQUEST":
        require(w["kind"] == "ordinary" and not r["added"] and _same(r["post"], r["before"])
                and w["selected_section"] == r["section"] and _same(w["selected"], [r["ordinal"], r["group"]])
                and _same(w["header"], r["header"]) and w["early_change"] is None,
                "wrong REQUEST redirection")
    else:
        require(w["selected_type"] == "MESSAGE" and w["target_section"] == w["selected_section"]
                and _same(w["target"], w["selected"]) and _same(w["header"], [0, 4, 231]) and r["added"],
                "unverified MESSAGE selection")
        if w["kind"] == "debit":
            require(_same(r["added"], [[5, r["declared_issue"][0]]])
                    and _same(w["early_change"], [[["remove"]], [5], [], [], r["before"]]),
                    "different opening removal or residual state")
        elif w["kind"] == "flag":
            number = w["selected_number"]
            require(_same(r["post"][1], [number])
                    and _same(w["early_change"], [[["take", number]], [], [], [], r["post"]]),
                    "different active flag or unexpected change")
        else:
            require(w["kind"] == "ordinary" and w["early_change"] is None, "unexpected MESSAGE effect")
    return w


def _compare(r, candidates, primary, joint=False):
    op = r["opening"]
    index = op["position"][1]
    state = op["before"] if joint else r["post"]
    witnesses, comparisons = [], []
    for w in candidates:
        require(w["script"] == r["script"], "foreign MESSAGE candidate")
        differences = [k for k, a, b in zip(messages.FIELDS, state, w["before"], strict=True) if not _same(a, b)]
        if not differences:
            require(not joint, "unreviewed joint input coincidence")
            witnesses.append(_match(r, w))
        else:
            left, right = state[0], w["before"][0]
            reordered = differences == ["slots"] and _same(sorted(n for _, n in left), sorted(n for _, n in right))
            comparisons.append(dict(w, differences=differences, reordered=reordered))
    # Cross-script collisions in the four global collections are exclusions.
    foreign = [{k: w[k] for k in ("source", "blob", "position", "trace", "script", "target", "selected")}
               for _, w in primary if w["script"] != r["script"] and _same(w.get("before"), state)]
    return dict(r, index=index, witnesses=witnesses, comparisons=comparisons, foreign=foreign)


def _join(parent, primary, extra, catalogue):
    require(digest([parent["entries"], parent["joint"]]) == parent["sha256"] == issues.report()["sha256"]
            and Counter(k for k, _ in primary) == PRIMARY and digest(primary) == PRIMARY_SHA256,
            "changed REQUEST receipt or MESSAGE address sequence")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in catalogue}
    paths = {r["script"] for r in parent["entries"]}
    scope = {p: [] for p in paths}
    addresses, covered = set(), set()
    for kind, raw in primary + extra:
        address = raw["source"], tuple(raw["position"])
        require(address not in addresses, "duplicate MESSAGE address")
        addresses.add(address)
        path = raw["script"]
        if path not in scope:
            continue
        scope[path].append(_owner(dict(raw, kind=kind), blocks))
        covered.add((path, raw["target"][0]))
    require(covered == {k for k, b in blocks.items() if k[0] in paths and b["raw_type"] == "MESSAGE"}
            and len(covered) == 51 and Counter(k for k, _ in extra) == dict(credit=15, long=4),
            "missing or different same-script MESSAGE sources")
    rows = [_compare(r, scope[r["script"]], primary) for r in parent["entries"]]
    joint = [_compare(r, scope[r["script"]], primary, True) for r in parent["joint"]]
    return rows, joint


def _summary(rows, joint):
    hits = [w for r in rows for w in r["witnesses"]]
    controls = [w for r in rows for w in r["comparisons"]]
    addresses = {(w["source"], tuple(w["position"])): w for w in hits + controls}
    return dict(groups=len(rows), scripts=len({r["script"] for r in rows}),
                target_sections=len({(w["script"], w["target"][0]) for w in addresses.values()}),
                same_script_addresses=dict(Counter(w["kind"] for w in addresses.values())),
                comparisons=len(hits)+len(controls), exact_groups=sum(bool(r["witnesses"]) for r in rows),
                matches=dict(Counter(w["kind"] for w in hits)), selected=dict(Counter(w["selected_type"] for w in hits)),
                distinct_traces=len({w["trace"] for w in hits}),
                flag_reassertions=sum(w["kind"] == "flag" for w in hits),
                removals_to_original_input=sum(w["kind"] == "debit" for w in hits),
                reordered=sum(w["reordered"] for w in controls), foreign=sum(len(r["foreign"]) for r in rows),
                without_same_script=[r["index"] for r in rows if not r["witnesses"] and not r["comparisons"]],
                joint_openings=len(joint), joint_comparisons=sum(len(r["comparisons"]) for r in joint),
                joint_matches=sum(len(r["witnesses"]) for r in joint))


@cache
def _public():
    parent = issues.report()
    paths = {r["script"] for r in parent["entries"]}
    primary = [*messages._ordinary(), *messages._operations()]
    extra = [*_credit_inputs(paths), *_long_inputs(paths)]
    rows, joint = _join(parent, primary, extra, frozen_catalogue()["source_event_blocks"])
    return serialize(dict(schema="stoneage.quest.request-unnumbered-messages.r1", entries=rows, joint=joint,
                          summary=_summary(rows, joint), sha256=digest([rows, joint]), primary_scope=PRIMARY,
                          sources=dict(issues=parent["sha256"], primary=digest(primary), ordinary=messages.ordinary.BLOB,
                                       alternate=messages.alternates.BLOB, flag=messages.flags.BLOB,
                                       debit=messages.debits.BLOB, credit=credits.BLOB, long=long.BLOB),
                          limits=dict(full_actor=False, continuous_visit=False, joint_reply=False, message_reply=False,
                                      new_observations=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    found = [r for r in doc["entries"] if _same(r["index"], index)]
    require(len(found) == 1, "expected a single-group REQUEST -1 CONDITIONS index")
    return found[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int)
    mode.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.details or args.index is not None else {k: result[k] for k in ("summary", "sha256")}))
