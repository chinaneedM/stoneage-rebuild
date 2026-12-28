"""Reconcile CREATE owners for REQUEST and same-number ACCEPT catalogue rows.

Only identification of source metadata is in scope. Keep raw brace positions
separate from indexed NPC rows, and keep partial coordinates unqualified.
"""
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_sink as sink
from tools import stoneage_quest_request_sites as sites
from tools import stoneage_quest_request_unpaired as unpaired
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _sections(cat):
    blocks = cat["source_event_blocks"]
    numbers = {b["event_number"] for b in blocks if b["raw_type"] == "REQUEST" and b["event_number"] >= 0}
    selected = [b for b in blocks if b["raw_type"] == "REQUEST"
                or (b["raw_type"] == "ACCEPT" and b["event_number"] in numbers)]
    scripts = {b["script_path"] for b in selected}
    files = {s["path"]: s for s in cat["source_scripts"] if s["path"] in scripts}
    require(len(numbers) == 52 and len(files) == len(scripts) == 108
            and Counter(b["raw_type"] for b in selected) == dict(REQUEST=81, ACCEPT=134)
            and len({(b["script_path"], b["script_block_ordinal"]) for b in selected}) == 215
            and all(b["source_file_sha"] == files[b["script_path"]]["original_sha256"] for b in selected),
            "changed section selection")
    return selected, files


def _place(key, row, ref, occupied):
    corner, center = row[7:9]
    raw = ref["borncenter_numeric"]
    require(_same(row[9], 1), "changed population")
    if corner is None and center is None:
        require(key == ("my/chengren/chengren.create", 0) and _same(raw, [54, 50]),
                "unknown short center")
        return "short_center", []
    require((corner is None) != (center is None) and _same(center, raw), "different source shape")
    if center:
        require(_same(center[2:], [1, 1]), "changed center size")
        return "unit_center", []
    if not _same(corner[:2], corner[2:]):
        return "region", []
    others = sorted(occupied[row[5], *corner[:2]] - {key})
    return ("shared_cell" if others else "point"), [list(k) for k in others]


def _identities(cat, npc, scripts, baseline):
    files = {r[0]: r[2] for r in npc["source_files"]}
    rows, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    refs = {(r["create_source_path"], r["create_brace_ordinal"]): r
            for r in cat["source_creation_references"] if r["original_script_path"] in scripts}
    require(len(rows) == 4985 and len(refs) == 111 and
            cat["source"]["original_RAR_sha256"] == npc["original_rar_sha256"] == sites.CARRIER,
            "different carrier or source index")
    old = {tuple(r["key"]): r for r in baseline["sites"]}
    require(len(old) == len(baseline["sites"]) == 39, "prior reference scope")
    occupied = defaultdict(set)
    for key, row in rows.items():
        if (row[7] and row[7][:2] == row[7][2:]) or (row[8] and row[8][2:] == [1, 1]):
            occupied[row[5], *(row[7] or row[8])[:2]].add(key)
    owners = []
    for key, row in sorted(rows.items()):
        if not any(a[0] in scripts for a in row[15]):
            continue
        require(row[11] == "changeevent" and len(row[13]) == len(row[15]) == 1,
                "different role or ambiguous source")
        template = tuple(row[13][0])
        path, resolution, script_sha = row[15][0]
        require(templates[template][3:5] == ["changeevent", "ExChangeMan"]
                and files[template[0]] == cat["source"]["qualifying_template_source_sha256"]
                and resolution == "EXACT_SAME_NPC_SUBTREE_PATH"
                and script_sha == files[path] == scripts[path]["original_sha256"], "source mismatch")
        prior = old.pop(key, None)
        # Only use a corrected ordinal when the existing exact site check owns this block.
        raw = prior["raw_brace_ordinal"] if prior else key[1]
        require(type(raw) is int and (raw == key[1] or (key == sites.SINK and raw == 14))
                and (key != sites.SINK or raw == 14), "different brace correction")
        ref = refs.pop((key[0], raw), None)
        require(ref is not None and _same([ref[k] for k in ("create_source_sha", "original_script_path",
                "original_script_sha", "floorid", "graphic_alias_numeric")],
                [files[key[0]], path, script_sha, row[5], row[6]]), "wrong CREATE owner")
        kind, shared = _place(key, row, ref, occupied)
        if prior:
            require(_same([prior[k] for k in ("path", "block_sha256", "floor", "same_cell")],
                          [path, row[4], row[5], shared]), "old and new binding differ")
        owners.append(dict(key=list(key), raw_brace_ordinal=raw, script=path, floor=row[5],
                           block=row[4], create=files[key[0]], script_sha256=script_sha,
                           shape=kind, shared_with=shared, in_pair_sites=bool(prior)))
    require(not refs and not old and len(owners) == 111
            and Counter(o["script"] for o in owners) ==
            {p: r["create_source_references"] for p, r in scripts.items()}, "unbound CREATE reference")
    return owners


def _join(sections, owners):
    links = defaultdict(list)
    for owner in owners:
        links[owner["script"]].append(owner["key"])
    result = []
    for b in sorted(sections, key=lambda r: (r["script_path"], r["script_block_ordinal"])):
        keys = links[b["script_path"]]
        require(len(keys) in (1, 2), "ambiguous script ownership")
        result.append(dict(script=b["script_path"], ordinal=b["script_block_ordinal"], section=b[SECTION], metadata_sha256=digest(b),
                           role=b["raw_type"], number=b["event_number"], owners=keys,
                           closed=b["source_End_found"]))
    summary = dict(sections=len(result), scripts=len(links), owners=len(owners),
                   create_files=len({o["key"][0] for o in owners}), floors=len({o["floor"] for o in owners}),
                   prior_owners=sum(o["in_pair_sites"] for o in owners),
                   associations=dict(Counter(r["role"] for r in result for key in r["owners"])),
                   multi_owner_sections=sum(len(r["owners"]) > 1 for r in result),
                   multi_owner_scripts=sorted(p for p, keys in links.items() if len(keys) > 1),
                   shapes=dict(Counter(o["shape"] for o in owners)))
    return result, summary


def _crosscheck(owners, entries, sink_ref, points, relay):
    # The three independent receipts use three different address shapes.
    site, = (o for o in owners if o["key"] == list(sites.SINK))
    request, = (r for r in entries if r["number"] == 40 and r["role"] == "REQUEST")
    require(_same([sink_ref[k] for k in (1, 2, 5, 6, 7, 8)],
                  [request["ordinal"], site["floor"], site["key"][1], site["raw_brace_ordinal"],
                   site["block"], request["metadata_sha256"]]) and _same(request["owners"], [site["key"]]),
            "unverified shifted owner")
    locations = sorted([[o["floor"], o["key"][1], o["block"], o["script_sha256"]]
                        for o in owners if o["script"] in (quiz.ASK, quiz.GIVE)])
    require(len(locations) == 4 and _same(locations, sorted([r[0], r[1], r[4], r[5]] for r in points)),
            "different quiz owners")
    deliveries = [[*o["key"], o["floor"]] for o in owners if o["script"] == "seimu/event/event01_2"]
    require(len(deliveries) == 2 and _same(deliveries, relay), "different relay owners")


@cache
def _public():
    cat = frozen_catalogue()
    sections, scripts = _sections(cat)
    prior = sites.site_report()
    owners = _identities(cat, read(NPC), scripts, prior)
    entries, summary = _join(sections, owners)
    _crosscheck(owners, entries, sink.load_report()["sources"]["sections"][0],
                quiz.load_report()["points"], unpaired.load_report()["sources"]["owners"]["seimu/event/event01_2"])
    sources = dict(prior["blobs"], quiz=quiz.BLOB, sink=sink.BLOB, unpaired=unpaired.BLOB)
    return serialize(dict(schema="stoneage.quest.request-section-owners.r1", sources=sources,
                          entries=entries, owners=owners, summary=summary, sha256=digest([entries, owners]),
                          limits=dict(selected_instance=False, physical_presence=False, movement=False,
                                      short_center_expanded=False, player_write=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    doc = report()
    print(serialize({k: doc[k] for k in ("schema", "summary", "sha256")}))
