"""Index public REQUEST metadata and same-number ACCEPT candidates.

The source unit is a zero-based TYPE section. A repeated ID or an EndSetFlg
reference does not establish event execution, item transfer or an NPC route.
Preserve absent condition detail, alternative groups and negative flag tests.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import re

from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import (
    CARRIER, REC, REPORTS, ROOT, SPECS, detail_index, frozen_catalogue, git_blob, require,
)
from tools.stoneage_quest_exchange_initialization import SHARD, read as read_item


def _key(block):
    return block["script_path"], block["script_block_ordinal"]


def _report(q):
    name, = [name for code, name, _ in SPECS if code == q]
    raw = (ROOT / REC / f"STONEAGE-QUEST{q}-{name}-R1.json").read_bytes()
    require(git_blob(raw) == REPORTS[q], "quest report changed")
    return json.loads(raw)


def _conditions(blocks, scripts):
    detail, _, _ = detail_index(blocks, scripts)
    result = {k: (q, condition) for k, (q, _, condition, _) in detail.items()}
    # Q19 has a separate numeric lifecycle summary, not per-script events.
    # Recover only its three ordered conditions that match the catalogue hash.
    report = _report("19")
    manifest = {s["path"]: s["sha256"] for s in report["original_scripts"]}
    for label, kind in (("postal_request", "REQUEST"), ("delivery", "REQUEST"),
                        ("promised_reward", "ACCEPT")):
        row = report["script_lifecycle_literal"][label]
        path = row["script"]
        expression = "&".join(row["predicates"])
        k, = [k for k, b in blocks.items() if k[0] == path and b["raw_type"] == kind
              and b["event_number"] == row["EventNo"]]
        require(k not in result and manifest[path] == scripts[path] and
                sha256(expression.encode()).hexdigest() ==
                blocks[k]["condition_expression_decoded_cp950_UTF8_sha256"], "Q19 condition identity")
        result[k] = "19", expression
    return result


def _terms(expression):
    """Preserve comma groups and ordered conjuncts without evaluating them."""
    groups = []
    for branch in expression.split(","):
        terms = []
        for token in branch.split("&"):
            m = re.fullmatch(r"(ITEM|LV|ENDEV|NOWEV|SP|PET)(!=|=|<=|>=|>|<)(\d+)(?:-(\d+))?(?:\*(\d+))?", token)
            require(m and (not m[4] or m[1] == "PET"), "unreviewed condition shape")
            terms.append([m[1], m[2], int(m[3]), int(m[4]) if m[4] else None, int(m[5]) if m[5] else None])
        groups.append(terms)
    return groups


def _section(b, conditions):
    path, ordinal = _key(b)
    q, expression = conditions.get((path, ordinal), (None, None))
    groups = None
    if expression is not None:
        require(sha256(expression.encode()).hexdigest() == b["condition_expression_decoded_cp950_UTF8_sha256"],
                "condition does not belong to this section")
        groups = _terms(expression)
        counts = Counter(t[0] for group in groups for t in group)
        # Q26's two REQUESTs use an additional field omitted by the catalogue.
        if q == "26" and b["event_number"] == 2 and b["raw_type"] == "REQUEST":
            require(counts.pop("SP", 0) == 2, "Q26 extra conditions")
        require(counts == b["condition_keywords"], "predicate keyword counts")
    return dict(path=path, ordinal=ordinal, type=b["raw_type"], event_number=b["event_number"],
                script_sha256=b["source_file_sha"],
                section_sha256=b["source_section_decoded_cp950_normalized_UTF8_sha256"],
                condition_sha256=b["condition_expression_decoded_cp950_UTF8_sha256"],
                condition_keywords=b["condition_keywords"], condition_report=q, conditions=groups,
                item_refs=b["item_numeric_refs"], end_flags=b["end_set_flags"],
                operations=b["source_operations"], closed=b["source_End_found"])


def _ref(b):
    return dict(path=b["script_path"], ordinal=b["script_block_ordinal"], type=b["raw_type"],
                event_number=b["event_number"], section_sha256=b["source_section_decoded_cp950_normalized_UTF8_sha256"])


def _flag_tests(section):
    if section["conditions"] is None:
        return None
    return [[[field, op, n] for field, op, n, _, _ in group if field in ("ENDEV", "NOWEV")]
            for group in section["conditions"]]


def _flag_references(pairs, requests, accepts, writers):
    """Look beyond the 52 groups. Event 12 for instance occurs only as ACCEPT."""
    refs = defaultdict(list)
    for n, pair in pairs.items():
        for side in ("request", "accept"):
            for branch, tests in enumerate(pair[side + "_flag_tests"] or [], 1):
                for field, op, flag in tests:
                    refs[flag].append(dict(event_number=n, side=side, branch=branch, field=field, op=op))
    return [dict(flag=flag, references=refs[flag],
                 request_keys=[[s["path"], s["ordinal"]] for s in requests.get(flag, ())],
                 accept_keys=[list(_key(b)) for b in accepts.get(flag, ())],
                 end_flag_writers=[_ref(b) for b in writers.get(flag, ())]) for flag in sorted(refs)]


def _batch(pair):
    req, acc = pair["request"], pair["accept"]
    if not req["closed"] or not acc["closed"]:
        return "nonstandard_end"
    if pair["shared_items"]:
        if not pair["both_conditions"]:
            return "shared_item_missing_detail"
        if pair["additional_accept_item_refs"]:
            return "shared_item_extra_conditions"
        if "NOWEV" not in acc["condition_keywords"]:
            return "shared_item_completion_gates"
        return "direct_item_candidates"
    if pair["predicate_only"] or pair["debit_only"]:
        return "partial_item_overlap"
    if not pair["both_conditions"]:
        return "missing_condition_detail"
    if req["item_refs"].get("GetItem"):
        return "different_item_refs"
    return "no_request_grant"


def _pair(req, acc):
    n = req["event_number"]
    require(n >= 0 and n == acc["event_number"] and req["type"] == "REQUEST" and acc["type"] == "ACCEPT",
            "candidate number identity")
    granted = set(req["item_refs"].get("GetItem", []))
    predicate = set(acc["item_refs"]["predicate_ITEM"])
    debit = set(acc["item_refs"].get("DelItem", []))
    # A catalogue reference can be negative or one choice among alternatives.
    # Count ID overlap independently of the precise tests retained above.
    pair = dict(event_number=n, request=req, accept=acc,
                both_conditions=req["conditions"] is not None and acc["conditions"] is not None,
                request_flag_tests=_flag_tests(req), accept_flag_tests=_flag_tests(acc),
                same_number_end_flag=n in acc["end_flags"],
                shared_items=sorted(granted & predicate & debit),
                predicate_only=sorted((granted & predicate) - debit),
                debit_only=sorted((granted & debit) - predicate),
                additional_accept_item_refs=sorted(predicate - granted))
    pair["batch"] = _batch(pair)
    return pair


def _focus(pairs, blocks, conditions):
    """Bind the Q27 ordered references independently of the number-only grouping."""
    report = _report("27")
    a, b = "sainasu/event/event03_1", "sainasu/event/event03_2"
    expected = [(b, 1, 3, "REQUEST"), (a, 0, 3, "ACCEPT"),
                (a, 1, 5, "REQUEST"), (b, 0, 5, "ACCEPT")]
    manifest = {r["path"]: r["sha256"] for r in report["source_manifest"]}
    order = []
    for (path, i, n, kind), link in zip(expected, report["source_item_and_flag_link_order"], strict=True):
        row = pairs[n][kind.lower()]
        require((link["script_path"], link["event_ordinal"], link["event_no"], link["type"]) ==
                (path, i, n, kind) and (row["path"], row["ordinal"]) == (path, i)
                and manifest[path] == row["script_sha256"] and link["section_sha256"] == row["section_sha256"]
                and conditions[path, i] == ("27", link["condition_literal"]), "Q27 ordered references")
        commands = {k: [int(v) for v in values] for k, values in link["commands"].items()}
        require(commands == {**{k: v for k, v in row["item_refs"].items() if k != "predicate_ITEM"},
                             **({"EndSetFlg": row["end_flags"]} if row["end_flags"] else {})},
                "Q27 commands")
        order.append(dict(path=path, ordinal=i, event_number=n, type=kind,
                          section_sha256=row["section_sha256"], commands=commands,
                          floor=link["source_floor"], create_ordinal=link["source_create_ordinal"]))
    require(pairs[3]["shared_items"] == [2416] and pairs[5]["shared_items"] == [2423]
            and pairs[5]["request_flag_tests"] == [[["ENDEV", "=", 3]]]
            and pairs[3]["accept"]["end_flags"] == [3] and pairs[5]["accept"]["end_flags"] == [5]
            and order[-1]["commands"]["GetItem"] == [2448], "Q27 item and flag references")
    shard = json.loads(read_item(SHARD))
    source = {r[0]: (r[1], r[3]) for r in shard["rows"]}
    items = []
    for item in report["source_items"]:
        n = item["item_ID"]
        raw, = [r for r in item["source_rows"] if r["table"] == "itemset.txt"]
        require((raw["sha256"], raw["image_alias"]) == source[n], "Q27 configured item")
        items.append(dict(id=n, line=raw["row"], sha256=raw["sha256"], image=raw["image_alias"]))
    require(sorted(r["id"] for r in items) == [2416, 2423, 2448], "Q27 item coverage")
    tail = _section(blocks[b, 2], conditions)
    require(tail["type"] == "MESSAGE" and tail["event_number"] == -1, "Q27 adjacent message")
    return dict(event_numbers=[3, 5], order=order, adjacent_message=tail, items=items,
                itemset_sha256=shard["source_itemset_rows_sha256_provenance"],
                quantities_omitted=True)


def request_index():
    catalogue = frozen_catalogue()
    scripts = {s["path"]: s["original_sha256"] for s in catalogue["source_scripts"]}
    blocks = {_key(b): b for b in catalogue["source_event_blocks"]}
    require(catalogue["source"]["original_RAR_sha256"] == CARRIER and len(scripts) == 295
            and len(blocks) == 1349 and all(b["source_file_sha"] == scripts[p] for (p, _), b in blocks.items()),
            "catalogue identities")
    conditions = _conditions(blocks, scripts)
    requests, accepts, writers = defaultdict(list), defaultdict(list), defaultdict(list)
    all_requests, missing = [], []
    for _, b in sorted(blocks.items()):
        n = b["event_number"]
        require(b["event_number_literals"] == ([] if n is None else [n])
                and (b["source_eventno_line"] is None) == (n is None), "ambiguous event number")
        if n is None:
            missing.append(_ref(b))
        if b["raw_type"] == "REQUEST":
            all_requests.append(_section(b, conditions))
            if n is not None and n >= 0:
                requests[n].append(all_requests[-1])
        elif b["raw_type"] == "ACCEPT" and n is not None and n >= 0:
            accepts[n].append(b)
        for flag in b["end_set_flags"]:
            writers[flag].append(b)
    groups, pairs, batches = [], {}, defaultdict(list)
    for n, req in sorted(requests.items()):
        acc = accepts[n]
        if len(req) == len(acc) == 1:
            status = "one_each"
            pairs[n] = _pair(req[0], _section(acc[0], conditions))
            batches[pairs[n]["batch"]].append(n)
        else:
            status = "multiple" if acc else "no_same_number_accept"
        groups.append(dict(event_number=n, status=status,
                           request_keys=[[r["path"], r["ordinal"]] for r in req],
                           accept_keys=[list(_key(b)) for b in acc],
                           same_number_flag_writers=[_ref(b) for b in writers[n] if b["event_number"] == n],
                           other_flag_writers=[_ref(b) for b in writers[n] if b["event_number"] != n]))
    summary = dict(requests=len(all_requests), scripts=len({r["path"] for r in all_requests}),
                   explicit_minus_one=len([r for r in all_requests if r["event_number"] == -1]),
                   missing_event_number=sum(r["event_number"] is None for r in all_requests),
                   numbered_requests=sum(map(len, requests.values())), event_numbers=len(requests),
                   group_counts=dict(Counter(g["status"] for g in groups)),
                   repeated_request_numbers=sorted(n for n in requests if len(requests[n]) > 1),
                   repeated_accept_numbers=sorted(n for n in requests if len(accepts[n]) > 1),
                   no_same_number_accept=sorted(n for n in requests if not accepts[n]),
                   no_end_flag_writer=sorted(n for n in requests if not writers[n]),
                   requests_with_conditions=sum(r["conditions"] is not None for r in all_requests),
                   both_conditions=sum(p["both_conditions"] for p in pairs.values()),
                   shared_item_numbers=[n for n, p in pairs.items() if p["shared_items"]],
                   nonstandard_end=[r["event_number"] for r in all_requests if not r["closed"]])
    require(summary["requests"] == 81 and summary["numbered_requests"] == 58
            and len(groups) == 52 and len(pairs) == 28, "REQUEST denominator")
    return dict(schema="stoneage.quest.request-index.r1", carrier_sha256=CARRIER,
                catalogue_blob=CATALOGUE_BLOB, report_blobs=REPORTS.copy(),
                condition_columns=["field", "comparison", "number", "secondary", "quantity"],
                summary=summary, requests=all_requests, groups=groups, pairs=list(pairs.values()),
                batches=dict(batches), flag_references=_flag_references(pairs, requests, accepts, writers),
                missing_event_numbers=missing, focus=_focus(pairs, blocks, conditions),
                limits=dict(number_is_proof=False, item_transfer_verified=False, flag_semantics_verified=False,
                            execution_order_verified=False, live_route_verified=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true", help="include all section references and conditions")
    report = request_index()
    if not parser.parse_args().details:
        report = {k: report[k] for k in ("schema", "catalogue_blob", "summary", "batches", "limits")}
    print(json.dumps(report, sort_keys=True, indent=1))
