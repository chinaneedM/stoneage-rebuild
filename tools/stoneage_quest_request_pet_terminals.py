"""Read-only index of the seven pet-service endpoints for requests 6 and 31.

A refusal forks off the first window. The return maps in the confirmation
belong to earlier calls, never to the interrupted pet service. Identical
scans at different script sections keep their own source positions.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_debit_operands as operands
from tools import stoneage_quest_request_delivery_revisits as revisits
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_message_special as special
from tools import stoneage_quest_request_opening_outcomes as windows
from tools import stoneage_quest_request_service_decisions_lab as lab
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

service = windows.service
branches = windows.branches
SOURCES = {m.NAME: m.BLOB for m in (windows.openings, service, operands, branches,
                                     stations, revisits, flags, special)}
OWNER = ("script", "ordinal", "group", "section")
# ACCEPT opening -> service trial, debit row. These are three different tables.
TARGETS = {2: (13, 132), 3: (14, 133), 4: (15, 134), 5: (16, 135),
           6: (17, 136), 19: (26, 264), 20: (27, 265)}
ROWS_SHA256 = "5a722b467aac2f78a4aaa27be3b55fb03dfba3d235c1e65467cfd3819b2115bf"


def _decision(opening, row, trial, raw):
    """Validate ownership before splitting a raw trial into its two branches."""
    idx = opening["index"]
    require(type(idx) is int and idx in TARGETS and _same(trial, TARGETS[idx][0]), "wrong opening index")
    service.check_observation(row, position=trial)
    require(_same(raw, [row["scans"], row["reads_sha256"]]), "different service receipt")
    witness, = opening["witnesses"]
    require(_same([opening[k] for k in (*OWNER, "before", "header")],
                  [row[k] for k in (*OWNER, "before", "header")])
            and opening["field30"] is None and opening["status"] == "service_stop"
            and row["service"] == "GetPet" and not row["roster"] and row["debit"] == "not_entered"
            and witness["source"] == service.NAME and witness["blob"] == service.BLOB
            and _same(witness["position"], ["trials", trial]) and witness["trace"] == digest(row)
            and witness["side_decline"] is True and _same(witness["replies"], [4, 1])
            and witness["stop"] == row["stop"] == service.PET and "post" not in witness,
            "unbound opening or invented continuation")
    scans, reads = raw
    cancel, confirm = lab._split(row)
    require(_same(cancel["scans"], [scans[0], scans[1]])
            and _same(confirm["scans"], [scans[0], scans[2], scans[3]])
            and _same([s[0] for s in scans], [None, 8, 4, 1])
            and _same([s[3] for s in scans], [service.OFFER, None, service.FINAL, None])
            and all(s[4] == "return" for s in scans[:3]) and scans[3][4] == service.PET
            and all(_same(s[5:], [[], [], []]) for s in scans), "wrong branch or observed mutation")
    last = scans[3]
    require(set(last[2]) == {"EventFile", "ExChangeManEventCheck", "ItemFullCheck"}
            and _same(last[2]["EventFile"], [row["group"]]) and _same(last[2]["ItemFullCheck"], [1]),
            "unknown return at service boundary")
    return dict(trial=trial, trial_sha256=digest(raw), scans_sha256=digest(scans),
                reads_sha256=reads, witness_sha256=witness["trace"],
                cancel=dict(indices=[0, 1], replies=[8], stop=scans[1][4]),
                confirm=dict(indices=[0, 2, 3], replies=[4, 1], stop=last[4],
                             checks=last[1], prior_returns=last[2], operations=last[5],
                             cleared=last[6], retired=last[7], service_return_observed=False))


def _clause(opening, position, declaration, raw):
    require(_same(position, TARGETS[opening["index"]][1]), "wrong debit position")
    require(_same([declaration[k] for k in ("script", "ordinal", "section", "number")],
                  [opening[k] for k in ("script", "ordinal", "section", "number")])
            and declaration["role"] == "ACCEPT" and _same(raw[1:], [declaration["line"], declaration["terms"]]),
            "different debit clause")
    term, = declaration["terms"]
    slots = [slot for slot, value in opening["before"][0] if value == term[0]]
    require(slots, "no matching input item")
    return dict(position=position, catalogue=raw[0], line=raw[1], item=term[0],
                quantity=term[1], matching_input_slots=slots)


def _refusals(opening, branch, station):
    script = opening["script"]
    if opening["number"] == 31:
        i = station["offer_sites"].index(opening["site"])
        obs = station["observations"]
        offer = obs["offers"][i]
        require(stations.PATHS[opening["site"]] == script and _same(offer["replies"], [8])
                and _same(offer["post"], obs["chain"][-1]["post"]) and not offer["changes"]
                and offer["stop"] == "return", "different station refusal")
        # The five offers fork from the last state. They do not follow one another.
        yield dict(source=stations.NAME, position=["observations", "offers", i],
                   basis="chain", trace=digest(offer), recorded_replies=offer["replies"], post=offer["post"])
        return
    six = branch["observations"]["6"]
    for count, offer in sorted(six["offers"].items()):
        if not _same(offer["section"], [opening["ordinal"], opening["group"]]):
            continue
        # _refuse saves headers and final state, but does not store the button.
        require(script == branches.PATHS[61] and offer["declined_header"] is None
                and _same(offer["header"], opening["header"]) and "replies" not in offer
                and _same(offer["post"], [[[5+i, 2414] for i in range(int(count))], [6], [], 1, 20]),
                "different early refusal")
        if count == "2":
            require(_same(six["held"]["post"], offer["post"])
                    and _same(six["route"][-1]["post"], offer["post"]), "different held inventory")
        yield dict(source=branches.NAME, position=["observations", "6", "offers", count],
                   basis="held" if count == "2" else "preset", trace=digest(offer),
                   recorded_replies=None, post=offer["post"])


def _terminals(entries):
    doc, rows = service.collect()
    scans = windows.openings.collect()["openings"]
    table = list(operands.by_section().values())
    raw_debits = _load(operands.NAME, operands.BLOB)["rows"]
    branch, station = branches.load_report(), stations.load_report()
    require(_same(doc["columns"], ["reply", "checks", "returns", "header", "stop", "ops", "cleared", "retired"]),
            "different service columns")
    positions = {(r["script"], r["ordinal"]): n for n, r in enumerate(table)}
    for e in entries:
        if e["number"] not in (6, 31) or e["status"] != "service_stop":
            continue
        k = e["index"]
        witness, = e["witnesses"]
        n = witness["position"][-1]
        trial = doc["trials"][n]
        decision = _decision(e, rows[n], n, trial)
        scan = scans[k]
        first = trial[0][0]
        require(_same(scan, [[e["ordinal"], e["group"]], first[3], first[1], first[2]["ExChangeManEventCheck"]]),
                "unrelated first window")
        pos = positions[e["script"], e["ordinal"]]
        clause = _clause(e, pos, table[pos], raw_debits[pos])
        shared = [i for i, s in enumerate(scans) if _same(s, scan)]
        peers = dict(opening_scan_count=len(shared),
                     opening_and_input=[i for i in shared if _same(entries[i]["before"], e["before"])
                                        and _same(entries[i]["field30"], e["field30"])],
                     service_scan=[i for i, t in enumerate(doc["trials"]) if _same(t[0], trial[0])],
                     service_trial=[i for i, t in enumerate(doc["trials"]) if _same(t, trial)])
        yield dict(opening=k, number=e["number"], before=e["before"], field30=e["field30"],
                   opening_scan=scan, clause=clause, matching_positions=peers,
                   refusals=list(_refusals(e, branch, station)), **{key: e[key] for key in OWNER}, **decision)

def _six(entries):
    double, single, refill = (entries[k] for k in (19, 20, 22))
    witness, = refill["witnesses"]
    raw = branches.load_report()["observations"]["6"]["controls"]["one"]
    (_, site, state, field, _), = [c for c in branches.controls(6) if c[0] == "one"]
    require(_same(single["before"], refill["before"]) and _same(single["header"], refill["header"])
            and _same(_post(state), single["before"]) and field is None
            and branches.PATHS[site] == refill["script"] != single["script"]
            and _same(single["witnesses"][0]["replies"], raw["replies"])
            and witness["source"] == branches.NAME and witness["trace"] == digest(raw)
            and witness["position"] == ["observations", "6", "controls", "one"]
            and raw["stop"] == "return" and _same(raw["inserted"], [6])
            and _same(raw["post"], double["before"]), "changed independent refill")
    doc = flags.collect()
    controls = []
    for i, ((script, ordinal), tag, actor, _) in enumerate(flags._cases(flags._targets(), doc["inputs"])):
        if script != refill["script"]:
            continue
        r = doc["observations"][i]
        require(_same(_post(actor), r["post"]) and not r["requested"] and not r["inserted"],
                "unexpected message effect")
        controls.append(dict(index=i, case=tag, script=script, ordinal=ordinal, before=_post(actor),
                             header=r["header"], stop=r["stop"], operations=r["ops"]))
    require([c["index"] for c in controls] == [40, 41, 42]
            and _same(controls[0]["before"], double["before"]) and _same(controls[0]["operations"], [["take", 6]])
            and [c["stop"] for c in controls] == ["return", "_rand", "_rand"], "different active control")
    return dict(refill=dict(opening=22, script=refill["script"], before=refill["before"],
                            position=witness["position"], replies=raw["replies"], inserted=raw["inserted"],
                            post=raw["post"], stop=raw["stop"]), messages=controls)


def _station(rows):
    data = stations.load_report()
    sections = {(s[0], s[1]): s for s in data["sections"]}
    messages = special.report()["entries"]
    selected = []
    terminals = {r["script"]: r for r in rows if r["number"] == 31}
    for i, r in enumerate(messages):
        if r["script"] not in terminals:
            continue
        target = terminals[r["script"]]
        site = stations.PATHS.index(r["script"])
        require(sections[site, 0][-1] == target["section"] and sections[site, 1][-1] == r["section"]
                and r["ordinal"] == 1 and r["input"][1:3] == [[], [28, 31]]
                and r["stop"] == "return" and _same(r["accept_del"], [1]) and not r["ops"]
                and r["empty"]["stop"] == "_rand", "unverified preset message")
        selected.append(dict(index=i, opening=target["opening"], ordinal=r["ordinal"], group=r["group"],
                             before=r["input"], roster=r["roster"], trace=r["trace_sha256"],
                             empty_trace=r["empty"]["trace_sha256"], accept_del=r["accept_del"]))
    checks = _load(revisits.NAME, revisits.BLOB)["checks"]
    pairs = []
    for i, (name, fingerprint, first, second) in enumerate(checks):
        if not name.startswith("28-"):
            continue
        # Only a digest and outcome columns were stored, not the full two conversations.
        pairs.append(dict(index=i, case=name, pair_sha256=fingerprint,
                          first=first, again=second, same_columns=[j for j, c in enumerate(checks)
                          if _same(c[2:], [first, second])]))
    require([r["index"] for r in selected] == list(range(9))
            and [r["index"] for r in pairs] == [3, 4, 5, 6]
            and pairs[1]["same_columns"] == [4, 5] and pairs[1]["pair_sha256"] != pairs[2]["pair_sha256"],
            "changed message or pair scope")
    return dict(messages=selected, pair_summaries=pairs)


def _groups(rows, key):
    buckets = defaultdict(list)
    for row in rows:
        buckets[row[key]].append(row["index"])
    return list(buckets.values())


def _summary(evidence):
    rows = evidence["entries"]
    counts = dict(Counter(r["number"] for r in rows))
    return dict(terminals=len(rows), by_number=counts,
                distinct_scans=len({r["scans_sha256"] for r in rows}),
                distinct_raw_trials=len({r["trial_sha256"] for r in rows}),
                distinct_reads=len({r["reads_sha256"] for r in rows}),
                sections=len({r["section"] for r in rows}),
                service_returns=sum(r["confirm"]["service_return_observed"] for r in rows),
                other_refusals=sum(len(r["refusals"]) for r in rows),
                matching_message_traces=_groups(evidence.get("station", {}).get("messages", []), "trace"),
                matching_empty_traces=_groups(evidence.get("station", {}).get("messages", []), "empty_trace"))


def _audit():
    windows_table = windows.report()["entries"]
    rows = list(_terminals(windows_table))
    require([r["opening"] for r in rows] == list(TARGETS), "terminal coverage")
    return dict(entries=rows, six=_six(windows_table), station=_station(rows))


@cache
def _public():
    evidence = _audit()
    require(digest(evidence) == ROWS_SHA256, "changed terminal identities or evidence")
    return serialize(dict(schema="stoneage.quest.request-pet-terminals.r1",
                          sources=SOURCES, windows_sha256=windows.ROWS_SHA256,
                          sha256=ROWS_SHA256, summary=_summary(evidence), **evidence,
                          limits=dict(merged_inputs=False, service_result=False, completion=False,
                                      pet_added=False, player_write=False, gameplay=False)))


def report(*, number=None, opening=None, trial=None):
    """Keep the requested terminal and label all unrelated comparisons separately."""
    require(sum(x is not None for x in (number, opening, trial)) <= 1, "select one scope")
    doc = json.loads(_public())
    if number is None and opening is None and trial is None:
        return doc
    rows = [r for r in doc.pop("entries") if all(x is None or _same(x, r[k]) for k, x in
            (("number", number), ("opening", opening), ("trial", trial)))]
    require(rows, "no such pet terminal")
    six, station = doc.pop("six"), doc.pop("station")
    evidence = dict(entries=rows)
    if rows[0]["number"] == 6:
        evidence["six"] = six
    else:
        ids = {r["opening"] for r in rows}
        station["messages"] = [r for r in station["messages"] if r["opening"] in ids]
        evidence["station"] = station
    doc.update(**evidence, scope_sha256=doc["sha256"], sha256=digest(evidence), summary=_summary(evidence))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    for name in ("number", "opening", "trial"):
        mode.add_argument("--" + name, type=int)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        doc = report(number=args.number, opening=args.opening, trial=args.trial)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(doc if args.details or "scope_sha256" in doc else doc["summary"]))
