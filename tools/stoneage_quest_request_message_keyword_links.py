"""Cross-check archived keyword observations against independent MESSAGE scans.

The blank controls have prior debit addresses. Equal actor fields do not
supply a keyword or connect independent calls. Long observations can have
multiple intended groups sharing one address. Keep the selected owner.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_message_debits as debits
from tools import stoneage_quest_request_message_keywords as keywords
from tools import stoneage_quest_request_message_long as long
from tools import stoneage_quest_request_message_openings as ordinary
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
FIELDS = ("slots", "now", "end", "level", "field17")
CANDIDATES = "f07a35894d1566de88237adf3c3555acb68e7ad73141b4ec2102ead3c4b313ef"


def _ref(module, position, raw):
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw))


def _differences(a, b):
    return [k for k, x, y in zip(FIELDS, a, b, strict=True) if not _same(x, y)]


def _prior(paths):
    doc = debits.load_report()
    blocks = debits._catalogue()
    cases = list(debits._cases(blocks, doc["conditions"]))
    require(digest([[k, j, t, _post(s)] for k, j, t, s in cases]) == doc["inputs_sha256"],
            "changed debit input order")
    for n, ((key, j, tag, state), row) in enumerate(zip(cases, doc["openings"], strict=True)):
        b = blocks[key]
        path = b["script_path"]
        if path not in paths:
            continue
        require(debits._verify_opening(b, key, j, tag, state, row) ==
                {"primary": "skipped", "with17": "alternate"}.get(tag), "unrelated prior opening")
        yield dict(**_ref(debits, ["openings", n], row), kind="debit", script=path, case=tag,
                   target=[b["script_block_ordinal"], j], before=_post(state),
                   selected=[row["checks"][-1], row["groups"][-1]], **row)


def _inputs(module, paths):
    if module is ordinary:
        doc = ordinary.collect()
        targets = ordinary._targets()
        keys = ordinary._keys(targets)
        require(digest(keys) == doc["keys_sha256"], "different ordinary scope")
        inputs = ((p, state, [[i, j]]) for (p, i, j), state in ordinary._vectors(keys, doc["inputs"]))
    else:
        doc = _load(long.NAME, long.BLOB)
        _, table = long.index.collect()
        vectors = list(long._vectors(long._targets(table), doc["supplement"]))
        require(digest([[p, i, j, _post(s), m] for p, i, j, s, m in vectors]) == doc["vectors_sha256"],
                "different long input order")
        aliases = defaultdict(list)
        for p, i, j, state, _ in vectors:
            aliases[p, state].append([i, j])
        inputs = ((p, s, aliases[p, s]) for p, s in long._unique(vectors))
    for n, ((p, s, intended), raw) in enumerate(zip(inputs, long._expand(doc), strict=True)):
        if p not in paths:
            continue
        target = intended[0]
        checks, groups, header, stop, effect = raw
        if module is ordinary:
            chosen = ordinary._entry(targets, (p, *target), s, raw)["selected"]
        else:
            chosen, _, _ = long._classify(raw, *target)
        require(_same(chosen, [checks[-1], groups[-1]]) and groups[-1] > 0
                and stop == "return" and effect is None, "different MESSAGE scan or early effect")
        yield dict(**_ref(module, ["indices", n], raw), pattern_position=["patterns", doc["indices"][n]],
                   kind="ordinary" if module is ordinary else "long", script=p, target=target, targets=intended,
                   before=_post(s), selected=chosen, checks=checks, groups=groups, header=header, stop=stop)


def _bind(w, blocks):
    p = w["script"]
    targets = [blocks[p, i] for i, j in w.get("targets", [w["target"]])]
    chosen = blocks[p, w["selected"][0]]
    require(all(b["raw_type"] == "MESSAGE" for b in [*targets, chosen]), "foreign MESSAGE section")
    return dict(w, target_section=targets[0][SECTION], target_sections=[b[SECTION] for b in targets],
                selected_section=chosen[SECTION], redirected=not _same(w["target"], w["selected"]))


def _trials(index, row, runs, blocks):
    trials = {"primary": row, **row["controls"]}
    if "split_control" in row:
        trials["split_control"] = row["split_control"]
    require(trials.keys() == runs.keys(), "different keyword trial coverage")
    result = {}
    for tag, trial in trials.items():
        b = blocks[row["script"], trial["selected"][0]]
        require(b["raw_type"] == "MESSAGE" and _same(runs[tag], [trial[k] for k in keywords.COLUMNS]),
                "wrong keyword selection or original observation")
        result[tag] = dict(**_ref(keywords, ["observations", index, tag], runs[tag]),
                           selected_section=b[SECTION], selected=trial["selected"])
    require(row["section"] == result["primary"]["selected_section"]
            and _same(row["post"], trials["extra"]["post"])
            and not _same(row["before"], trials["extra"]["before"]), "unverified shared return")
    for tag, previous in (("with17", "with17_empty"), ("split_control", "empty")):
        if tag in trials:
            require(_same(trials[tag], trials[previous]) and result[tag]["position"] != result[previous]["position"],
                    "different control or merged address")
    return result


def _blank(row, tag, candidates):
    trial = row["controls"][tag]
    links = []
    for w in candidates:
        if not _same(w["before"], trial["before"]):
            continue
        require(w["script"] == row["script"] and all(_same(w[k], trial[k]) for k in
                ("selected", "header", "checks", "groups", "stop")), "different blank control")
        if w["kind"] == "debit":
            require(w["target_section"] == row["section"] and w["redirected"]
                    and w["case"] == ("primary" if tag == "empty" else "with17")
                    and all(_same(w[k], trial[k]) for k in keywords.COLUMNS[:-2]),
                    "wrong prior address or retained debit fields")
        else:
            require(w["redirected"] == (w["kind"] == "long" and tag == "empty"),
                    "wrong intended group on independent blank observation")
        links.append(w)
    kinds = [w["kind"] for w in links]
    require(kinds in (["debit", "ordinary"], ["debit", "ordinary", "long"]) if tag == "empty"
            else kinds == ["debit", "long"], "incomplete blank address set")
    return links


def _missing(row, candidates):
    trial = row["controls"]["missing"]
    matches = [w for w in candidates if _same(w["selected"], trial["selected"])]
    require(len(matches) == 1, "ambiguous missing-material comparison")
    w, = matches
    diff = _differences(trial["before"], w["before"])
    # The keyword probe checks the intended ordinal once before the
    # fallback. The separate blank MESSAGE scan omits that check.
    checks, groups = trial["checks"].copy(), trial["groups"].copy()
    offset = checks.index(row["ordinal"])
    skipped = [checks.pop(offset), groups.pop(offset)]
    require(w["script"] == row["script"] and w["kind"] == "ordinary" and not w["redirected"]
            and _same(w["header"], trial["header"]) and diff in (["slots"], ["slots", "end"])
            and _same(skipped, [row["ordinal"], -1])
            and _same([checks, groups], [w["checks"], w["groups"]]), "wrong fallback or scan difference")
    return dict(w, differences=diff, omitted_check=offset)


def _row(index, row, runs, candidates, blocks):
    trials = _trials(index, row, runs, blocks)
    empty = _blank(row, "empty", candidates)
    prior17 = _blank(row, "with17_empty", candidates) if "with17_empty" in trials else []
    missing = _missing(row, candidates)
    exact, other = [], []
    for w in candidates:
        if not _same(w["before"][0], row["post"][0]):
            continue
        diff = _differences(row["post"], w["before"])
        require(w["script"] == row["script"] and w["kind"] in ("ordinary", "long")
                and _same(w["header"], [0, 4, 231]) and diff in ([], ["end"])
                and w["selected_section"] != row["section"], "wrong post-state comparison")
        (other if diff else exact).append(dict(w, differences=diff))
    require((exact or other) and len({w["trace"] for w in exact}) <= 1,
            "missing same-slot comparison or inconsistent duplicate target")
    address = {k: trials["primary"][k] for k in ("source", "blob", "position", "trace")}
    return dict(row, **address, index=index, trials=trials, empty_links=empty, with17_links=prior17,
                missing_link=missing, post_links=exact, post_differences=other)


def _join(doc, entries, candidates, catalogue):
    require(digest(entries) == doc["entries_sha256"] and git_blob((serialize(doc)+"\n").encode()) == keywords.BLOB,
            "changed keyword observations")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in catalogue}
    by_path = defaultdict(list)
    addresses = set()
    for w in candidates:
        key = w["source"], tuple(w["position"])
        require(key not in addresses, "repeated first-call address")
        addresses.add(key)
        by_path[w["script"]].append(_bind(w, blocks))
    require(digest(candidates) == CANDIDATES
            and Counter(w["kind"] for w in candidates) == dict(debit=60, ordinary=536, long=704)
            and set(by_path) == {r["script"] for r in entries}, "wrong same-script comparison scope")
    return [_row(i, r, runs, by_path[r["script"]], blocks)
            for i, (r, runs) in enumerate(zip(entries, doc["observations"], strict=True))]


def _summary(rows):
    blanks = [w for r in rows for w in r["empty_links"] + r["with17_links"]]
    posts = [w for r in rows for w in r["post_links"]]
    return dict(groups=len(rows), trial_addresses=sum(len(r["trials"]) for r in rows),
                blank_links=dict(Counter(w["kind"] for w in blanks)),
                blank_long_redirects=sum(w["kind"] == "long" and w["redirected"] for w in blanks),
                split_controls=sum("split_control" in r for r in rows), with17=sum(bool(r["with17_links"]) for r in rows),
                missing_slots_only=sum(r["missing_link"]["differences"] == ["slots"] for r in rows),
                missing_slots_end=sum("end" in r["missing_link"]["differences"] for r in rows),
                silent=[r["index"] for r in rows if r["missing_link"]["header"] is None],
                post_groups=sum(bool(r["post_links"]) for r in rows),
                post_links=dict(Counter(w["kind"] for w in posts)),
                post_redirects=sum(w["redirected"] for w in posts),
                post_pairs=sum(len(r["post_links"]) == 2 for r in rows),
                post_end_differences=sum(len(r["post_differences"]) for r in rows),
                no_equal_post=[r["index"] for r in rows if not r["post_links"]])


@cache
def _public():
    doc, entries = keywords.collect()
    paths = {r["script"] for r in entries}
    candidates = [*_prior(paths), *_inputs(ordinary, paths), *_inputs(long, paths)]
    rows = _join(doc, entries, candidates, frozen_catalogue()["source_event_blocks"])
    return serialize(dict(schema="stoneage.quest.request-message-keyword-links.r1", entries=rows,
                          summary=_summary(rows), sha256=digest(rows),
                          sources=dict(keywords=keywords.BLOB, debits=debits.BLOB, ordinary=ordinary.BLOB,
                                       long=long.BLOB, candidates=digest(candidates)),
                          limits=dict(keyword_export=False, same_trigger_inferred=False, continuous_visit=False,
                                      new_observations=False, reply=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a keyword group index")
    return doc["entries"][index]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.index is not None else {k: result[k] for k in ("summary", "sha256")}))
