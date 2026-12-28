"""Join supplied debit slots to reference tables and interrupted insertions.

Only the 12 returned intervals with preloaded removals are in the slot table.
The independent return-address scan counts insertions, not items already held.
No stopped prefix is ever treated as a returned state or joined to a trial.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_collection_sources as collection
from tools import stoneage_quest_request_finish_calls as finish
from tools import stoneage_quest_request_interval_issues as issues
from tools import stoneage_quest_request_material_origins as origins
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_seventeen_sources as seventeen
from tools import stoneage_quest_request_sink as sink
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


MATERIALS = {13: [2428, 2429, 2430], 17: [2457, 2458, 2459], 39: [2698],
             40: [2706], 65: [18551, 18552]}
FOCUS = frozenset(v for ids in MATERIALS.values() for v in ids)
IDENTITY = (*finish.ADDRESS, "number", "script", "ordinal", "group", "section")


def _returned(contacts, ends):
    """Use physical positions, including controls, even if traces are equal."""
    def key(r):
        return r["source"], serialize(r["position"])

    indexed = {key(r): i for i, r in enumerate(ends)}
    require(len(indexed) == len(ends) == 136 and all(r["stop"] == "return" for r in ends)
            and len({key(r) for r in contacts}) == len(contacts) == 116, "duplicate or missing return")
    unique = list(ends)
    for c in contacts:
        i = indexed.get(key(c))
        require(_same(c["index"], i), "wrong return overlap")
        if i is None:
            unique.append(c)
        else:
            require(all(_same(c[k], ends[i][k]) for k in (*IDENTITY, "added")), "conflicting return")
    added = [item for r in unique for _, item in r["added"]]
    matches = [item for item in added if item in FOCUS]
    require(len(unique) == 200 and len(added) == 186 and not matches, "revisit returned insertions")
    return dict(interval_contacts=len(contacts), indexed=len(ends), overlap=len(contacts)+len(ends)-len(unique),
                addresses=len(unique), insertions=len(added), material_insertions=len(matches))


def _boundaries():
    for n, mod, site in ((39, ruri, 3), (40, sink, 1)):
        doc = _load(mod.NAME, mod.BLOB)["observations"]
        yield (n, mod, mod.PATHS[site], 1, ["observations", "boundary"], doc["boundary"],
               ["observations", "route", 0, "post"], doc["route"][0]["post"])
    doc = _load(poru.NAME, poru.BLOB)
    for name, ordinal in (("first", 3), ("second", 2)):
        yield (65, poru, poru.AUX, ordinal, ["observations", "65", "service_stops", name],
               doc["observations"]["65"]["service_stops"][name],
               ["service_inputs", name], doc["service_inputs"][name])


def _stopped(grant, prefix, boundary):
    n, mod, script, ordinal, position, raw, input_position, start = boundary
    item = prefix["item"]
    slot = prefix["inserted_at"]
    require(_same(grant[:4], [script, ordinal, "ACCEPT", -1]) and item in MATERIALS[n]
            and _same(raw["selected"], [[ordinal, 1]] * 2) and raw["stop"] == prefix["stop"] == ruri.SERVICE
            and "post" not in raw and "post" not in prefix and _same(raw["calls"], [["create"], ["insert"]])
            and _same(raw["requested"], [item]) and _same(raw["cleared"], [])
            and _same(raw["inserted"], [slot]) and _same(slot, 5 + len(start[0]))
            and _same(prefix["input"], start), "wrong interrupted source or invented return")
    return dict(kind="stopped_insertion", source=mod.NAME, blob=mod.BLOB, position=position,
                script=script, ordinal=ordinal, section=grant[4], trace=digest(raw),
                input_position=input_position, **prefix)


def _references(material, collected, linked):
    selected = [r for r in material["entries"] if r["number"] in MATERIALS]
    singles = {r["number"]: r for r in selected}
    require(len(selected) == 4 and _same(sorted(singles), [13, 39, 40, 65]) and all(
        _same([v["item"] for v in r["materials"]], MATERIALS[n])
        and _same(r["input_profiles"], 6 if n == 13 else 1)
        and all(v["listed"] is False for v in r["materials"]) for n, r in singles.items()),
        "different single-pair inputs")
    refs = {}
    scope = collected["private_scope"]
    variants = [row for row in scope["variants"] if row[2] in MATERIALS[13]]
    definitions = dict(collected["definitions"])
    require(_same(variants, [[352, 513, 2428], [353, 514, 2429], [354, 515, 2430]])
            and _same(scope["unlinked_variants"], [v for _, v, _ in variants])
            and not set(scope["unlinked_variants"]).intersection(g[-1] for g in scope["groups"])
            and _same(collected["roles"][0]["missing"], MATERIALS[13])
            and _same(collected["roles"][0]["event"], 13) and collected["roles"][0]["issued"] == 2431,
            "different unlinked material reference")
    for (line, variant, item), m in zip(variants, singles[13]["materials"], strict=True):
        require(m["definition"] == definitions[item] and _same(m["declared_grants"], [])
                and item in material["no_numeric_grant"], "unverified collection material")
        refs[item] = dict(kind="unlinked_variant", variant=variant, variant_line=line)

    links = linked["links"]
    require(_same(linked["gate"]["free_operands"], MATERIALS[17])
            and _same([v[0] for v in linked["definitions"]], [*MATERIALS[17], 2505])
            and _same([[v["item"], v["variant"], v["group"], v["encounter"], v["appearing_item"]]
                       for v in links], [[2457, 562, 404, 261, 2505], [2458, 560, 405, 262, 2505],
                                        [2459, 559, 406, 263, 2505]]), "different linked material reference")
    for link in links:
        refs[link["item"]] = dict(kind="linked_variant", **link)

    blocks = frozen_catalogue()["source_event_blocks"]
    declarations = {item: [] for item in FOCUS}
    for b in blocks:
        for op in ("GetItem", "GetRandItem"):
            for item in b["item_numeric_refs"].get(op, []):
                if item in declarations:
                    require(op == "GetItem", "random material grant")
                    declarations[item].append([b["script_path"], b["script_block_ordinal"], b["raw_type"],
                                               b["event_number"], b[origins.SECTION]])
    require(all(not declarations[item] for item in refs), "additional numeric source")
    for prefix, boundary in zip(material["warp_prefixes"], _boundaries(), strict=True):
        n, item = boundary[0], prefix["item"]
        require(item in MATERIALS[n] and item not in refs and len(declarations[item]) == 1,
                "ambiguous interrupted source")
        m = singles[n]["materials"][MATERIALS[n].index(item)]
        require(_same(m["declared_grants"], declarations[item]), "different grant declaration")
        refs[item] = _stopped(declarations[item][0], prefix, boundary)
    require(refs.keys() == FOCUS, "missing material source")
    return singles, refs


def _compare(ref, slot, item, initial, before):
    """Compare only the recorded slots. The two Poru inputs remain independent."""
    prefix = ref["input"][0] + [[ref["inserted_at"], item]]
    same = _same(prefix, before[0])
    require(_same(ref["supplied_slots"], before[0]) and _same(ref["same_slot_prefix"], same)
            and _same(ref["input"][1:], before[1:]), "wrong service input or handoff")
    return dict(slots=prefix, inserted_slot_matches=_same(ref["inserted_at"], slot),
                matches_initial_slots=_same(prefix, initial[0]), matches_delivery_slots=same,
                same_delivery_items=_same(sorted(v for _, v in prefix), sorted(v for _, v in before[0])),
                input_fields_match_initial=_same(ref["input"][1:], initial[1:]))


def _slots(row, end, singles, refs):
    n = row["number"]
    initial, before = row["initial"], end["before"]
    require(type(n) is int and n in MATERIALS and _same([row["start"], row["distance"]], [0, 1])
            and len(row["steps"]) == 2 and _same(initial, row["before"]) and _same(before, row["post"])
            and _same(row["profile"], end["interval"]) and _same(row["opening"], end["index"])
            and end["control"] == "normal" and _same(end["end_added"], [n]), "different supplied interval")
    first, last = row["steps"]
    name = row["profile"]["name"]
    if n == 17:
        route = ["observations", "17", "routes", name.removeprefix("supplied-")]
        pair = [[*route, j] for j in (0, 1)]
    elif n == 65:
        pair = [["observations", "65", k] for k in ("preloaded", "independent")]
    else:
        pair = [["trials", name, "complete", j, "result"] for j in (0, 1)]
    require(_same([first["position"], last["position"]], pair)
            and first["source"] == last["source"] and first["blob"] == last["blob"], "unrelated trials")
    removed = row["delivery_removed"]
    require(all(_same(row[k], first[k]) and _same(end[k], last[k]) for k in IDENTITY)
            and first["role"] == "REQUEST" and last["role"] == "ACCEPT" and _same(end["number"], n)
            and not first["removed"] and _same(last["removed"], removed)
            and _same(end["removed"], [[s["slot"], s["item"]] for s in removed])
            and _same(before[0], initial[0]+first["added"]), "different recorded debit or issue")
    if n != 17:
        require(_same(singles[n]["accept"], [end["script"], end["ordinal"]]), "wrong delivery section")
    given = [v for v in removed if v["origin"] == "initial"]
    other = [v for v in removed if v["origin"] != "initial"]
    require(_same([v["item"] for v in given], MATERIALS[n])
            and _same(sorted([[v["slot"], v["item"]] for v in given]), initial[0])
            and all(v["step"] is None for v in given)
            and _same(other, [dict(slot=s, item=v, origin="issue", step=0) for s, v in first["added"]]),
            "wrong preloaded slot or issue substitution")
    for i, v in enumerate(removed):
        if v["origin"] != "initial":
            continue
        slot, item = v["slot"], v["item"]
        ref = refs[item]
        comparison = _compare(ref, slot, item, initial, before) if ref["kind"] == "stopped_insertion" else None
        yield dict(**{k: end[k] for k in IDENTITY}, finish_position=row["finish_position"],
                   profile=row["profile"], request_position=row["position"], request_trace=row["trace"],
                   initial=initial, before=before, slot=slot, item=item, debit_index=i,
                   reference=ref, comparison=comparison)


def _summary(rows):
    comparisons = [r["comparison"] for r in rows if r["comparison"] is not None]
    return dict(endpoints=len({r["finish_position"] for r in rows}), slots=len(rows),
                materials=len({r["item"] for r in rows}), by_number=dict(Counter(str(r["number"]) for r in rows)),
                by_reference=dict(Counter(r["reference"]["kind"] for r in rows)),
                prefix_matches={k: sum(c[k] for c in comparisons) for k in (
                    "inserted_slot_matches", "matches_initial_slots", "matches_delivery_slots",
                    "same_delivery_items", "input_fields_match_initial")})


@cache
def _public():
    intervals, ends = issues.report(), finish.report()
    material, collected, linked = origins.report(), collection.report(), seventeen.report()
    singles, refs = _references(material, collected, linked)
    scope = _returned(intervals["contacts"], ends["entries"])
    rows, used = [], set()
    for r in intervals["entries"]:
        if not any(v["origin"] == "initial" for v in r["delivery_removed"]):
            continue
        i = r["finish_position"]
        require(type(i) is int and 0 <= i < len(ends["entries"]) and i not in used, "repeated or invalid endpoint")
        used.add(i)
        rows.extend(_slots(r, ends["entries"][i], singles, refs))
    require(len(used) == intervals["summary"]["with_preloaded_removals"] == 12
            and len(rows) == intervals["summary"]["removed"]["initial"] == 31
            and {r["item"] for r in rows} == FOCUS, "different preloaded scope")
    return serialize(dict(schema="stoneage.quest.request-preloaded-sources.r1", entries=rows,
                          summary=_summary(rows), sha256=digest(rows), returned_scope=scope,
                          sources=dict(intervals=intervals["sha256"], contacts=intervals["contacts_sha256"],
                                       finishes=ends["sha256"], origins=digest(material),
                                       collection=digest(collected), seventeen=digest(linked)),
                          limits=dict(material_acquisition_observed=False, sources_exhaustive=False,
                                      warp_return=False, drop_verified=False, prefix_continued=False,
                                      private_inputs_read=False, player_write=False, gameplay_enabled=False)))


def report(*, item=None):
    doc = json.loads(_public())
    if item is None:
        return doc
    require(type(item) is int and item in FOCUS, "expected a preloaded material id")
    rows = [r for r in doc["entries"] if r["item"] == item]
    return dict(item=item, entries=rows, summary=_summary(rows), sha256=digest(rows),
                scope_sha256=doc["sha256"], limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", type=int)
    args = parser.parse_args()
    try:
        result = report(item=args.item)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.item is not None else {k: result[k] for k in ("summary", "returned_scope", "sha256")}))
