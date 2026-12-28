"""Bind the 72 competing ACCEPT scans to archived decisions and fork digests.

The decline is an independent contrast. The two affirmative phases have
their own positions. At the random-item boundary only a partial inventory
snapshot exists. A replayed baseline is never another recorded trial.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_keyword_competing as competing
from tools import stoneage_quest_request_keyword_forks as forks
from tools import stoneage_quest_request_minus_openings as openings
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


OWNER = ("script", "ordinal", "group", "section")


def _bind(row, key, archive, catalogue):
    index, offset = row["index"], row["input_index"]
    require(type(index) is type(offset) is int and 0 <= index < len(archive["scans"])
            and 0 <= offset < len(archive["inputs"])
            and row["source"] == openings.NAME and row["blob"] == openings.BLOB
            and _same(row["position"], ["scans", index]) and _same(row["input_position"], ["inputs", offset])
            and _same([row[k] for k in OWNER], key) and row["category"] == "keyword_competing"
            and row["status"] == "selected" and row["case"] == "standard" and row["keyword"] is False,
            "different competing owner or scan")
    raw, scan = archive["inputs"][offset], archive["scans"][index]
    n = row["catalogue_index"]
    require(type(n) is int and 0 <= n < len(catalogue) and _same(n, row["selected_catalogue_index"]),
            "wrong catalogue address")
    block = catalogue[n]
    script, ordinal, group, section = key
    require(_same([block["script_path"], block["script_block_ordinal"], block[positions.SECTION]],
                  [script, ordinal, section]) and block["raw_type"] == "ACCEPT" and _same(block["event_number"], -1)
            and _same(row["selected"], [ordinal, group]) and _same(row["physical_selected"], [scan[0][-1], scan[1]])
            and _same(row["selected"], row["physical_selected"]) and _same(scan[2:], [competing.OFFER, []])
            and _same(scan[2], row["header"]) and digest(scan) == row["trace"] and digest(raw) == row["input_trace"],
            "changed input, opening or section")
    ids = block["item_numeric_refs"]["DelItem"]
    require(type(group) is int and 1 <= group <= len(ids)
            and _same(raw, [[ids[group-1]], [], [], 1]), "different debit operand or material")
    state = Start(tuple(raw[0]))
    require(_same(row["before"], _post(state)), "different opening state")
    return (script, ordinal, group), state, scan, block


def _detail(i, case, trial, result):
    # The full four-phase comparison above the compressed parent scan is
    # checked by competing._entry. Expose each source address independently.
    key, state, scan, _ = case
    before = _post(state)
    opened, decision, final = trial["open"], trial["decision"], trial["final"]
    require(_same(opened["checks"], scan[0]*2) and _same(opened["selected"], list(key[1:]))
            and _same(opened["post"], before) and _same(trial["decline"]["post"], before)
            and _same(decision["post"], before) and _same(final["cleared"], [5])
            and _same(final["post"], [[], *before[1:]]), "different scan, control or debit snapshot")
    returned = final["stop"] == "return"
    require(_same(final["outer"], 1 if returned else None)
            and returned == (result["status"] == "debit_only")
            and (returned or final["stop"] == competing.RANDOM), "unverified outer return")
    stages = {}
    for name in ("open", "decline", "decision", "final"):
        phase = trial[name]
        stages[name] = dict(position=["trials", i, name], trace=digest(phase),
                            **{k: phase[k] for k in ("selected", "header", "reply", "stop", "ops")})
    return dict(index=i, source=competing.NAME, blob=competing.BLOB, position=["trials", i],
                key_position=["keys", i], trace=digest(trial), stages=stages,
                status=result["status"], returned=returned, replies=result["replies"],
                removed=before[0], **{k: final[k] for k in ("stop", "cleared", "credit", "inserted",
                                                           "debit", "grant", "outer")},
                **({"post": final["post"]} if returned else {"partial_snapshot": final["post"]}))


def _join(parent, archive, detail, catalogue):
    selected = [r for r in parent["entries"] if r["category"] == "keyword_competing"]
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"]
            and detail["opening_blob"] == openings.BLOB
            and _same([r["input_index"] for r in parent["entries"]], list(range(len(archive["inputs"]))))
            and len({r["index"] for r in selected}) == len({r["input_index"] for r in selected}) == 72,
            "wrong parent or repeated opening")
    # Several distinct script addresses have byte-identical scans and inputs.
    # Reject a swap even when both stored digests still match.
    excluded = {r["index"] for r in parent["controls"]}
    require(_same([r["index"] for r in parent["entries"]],
                  [i for i in range(len(archive["scans"])) if i not in excluded]), "changed scan order")
    rows, verified = [], []
    for i, (row, key, trial) in enumerate(zip(selected, detail["keys"], detail["trials"], strict=True)):
        case = _bind(row, key, archive, catalogue)
        entry = competing._entry(case, trial)
        verified.append(entry)
        require(all(_same(entry[k], row[k]) for k in (*OWNER, "before", "selected", "header")),
                "foreign reply record")
        rows.append(dict(**row, width=entry["width"], item=row["before"][0][0][1],
                         trial=_detail(i, case, trial, entry)))
    require(len(rows) == 72 and digest(verified) == detail["entries_sha256"], "changed competing receipt")
    return rows


def _forks(rows, detail, doc, records):
    # The supplementary file contains only digests for the marked cases.
    # Its record indices include unmarked replays, so they cannot address
    # the shorter marked_sha256 array directly.
    owners = {tuple(r[k] for k in OWNER): r for r in rows}
    require(len(owners) == 72 and doc["competing_blob"] == competing.BLOB
            and digest(records) == doc["entries_sha256"] and len(records) == 144
            and len(doc["marked_sha256"]) == 72, "different fork scope")
    seen, cursor = set(), 0
    for i, record in enumerate(records):
        key = tuple(record[k] for k in OWNER)
        require(key in owners, "unbound fork")
        row = owners[key]
        peers = [v["trial"]["index"] for v in rows if v["item"] == row["item"]]
        require(len(peers) == 3 and peers[i % 3] == row["trial"]["index"], "wrong observation within step")
        link = row["trial"]
        before = record["before"]
        end = before[2]
        marked = bool(end)
        branch = "carried" if marked else "replay"
        require((key, branch) not in seen and _same(list(key), [row[k] for k in OWNER])
                and _same([*before[:2], *before[3:]], [*row["before"][:2], *row["before"][3:]])
                and _same(record["cleared"], link["cleared"]) and _same(record["observed_slots"], [])
                and _same(record["completed_callback"], link["returned"]) and record["stop"] == link["stop"]
                and record["status"] == ("debit_only" if link["returned"] else "random_stop"),
                "different fork actor, operation or stop")
        seen.add((key, branch))
        family, = [f for f in competing.endpoints.FAMILIES if row["script"].startswith(f[1])]
        require(_same(end, [family[-1]] if marked else [])
                and _same(record["start"], [family[1]+family[2], 5 if marked else 6, 1])
                and _same(record["step"], row["item"]-family[-2]+1), "wrong carried flag or step")
        evidence = dict(record_index=i, start=record["start"], step=record["step"],
                        observation_sha256=record["observation_sha256"])
        if marked:
            state = Start((row["item"],), end=tuple(end))
            raw = detail["trials"][link["index"]]
            require(cursor < len(doc["marked_sha256"]) and _same(_post(state), before)
                    and digest(forks._expected(raw, state)) == doc["marked_sha256"][cursor]
                    == evidence["observation_sha256"] != link["trace"], "different carried digest")
            evidence.update(source=forks.NAME, blob=forks.BLOB, position=["marked_sha256", cursor],
                            before=before, differences=["end"])
            cursor += 1
        else:
            require(_same(before, row["before"]) and evidence["observation_sha256"] == link["trace"],
                    "different baseline replay")
            evidence.update(reuses_trial=link["index"])
        row[branch] = evidence
    require(cursor == 72 and len(seen) == 144, "missing fork control")


def _summary(rows):
    require(Counter(Counter(r["item"] for r in rows).values()) == {3: 24}, "different material coverage")
    return dict(openings=len(rows), scripts=len({r["script"] for r in rows}),
                sections=len({r["catalogue_index"] for r in rows}), materials=len({r["item"] for r in rows}),
                section_digests=len({r["section"] for r in rows}), scan_traces=len({r["trace"] for r in rows}),
                trial_traces=len({r["trial"]["trace"] for r in rows}),
                widths=dict(Counter(str(r["width"]) for r in rows)),
                outcomes=dict(Counter(r["trial"]["status"] for r in rows)),
                returned_removals=sum(len(r["trial"]["removed"]) for r in rows if r["trial"]["returned"]),
                partial_removals=sum(len(r["trial"]["removed"]) for r in rows if not r["trial"]["returned"]),
                inserted=sum(len(r["trial"]["inserted"]) for r in rows),
                replays=sum("replay" in r for r in rows), carried_digests=sum("carried" in r for r in rows),
                carried_flags=dict(Counter(str(r["carried"]["before"][2][0]) for r in rows)),
                carried_distinct=len({r["carried"]["observation_sha256"] for r in rows}))


@cache
def _public():
    parent = positions.report()
    archive, detail = _load(openings.NAME, openings.BLOB), _load(competing.NAME, competing.BLOB)
    rows = _join(parent, archive, detail, frozen_catalogue()["source_event_blocks"])
    doc, records = forks.collect()
    _forks(rows, detail, doc, records)
    return serialize(dict(schema="stoneage.quest.request-minus-keywords.r1", entries=rows, summary=_summary(rows),
                          sha256=digest(rows), sources=dict(positions=parent["sha256"], openings=openings.BLOB,
                          competing=competing.BLOB, forks=forks.BLOB, fork_entries=doc["entries_sha256"]),
                          limits=dict(carried_raw_phases=False, replay_independent=False, stopped_return=False,
                                      random_result=False, item_awarded=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
