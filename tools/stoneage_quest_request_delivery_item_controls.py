"""Compare supplied item handoffs with archived creation and insertion failures.

The eight supplied trials repeat the request. Poru resets directly to a
declared actor input, without the request or the side-decline observation.
The fault positions stay outside the finish-call index.
"""
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_finish_calls as finish
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_supplied_handoffs as supplied
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FAULTS = ("factory", "insert")
PORU = ["observations", "65"]


def _sample(ref, position, before, raw, fault=None, differences=(), side_decline=True):
    """Check the ordered calls and the physical inventory independently."""
    finish._pages([ref["ordinal"], ref["group"]], raw)
    changed = [k for k, x, y in zip(("slots", "now", "end", "level", "field17"),
                                    ref["before"], before, strict=True) if not _same(x, y)]
    require(changed == list(differences) and raw["decline"] is side_decline
            and _same(raw["replies"], ref["replies"]) and fault in (None, *FAULTS),
            "different actor, confirmation or failure control")
    state = finish.effects._effects(dict(number=ref["number"], before=before), raw, fault)
    require(_same(raw["requested"], ref["requested"]) and len(raw["requested"]) == 1
            and state["now_removed"] == state["end_added"] == [ref["number"]]
            and state["field17_delta"] == ref["field17_delta"]
            and len(state["added"]) == len(state["reused_slots"]) == int(fault is None),
            "different request, flag change or physical insertion")
    if "slots" not in changed:
        require(_same(state["removed"], ref["removed"]), "different removal order")
    else:
        require([i for _, i in state["removed"]] == [i for _, i in ref["removed"]],
                "different material order")
    if not changed:
        require(_same(raw["post"][1:], ref["post"][1:]), "different returned actor fields")
    (phase, ops), = raw["changes"]
    return dict(position=position, trace=digest(raw), side_decline=raw["decline"],
                before=before, differences=changed, post=raw["post"], requested=raw["requested"],
                removed=state["removed"], added=state["added"], creates=ops.count(["create"]),
                insert_calls=ops.count(["insert"]), finish_call=[phase, ops.index(["finish", ref["number"]]),
                                                                ref["number"]],
                now_removed=state["now_removed"], end_added=state["end_added"],
                field17_delta=state["field17_delta"])


def _anchor(table, source, profile, number, position, before, raw):
    ref = table.get((source.NAME, serialize(position)))
    require(ref and ref["source"] == source.NAME and ref["blob"] == source.BLOB
            and _same(ref["position"], position) and _same(ref["number"], number)
            and _same(ref["interval"], dict(kind="pair", name=profile))
            and ref["control"] == "normal" and ref["encoding"] == "direct" and ref["field30"] is None
            and ref["trace"] == digest(raw) and _same(ref["before"], before)
            and all(_same(ref[k], raw[k]) for k in finish.effects.TRACE),
            "wrong delivery address, input or interval")
    complete = _sample(ref, position, before, raw)
    require(complete["removed"] and _same(complete["added"], ref["added"])
            and _same([complete["finish_call"]], ref["finish_calls"]), "different successful delivery")
    group = {k: ref[k] for k in (*finish.OWNER, "source", "blob")}
    group.update(profile=profile, complete=complete, faults={}, contrasts={})
    return ref, group


def _supplied(table, trials):
    require(set(trials) == {name for name, _, _ in supplied._cases()}, "supplied trial coverage")
    for name, n, start in supplied._cases():
        variants = trials[name]
        require(set(variants) == {"complete", *FAULTS}, "missing supplied control")
        first, last = variants["complete"]
        mod, _, sites = supplied.SCRIPTS[n]
        require(_same([first["site"], last["site"]], list(sites))
                and _same(first["before"], supplied._post(start)) and first["result"]["stop"] == "return"
                and _same(first["result"]["post"], last["before"]), "wrong request or predecessor")
        path = ["trials", name]
        ref, group = _anchor(table, supplied, name, n, path + ["complete", 1, "result"],
                             last["before"], last["result"])
        require(ref["script"] == mod.PATHS[sites[1]], "wrong supplied site")
        group["input_basis"] = "repeated_request"
        group["complete"].update(previous_position=path + ["complete", 0, "result"],
                                 previous_trace=digest(first["result"]))
        for fault in FAULTS:
            previous, attempt = variants[fault]
            require(_same(first, previous) and _same(attempt["site"], last["site"])
                    and _same(previous["result"]["post"], attempt["before"]),
                    "different supplied request or delivery input")
            sample = _sample(ref, path + [fault, 1, "result"], attempt["before"], attempt["result"], fault)
            sample.update(previous_position=path + [fault, 0, "result"], previous_trace=digest(previous["result"]))
            group["faults"][fault] = sample
        yield group


def _poru(table, doc):
    # The control receipts omit the initial actor. Verify the complete input
    # specification against the archive before using any of its reset states.
    inputs = {n: list(poru.controls(n)) for n in poru.ASK}
    specs = [[n, key, path, asdict(state), ordinal, mode] for n, controls in inputs.items()
             for key, path, state, ordinal, mode in controls]
    require(digest(specs) == doc["controls_sha256"], "different Poru control inputs")
    data = doc["observations"]["65"]
    require(data["preloaded"]["stop"] == "return", "unreturned Poru predecessor")
    ref, group = _anchor(table, poru, "supplied-65", 65, PORU + ["independent"],
                         data["preloaded"]["post"], data["independent"])
    group["input_basis"] = "independent_reset"
    group["complete"].update(previous_position=PORU + ["preloaded"], previous_trace=digest(data["preloaded"]))
    changed = {"only_now65": ("now", "end"), "full_delivery": ("slots",)}
    for key, path, state, ordinal, mode in inputs[65]:
        if key not in (*FAULTS, *changed):
            continue
        require(path == ref["script"] and ordinal == ref["ordinal"] and mode == (key if key in FAULTS else ""),
                "different Poru site, section or control")
        pos = PORU + ["controls", key]
        raw = data["controls"][key]
        sample = _sample(ref, pos, poru._post(state), raw, mode or None, changed.get(key, ()), False)
        if mode:
            group["faults"][key] = sample
        else:
            witness = table.get((poru.NAME, serialize(pos)))
            require((witness is not None) == (key == "only_now65")
                    and (witness is None or (witness["opening_witness"] and witness["trace"] == sample["trace"]
                         and all(_same(witness[k], ref[k]) for k in (*finish.OWNER, "blob"))
                         and _same(witness["before"], sample["before"]))), "different Poru opening")
            sample["opening_witness"] = witness is not None
            group["contrasts"][key] = sample
    require(set(group["contrasts"]) == set(changed), "missing Poru contrast")
    return group


@cache
def _public():
    parent = finish.report()
    table = {(r["source"], serialize(r["position"])): r for r in parent["entries"]}
    require(len(table) == len(parent["entries"]) == 136, "changed finish address scope")
    groups = [*_supplied(table, _load(supplied.NAME, supplied.BLOB)["trials"]),
              _poru(table, _load(poru.NAME, poru.BLOB))]
    faults = [r for g in groups for r in g["faults"].values()]
    extra = {(g["source"], serialize(r["position"])) for g in groups for r in g["faults"].values()}
    require(len(extra) == len(faults) == 18 and extra.isdisjoint(table), "duplicate or indexed fault")
    summary = dict(finish_positions=len(table), successful_anchors=len(groups),
                   repeated_requests=sum(g["input_basis"] == "repeated_request" for g in groups),
                   reset_inputs=sum(g["input_basis"] == "independent_reset" for g in groups),
                   different_inputs=sum(len(g["contrasts"]) for g in groups),
                   anchor_removals=sum(len(g["complete"]["removed"]) for g in groups),
                   fault_positions=len(faults), fault_removals=sum(len(r["removed"]) for r in faults),
                   fault_creates=sum(r["creates"] for r in faults),
                   fault_insert_calls=sum(r["insert_calls"] for r in faults),
                   fault_insertions=sum(len(r["added"]) for r in faults),
                   fault_finishes=sum(len(r["end_added"]) for r in faults))
    return serialize(dict(schema="stoneage.quest.request-delivery-item-controls.r1",
                          sources=dict(finish_calls=parent["sha256"], supplied=supplied.BLOB, poru=poru.BLOB),
                          summary=summary, entries=groups, sha256=digest(groups),
                          limits=dict(finish_index_extended=False, poru_requests_repeated=False,
                                      native_rollback=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
