"""Join final ACCEPT checks to the fixed 76-section service inventory.

Count a section once at the furthest observed call on its own input.
Declaration, final checked group, earlier guard and service return remain
separate. Repeated controls do not increase the section or group counts.
"""
import argparse
from collections import Counter, defaultdict

from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_service_scope as scope
from tools import stoneage_quest_request_service_variants as variants
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

CLEAR = scope.clean.CLEAR
NAME_LOOKUP = "_CHAR_getUseName"
DECLARED = {decisions.PET:"GetPet", decisions.RANDOM:"GetRandItem", CLEAR:"CLEAN"}
STAGES = {decisions.PET:"pet_call", decisions.RANDOM:"random_call", CLEAR:"clear_call",
          decisions.TEAM:"roster_check", NAME_LOOKUP:"name_lookup", None:"malformed"}
MAIL = (scope.mail.MAIL, 1)
OTHER = (scope.divergent.PATHS[4], 1)


def _decisions(index, entries):
    groups = defaultdict(dict)
    # Five event 31 sites have identical inputs, scans and read digests.
    # Check the archived order before projecting decisions onto section keys.
    require(type(entries) is list and len(entries) == 63, "incomplete decision array")
    for position, trial in enumerate(entries):
        decisions.check_observation(trial, position=position)
        row = scope._owner(index, trial, "ACCEPT")
        key = row["script"], row["ordinal"]
        i, j = row["ordinal"], trial["group"]
        require(row["stage"] in ("opening","prior_selection_only") and type(j) is int
                and 1 <= j <= len(row["groups"]) and row["groups"][j-1] == "selected"
                and j not in groups[key] and row["declared"] == [trial["service"]],
                "unexpected service decision")
        reply, checks, results, header, stop, ops, cleared, retired = trial["scans"][-1]
        require(reply == 1 and header is None and stop == trial["stop"] and checks[-1] == i
                and results["ExChangeManEventCheck"][-1] == j and results["EventFile"] == [j]
                and "AcceptDel" not in results and "post" not in trial, "missing final selection")
        guarded = "DelPet" in row["other_operations"]
        require(guarded == bool(trial["roster"]) and
                (stop == decisions.TEAM if guarded else DECLARED.get(stop) == trial["service"]),
                "service inferred beyond guard")
        debit = "not_entered"
        if "EventDelItem" in results:
            require(stop == decisions.RANDOM and results["EventDelItem"] == [1], "unverified debit")
            debit = "slot_cleared" if cleared else "returned_without_clear"
        expected = [[["remove"]],[5],[1005]] if debit == "slot_cleared" else [[],[],[]]
        require([ops, cleared, retired] == expected and trial["debit"] == debit, "changed debit evidence")
        groups[key][j] = trial
    return groups


def _control_inputs(trials, controls):
    """Count ordered states once within each selected group, including the five original orders."""
    seen = {(key, j): {digest(row["before"])} for key, group in trials.items() for j,row in group.items()}
    prior = set()
    for control in controls:
        key = control["script"], control["ordinal"]
        j = control["group"]
        row = trials[key][j]
        require(row["section"] == control["section"] and row["stop"] == decisions.RANDOM
                and control["selection"] == [key[1],j], "unrelated inventory control")
        state = digest(control["before"])
        if state in seen[key,j]:
            require(control["control"] == "permutation" and row["before"] == control["before"]
                    and row["debit"] == "returned_without_clear", "unexpected duplicate input")
            prior.add((key,j))
        seen[key,j].add(state)
    require(len(prior) == 5 and sum(map(len,seen.values())) == 169, "variant overlap")
    return {key:len(states) for key,states in seen.items()}


def _handoffs(index, trials, loose, controls):
    """Only match an old input if all five incoming fields are identical."""
    require(len(loose) == 1 and loose[0]["script"] == OTHER[0]
            and loose[0]["ordinal"] is loose[0]["group"] is None, "changed script-only trace")
    for key in (MAIL, OTHER):
        require(set(trials.get(key, {})) == {1}, "missing confirmation")
        row = trials[key][1]
        require(row["stop"] == decisions.RANDOM and row["debit"] == "not_entered",
                "unexpected random confirmation")
    matches, held = [], []
    for observation in index[MAIL]["observations"]:
        dest = matches if observation["before"] == trials[MAIL][1]["before"] else held
        dest.append(observation)
    require(len(matches) == len(held) == 1 and matches[0]["selected"] == [[1,1],[1,1]]
            and held[0]["before"] == scope.mail._post(scope.mail.BOUNDARIES["supplied_38"]),
            "overextended mail confirmation")
    require(loose[0]["before"] == trials[OTHER][1]["before"] and loose[0]["stop"] == decisions.RANDOM,
            "changed script input")
    extra, = [r for r in controls if r["control"] == "supplied_38"]
    require((extra["script"],extra["ordinal"]) == MAIL and extra["before"] == held[0]["before"]
            and extra["selection"] == [1,1] and not extra["cleared"], "alternate mail confirmation")
    # The new traces document these input/selection pairs independently.
    # The historical script-only observation itself still has no ordinal.
    return {MAIL:dict(matched="prior_decision", before=matches[0]["before"],
                      alternate_confirmed=extra["before"]),
            OTHER:dict(matched="script_only", before=loose[0]["before"], prior_ordinal=None)}


def _retained(row):
    stage, stop = row["stage"], row["stop"]
    require({"first_call": decisions.PET, "after_debit": decisions.RANDOM,
             "clear_requested": CLEAR, "before_selection": NAME_LOOKUP,
             "malformed": None}.get(stage, "unknown") == stop, "unknown prior stage")
    if stage in ("before_selection","malformed"):
        require(not row["observations"], "invented selection before boundary")
        return []
    buckets = defaultdict(list)
    for observation in row["observations"]:
        buckets[observation["group"]].append(observation)
    groups = []
    for j, controls in sorted(buckets.items()):
        if stage == "after_debit":
            require(len(controls) == 2 and {bool(c["before"][2]) for c in controls} == {True,False}
                    and all(c["cleared"] == [5] for c in controls), "changed hand-in controls")
        elif stage == "clear_requested":
            require(len(controls) == 2 and {c["guarded"] for c in controls} == {True,False}
                    and len({c["clear_operand"] for c in controls}) == 1, "changed clear controls")
        else:
            require(j == 1 and len(controls) == 1, "duplicate pet terminal")
        groups.append(dict(group=j, inputs=len(controls),
                           debit="slot_cleared" if stage == "after_debit" else None))
    return groups


def _row(ref, trials, handoffs, counts):
    key = ref["script"], ref["ordinal"]
    if ref["stage"] in ("opening","prior_selection_only"):
        selected = trials.pop(key,{})
        require(set(selected) == set(range(1,len(ref["groups"])+1)), "incomplete decision coverage")
        stops = {r["stop"] for r in selected.values()}
        require(len(stops) == 1, "different group boundaries")
        stop = stops.pop()
        groups = [dict(group=j, inputs=counts[key,j], debit=r["debit"]) for j,r in sorted(selected.items())]
        source = "decisions"
    else:
        stop, groups, source = ref["stop"], _retained(ref), "scope"
    if ref["kind"] == "ACCEPT":
        require([r["group"] for r in groups] == [j for j,s in enumerate(ref["groups"],1) if s == "selected"],
                "changed ACCEPT openings")
    reached = DECLARED.get(stop)
    require(reached is None or reached in ref["declared"], "undeclared service")
    result = dict(script=key[0], ordinal=key[1], section=ref["section"], kind=ref["kind"],
                  number=ref["number"], declared=ref["declared"], prior=ref["stage"], source=source,
                  boundary=STAGES[stop], stop=stop, groups=groups, observed_call=reached,
                  unobserved=[op for op in ref["declared"] if op != reached],
                  service_return=False, write_allowed=False)
    if key in handoffs:
        result["comparison"] = handoffs[key]
    if "also_selected_from" in ref:
        result["also_selected_from"] = ref["also_selected_from"]
    return result


def _join(previous, current, controls):
    old, loose = previous["entries"], previous["unassigned"]
    require(previous["carrier"] == CARRIER and len(loose) == 1 and
            digest([old,loose[0]]) == previous["evidence_sha256"] == scope.REVIEW, "changed service baseline")
    index = {(r["script"],r["ordinal"]):r for r in old}
    require(len(index) == len(old) == 76, "duplicate service owner")
    require(_same(previous, scope._package(index, loose[0])), "changed service scope metadata")
    receipt = _load(decisions.NAME, decisions.BLOB)
    require(type(current) is dict and "entries" in current
            and _same({k: v for k, v in current.items() if k != "entries"},
                      dict(summary=receipt["summary"], limits=receipt["limits"])),
            "changed decision summary or limits")
    trials = _decisions(index,current["entries"])
    require(digest(controls) == _load(variants.NAME,variants.BLOB)["entries_sha256"], "control receipt")
    counts = _control_inputs(trials, controls)
    linked = _handoffs(index,trials,loose,controls)
    entries = [_row(index[k],trials,linked,counts) for k in sorted(index)]
    require(not trials, "unused confirmation")
    pin = receipt["entries_sha256"]
    require(digest(current["entries"]) == pin, "unverified decision rows")
    sections = Counter(r["boundary"] for r in entries)
    groups = Counter(r["boundary"] for r in entries for _ in r["groups"])
    debit = Counter(g["debit"] for r in entries if r["kind"] == "ACCEPT" for g in r["groups"])
    require(sections == dict(random_call=39,pet_call=21,clear_call=5,roster_check=9,name_lookup=1,malformed=1)
            and groups == dict(random_call=76,pet_call=21,clear_call=7,roster_check=12)
            and debit == dict(slot_cleared=68,returned_without_clear=5,not_entered=32), "boundary partition")
    summary = dict(sections=len(entries), section_boundaries=dict(sections),
                   selected_groups=sum(groups.values()), group_boundaries=dict(groups),
                   declared_call_sections=sum(r["observed_call"] is not None for r in entries),
                   decision_inputs=sum(counts.values()), repeated_controls=len(controls)+len(counts)-sum(counts.values()),
                   accept_group_debits=dict(debit), verified_service_returns=0, writable_sections=0)
    return dict(schema="stoneage.quest.request-service-review.r1",carrier=CARRIER, scope_sha256=scope.REVIEW,
                variants_blob=variants.BLOB, decisions_blob=decisions.BLOB, decisions_sha256=pin, summary=summary, entries=entries,
                entries_sha256=digest(entries), limits=dict(service_return=False, award=False,
                clear_effect=False, pet_transfer=False, final_inventory=False, native_rollback=False,
                player_write=False, gameplay_enabled=False))


def report():
    return _join(scope.report(), decisions.report(), variants.collect()[1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    data = report()
    print(serialize(data if args.details else data["summary"]))
