"""Compare both-true REQUEST openings with each single-group control.

Group zero labels the joint input, never the selected group. Replies remain
attached to their own single-group addresses. Field 30 is an independent
input and cannot be inferred from the five actor fields.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_issue_openings as numbered
from tools import stoneage_quest_request_unnumbered_issues as anonymous
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _inputs(refs, groups, doc):
    cases = list(conditions._cases(groups))
    vectors = [[key, g, inv, _post(state), bits] for key, g, inv, state, bits in cases]
    require(digest(vectors) == doc["inputs_sha256"] and digest(groups) == doc["groups_sha256"],
            "changed REQUEST input order")
    sections = {conditions.anon._key(r): r for r in refs if len(groups[conditions.anon._key(r)]) == 2}
    result = {}
    for index, (case, raw) in enumerate(zip(cases, doc["observations"], strict=True)):
        key, g, inv, state, bits = case
        if inv or key not in sections:
            continue
        ref = sections[key]
        selected, stop, header, read, change = raw
        true_groups = [i for i, terms in enumerate(groups[key], 1)
                       if all(conditions._truth(terms, state, bits))]
        require((key, g) not in result and ref["type"] == "REQUEST"
                and _same(true_groups, [g] if g else [1, 2])
                and _same(selected, [ref["ordinal"], true_groups[0]]) and stop == "return"
                and change is None and read is (ref["event_number"] == 2) and read is bool(bits),
                "wrong joint selection, field read or effect")
        result[key, g] = dict(index=index, key=key, script=ref["path"], ordinal=ref["ordinal"],
                              number=ref["event_number"], section=ref["section_sha256"], group=g,
                              before=_post(state), field30=bits if read else None, selected=selected,
                              header=header, true_groups=true_groups, source=conditions.NAME, blob=conditions.BLOB,
                              position=["observations", index], trace=digest(raw))
    require(len(sections) == 11 and len(result) == 33, "different two-group scope")
    return result


def _bind(op, record):
    # Anonymous group-zero entries carry their opening in a nested object.
    view = record.get("opening", record)
    require(all(_same(record[k], op[k]) for k in ("key", "script", "ordinal", "section"))
            and _same(record.get("group", 0), op["group"])
            and _same(record.get("number", -1), op["number"])
            and _same(view.get("field30"), op["field30"])
            and all(_same(view[k], op[k]) for k in
                    ("key", "source", "blob", "position", "trace", "selected", "header", "before")),
            "wrong opening address, group or input")


def _differences(left, right):
    a = [*left["before"], left["field30"]]
    b = [*right["before"], right["field30"]]
    return [name for name, x, y in zip(numbered.FIELDS, a, b, strict=True) if not _same(x, y)]


def _single(joint, op, record, load):
    _bind(op, record)
    require(_same([op["key"], op["section"], op["header"]],
                  [joint["key"], joint["section"], joint["header"]])
            and _same(op["selected"], [joint["ordinal"], op["group"]])
            and op["group"] in (1, 2) and joint["group"] == 0, "unrelated single-group control")
    if op["number"] == -1:
        ref = record
        source, field = ((conditions.anon, "observations") if op["group"] == 1
                         else (conditions, "second_unnumbered"))
        require(ref["source"] == source.NAME and ref["blob"] == source.BLOB
                and _same(ref["position"], [field, op["key"]]), "foreign anonymous reply")
    else:
        require(len(record["issues"]) == 1, "ambiguous issue address")
        ref = record["issues"][0]
    raw = _at(load(ref["source"], ref["blob"]), ref["position"])
    confirmed = [i for i, v in enumerate(raw["replies"], 1) if _same(v, 4)]
    require(len(confirmed) == 1 and raw["stop"] == "return" and digest(raw) == ref["trace"]
            and _same(raw["selected"][0], op["selected"])
            and _same(raw["selected"][confirmed[0]], op["selected"])
            and _same([0, *raw["headers"][0]], op["header"])
            and _same(ref.get("field30"), op["field30"]), "invalid independent confirmation")
    receipt = dict(source=ref["source"], blob=ref["blob"], position=ref["position"], trace=ref["trace"],
                   before=ref["before"], field30=ref.get("field30"), **raw)
    delta = _differences(joint, op)
    receipt["differences"] = _differences(joint, receipt)
    require(len(delta) == 1 and receipt["differences"] and (op["number"] > 0
            or _same(op["before"], receipt["before"])), "joint input mistaken for individual input")
    return dict(**op, differences=delta, receipt=receipt)


def _matrix(joint, singles, terms, matrix):
    """Use the site column as well as the field. Equal cells can occur in both columns."""
    if joint["number"] != 2:
        return []
    site, = (k for k in (21, 22) if branches.PATHS[k] == joint["script"])
    require(_same(joint["before"], _post(Start())) and _same(joint["ordinal"], 2),
            "wrong field matrix target")
    controls = {r["field30"]: r for r in [*singles, joint]}
    result = []
    for bits in branches.FIELD30:
        pos = ["observations", "2", "matrix", str(bits), site-21]
        raw = matrix[str(bits)][site-21]
        selected, header, stop, read = raw
        groups = [i for i, branch in enumerate(terms, 1) if all(conditions._truth(branch, Start(), bits))]
        expected = [[2, groups[0]], [0, 12, 234], "return", True] if groups else [[-1, -1], None, "_rand", True]
        require(_same(raw, expected), "different branch priority or field read")
        control = controls.get(bits)
        if control:
            require(_same([selected, header, groups], [control["selected"], control["header"], control["true_groups"]]),
                    "different independent first window")
        result.append(dict(source=branches.NAME, blob=branches.BLOB, position=pos, trace=digest(raw),
                           field30=bits, field30_read=read, before=_post(Start()), true_groups=groups,
                           selected=selected, header=header, stop=stop,
                           conditions_index=control["index"] if control else None))
    require(len(controls) == 3 and sum(v["conditions_index"] is not None for v in result) == 3,
            "missing independent field control")
    return result


def _join(inputs, groups, parents, matrix):
    keys = {k for k, g in inputs if not g}
    joint, individual = {}, {}
    for doc in parents:
        require(digest([doc["entries"], doc["joint"]]) == doc["sha256"], "changed parent order")
        for row in doc["joint"]:
            require(row["key"] not in joint, "duplicate joint opening")
            joint[row["key"]] = row
        for row in doc["entries"]:
            if row["key"] in keys:
                key = row["key"], row["group"]
                require(key not in individual, "duplicate individual opening")
                individual[key] = row
    require(joint.keys() == keys and individual.keys() == {(k, g) for k in keys for g in (1, 2)},
            "missing group or section")
    load = cache(_load)
    rows = []
    for (key, g), op in inputs.items():
        if g:
            continue
        _bind(op, joint[key])
        singles = [_single(op, inputs[key, j], individual[key, j], load) for j in (1, 2)]
        require(op["trace"] == singles[0]["trace"] != singles[1]["trace"], "unexpected joint first window")
        rows.append(dict(**op, singles=singles, matrix=_matrix(op, singles, groups[key], matrix)))
    return rows


def _summary(rows):
    singles = [r for j in rows for r in j["singles"]]
    cells = [c for j in rows for c in j["matrix"]]
    return dict(joint=len(rows), scripts=len({r["script"] for r in rows}),
                numbered=sum(r["number"] > 0 for r in rows), first_selected=sum(r["selected"][1] == 1 for r in rows),
                joint_traces=len({r["trace"] for r in rows}), singles=len(singles),
                differences=dict(Counter(k for r in singles for k in r["differences"])),
                receipt_addresses=len({(r["receipt"]["source"], serialize(r["receipt"]["position"])) for r in singles}),
                same_joint_reply_inputs=sum(not r["receipt"]["differences"] for r in singles),
                matrix_cells=len(cells), matrix_both=sum(c["true_groups"] == [1, 2] for c in cells),
                matrix_exact=sum(c["conditions_index"] is not None for c in cells),
                matrix_exact_joint=sum(c["conditions_index"] == r["index"] for r in rows for c in r["matrix"]))


@cache
def _public():
    doc = conditions.load_report()
    refs = conditions.request_index()["requests"]
    groups = conditions._resolve(refs, doc["supplements"])
    parents = numbered.report(), anonymous.report()
    matrix = branches.load_report()["observations"]["2"]["matrix"]
    rows = _join(_inputs(refs, groups, doc), groups, parents, matrix)
    return serialize(dict(schema="stoneage.quest.request-joint-openings.r1", entries=rows,
                          sources=dict(conditions=conditions.BLOB, inputs=doc["inputs_sha256"],
                                       numbered=parents[0]["sha256"], anonymous=parents[1]["sha256"],
                                       branches=branches.BLOB),
                          summary=_summary(rows), sha256=digest(rows),
                          limits=dict(joint_reply=False, joint_item_effect=False, shared_trial=False,
                                      all_inputs=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
