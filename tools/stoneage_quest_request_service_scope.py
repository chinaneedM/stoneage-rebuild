"""Reconcile declared PC quest services against pinned, offline observations.

One row per catalogue section, even when it declares two services. An opening,
a selection on the prior decision and a checked call are distinct evidence.
No return, award, successful clear or permission to persist is derived here.
"""
import argparse
from collections import Counter

from tools import stoneage_quest_request_accept_coverage as accepts
from tools import stoneage_quest_request_cleanup as clean
from tools import stoneage_quest_request_divergent as divergent
from tools import stoneage_quest_request_keyword_forks as forks
from tools import stoneage_quest_request_message_debits as debits
from tools import stoneage_quest_request_message_openings as ordinary
from tools import stoneage_quest_request_uncertain as mail
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
CONDITION = "condition_expression_decoded_cp950_UTF8_sha256"
REVIEW = "3930987cf39ddc9e4c9883e6488f355f7753f124297f456860ecaaef02f2bc15"


def _scope(catalogue):
    blocks = catalogue["source_event_blocks"]
    require(len(blocks) == len({_key(b) for b in blocks}) == 1349, "changed catalogue")
    pins = {s["path"]: s["original_sha256"] for s in catalogue["source_scripts"]}
    rows = {}
    for b in blocks:
        kind, ops = b["raw_type"], b["source_operations"]
        declared = [field for field in ("GetPet", "GetRandItem") if field in ops]
        if kind == "CLEAN":
            require(not declared, "unexpected CLEAN grant")
            declared = ["CLEAN"]
        if not declared:
            continue
        p, i = _key(b)
        require(type(i) is int and pins[p] == b["source_file_sha"] and b["source_End_found"]
                and b["condition_present"] and all(ops[k] == 1 for k in declared if k != "CLEAN"),
                "unverified service section")
        rows[p,i] = dict(script=p, ordinal=i, section=b[SECTION], kind=kind, number=b["event_number"],
                         condition=b[CONDITION], predicates=b["condition_keywords"], declared=declared,
                         other_operations=sorted(set(ops) - {"TYPE","EVENT","EventNo",*declared}),
                         noninteger=b["has_noninteger_operation_arguments"],
                         stage=None, stop=None, observations=[])
    counts = Counter((r["kind"], tuple(r["declared"])) for r in rows.values())
    require(counts == {("ACCEPT", ("GetPet",)):21, ("ACCEPT", ("GetRandItem",)):46,
                       ("MESSAGE", ("GetPet","GetRandItem")):4, ("CLEAN", ("CLEAN",)):5},
            "service partition")
    return rows


def _owner(rows, ref, kind):
    p, i = ref["script"], ref["ordinal"]
    require(type(i) is int and (p,i) in rows, "unknown service")
    row = rows[p,i]
    require(row["kind"] == kind and row["section"] == ref["section"], "service identity")
    return row


def _openings(rows, evidence, roster):
    for ref in evidence:
        if (ref["script"], ref["ordinal"]) not in rows:
            continue
        row = _owner(rows, ref, "ACCEPT")
        require(row["stage"] is None and row["number"] == ref["number"], "duplicate offer")
        row["groups"] = ref["groups"]
        if ref["opening"]:
            require(not ref["hold"] and ref["groups"] and set(ref["groups"]) == {"selected"},
                    "partial service opening")
            row["stage"] = "opening"
        elif ref["hold"] == "malformed":
            require(not ref["groups"], "invented malformed group")
            row["stage"] = "malformed"
        else:
            require(ref["groups"] == ["service_stop"], "unknown earlier boundary")
            row["stage"] = "before_selection"
    for ref in roster:
        if ref["status"] != "service_stop" or (ref["script"], ref["ordinal"]) not in rows:
            continue
        row = _owner(rows, ref, "ACCEPT")
        require(row["stage"] == "before_selection" and ref["stop"] == "_CHAR_getUseName"
                and ref["selected"] is None and not row["stop"], "wrong roster call")
        row["stop"] = ref["stop"]
    require(all(r["stage"] and (r["stage"] != "before_selection" or r["stop"])
                for r in rows.values() if r["kind"] == "ACCEPT"), "missing ACCEPT entry")


def _random(rows, cases):
    # Includes the 42 unmarked controls once. Their prior receipt is not
    # another 42 inputs. Comparisons with debit-only sections stay separate.
    seen = set()
    for r in cases:
        if r["status"] == "debit_only":
            require((r["script"], r["ordinal"]) not in rows, "service mislabelled as debit only")
            continue
        row = _owner(rows, r, "ACCEPT")
        j, before = r["group"], r["before"]
        key = r["script"], r["ordinal"], j, digest(before)
        require(row["declared"] == ["GetRandItem"] and row["stage"] in ("opening","after_debit")
                and type(j) is int and 1 <= j <= len(row["groups"]) and key not in seen
                and r["status"] == "random_stop" and r["stop"] == mail.RANDOM
                and r["completed_callback"] is False and r["cleared"] == [5] and not r["observed_slots"]
                and len(before[0]) == 1 and before[0][0][0] == 5, "unverified random hand-in")
        seen.add(key)
        row["stage"], row["stop"] = "after_debit", r["stop"]
        row["observations"].append(dict(group=j, before=before, cleared=r["cleared"]))
    require(len(seen) == 84, "missing random control")


def _prior_decisions(rows, controls, chain):
    # Two selections are retained for mail. The final callback has no
    # separate selection trace. Never assign by matching the window alone.
    row = rows[mail.MAIL,1]
    require(row["stage"] == "opening" and row["declared"] == ["GetRandItem"]
            and set(controls) == set(mail.BOUNDARIES), "mail owner")
    for name, state in mail.BOUNDARIES.items():
        trial = controls[name]
        require(trial["start"] == mail._post(state) and trial["selected"] == [[1,1],[1,1]]
                and trial["replies"] == [4,1] and trial["stop"] == mail.RANDOM and "post" not in trial,
                "unverified mail decision")
        row["observations"].append(dict(group=1, before=trial["start"], selected=trial["selected"]))
    row["stage"], row["stop"] = "prior_selection_only", mail.RANDOM
    # The other trace does not record *any* selected pair for this call.
    # Keep the script-level evidence outside the section statistics.
    require(chain[-2]["post"] == [[],[21],[20],1,20] and chain[-1] == dict(stop=mail.RANDOM,
            headers=[[0,12,235],[0,1,430]], replies=[4,1], calls=[]), "unbound script trace")
    return dict(script=divergent.PATHS[4], ordinal=None, group=None, before=chain[-2]["post"],
                stop=chain[-1]["stop"], reason="no_selection_recorded")


def _pets(rows, data, attempts):
    blocks = debits._catalogue()
    cases = debits._cases(blocks, data["conditions"])
    for (k,j,tag,state), obs in zip(cases, data["openings"], strict=True):
        if obs["stop"] != debits.STOP:
            continue
        b = blocks[k]
        row = rows[_key(b)]
        require(row["kind"] == "MESSAGE" and row["section"] == b[SECTION] and not row["stage"]
                and debits._verify_opening(b,k,j,tag,state,obs) == "service", "unverified pet stop")
        row["stage"], row["stop"] = "first_call", debits.STOP
        row["observations"].append(dict(group=j, before=debits._post(state)))
    redirected = [r for r in attempts if r["stop"] == debits.STOP]
    require(len(redirected) == 1, "wrong pet redirect count")
    ref = redirected[0]
    require((ref["script"],ref["ordinal"],ref["group"]) == ("jaruga/event/oev_ed1",1,1)
            and ref["selected"] == [0,1] and ref["status"] == "service_stop"
            and ref["effect"] is None and ref["header"] is None, "wrong earlier service")
    owner = rows[ref["script"],ref["selected"][0]]
    require(owner["stage"] == "first_call" and owner["stop"] == ref["stop"], "wrong selected owner")
    owner["also_selected_from"] = [ref["ordinal"],ref["group"]]


def _clears(rows, evidence):
    for ref in evidence:
        row = _owner(rows, ref, "CLEAN")
        require(row["stage"] is None and row["condition"] == ref["condition"], "duplicate CLEAN")
        row["stage"], row["stop"] = "clear_requested", clean.CLEAR
        for case in ref["cases"]:
            phases = case["phases"]
            require(phases["open"][3] == clean.OFFER and phases["decline"] == [8,[],[],None,"return",None,[]]
                    and phases["confirm"][0] == 4 and phases["confirm"][2][-1] == case["branch"]
                    and phases["confirm"][3:] == [None,clean.CLEAR,ref["flag"],[]], "changed clear operand")
            row["observations"].append(dict(group=case["branch"], field30=case["field30"],
                                            guarded=case["guarded"], clear_operand=ref["flag"]))


def _package(rows, unbound):
    entries = [rows[k] for k in sorted(rows)]
    stages = Counter(r["stage"] for r in entries)
    samples = Counter()
    for row in entries:
        if row["observations"]:
            samples[row["stage"]] += len(row["observations"])
    require(stages == dict(opening=58, malformed=1, before_selection=1, after_debit=6,
                           prior_selection_only=1, first_call=4, clear_requested=5)
            and samples == dict(after_debit=84, prior_selection_only=2, first_call=4, clear_requested=14),
            "stage coverage")
    summary = dict(sections=len(entries), scripts=len({r["script"] for r in entries}),
                   declarations=dict(Counter(k for r in entries for k in r["declared"])),
                   also_del_pet=sum("DelPet" in r["other_operations"] for r in entries),
                   accept_openings=sum("selected" in r.get("groups",()) for r in entries),
                   stages=dict(stages), inputs=dict(samples), additional_pet_redirects=1,
                   unassigned_script_stops=1, verified_service_returns=0)
    return dict(schema="stoneage.quest.request-service-scope.r1", carrier=CARRIER,
                catalogue_blob=CATALOGUE_BLOB, accept_coverage_sha256=accepts.SECTIONS_SHA256,
                sources=[m.BLOB for m in (forks, mail, divergent, debits, ordinary, clean)],
                summary=summary, entries=entries, unassigned=[unbound],
                evidence_sha256=digest([entries,unbound]),
                limits=dict(service_return=False, award=False, clear_effect=False, final_inventory=False,
                            native_rollback=False, player_write=False, gameplay_enabled=False))


def report():
    rows = _scope(frozen_catalogue())
    _openings(rows, accepts.report()["entries"], accepts.roster.load_report()["entries"])
    _random(rows, forks.report()["entries"])
    unbound = _prior_decisions(rows, mail.load_report()["observations"]["independent"],
                               divergent.load_report()["observations"]["initial"])
    _pets(rows, debits.load_report(), ordinary.report()["entries"])
    _clears(rows, clean.report()["entries"])
    result = _package(rows, unbound)
    require(result["evidence_sha256"] == REVIEW, "changed service review")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else data["summary"]))
