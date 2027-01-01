"""Explain source_exception without changing the lifecycle ledger or admitting play.

The unit is a script section. Repeated CREATE sites and equal predicate
digests are cross-references, never additional witnesses.
"""
from collections import Counter, defaultdict

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
CONDITION = "condition_expression_decoded_cp950_UTF8_sha256"


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _key(row):
    _require(type(row["ordinal"]) is int, "invalid section ordinal")
    return row["script"], row["ordinal"]


def _origins(cat):
    blocks, sites, peers = {}, defaultdict(list), defaultdict(list)
    seen = set()
    for i, ref in enumerate(cat["source_creation_references"]):
        key = ref["create_source_path"], ref["create_brace_ordinal"]
        _require(key not in seen, "duplicate CREATE")
        seen.add(key)
        sites[ref["original_script_path"]].append((i, list(key)))
    for i, block in enumerate(cat["source_event_blocks"]):
        key = block["script_path"], block["script_block_ordinal"]
        _require(key not in blocks and sites[key[0]], "missing or duplicate source identity")
        blocks[key] = i, block
        peers[block[CONDITION]].append(i)
    _require(len(blocks) == 1349 and len(seen) == 315, "catalogue scope")
    return blocks, sites, peers


def _evidence(cat, times, tickets, defects):
    blocks, sites, peers = _origins(cat)
    result = {}

    def add(key, kind, **detail):
        _require(key in blocks and key not in result, "foreign or repeated exception")
        i, b = blocks[key]
        links = sites[key[0]]
        _require(all(cat["source_creation_references"][j]["original_script_sha"] ==
                     b["source_file_sha"] for j, _ in links), "wrong CREATE script")
        result[key] = dict(script=key[0], ordinal=key[1], role=b["raw_type"], kind=kind,
                           section=b[SECTION], condition=b[CONDITION], catalogue_index=i,
                           create_indices=[j for j, _ in links], owners=sorted(k for _, k in links),
                           equal_condition_indices=[j for j in peers[b[CONDITION]] if j != i],
                           **detail)

    def source(row):
        key = _key(row)
        _require(key in blocks and blocks[key][1][SECTION] == row["section"],
                 "wrong evidence section")
        return blocks[key][1]

    trials = defaultdict(list)
    for i, row in enumerate(times):
        _require("TIME" in source(row)["condition_keywords"], "foreign clock sample")
        trials[_key(row)].append((i, row))
    for key, samples in trials.items():
        counts = Counter(row["outcome"] for _, row in samples)
        expected = Counter(opened=16, fallback=4)
        if blocks[key][1]["raw_type"] == "ACCEPT":
            expected.update(cancelled=1, credit_without_debit=3, no_selection=2)
        plans = {(row["case"], tuple(map(tuple, row["plan"]))) for _, row in samples}
        _require(counts == expected and len(plans) == len(samples), "incomplete clock trials")
        add(key, "time", time_indices=[i for i, _ in samples], outcomes=dict(counts))

    for i, row in enumerate(tickets):
        b = source(row)
        _require(b[CONDITION] == row["condition"] and b["raw_type"] == "ACCEPT"
                 and row["witnessed"] == [1] and row["unresolved"] == [2, 3, 4],
                 "different ticket evidence")
        hits = [s["level"] for s in row["samples"] if s["selected"] == [0, 1]]
        add(_key(row), "dr", ticket_index=i, witnessed=row["witnessed"],
            unresolved=row["unresolved"], level_hits=hits)
    for i, row in enumerate(defects):
        b = source(row)
        _require(b[CONDITION] == row["condition"] and b["raw_type"] == row["kind"]
                 and row["defects"], "wrong defect reference")
        add(_key(row), "malformed", defect_index=i, defects=row["defects"])

    # These sections already have groups. Locate the missing control within
    # its own script, independently of the condition exception lists.
    anomalies = {a["path"]: a["counts"] for a in cat["anomalous_source_script_controls"]}
    controls = Counter()
    for key, (_, b) in blocks.items():
        if b["event_number"] is None:
            _require(b["source_eventno_line"] is None and not b["event_number_literals"]
                     and "EventNo" not in b["source_operations"], "ambiguous missing number")
            controls[key[0], "EventNo"] += 1
            add(key, "missing_number", controls=anomalies[key[0]])
        if not b["source_End_found"]:
            controls[key[0], "EventEnd"] += 1
            add(key, "missing_end", controls=anomalies[key[0]])
    _require(controls == {(p, field): c["TYPE"] - c[field] for p, c in anomalies.items()
                          for field in ("EventNo", "EventEnd") if c["TYPE"] != c[field]},
             "script and section controls disagree")
    _require(Counter(r["kind"] for r in result.values()) ==
             dict(time=10, dr=5, malformed=5, missing_number=1, missing_end=1),
             "source exception population")
    return result


def _bind(entries, index, cat):
    pending = dict(index)
    output = []
    for i, row in enumerate(entries):
        key = _key(row)
        if row["next"] != "source_exception":
            continue
        _require(key in pending, "unexpected lifecycle exception")
        ref = pending.pop(key)
        b = cat["source_event_blocks"][ref["catalogue_index"]]
        kind = ref["kind"]
        syntax = "parsed" if kind in ("missing_end", "missing_number") else kind
        _require(row["syntax"] == syntax and row["role"] == ref["role"]
                 and type(row["number"]) is type(b["event_number"])
                 and row["number"] == b["event_number"] and row["closed"] is b["source_End_found"]
                 and row["section"] == ref["section"] and row["condition"] == ref["condition"]
                 and row["script_sha256"] == b["source_file_sha"] and row["owners"] == ref["owners"]
                 and bool(row["groups"]) == (syntax == "parsed")
                 and len(row["holds"]) == int(syntax != "parsed"), "lifecycle mismatch")
        output.append(dict(**ref, lifecycle_index=i, number=row["number"],
                           holds=row["holds"], group_states=[g["status"] for g in row["groups"]]))
    _require(not pending, "missing lifecycle exception")
    return output


def report(frontier):
    from tools import stoneage_quest_request_condition_exceptions as damaged
    from tools import stoneage_quest_request_ticket_groups as tickets
    from tools import stoneage_quest_request_time_windows as timed
    from tools.stoneage_quest_exchange_audit import frozen_catalogue
    from tools.stoneage_quest_request_probe import digest

    _require(digest([frontier[k] for k in ("entries", "source_only", "runtime")])
             == frontier["sha256"], "changed frontier")
    cat = frozen_catalogue()
    time_doc, samples = timed.collect()
    ticket_doc, checks = tickets.collect()
    index = _evidence(cat, samples, checks, damaged.report()["entries"])
    rows = _bind(frontier["entries"], index, cat)
    summary = dict(sections=len(rows), scripts=len({r["script"] for r in rows}),
                   conditions=len({r["condition"] for r in rows}),
                   kinds=dict(Counter(r["kind"] for r in rows)),
                   create_references=len({i for r in rows for i in r["create_indices"]}),
                   section_create_pairs=sum(len(r["create_indices"]) for r in rows),
                   already_grouped=sum(bool(r["group_states"]) for r in rows),
                   original_groups=sum(len(r["groups"]) for r in frontier["entries"]),
                   time_groups=time_doc["summary"]["sections"],
                   ticket_groups=ticket_doc["summary"]["source_groups"],
                   unresolved_dr=sum(len(r.get("unresolved", [])) for r in rows),
                   defect_positions=sum(len(r.get("defects", [])) for r in rows))
    summary["structural_groups"] = sum(summary[k] for k in
                                       ("original_groups", "time_groups", "ticket_groups"))
    _require(summary["original_groups"] == frontier["summary"]["groups"] == 2732
             and summary["structural_groups"] == 2762, "inconsistent group counts")
    sources = dict(frontier=frontier["sha256"], catalogue=frontier["sources"]["catalogue"],
                   time=timed.BLOB, tickets=tickets.BLOB, defects=damaged.BLOB)
    return dict(schema="stoneage.quest.lifecycle-source-exceptions.r1", sources=sources,
                entries=rows, summary=summary, sha256=digest([sources, rows]),
                limits=dict(repaired=False, inherited_witness=False, service_inferred=False,
                            gameplay_enabled=False, player_write=False))
