"""Trace ordinary MESSAGE targets which actually opened unnumbered ACCEPT.

Only numeric receipts are compared. A matching pair of slot and level
values in exchange-only archives cannot fill missing actor fields.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_message_reply_links as replies
from tools import stoneage_quest_request_minus_compact as compact
from tools import stoneage_quest_request_minus_exception_links as exceptions
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_ticket_checks as tickets
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _ticket(row, op):
    records = [w for k in ("witnesses", "repeated", "other_starts") for w in op[k]]
    slots, _, _, level, _ = row["before"]
    matches = [w for w in records if _same(w["initial"]["slots"], slots)
               and _same(w["initial"]["level"], level) and _same(w["selection"][0], row["selected"])]
    require(op["script"] == row["script"] and _same(op["index"], row["index"])
            and len(matches) == int(row["index"] != 3), "ticket start not unique or changed")
    if not matches:
        require(not records and op["reply_comparison"] == "no_record_in_scope", "unexpected ticket sessions")
        return None
    w, = matches
    item = slots[0][1]
    require(w["script"] == row["script"] and w["start_section"] == row["section"]
            and w["tag"] == "own" and _same(w["selection"], [row["selected"]]*3)
            and _same(w["unknown"], ["now", "end", "field17"])
            and w["change_at"] is None and w["prior"]["trace"] == w["compact_trace"]
            and _same(w["reopen"], [row["selected"], row["header"], []])
            and _same(w["charged"], 0) and _same(w["post"], [[5, item], [6, item]])
            and _same(w["added"], [[6, item]]) and not w["cleared"], "different ticket comparison")
    return w


def _compare(row, op):
    # Identical selection and header are necessary but insufficient.
    require(row["script"] == op["script"] and row["section"] == op["section"] == op["selected_section"]
            and _same(op["selected"], row["selected"]) and _same(op["header"], row["header"])
            and op["case"] == "standard" and op["keyword"] is False, "different MINUS control")
    diff = [k for k, a, b in zip(replies.openings.FIELDS, row["before"], op["before"], strict=True)
            if not _same(a, b)]
    require(diff == (["end"] if row["index"] == 191 else ["slots"]), "different actor comparison")
    return dict(scan=op, differences=diff)


def _other_reply(row, reference):
    trial, = reference["witnesses"]
    require(reference["script"] == row["script"] and reference["section"] == row["section"]
            and _same(reference["index"], row["control"]["scan"]["index"])
            and _same(trial["before"], row["control"]["scan"]["before"])
            and _same(trial["before"][2], []) and _same(row["before"][2], [20, 21])
            and _same(trial["selected"], [row["selected"]]*3) and _same(trial["replies"], [4, 1])
            and _same(trial["added"], [[5, 2486]]), "wrong ending flags or reply attribution")
    return trial


def _join(scope, blocks, scans, unusual, ticket_rows, other, load):
    by_target = {(r["script"], r["ordinal"], r["group"]): r for r in scans}
    dr = {(r["script"], r["ordinal"]): r for r in unusual if r["status"] == "prior_dr"}
    for archive, raw in scope:
        sel = raw["selected"]
        if not sel or sel[0] < 0 or blocks[raw["script"], sel[0]]["raw_type"] != "ACCEPT":
            continue
        row = dict(raw, archive=archive, index=raw["position"][1])
        owner, target = replies._checked_opening(row, blocks, load)
        require(archive == "ordinary" and _same(owner["event_number"], -1)
                and _same(sel, [0 if row["index"] < 10 else 2, 1])
                and _same(row["header"], [0, 12, 235]), "different redirect")
        row.update(section=owner[replies.openings.SECTION], target_section=target[replies.openings.SECTION],
                   control=None, exception=None, ticket=None, other_reply=None)
        op = by_target.get((row["script"], *sel))
        if op:
            row["control"] = _compare(row, op)
        else:
            e = dr[row["script"], sel[0]]
            require(e["section"] == row["section"] and _same(e["minus_index"], row["index"])
                    and _same(e["unresolved_groups"], [2, 3, 4]), "unrelated exception")
            row["exception"] = {k: e[k] for k in ("index", "source", "blob", "position", "trace", "status")}
        if row["index"] < 10:
            row["ticket"] = _ticket(row, ticket_rows[row["script"]])
        elif row["index"] == 191:
            row["other_reply"] = _other_reply(row, other)
        yield row


@cache
def _public():
    blocks = {(r["script_path"], r["script_block_ordinal"]): r for r in frozen_catalogue()["source_event_blocks"]}
    parent, unusual, ticket, other = positions.report(), exceptions.report(), tickets.report(), compact.report()
    reference, = [r for r in other["entries"] if r["index"] == 219]
    rows = list(_join(replies.openings._ordinary(), blocks, parent["entries"], unusual["entries"],
                      {r["script"]: r for r in ticket["entries"]}, reference, cache(_load)))
    require(_same([r["index"] for r in rows], [*range(10), 191, *range(574, 594)]), "different redirect list")
    controls = [r["control"] for r in rows if r["control"]]
    summary = dict(openings=len(rows), selected_sections=len({(r["script"], r["selected"][0]) for r in rows}),
                   scans=len({w["scan"]["index"] for w in controls}),
                   differences=dict(Counter(w["differences"][0] for w in controls)),
                   exceptions=sum(r["exception"] is not None for r in rows),
                   partial_tickets=sum(r["ticket"] is not None for r in rows),
                   other_replies=sum(r["other_reply"] is not None for r in rows))
    return serialize(dict(schema="stoneage.quest.request-message-accept-links.r1",
                          summary=summary, entries=rows, sha256=digest(rows),
                          sources=dict(positions=parent["sha256"], exceptions=unusual["sha256"],
                                       tickets=ticket["sha256"], compact=other["sha256"]),
                          limits=dict(complete_match=False, transferred_rewards=False, same_trial=False,
                                      inferred_flags=False, gameplay=False, player_write=False)))


def report(index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    found = [r for r in doc["entries"] if _same(r["index"], index)]
    require(len(found) == 1, "expected one ordinary MESSAGE index redirected to ACCEPT")
    return found[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    index = parser.parse_args().index
    doc = report(index)
    print(serialize(doc if index is not None else {k: doc[k] for k in ("schema", "summary", "sha256")}))
