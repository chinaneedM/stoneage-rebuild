"""Isolated first calls on the 48 keyword-gated MESSAGE sections.

The complete trigger remains private. Bind it to the original line and
section, not a token obtained by splitting a joined script. Preserve the
old no-input controls. No reply, inventory persistence or service calls.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_message_debits as old
from tools import stoneage_quest_request_message_index as index
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-KEYWORDS-20261226.json"
BLOB = "014301572df90046103021c62d84c92587a825a2"
COLUMNS = ["checks", "groups", "header", "ops", "cleared", "credit", "inserted",
           "post", "stop", "grant", "outer"]
LIMITS = dict(reply=False, service_execution=False, keyword_export=False, production_write=False,
              natural_route=False, completion=False, rollback_verified=False, general_rule=False)


def _scope():
    doc, table = index.collect()
    targets = {(r["script"], r["ordinal"]): r for r in table if r["keyword"]}
    previous = old.load_report()
    blocks = old._catalogue()
    grouped = defaultdict(dict)
    for (label, j, tag, state), prior in zip(old._cases(blocks, previous["conditions"]),
                                            previous["openings"], strict=True):
        block = blocks[label]
        key = index._key(block)
        if key not in targets:
            continue
        kind = old._verify_opening(block, label, j, tag, state, prior)
        require(j == 1 and (tag, kind) in (("primary", "skipped"), ("with17", "alternate"))
                and tag not in grouped[key], "incorrect empty-input controls")
        grouped[key][tag] = state, prior
    require(len(targets) == len(grouped) == previous["summary"]["primary"]["skipped"] == 48
            and len({p for p, _ in targets}) == 48 and sum(map(len, grouped.values())) == 60,
            "keyword denominator")
    result = []
    for key, ref in sorted(targets.items()):
        path, n = key
        block = blocks[path + "#" + str(n)]
        refs = block["item_numeric_refs"]
        state, _ = grouped[key]["primary"]
        require(ref["group"] == "debit_credit" and ref["number"] == -1 and len(ref["group_sizes"]) == 1
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == ref["section"]
                and block["source_file_sha"] == ref["script_sha256"]
                and refs["DelItem"] == list(state.ids) and len(state.ids) == len(refs["GetItem"]) == 1
                and len({state.ids[0], refs["GetItem"][0], 2479}) == 3, "keyword binding")
        result.append((ref, block, grouped[key]))
    return doc, result


def _cases(block, baseline):
    state, _ = baseline["primary"]
    reward, = block["item_numeric_refs"]["GetItem"]
    vectors = dict(empty=state, primary=state, held=replace(state, ids=state.ids+(reward,)),
                   full=replace(state, ids=state.ids+(2479,)*14), extra=replace(state, ids=state.ids*2),
                   missing=replace(state, ids=(2479,)))
    if "with17" in baseline:
        altered, _ = baseline["with17"]
        vectors.update(with17_empty=altered, with17=altered)
    return vectors


def _binding(data, script, block):
    lines = data.splitlines()
    ordinal = block["script_block_ordinal"]
    loc = block["source_type_line"] - 1
    indices = [j for j, line in enumerate(lines) if line.strip().startswith(b"TYPE:")]
    require(0 <= ordinal < len(indices) and indices[ordinal] == loc and lines[loc] == b"TYPE:MESSAGE"
            and lines[loc+1].startswith(b"EVENT:") and sha256(lines[loc+1][6:]).hexdigest()
            == block["condition_expression_decoded_cp950_UTF8_sha256"], "private source identity")
    end = lines.index(b"EventEnd", loc+2)
    values = [v[8:] for v in lines[loc+2:end] if v.startswith(b"KeyWord:")]
    require(len(values) == 1 and 0 < len(values[0]) < 64 and b"\0" not in values[0]
            and sum(v.startswith(b"KeyWord:") for v in lines) == 1
            and script.count(b"KeyWord:" + values[0] + b"|") == 1, "private trigger binding")
    # A joined-field split is a negative control only, never a source.
    first = [v[8:] for v in script.split(b"EventEnd")[ordinal].split(b"|") if v.startswith(b"KeyWord:")]
    require(len(first) == 1 and first[0] and values[0].startswith(first[0]), "control binding")
    return values[0], first[0]


def _call(probe, script, state, word):
    probe.word = word
    try:
        row, bag, _ = probe.step(script, *probe.start(state), None, None, None)
    finally:
        probe.word = b""
    require(not row["writes"] and not row["prices"] and probe.gold == probe.fixture_gold,
            "unexpected wallet action")
    returns = row["returns"]
    def outcome(name):
        result = returns.get(name, [])
        require(result in ([], [1], [0]), "ambiguous helper status")
        return result[0] if result else None
    return [row["checks"], returns["ExChangeManEventCheck"], row["header"], probe.ops, row["cleared"],
            row["requested"], row["inserted"], probe.state(bag), row["stop"],
            outcome("EventAddItem"), outcome("AcceptDel")]


def _observe(root, targets):
    raw, scripts = sources(root, [ref["script"] for ref, _, _ in targets])
    pins = {r["path"]: (r["original_size"], r["original_sha256"]) for r in frozen_catalogue()["source_scripts"]}
    probe = old._Opening(raw, symbols(raw))
    rows = []
    for ref, block, baseline in targets:
        path = ref["script"]
        script = scripts[path]
        data = checked(root, "data/npc/"+path, pins[path])
        word, first = _binding(data, script, block)
        runs = {}
        for tag, state in _cases(block, baseline).items():
            blank = tag in ("empty", "with17_empty")
            runs[tag] = _call(probe, script, state, b"" if blank else word)
            if blank:
                prior = baseline["primary" if tag == "empty" else "with17"][1]
                require(digest(dict(zip(COLUMNS[:-2], runs[tag][:-2], strict=True))) == digest(prior),
                        "empty-input opening changed")
        if first != word:
            runs["split_control"] = _call(probe, script, baseline["primary"][0], first)
        rows.append(runs)
    return rows


def _project(ref, block, baseline, tag, state, raw):
    obs = dict(zip(COLUMNS, raw, strict=True))
    if tag in ("empty", "with17_empty"):
        prior = baseline["primary" if tag == "empty" else "with17"][1]
        require(digest({k: obs[k] for k in COLUMNS[:-2]}) == digest(prior), "previous empty-input witness")
    checks, groups = obs["checks"], obs["groups"]
    silent = tag == "missing" and ref["script"] == "sainasu/event/oev_4d"
    require(checks and len(checks) == len(groups) and all(type(v) is int for v in checks+groups)
            and groups[-1] > 0, "opening scan")
    if tag == "missing":
        # The target is checked in the first scan and omitted from the
        # second. The silent fallback has no second scan at all.
        first = list(range(checks[-1]+1))
        second = [] if silent else [v for v in first if v != ref["ordinal"]]
        require(checks[-1] in (4, 5) and checks == first+second
                and groups == [1 if i == first[-1] else -1 for i in checks], "missing material scan")
    else:
        size = len(checks)//2
        require(size > 0 and checks[:size] == checks[size:] and groups[:size] == groups[size:]
                and groups[:size-1] == [-1]*(size-1), "repeated opening scan")
    selected = [checks[-1], groups[-1]]
    target = [ref["ordinal"], 1]
    match = tag in ("primary", "full", "held", "extra")
    if match:
        require(checks == list(range(ref["ordinal"]+1))*2, "direct check order")
    if tag == "with17":
        require(checks == [0, 0] and 1 <= groups[-1] <= 12, "prior message not selected")
    require((selected == target) == match and obs["stop"] == "return"
            and obs["header"] == (None if silent else [0, 4, 231]), "unexpected selection or window")
    before = old._post(state)
    expected = dict(ops=[], cleared=[], credit=[], inserted=[], post=before, grant=None, outer=None if silent else 1)
    if match:
        debit, = block["item_numeric_refs"]["DelItem"]
        reward, = block["item_numeric_refs"]["GetItem"]
        cleared = [s for s, v in before[0] if v == debit]
        retained = [pair for pair in before[0] if pair[1] != debit]
        require(cleared == ([5, 6] if tag == "extra" else [5]), "incorrect input slots")
        expected.update(ops=[["remove"] for _ in cleared]+[["create"], ["insert"]], cleared=cleared,
                        credit=[reward], inserted=[5], post=[[[5, reward]]+retained, *before[1:]], grant=1)
    require(digest({k: obs[k] for k in expected}) == digest(expected), "opening item or flag effect")
    return dict(before=before, selected=selected, status="selected" if match else "redirected", **obs)


def _expand(targets, rows):
    entries = []
    for (ref, block, baseline), runs in zip(targets, rows, strict=True):
        vectors = _cases(block, baseline)
        require(set(runs)-{"split_control"} == vectors.keys(), "control coverage")
        samples = {tag: _project(ref, block, baseline, tag, state, runs[tag]) for tag, state in vectors.items()}
        primary = samples.pop("primary")
        debit, = block["item_numeric_refs"]["DelItem"]
        reward, = block["item_numeric_refs"]["GetItem"]
        entry = dict(script=ref["script"], ordinal=ref["ordinal"], group=1, section=ref["section"],
                     debit_id=debit, credit_id=reward, controls=samples, **primary)
        if "split_control" in runs:
            require(digest(runs["split_control"]) == digest(runs["empty"]), "split control result")
            entry["split_control"] = _project(ref, block, baseline, "split_control",
                                              vectors["primary"], runs["split_control"])
        entries.append(entry)
    return entries


def _receipt(doc, targets, rows):
    entries = _expand(targets, rows)
    counters = Counter(tag for e in entries for tag in e["controls"])
    main = Counter(e["status"] for e in entries)
    split = sum("split_control" in e for e in entries)
    alternates = [e["controls"]["with17"]["selected"][1] for e in entries if "with17" in e["controls"]]
    require(counters == dict(empty=48, held=48, full=48, extra=48, missing=48, with17=12, with17_empty=12)
            and main == {"selected": 48} and split == 5 and sorted(alternates) == list(range(1, 13)),
            "coverage drift")
    all_runs = entries + [control for entry in entries for control in entry["controls"].values()]
    all_runs.extend(e["split_control"] for e in entries if "split_control" in e)
    summary = dict(sections=len(entries), groups=len(entries), counts=dict(main), controls=dict(counters),
                   split_controls=split, openings=len(all_runs), empty_verified=counters["empty"]+len(alternates),
                   changed=sum(e["before"] != e["post"] for e in all_runs),
                   removed=sum(len(e["cleared"]) for e in all_runs),
                   inserted=sum(len(e["inserted"]) for e in all_runs),
                   silent=sum(e["header"] is None for e in all_runs))
    return dict(schema="stoneage.quest.request-message-keywords.r1", carrier_sha256=CARRIER,
                index_blob=index.BLOB, debit_blob=old.BLOB, table_sha256=doc["table_sha256"],
                columns=COLUMNS, summary=summary, entries_sha256=digest(entries),
                observations=rows, limits=LIMITS.copy())


def collect(root=None):
    doc, targets = _scope()
    reference = _load(NAME, BLOB)
    rows = reference["observations"] if root is None else _observe(Path(root).resolve(), targets)
    result = _receipt(doc, targets, rows)
    require(serialize(result) == serialize(reference) and git_blob((serialize(result)+"\n").encode()) == BLOB,
            "keyword receipt changed")
    return result, _expand(targets, rows)


def report(root=None):
    receipt, entries = collect(root)
    return dict(entries=entries, **{k: v for k, v in receipt.items() if k not in ("observations", "columns")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    receipt, _ = collect(args.root)
    print(serialize(receipt if args.root or args.details else receipt["summary"]))

