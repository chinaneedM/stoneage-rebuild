"""First-window evidence for parsed minus-one ACCEPTs with roster checks.

Observe only the initial selection under a read-only, controlled roster.
Never send a reply. Material counts and levels are input fixtures, not
evidence of recruitment, player eligibility, debit or reward.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_roster as roster
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MINUS-ROSTER-20261226.json"
BLOB = "a416f540cf4a457d8f4ce4d571a02423e4aebb08"


def _targets():
    _, table = index.collect()
    blocks, _ = index._sources(frozen_catalogue())
    result = {}
    for row in table:
        key = row["script"], row["ordinal"]
        if row["group"] == "minus_one" and row["syntax"] == "parsed" and "PET" in blocks[key]["condition_keywords"]:
            require(key not in result and row["number"] == -1 and key != index.DAMAGED, "wrong roster section")
            result[key] = row
    require(len(result) == 48 and len({path for path, _ in result}) == 10
            and sum(len(r["group_sizes"]) for r in result.values()) == 75, "roster denominator")
    return result


# The callback indexes EventEnd slices. One slice lacks a standalone
# TYPE / EVENT pair in the source catalogue. Keep both ordinal spaces.
GAP = ("extra/event/M_3000", 3)
NAME_LOOKUP = "unsupported call _CHAR_getUseName at 43f040, caller 4a8b72"


def _logical(path, physical):
    if physical is None or physical == [-1, -1]:
        return physical
    i, j = physical
    require((path, i) != GAP, "uncatalogued selector")
    return [i - int(path == GAP[0] and i > GAP[1]), j]


def _groups(scripts, targets):
    # Join by order and verify the digest at every ordinal. Repeated
    # predicates alone are insufficient to identify the selected section.
    catalogue = {(b["script_path"], b["script_block_ordinal"]): b
                 for b in frozen_catalogue()["source_event_blocks"] if b["script_path"] in scripts}
    seen = set()
    for path, script in sorted(scripts.items()):
        parts = script.split(b"EventEnd")
        require(not parts[-1].strip(b"|"), "trailing script data")
        for k, block in enumerate(parts[:-1]):
            lines = block.split(b"|")
            kinds = [x[5:] for x in lines if x.startswith(b"TYPE:")]
            events = [x[6:] for x in lines if x.startswith(b"EVENT:")]
            if (path, k) == GAP:
                require(not kinds and not events, "ordinal gap changed")
                continue
            i, _ = _logical(path, [k, 1])
            b = catalogue[path, i]
            require(kinds == [b["raw_type"].encode("ascii")] and len(events) == 1 and
                    sha256(events[0]).hexdigest() == b["condition_expression_decoded_cp950_UTF8_sha256"],
                    "roster condition identity")
            seen.add((path, i))
            if (path, i) in targets:
                groups = _terms(events[0].decode("ascii"))
                require([len(g) for g in groups] == targets[path, i]["group_sizes"], "condition order changed")
                for j, terms in enumerate(groups, 1):
                    yield path, i, j, terms
    require(seen == set(catalogue), "roster script coverage")


def _vector(terms):
    flags = {"NOWEV": [], "ENDEV": []}
    ids, members, level = [], [], 1
    for key, op, value, other, count in terms:
        amount = 1 if count is None else count
        require(type(value) is int and type(amount) is int and 1 <= amount <= 5, "unexpected operand")
        if key == "PET":
            require(op in (">", "=") and type(other) is int and other > 0, "roster expression")
            members.extend([(other, 0, value + int(op == ">"))] * amount)
        elif key == "ITEM":
            require(op in ("=", "!=") and other is None, "item expression")
            if op == "=":
                ids.extend([value] * amount)
        elif key == "LV":
            require(op == ">" and other is None and count is None, "level expression")
            level = value + 1
        else:
            require(key in flags and op == "=" and other is None and count is None, "flag expression")
            flags[key].append(value)
    require(1 <= len(members) <= 5 and len(ids) <= 15, "unsupported fixture size")
    return Start(tuple(ids), tuple(sorted(flags["NOWEV"])), tuple(sorted(flags["ENDEV"])), level), tuple(members)


def _status(target, selected, stop):
    if stop == "_CHAR_getUseName":
        return "service_stop"
    if selected in (None, [-1, -1]):
        return "no_match"
    return "selected" if selected == target else "redirected"


def _open(probe, script, key, state, members):
    path, i, j = key
    probe.roster = tuple({53: code, 67: other, 8: level} for code, other, level in members)
    try:
        row, _, _ = probe.stage(script, *probe.start(state))
    except ValueError as e:
        if str(e) != NAME_LOOKUP or path != "jaruga/event/kikukuev":
            raise
        # The observer stopped before the first predicate returned. Neither
        # its ordinal nor a duplicate input implies a completed selection.
        require(probe.checked == [0] and not probe.results["_NPC_ExChangeManEventCheck"]
                and not (probe.ops or probe.windows or probe.prices or probe.writes)
                and not (probe.removed or probe.requested or probe.added or probe.ended)
                and probe.gold == probe.fixture_gold, "name lookup boundary changed")
        stop, physical, header = "_CHAR_getUseName", None, None
    else:
        require(not row["ops"] and row["state"] == _post(state), "mutation before reply")
        stop, physical, header = row["stop"], _selected(row), row["header"]
    finally:
        probe.roster = ()
    selected = _logical(path, physical)
    record = dict(status=_status([i, j], selected, stop), selected=selected, physical_selected=physical,
                  header=header, stop=stop, reads=len(probe.reads_pet))
    trace = [probe.checked, probe.results["_NPC_ExChangeManEventCheck"], probe.flag_reads, probe.reads_pet]
    return record, trace


def _observe(root, targets):
    raw, scripts = sources(root, [path for path, _ in targets])
    probe = roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 35, 42))
    entries = []
    for p, i, j, terms in _groups(scripts, targets):
        state, members = _vector(terms)
        primary, first = _open(probe, scripts[p], (p, i, j), state, members)
        short, second = _open(probe, scripts[p], (p, i, j), state, members[:-1])
        entries.append(dict(script=p, ordinal=i, group=j, section=targets[p, i]["section"],
                            input=_post(state), roster=[list(m) for m in members], **primary,
                            short=short, trace_sha256=digest([first, second])))
    return entries


def _check_window(key, observation):
    path, i, j = key
    selected = _logical(path, observation["physical_selected"])
    stop, header = observation["stop"], observation["header"]
    status = _status([i, j], selected, stop)
    require(serialize(selected) == serialize(observation["selected"]) and status == observation["status"]
            and type(observation["reads"]) is int and observation["reads"] >= 0, "selector or roster reads")
    if status == "service_stop":
        require(path == "jaruga/event/kikukuev" and header is None and selected is None, "invented service return")
    elif status == "no_match":
        require(header is None and stop == "_rand" and selected == [-1, -1], "fallback result")
    else:
        require(stop == "return" and selected[0] >= 0 and selected[1] >= 1 and header is not None,
                "missing opening")


def _package(targets, entries):
    expected = [(path, i, j) for (path, i), ref in targets.items()
                for j in range(1, len(ref["group_sizes"]) + 1)]
    keys = [(r["script"], r["ordinal"], r["group"]) for r in entries]
    require(serialize(keys) == serialize(expected), "missing, duplicated or reordered roster group")
    for key, row in zip(keys, entries):
        require(row["section"] == targets[key[:2]]["section"], "roster section changed")
        require(1 <= len(row["roster"]) <= 5 and all(f == 0 for _, f, _ in row["roster"])
                and row["reads"] > 0, "unobserved roster")
        _check_window(key, row)
        _check_window(key, row["short"])
    totals = Counter(r["status"] for r in entries)
    short = Counter(r["short"]["status"] for r in entries)
    hits = [r for r in entries if r["status"] == "selected"]
    require(totals == {"selected": 73, "service_stop": 2} and short == {"redirected": 52, "no_match": 23}
            and Counter(tuple(r["header"]) for r in hits) == {(0, 12, 235): 72, (0, 1, 231): 1},
            "opening matrix changed")
    summary = dict(scripts=len({path for path, i in targets}), sections=len(targets), groups=len(entries),
                   sections_selected=len({(r["script"], r["ordinal"]) for r in hits}),
                   selected=totals["selected"], redirected=totals["redirected"], no_match=totals["no_match"],
                   service_stop=totals["service_stop"], offers=sum(r["header"] == [0, 12, 235] for r in hits),
                   notices=sum(r["header"] == [0, 1, 231] for r in hits),
                   remapped=sum(r["selected"] != r["physical_selected"] for r in entries),
                   short_selected=short["selected"], short_redirected=short["redirected"],
                   short_no_match=short["no_match"], short_service_stop=short["service_stop"])
    return dict(schema="stoneage.quest.request-minus-roster.r1", carrier=CARRIER, index_blob=index.BLOB,
                ordinal_gap=list(GAP), summary=summary, entries=entries,
                limits=dict(native_roster=False, roster_write=False, field67_meaning=False, reply=False,
                            service_execution=False, transfer=False, reward=False, player_write=False,
                            natural_route=False))


def private_check(root):
    targets = _targets()
    return _package(targets, _observe(Path(root).resolve(), targets))


def verify(report):
    result = _package(_targets(), report["entries"])
    require(serialize(result) == serialize(report) and git_blob((serialize(report)+"\n").encode()) == BLOB,
            "roster observations or scope changed")
    return report


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
