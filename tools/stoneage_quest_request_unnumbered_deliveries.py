"""Compare actual REQUEST -1 returns to independent inputs on the same script.

An equal five-field projection neither joins two trials nor establishes
a later reply. Team checks before selection and compact marked fork
observations remain separate from the standard ACCEPT openings.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_accept_openings as paired
from tools import stoneage_quest_request_issue_openings as numbered
from tools import stoneage_quest_request_minus_evidence as minus
from tools import stoneage_quest_request_minus_roster_comparisons as rosters
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_request_roster_switch as switches
from tools import stoneage_quest_request_unnumbered_issues as issues
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


ADDRESS = ("source", "blob", "position", "trace")
OWNER = ("script", "ordinal", "group", "section")
FIELDS = ("slots", "now", "end", "level", "field17")
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _copy(row, keys):
    return {k: row[k] for k in keys}


def _compare(post, before):
    """Distinguish one differing field from one physical slot or one flag."""
    fields = [k for k, x, y in zip(FIELDS, post, before, strict=True) if not _same(x, y)]
    a, b = dict(post[0]), dict(before[0])
    slots = [[s, a.get(s), b.get(s)] for s in sorted(a.keys() | b.keys()) if not _same(a.get(s), b.get(s))]
    flags = {k: sorted(set(post[i]) ^ set(before[i])) for i, k in ((1, "now"), (2, "end"))}
    count = len(slots) + sum(map(len, flags.values())) + sum(k in fields for k in FIELDS[3:])
    require(bool(fields) == bool(count), "unaccounted slot order or flag difference")
    return dict(differences=fields, slots=slots, flags=flags, changes_count=count)


def _offers(paths, paired_rows, ordinary, teams, archive):
    for kind, rows, expected in (("paired", paired_rows, 178), ("minus", ordinary, 417), ("roster", teams, 75)):
        require(len(rows) == expected, "changed independent opening population")
        for i, row in enumerate(rows):
            if row["script"] not in paths:
                continue
            owner = _copy(row, OWNER)
            require(_same(row["index"], i), "wrong independent opening position")
            selected = [row["ordinal"], row["group"]]
            if kind == "paired":
                raw = archive["openings"][i]
                require(_same(raw[:2], [selected, row["header"]]) and row["field30"] is None,
                        "different numbered opening or extra input")
                ref = dict(source=paired.NAME, blob=paired.BLOB, position=["openings", i], trace=digest(raw))
                detail = dict(number=row["number"], selected=selected, before=row["before"], field30=None)
            else:
                ref = _copy(row, ADDRESS)
                if kind == "minus":
                    require(row["case"] == "standard" and row["keyword"] is False and row["status"] == "selected"
                            and _same(row["selected"], selected) and _same(row["position"], ["scans", i])
                            and row["selected_type"] == "ACCEPT" and row["selected_number"] == -1
                            and row["selected_section"] == row["section"], "different standard opening or keyword")
                    detail = dict(number=-1, selected=selected,
                                  **_copy(row, ("before", "keyword", "input_position", "input_trace")))
                else:
                    require(row["selected"] is row["header"] is None and row["stop"] == switches.LOOKUP
                            and _same(row["position"], ["entries", i]), "unverified roster selection")
                    detail = dict(number=-1, selected=None, before=row["input"], roster=row["roster"], stop=row["stop"])
            yield dict(kind=kind, role="ACCEPT", index=i, **owner, **ref, **detail, header=row["header"])


def _requests(paths, receipts, positive):
    for row in receipts:
        yield dict(kind="anonymous", role="REQUEST", index=row["opening"]["position"][1],
                   **_copy(row, (*OWNER, *ADDRESS, "before", "number")))
    require(sum(len(row["issues"]) for row in positive) == 72, "changed numbered receipts")
    for row in positive:
        if row["script"] in paths:
            for witness in row["issues"]:
                require(witness["field30"] is None and row["number"] > 0, "different numbered controls")
                yield dict(kind="numbered", role="REQUEST", **_copy(row, (*OWNER, "number")),
                           **_copy(witness, (*ADDRESS, "before", "cohort", "index")))


def _targets(receipts, comparisons, catalogue):
    paths = {row["script"] for row in receipts}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in catalogue
              if b["script_path"] in paths and b["raw_type"] in ("ACCEPT", "REQUEST")}
    result = defaultdict(list)
    addresses, used = set(), set()
    for row in comparisons:
        key = row["script"], row["ordinal"]
        block = blocks[key]
        address = row["source"], tuple(row["position"])
        require(address not in addresses and row["section"] == block[SECTION] and row["role"] == block["raw_type"]
                and _same(row["number"], block["event_number"]), "duplicate or foreign comparison")
        addresses.add(address)
        used.add(key)
        result[row["script"]].append(row)
    require(used == blocks.keys() and len(used) == 96 and len(addresses) == 125,
            "incomplete same-script comparison scope")
    return result


def _keyword(receipt, op):
    """Reuse the marked digest or the unmarked trial at the first recorded fork."""
    trial = op["trial"]
    after = receipt["post"]
    marked = bool(after[2])
    fork = op["carried" if marked else "replay"]
    require(_same(fork["start"], [receipt["script"], receipt["ordinal"], receipt["group"]])
            and _same(fork["step"], 1) and op["keyword"] is False
            and _same(receipt["added"], trial["removed"]) and _same(after[0], trial["removed"])
            and _same(trial["cleared"], [5]) and trial["returned"] is True
            and _same(trial["post"], [[], *op["before"][1:]]), "different first fork or item")
    detail = _load(trial["source"], trial["blob"])
    i = trial["index"]
    require(_same(detail["keys"][i], [op[k] for k in OWNER])
            and _same(trial["position"], ["trials", i]) and digest(detail["trials"][i]) == trial["trace"],
            "wrong keyword baseline")
    if marked:
        raw = _load(fork["source"], fork["blob"])
        field, n = fork["position"]
        require(field == "marked_sha256" and type(n) is int and 0 <= n < len(raw[field])
                and raw[field][n] == fork["observation_sha256"] and _same(fork["before"], after) and fork["differences"] == ["end"]
                and fork["observation_sha256"] != trial["trace"], "wrong carried input")
        ref = dict(**_copy(fork, ("source", "blob", "position")), trace=digest(raw[field][n]))
    else:
        require(_same(after, op["before"]) and _same(fork["reuses_trial"], trial["index"])
                and fork["observation_sha256"] == trial["trace"], "different unmarked replay")
        ref = _copy(trial, ADDRESS)
    return dict(**ref, record_index=fork["record_index"], reference="marked_digest" if marked else "reused_trial",
                end=after[2], keyword=op["keyword"], step=fork["step"], observation_sha256=fork["observation_sha256"])


def _names(row, controls):
    """A held-item roster check can stop before selecting any ACCEPT."""
    matches = []
    for i, control in enumerate(controls):
        raw = control["scan"]
        if control["script"] != row["script"] or not _same(control["input"], row["post"]) or raw[4] == "return":
            continue
        require(raw[:2] == [None, None] and _same(raw[2:4], [[0], {}]) and raw[4] == switches.LOOKUP
                and raw[5] == ["_NPC_ExChangeManEventCheck"] and control["roster"], "unknown preselection stop")
        matches.append(dict(source=switches.NAME, blob=switches.BLOB, position=["controls", i],
                            trace=digest(control), before=control["input"], roster=control["roster"],
                            case=control["case"], stop=raw[4], selected=None))
    return matches


def _join(receipts, targets, ordinary, controls):
    entries = []
    for row in receipts:
        index = row["opening"]["position"][1]
        comparisons, own = [], []
        for other in targets[row["script"]]:
            if other["source"] == row["source"] and _same(row["position"], other["position"]):
                own.append(other)
                continue
            diff = _compare(row["post"], other["before"])
            current = dict(other, **diff)
            if other["kind"] == "minus" and diff["differences"] in ([], ["end"]):
                current["fork"] = _keyword(row, ordinary[other["index"]])
            comparisons.append(current)
        require(len(own) == 1 and own[0]["kind"] == "anonymous"
                and _same(own[0]["index"], index) and all(_same(own[0][k], row[k]) for k in (*OWNER, *ADDRESS, "before")),
                "missing or wrong receipt address")
        entries.append(dict(row, index=index, comparisons=comparisons, roster_stops=_names(row, controls)))
    require(len(entries) == len({row["index"] for row in entries}) == 30, "repeated anonymous opening")
    return entries


def _summary(entries):
    rows = [r for e in entries for r in e["comparisons"]]
    return dict(groups=len(entries), scripts=len({r["script"] for r in entries}),
                comparisons=len(rows), by_kind=dict(Counter(r["kind"] for r in rows)),
                same_five=sum(not r["differences"] for r in rows),
                one_field=dict(Counter(r["differences"][0] for r in rows if len(r["differences"]) == 1)),
                one_slot=sum(r["changes_count"] == 1 and bool(r["slots"]) for r in rows),
                one_flag=sum(r["changes_count"] == 1 and bool(r["flags"]["end"]) for r in rows),
                forks=dict(Counter(r["fork"]["reference"] for r in rows if "fork" in r)),
                independent_roster_stops=sum(len(r["roster_stops"]) for r in entries))


@cache
def _public():
    docs = dict(issues=issues.report(), numbered=numbered.report(), outcomes=outcomes.report(),
                minus=minus.report(), rosters=rosters.report())
    for name, doc in docs.items():
        content = [doc["entries"], doc["joint"]] if name in ("issues", "numbered") else doc["entries"]
        require(digest(content) == doc["sha256"], "changed input ledger")
    receipts, ordinary = docs["issues"]["entries"], docs["minus"]["entries"]
    paths = {r["script"] for r in receipts}
    offers = _offers(paths, docs["outcomes"]["entries"], ordinary, docs["rosters"]["entries"], paired.collect())
    requests = _requests(paths, receipts, docs["numbered"]["entries"])
    targets = _targets(receipts, [*offers, *requests], frozen_catalogue()["source_event_blocks"])
    controls = _load(switches.NAME, switches.BLOB)["controls"]
    entries = _join(receipts, targets, ordinary, controls)
    return serialize(dict(schema="stoneage.quest.request-unnumbered-deliveries.r1", entries=entries,
                          summary=_summary(entries), sha256=digest(entries),
                          sources=dict(switches=switches.BLOB, paired=paired.BLOB,
                                       **{k: v["sha256"] for k, v in docs.items()}),
                          limits=dict(continuous_visit=False, new_replies=False, keyword_text=False,
                                      roster_selection=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    rows = [row for row in doc["entries"] if _same(row["index"], index)]
    require(len(rows) == 1, "expected a standard REQUEST -1 CONDITIONS index")
    return rows[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(data if args.index is not None else {k: data[k] for k in ("summary", "sha256")}))
