"""Attribute the 193 one-term REQUEST contrasts to their actual first selection.

Use the original absolute index even when different predicate trials create
identical actor inputs. Never infer a service reply from a missing selection.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_issue_openings as openings
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
FIELDS = dict(LV="level", SP="field30", ITEM="slots", NOWEV="now", ENDEV="end")


def _address(index, raw):
    return dict(source=conditions.NAME, blob=conditions.BLOB, position=["observations", index], trace=digest(raw))


def _comparison(ref, terms, inv, data, original, groups, blocks):
    idx, state, bits, raw = data
    pos, base, base_bits, control = original
    p, i = ref["path"], ref["ordinal"]
    group = control[0][1]
    before, normal = conditions.anon._post(state), conditions.anon._post(base)
    require(type(inv) is int and 1 <= inv <= len(terms) and type(group) is int
            and _same(control[0], [i, group]) and control[1] == "return" and control[-1] is None
            and ref["section_sha256"] == blocks[p, i][SECTION], "different source or missing positive control")
    term = terms[inv-1]
    contrast = [name for name, a, b in zip(openings.FIELDS, [*before, bits], [*normal, base_bits], strict=True)
                if not _same(a, b)]
    failed = [j for j, v in enumerate(conditions._truth(terms, state, bits), 1) if not v]
    require(contrast == [FIELDS[term[0]]] and failed == [inv]
            and all(conditions._truth(terms, base, base_bits)), "changed multiple predicates or actor fields")
    sel, stop, header, read, early = raw
    require(_same(early, conditions._early(conditions.anon._key(ref), inv, state))
            and read is (ref["event_number"] == 2 and inv != 1), "unexplained early change or field read")
    dest = None
    if _same(sel, [-1, -1]):
        require(stop in ("_rand", "return") and header is None and early is None
                and (stop == "return") == (idx == 180), "unexpected unselected window")
        status = "random_stop" if stop == "_rand" else "empty_return"
    else:
        ordinal, selected_group = sel
        require(type(ordinal) is type(selected_group) is int and ordinal != i and selected_group > 0
                and stop == "return" and (p, ordinal) in blocks, "invalid redirect")
        target = blocks[p, ordinal]
        status = target["raw_type"]
        require(status in ("REQUEST", "MESSAGE", "ACCEPT") and (early is None or status == "MESSAGE"),
                "unreviewed target")
        dest = dict(script=p, ordinal=ordinal, group=selected_group, number=target["event_number"],
                    section=target[SECTION], role=status)
        if status == "REQUEST":
            branches = groups[p+"#"+str(ordinal)]
            active = [j for j, branch in enumerate(branches, 1) if all(conditions._truth(branch, state, bits))]
            require(active and active[0] == selected_group, "wrong redirected condition group")
            dest["satisfied"] = active
    reference = dict(**_address(pos, control), index=pos, before=normal, field30=base_bits, header=control[2])
    return dict(**_address(idx, raw), index=idx, script=p, ordinal=i, group=group, number=ref["event_number"],
                section=ref["section_sha256"], inverted=inv, term=term, changed_field=contrast[0],
                before=before, field30=bits, field30_read=read, selected=sel, stop=stop, header=header,
                early_change=early, status=status, target=dest, reference=reference)


def _audit(refs, groups, blocks, doc):
    cases = list(conditions._cases(groups))
    inputs = [[k, g, j, conditions.anon._post(s), b] for k, g, j, s, b in cases]
    require(digest(inputs) == doc["inputs_sha256"] and digest(groups) == doc["groups_sha256"],
            "different condition inputs")
    owners = {conditions.anon._key(r): r for r in refs}
    repeated, single, trials, joint = defaultdict(list), {}, {}, []
    for i, ((key, group, inv, state, bits), raw) in enumerate(zip(cases, doc["observations"], strict=True)):
        data = (i, state, bits, raw)
        signature = serialize([owners[key]["path"], conditions.anon._post(state), bits])
        repeated[signature].append(i)
        if inv:
            require((key, group, inv) not in trials, "duplicate predicate inversion")
            trials[key, group, inv] = data
        elif group:
            require((key, group) not in single and _same(raw[0], [owners[key]["ordinal"], group]),
                    "different group input")
            single[key, group] = data
        else:
            require(len(groups[key]) == 2 and _same(raw[0], [owners[key]["ordinal"], 1])
                    and raw[-1] is None, "different joint priority")
            joint.append(i)
    expected = {(key, g, j) for key, gs in groups.items()
                for g, terms in enumerate(gs, 1) for j in range(1, len(terms)+1)}
    require(trials.keys() == expected and len(single) == 92 and len(joint) == 11 and len(trials) == 193,
            "missing trial")
    duplicates = [indices for indices in repeated.values() if len(indices) > 1]
    for indices in duplicates:
        scans = [doc["observations"][i] for i in indices]
        require(all(_same(s, scans[0]) for s in scans), "different first selection at identical input")
    rows = [_comparison(owners[k], groups[k][g-1], inv, data, single[k, g], groups, blocks)
            for (k, g, inv), data in trials.items()]
    return rows, duplicates, joint


def _summary(rows):
    return dict(trials=len(rows), inputs=len({serialize([r["script"], r["before"], r["field30"]]) for r in rows}),
                sections=len({(r["script"], r["ordinal"]) for r in rows}),
                groups=len({(r["script"], r["ordinal"], r["group"]) for r in rows}),
                targets=len({(r["script"], r["selected"][0]) for r in rows if r["target"]}),
                statuses=dict(Counter(r["status"] for r in rows)),
                fields={k: dict(Counter(r["status"] for r in rows if r["changed_field"] == k))
                        for k in FIELDS.values()},
                early=[r["index"] for r in rows if r["early_change"] is not None])


@cache
def _public():
    doc = conditions.load_report()
    refs = conditions.request_index()["requests"]
    groups = conditions._resolve(refs, doc["supplements"])
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    rows, shared, joint = _audit(refs, groups, blocks, doc)
    return serialize(dict(schema="stoneage.quest.request-condition-inversions.r1",
                          summary=_summary(rows), entries=rows, equal_inputs=shared, joint_indices=joint,
                          sources=dict(conditions=conditions.BLOB, catalogue=doc["catalogue_blob"],
                                       inputs=doc["inputs_sha256"]), sha256=digest([rows, shared, joint]),
                          limits=dict(random_return=False, replies_inferred=False, player_write=False,
                                      gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is not None:
        found = [r for r in doc["entries"] if _same(r["index"], index)]
        require(len(found) == 1, "expected an absolute single-term contrast index")
        return found[0]
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k: data[k] for k in ("summary", "sha256")}))
