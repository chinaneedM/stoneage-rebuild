"""Compare inverted REQUEST controls with independently addressed MESSAGE openings.

Index by the actual selected script, section and group. Keep the intended
target too, including ordinary trials that reached a different section.
The comparison covers recorded numeric inputs only. It stops at the opening.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_message_alternates as alternates
from tools import stoneage_quest_request_message_debits as debits
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_message_openings as ordinary
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
FIELDS = ("slots", "now", "end", "level", "field17")
SPECIAL = "STONEAGE-QUEST-REQUEST-MESSAGE-SPECIAL-20261226.json"
SPECIAL_BLOB = "079745924ab6dbf3e54ea72412bb32388853a584"


def _controls(refs, doc, blocks):
    groups = conditions._resolve(refs, doc["supplements"])
    trials = [[k, j, i, _post(s), bits] for k, j, i, s, bits in conditions._cases(groups)]
    require(digest(trials) == doc["inputs_sha256"] and digest(groups) == doc["groups_sha256"]
            and len(trials) == 296 and sum(t[2] > 0 for t in trials) == 193, "different REQUEST controls")
    requests = {conditions.anon._key(r): r for r in refs}
    for index, (trial, raw) in enumerate(zip(trials, doc["observations"], strict=True)):
        key, group, inverted, before, bits = trial
        selected, stop, header, read, change = raw
        if not inverted or _same(selected, [-1, -1]):
            continue
        r = requests[key]
        script = r["path"]
        ordinal, chosen = selected
        require(type(ordinal) is type(chosen) is int and chosen > 0 and (script, ordinal) in blocks
                and ordinal != r["ordinal"], "unknown selection")
        owner = blocks[script, ordinal]
        if owner["raw_type"] != "MESSAGE":
            continue
        require(r["type"] == "REQUEST" and r["section_sha256"] == blocks[script, r["ordinal"]][SECTION]
                and stop == "return" and read is False and _same(bits, 0), "different opening scope")
        yield dict(index=index, source=conditions.NAME, blob=conditions.BLOB, position=["observations", index],
                   trace=digest(raw), script=script, ordinal=ordinal, group=chosen, section=owner[SECTION],
                   number=owner["event_number"], selected=selected, before=before, field30_read=read,
                   header=header, stop=stop, early_change=change, request=dict(
                       key=key, ordinal=r["ordinal"], section=r["section_sha256"], number=r["event_number"],
                       group=group, inverted=inverted, field=groups[key][group-1][inverted-1][0]))


def _pattern(module, doc, i, raw, key, state, entry, tag):
    # An index position identifies a trial. A pattern can be shared by many trials.
    pattern = doc["indices"][i]
    require(_same(doc["patterns"][pattern], raw) and _same(list(key), [
        entry["script"], entry["ordinal"], entry["group"]]), "different expanded observation")
    return dict(source=module.NAME, blob=module.BLOB, position=["indices", i],
                pattern_position=["patterns", pattern], trace=digest(raw), script=key[0],
                target=list(key[1:]), case=tag, before=_post(state), roster=[],
                selected=entry["selected"], physical_selected=entry["physical_selected"],
                header=entry["header"], stop=entry["stop"], early_change=entry["effect"])


def _ordinary():
    doc = ordinary.collect()
    targets = ordinary._targets()
    keys = ordinary._keys(targets)
    require(digest(keys) == doc["keys_sha256"], "different ordinary key order")
    base = {}
    vectors = ordinary._vectors(keys, doc["inputs"])
    for i, ((k, s), raw) in enumerate(zip(vectors, ordinary.long._expand(doc), strict=True)):
        entry = ordinary._entry(targets, k, s, raw)
        if entry["status"] == "redirected":
            base[k] = entry, s
        yield "ordinary", _pattern(ordinary, doc, i, raw, k, s, entry, "base")
    doc, _ = alternates.collect()
    cases = list(alternates._cases(base, doc["supplements"]))
    # Contained targets have no supplemental position. One other target has two.
    require(digest([[k, t, _post(s) if s is not None else None] for k, t, s in cases])
            == doc["vectors_sha256"], "different supplemental inputs")
    measured = (c for c in cases if c[2] is not None)
    for i, ((k, tag, s), raw) in enumerate(zip(measured, ordinary.long._expand(doc), strict=True)):
        entry = ordinary._entry(targets, k, s, raw)
        yield "alternate", _pattern(alternates, doc, i, raw, k, s, entry, tag)


def _operation(module, position, raw, key, state, tag, party):
    checks, groups = raw["checks"], raw["groups"]
    selected = [checks[-1], groups[-1]] if groups and groups[-1] > 0 else [-1, -1] if groups else None
    before = _post(state)
    if module is debits and raw["stop"] == debits.STOP:
        require(set(raw) == {"checks", "groups", "stop"}, "unexpected service result")
        return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw),
                    script=key[0], target=list(key[1:]), case=tag, selected=selected, stop=raw["stop"])
    if module is flags:
        require(_same(selected, raw["selected"]), "different flag selection")
        cleared, requested = [], raw["requested"]
    else:
        cleared, requested = raw["cleared"], raw["credit"]
    effect = [raw["ops"], cleared, requested, raw["inserted"], raw["post"]]
    if not raw["ops"] and _same(raw["post"], before):
        require(not any(effect[1:4]), "unrecorded inventory operation")
        effect = None
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw), script=key[0],
                target=list(key[1:]), case=tag, before=before, roster=party, selected=selected,
                physical_selected=selected, header=raw["header"], stop=raw["stop"], early_change=effect)


def _operations():
    doc, refs = flags.collect(), flags._targets()
    require(digest(list(refs)) == doc["keys_sha256"], "different flag key order")
    cases = flags._cases(refs, doc["inputs"])
    for i, ((key, tag, s, party), raw) in enumerate(zip(cases, doc["observations"], strict=True)):
        yield "flag", _operation(flags, ["observations", i], raw, (*key, 1), s, tag, party)
    doc = debits.load_report()
    cases = list(debits._cases(debits._catalogue(), doc["conditions"]))
    require(digest([[k, j, t, _post(s)] for k, j, t, s in cases]) == doc["inputs_sha256"],
            "different debit inputs")
    for i, ((key, group, tag, s), raw) in enumerate(zip(cases, doc["openings"], strict=True)):
        path, ordinal = key.rsplit("#", 1)
        yield "debit", _operation(debits, ["openings", i], raw, (path, int(ordinal), group), s, tag, [])


def _compare(control, witness):
    require(control["source"] != witness["source"] and control["script"] == witness["script"]
            and _same(control["selected"], witness["physical_selected"])
            and all(_same(witness[k], control[k]) for k in ("selected", "header", "stop", "early_change"))
            and control["field30_read"] is False and _same(witness["roster"], []),
            "different MESSAGE owner, opening or side effect")
    differences = [k for k, a, b in zip(FIELDS, control["before"], witness["before"], strict=True)
                   if not _same(a, b)]
    return dict(witness, differences=differences, same_input=not differences)


def _join(controls, evidence):
    selected, targets, seen = defaultdict(list), {}, set()
    for kind, witness in evidence:
        address = witness["source"], serialize(witness["position"])
        require(address not in seen, "duplicate MESSAGE observation")
        seen.add(address)
        row = dict(witness, kind=kind)
        if kind == "ordinary":
            target = row["script"], *row["target"]
            require(target not in targets, "duplicate ordinary target")
            targets[target] = row
        if row["stop"] == "return" and row["selected"] is not None and row["selected"] != [-1, -1]:
            selected[row["script"], *row["selected"]].append(row)
    rows = []
    for c in controls:
        owner = c["script"], *c["selected"]
        intended = targets.get(owner)
        redirected = intended if intended and not _same(intended["selected"], c["selected"]) else None
        matches = [_compare(c, w) for w in selected[owner]]
        base = [m for m in matches if m["kind"] == "ordinary"]
        if base:
            status = "same_input" if any(m["same_input"] for m in base) else "different_input"
        else:
            status = "redirected" if redirected else "outside"
        outcome = ("same_input" if any(m["same_input"] for m in matches)
                   else "different_input" if matches else "unwitnessed")
        rows.append(dict(c, ordinary_status=status, redirected_target=redirected, witnesses=matches, outcome=outcome))
    return rows


def _additional(controls, doc, blocks):
    """The empty-roster controls record operations without a post-state."""
    entries = doc["entries"]
    require(digest(entries) == doc["entries_sha256"] and sum(bool(e.get("empty")) for e in entries) == 19,
            "different empty-roster scope")
    extras = []
    for i, e in enumerate(entries):
        empty = e.get("empty")
        if not empty or empty["status"] != "redirected":
            continue
        for c in controls:
            if c["script"] != e["script"] or not _same(c["selected"], empty["selected"]):
                continue
            require(e["section"] == blocks[e["script"], e["ordinal"]][SECTION]
                    and empty["reason"] == "empty_roster" and "post" not in empty
                    and _same(empty["ops"], []) and c["early_change"] is None
                    and _same(c["header"], empty["header"]) and c["stop"] == empty["stop"] == "return",
                    "different empty-roster observation")
            extras.append(dict(index=c["index"], source=SPECIAL, blob=SPECIAL_BLOB, position=["entries", i, "empty"],
                               trace=digest(empty), script=e["script"], target=[e["ordinal"], e["group"]],
                               selected=empty["selected"], header=empty["header"], ops=empty["ops"],
                               before=e["input"], same_input=_same(c["before"], e["input"]), post_recorded=False))
    return extras


def _summary(rows):
    def addresses(links):
        return len({(w["source"], serialize(w["position"])) for w in links})

    links = [w for r in rows for w in r["witnesses"]]
    same = [w for w in links if w["same_input"]]
    require(len({r["index"] for r in rows}) == len(rows), "repeated REQUEST observation")
    return dict(controls=len(rows), scripts=len({r["script"] for r in rows}),
                request_sections=len({r["request"]["key"] for r in rows}),
                message_sections=len({(r["script"], r["ordinal"]) for r in rows}),
                message_groups=len({(r["script"], *r["selected"]) for r in rows}),
                distinct_inputs=len({serialize([r["script"], r["selected"], r["before"]]) for r in rows}),
                without_header=sum(r["header"] is None for r in rows),
                early_changes=sum(r["early_change"] is not None for r in rows),
                ordinary=dict(Counter(r["ordinary_status"] for r in rows)),
                outcomes=dict(Counter(r["outcome"] for r in rows)),
                links=len(links), addresses=addresses(links), same_input_addresses=addresses(same),
                same_input_links=dict(Counter(w["kind"] for w in same)))


@cache
def _public():
    doc = conditions.load_report()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    controls = list(_controls(conditions.request_index()["requests"], doc, blocks))
    evidence = [*_ordinary(), *_operations()]
    counts = Counter(k for k, _ in evidence)
    require(len(controls) == 56 and counts == dict(ordinary=1046, alternate=49, flag=107, debit=95),
            "different comparison scope")
    rows = _join(controls, evidence)
    extras = _additional(controls, _load(SPECIAL, SPECIAL_BLOB), blocks)
    return serialize(dict(schema="stoneage.quest.request-redirect-messages.r1", entries=rows,
                          summary=_summary(rows), sha256=digest(rows), comparison_scope=dict(counts),
                          additional_controls=extras, additional_sha256=digest(extras),
                          sources=dict(conditions=conditions.BLOB, inputs=doc["inputs_sha256"],
                                       groups=doc["groups_sha256"], ordinary=ordinary.BLOB,
                                       alternate=alternates.BLOB, flag=flags.BLOB, debit=debits.BLOB,
                                       special=SPECIAL_BLOB),
                          limits=dict(reply=False, full_state_equality=False, new_observations=False,
                                      exhaustive=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else {k: data[k] for k in ("summary", "sha256")}))
