"""Independent numeric controls for archived MESSAGE credit openings.

Distinguish inputs to the same grant, later-looking opening inputs and
replies stored in a separate Poru trial. Preserve roster controls, changed
slot order and refusals without inferring a journey or inventory carry.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_message_credit_effects as effects
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_redirect_messages as messages
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

TRIALS_SHA256 = "1c9babc05d94359c2656b907ea6f159eb2ef5134e689a654f57f19cf3dbcf459"


def _diff(a, b):
    return [k for k, x, y in zip(messages.FIELDS, a, b, strict=True) if not _same(x, y)]


def _reordered(a, b):
    return _diff(a, b) == ["slots"] and _same(sorted(v for _, v in a[0]), sorted(v for _, v in b[0]))


def _scope(trials, paths, blocks, flags):
    require(digest(trials) == TRIALS_SHA256 and Counter(k for k, _ in trials) ==
            dict(ordinary=1046, alternate=49, flag=107), "different first-call address table")
    for kind, w in trials:
        p = w["script"]
        if p not in paths:
            continue
        target = blocks[p, w["target"][0]]
        chosen = w["selected"]
        owner = None if chosen == [-1, -1] else blocks[p, chosen[0]]
        require(target["raw_type"] == "MESSAGE" and _same(chosen, w["physical_selected"])
                and w["stop"] == ("return" if owner else "_rand"), "different observed selection")
        link = dict(w, kind=kind, target_section=target[effects.SECTION],
                    selected_section=owner[effects.SECTION] if owner else None,
                    selected_type=owner["raw_type"] if owner else None)
        if kind == "flag":
            raw = flags["observations"][w["position"][1]]
            require(digest(raw) == w["trace"], "wrong flag observation")
            link["roster_reads"] = raw["roster_reads"]
        yield link


def _flag(r, w):
    # FLAGS stores [code, level] and fixes the middle member field at zero.
    party = [[code, 0, level] for code, level in w["roster"]]
    diff = _diff(r["before"], w["before"]) + ([] if _same(party, r["roster"]) else ["roster"])
    ops, cleared, requested, inserted, post = w["early_change"]
    slots = w["before"][0]
    require(w["script"] == r["script"] and w["case"] == "ended" and w["selected_type"] == "MESSAGE"
            and w["selected_section"] == r["selected_section"] and _same(w["selected"], r["selected"])
            and w["target"] != w["selected"] and _same(w["header"], r["header"])
            and _same(w["roster_reads"], 0) and not cleared and _same(ops, r["ops"])
            and _same(requested, r["requested"]) and _same(inserted, [5+len(slots)])
            and _same(post, [[*slots, [inserted[0], requested[0]]], *w["before"][1:]])
            and diff in ([], ["roster"], ["slots"]) and _same(post, r["post"]) == ("slots" not in diff),
            "different redirected flag grant, party or slot")
    return dict(w, normalized_roster=party, differences=diff, same_input=not diff)


def _calls(r, candidates):
    flags, openings, rejected = [], [], []
    for w in candidates:
        require(r["script"] == w["script"], "foreign first call")
        if w["kind"] == "flag":
            if (w["early_change"] and w["early_change"][2] and r["case"] == "primary"
                    and w["selected_section"] == r["selected_section"]):
                flags.append(_flag(r, w))
            continue
        if _same(r["post"], w["before"]):
            require(w["kind"] == "ordinary" and _same(w["roster"], r["roster"]) and r["added"]
                    and _same(w["selected"], w["target"]) and w["selected_type"] == "MESSAGE"
                    and w["selected_section"] != r["selected_section"] and _same(w["header"], [0, 4, 231])
                    and w["early_change"] is None, "wrong owner, roster or independent opening")
            openings.append(w)
        elif _same(r["before"], w["before"]):
            require(not _same(r["roster"], w["roster"]) and w["selected_section"] != r["selected_section"],
                    "unexpected same-input opening")
            rejected.append(dict(w, reason="different_roster"))
        elif _reordered(r["post"], w["before"]):
            require(w["kind"] == "alternate" and w["early_change"] is None, "unexpected slot control")
            rejected.append(dict(w, reason="reordered_input"))
        elif w["early_change"] and _reordered(r["post"], w["early_change"][-1]):
            require(w["kind"] == "ordinary" and w["selected_section"] != r["selected_section"]
                    and w["target"] != w["selected"] and not _same(r["requested"], w["early_change"][2]),
                    "reordered return belongs to another credit")
            rejected.append(dict(w, reason="reordered_return"))
    return flags, openings, rejected


def _poru_trials(doc, paths, blocks):
    specs, rows = [], []
    for n in poru.ASK:
        for key, p, s, ordinal, mode in poru.controls(n):
            specs.append([n, key, p, asdict(s), ordinal, mode])
            if p not in paths:
                continue
            raw = doc["observations"][str(n)]["controls"][key]
            require(_same(raw["selected"][0], [ordinal, 1] if ordinal >= 0 else [-1, -1]),
                    "wrong Poru control address")
            rows.append((p, ["observations", str(n), "controls", key], _post(s), raw))
    require(digest(specs) == doc["controls_sha256"], "wrong Poru inputs")
    # The declined offer has no recorded reply array. Its input is the
    # previous active observation. Keep it apart from the refill controls.
    boy, titan = doc["observations"]["63"], doc["observations"]["65"]
    rows.append((poru.GIVE[63], ["observations", "63", "offer"], boy["active"]["post"], boy["offer"]))
    rows.append((poru.GIVE[65], ["observations", "65", "independent"],
                 titan["preloaded"]["post"], titan["independent"]))
    rows.append((poru.GIVE[65], ["observations", "65", "repeat"], titan["independent"]["post"], titan["repeat"]))
    for path, position, before, raw in rows:
        offer = position[-1] == "offer"
        selected = raw["section"] if offer else raw["selected"][0]
        b = None if selected == [-1, -1] else blocks[path, selected[0]]
        if offer:
            require(b["raw_type"] == "ACCEPT" and raw["declined_header"] is None
                    and _same(raw["post"], before) and _same(raw["header"], [0, 12, 235]),
                    "different offer or refusal")
        yield dict(source=poru.NAME, blob=poru.BLOB, script=path, position=position, trace=digest(raw),
                   selected_section=b[effects.SECTION] if b else None, selected_type=b["raw_type"] if b else None,
                   first=selected, before=before, observation=raw)


def _poru_compare(r, w):
    require(r["script"] == w["script"] and not r["roster"], "wrong Poru control or party")
    raw = w["observation"]
    diff = _diff(r["before"], w["before"])
    same = _same(w["first"], r["selected"]) and w["selected_section"] == r["selected_section"]
    if same and (not diff or diff == ["now", "end"]):
        require(w["selected_type"] == "MESSAGE" and _same(raw["selected"], [r["selected"], None])
                and _same(raw["headers"], [r["header"][1:]]) and _same(raw["replies"], [r["header"][1]])
                and raw["stop"] == "return" and not raw["decline"] and not raw["cleared"]
                and _same(raw["changes"], [[0, r["ops"]]] if r["ops"] else [])
                and _same(raw["requested"], r["requested"]) and _same(raw["inserted"], r["inserted"])
                and _same(raw["post"], [r["post"][0], *w["before"][1:]]), "wrong independent reply or effect")
    require(same or diff, "same Poru input selected another section")
    return dict(w, differences=diff, same_selection=same, same_input=not diff)


def _join(parent, trials, flag_doc, poru_doc, catalogue):
    entries = parent["entries"]
    require(digest(entries) == parent["sha256"] == effects.report()["sha256"]
            and _same(poru_doc, _load(poru.NAME, poru.BLOB)), "different MESSAGE credit or Poru receipt")
    paths = {r["script"] for r in entries}
    blocks = {(r["script_path"], r["script_block_ordinal"]): r for r in catalogue}
    calls = list(_scope(trials, paths, blocks, flag_doc))
    controls = list(_poru_trials(poru_doc, paths, blocks))
    rows = []
    for r in entries:
        candidates = [w for w in calls if w["script"] == r["script"]]
        flags, openings, rejected = _calls(r, candidates)
        checks = [_poru_compare(r, w) for w in controls if w["script"] == r["script"]]
        rows.append(dict(r, flags=flags, openings=openings, poru=checks, rejections=rejected,
                         comparison_counts=dict(Counter(w["kind"] for w in candidates))))
    redirected = [w for w in calls if w["kind"] == "flag" and w["early_change"] and w["early_change"][2]]
    direct = [w for r in rows if r["status"] == "selected" for w in r["flags"]]
    require(sorted(w["position"] for w in redirected) == sorted(w["position"] for w in direct)
            and len(direct) == 6, "missing or repeated flag grant owner")
    return rows, dict(Counter(w["kind"] for w in calls), poru=len(controls))


def _summary(rows):
    flags = [w for r in rows if r["status"] == "selected" for w in r["flags"]]
    checks = [w for r in rows for w in r["poru"] if w["same_input"]]
    openings = [w for r in rows for w in r["openings"]]
    return dict(positions=len(rows), comparisons=sum(sum(r["comparison_counts"].values()) for r in rows),
                flag_grants=len(flags), flag_links=sum(len(r["flags"]) for r in rows),
                flag_inputs=dict(Counter(w["differences"][0] if w["differences"] else "same" for w in flags)),
                post_to_opening=len(openings), opening_traces=len({w["trace"] for w in openings}),
                rejections=dict(Counter(w["reason"] for r in rows for w in r["rejections"])),
                poru_comparisons=sum(len(r["poru"]) for r in rows), poru_same_inputs=len(checks),
                poru_replies=[w["observation"]["replies"][0] for w in checks],
                poru_different_flags=sum(w["same_selection"] and w["differences"] == ["now", "end"]
                                         for r in rows for w in r["poru"]),
                without_match=sum(not r["openings"] and not any(w["same_input"] for w in r["flags"] + r["poru"])
                                  for r in rows))


@cache
def _public():
    parent = effects.report()
    trials = [(k, w) for k, w in (*messages._ordinary(), *messages._operations()) if k != "debit"]
    rows, scope = _join(parent, trials, _load(messages.flags.NAME, messages.flags.BLOB),
                        poru.load_report(), frozen_catalogue()["source_event_blocks"])
    return serialize(dict(schema="stoneage.quest.request-message-credit-neighbors.r1", entries=rows,
                          sha256=digest(rows), summary=_summary(rows), same_script_addresses=scope,
                          sources=dict(credits=parent["sha256"], trials=TRIALS_SHA256, flags=messages.flags.BLOB,
                                       ordinary=messages.ordinary.BLOB, alternate=messages.alternates.BLOB, poru=poru.BLOB),
                          limits=dict(continuous_visit=False, reply_in_credit_archive=False, party_inferred=False,
                                      natural_inventory=False, player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    doc = json.loads(_public())
    if index is None:
        return doc
    require(type(index) is int and 0 <= index < len(doc["entries"]), "expected a MESSAGE credit index")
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
