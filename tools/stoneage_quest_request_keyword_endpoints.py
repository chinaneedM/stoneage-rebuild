"""Verify fixed keyword stations, separate empty-bag grants and terminal stops.

Only pinned public observations are joined. Matching numbered items or NPC
references cannot establish movement, service completion, or a playable route.
"""
from collections import Counter

from tools import stoneage_quest_request_message_debits as messages
from tools import stoneage_quest_request_message_keywords as keywords
from tools import stoneage_quest_request_minus_openings as offers
from tools import stoneage_quest_request_unnumbered as starts
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, bindings, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

# CREATE file, script prefix, initial suffix, two station suffixes,
# terminal suffixes, first item and independently supplied completed flag.
FAMILIES = (
    ("jaruga/event/oev.create", "jaruga/event/oev_", "0", ("", "b"), ("ed1", "edb"), 2552, 2),
    ("sainasu/event/oev2.create", "sainasu/event/oev_", "0cd", ("c", "d"), ("edc", "edd"), 2575, 17),
)
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _sites(catalogue, npc, entries):
    linked, _, _ = bindings(catalogue, npc)
    rows = indexed(npc["create_rows"])
    hashes = {(b["script_path"], b["script_block_ordinal"]): b[SECTION]
              for b in catalogue["source_event_blocks"]}
    middle = {r["script"]: r for r in entries}
    require(len(middle) == len(entries) == 48, "keyword script coverage")
    sites = {}
    for file, prefix, start, sides, ends, first, _ in FAMILIES:
        names = [start, *(str(i)+suffix for suffix in sides for i in range(1, 13)), *ends]
        require({k for path, k in rows if path == file} == set(range(27)), "CREATE ordinal coverage")
        for k, name in enumerate(names):
            path = prefix + name
            site, = linked[path]
            row = rows[file, k]
            require(site.key == (file, k) and site.block_sha == row[4] and row[9] == 1
                    and row[7] == [site.x, site.y]*2 and row[15][0][0] == path,
                    "wrong entity binding")
            sites[path] = [file, k, site.floor, site.x, site.y, site.graphic]
            if 1 <= k <= 24:
                require(path in middle, "unbound keyword script")
                trial = middle.pop(path)
                material = first+(k-1)%12
                require(trial["section"] == hashes.get((path, trial["ordinal"])) and trial["group"] == 1
                        and trial["debit_id"] == material and trial["credit_id"] == material+1
                        and trial["status"] == "selected", "wrong station or material")
    require(not middle and len({tuple(s[2:5]) for s in sites.values()}) == len(sites) == 54,
            "missing or repeated fixed station")
    return sites


def _starts(doc, blocks, sites):
    refs = {s["key"]: s for s in doc["sections"]}
    results = []
    for _, prefix, suffix, _, _, item, flag in FAMILIES:
        p = prefix+suffix
        for i in (5, 6):
            key = f"{p}#{i}"
            ref, row = refs[key], doc["observations"][key]
            state = starts._inputs(starts._terms(ref["condition"]))
            require(state == Start(end=(flag,) if i == 5 else ()) and ref["owner"] == sites[p][:2]
                    and ref["section"] == blocks[p, i][SECTION] and ref["issued"] == [item],
                    "initial section, owner or empty input")
            require(row["selected"][0] == [i, 1] and row["stop"] == "return"
                    and row["replies"] == [4, 1] and row["requested"] == [item] and row["inserted"] == [5]
                    and row["post"] == _post(Start((item,), end=state.end)), "unobserved initial grant")
            results.append(dict(script=p, ordinal=i, group=1, section=ref["section"], site=sites[p],
                                before=_post(state), post=row["post"], credit_id=item))
    return results


def _ends(doc, blocks, sites):
    refs = messages._catalogue()
    cases = messages._cases(refs, doc["conditions"])
    terminal = {prefix+ending: (first+12, flag) for _, prefix, _, _, ends, first, flag in FAMILIES
                for ending in ends}
    results, redirected = [], []
    for (key, j, tag, state), row in zip(cases, doc["openings"], strict=True):
        b = refs[key]
        p, i = b["script_path"], b["script_block_ordinal"]
        if p not in terminal:
            continue
        item, flag = terminal[p]
        kind = messages._verify_opening(b, key, j, tag, state, row)
        require(state.ids == (item,) and b["item_numeric_refs"]["DelItem"] == [item]
                and b[SECTION] == blocks[p, i][SECTION], "terminal identity")
        if tag == "with17":
            require(kind == "alternate" and state.end == (17,) and row["post"] == _post(state)
                    and not row["ops"], "terminal alternate effect")
            redirected.append([p, i, row["checks"][-1], row["groups"][-1]])
            continue
        require(kind == "service" and state == Start((item,), end=(flag,) if p.endswith(("edb", "edc")) else ())
                and row["stop"] == messages.STOP and "post" not in row, "invented terminal result")
        results.append(dict(script=p, ordinal=i, group=j, section=b[SECTION], site=sites[p], before=_post(state),
                            debit_id=item, status="service_stop", stop=row["stop"]))
    require({r["script"] for r in results} == set(terminal) and len(results) == 4
            and redirected == [["sainasu/event/oev_edd", 1, 0, 1]], "terminal coverage")
    return sorted(results, key=lambda r: r["script"]), redirected[0]


def _competing(blocks, sites, entries):
    # Intermediate inputs are also named in three ACCEPT predicates per
    # region and item. Check the observed openings without assuming debits.
    alternatives = {(p, i): b for (p, i), b in blocks.items() if p in sites and b["raw_type"] == "ACCEPT"}
    expected = {(p, i, j) for (p, i), b in alternatives.items()
                for j in range(1, len(b["item_numeric_refs"]["DelItem"])+1)}
    seen = set()
    for row in entries:
        p, i = row["script"], row["ordinal"]
        if (p, i) not in alternatives:
            continue
        key = p, i, row["group"]
        require(key not in seen and row["section"] == alternatives[p, i][SECTION]
                and row["status"] == "selected" and row["header"] == [0, 12, 235], "alternative opening")
        seen.add(key)
    require(seen == expected and len(seen) == 72 and len(alternatives) == 18, "alternative coverage")
    for _, prefix, _, _, _, first, _ in FAMILIES:
        items = set(range(first, first+13))
        debit, credit = Counter(), Counter()
        for (p, _), b in blocks.items():
            refs = b["item_numeric_refs"]
            if any(items.intersection(values) for values in refs.values()):
                require(p in sites and p.startswith(prefix), "cross-family item reference")
            debit.update(items.intersection(refs.get("DelItem", [])))
            credit.update(items.intersection(refs.get("GetItem", [])))
        require(all(credit[n] == 2 and debit[n] == (2 if n == first+12 else 5) for n in items),
                "material reference counts")
    return dict(accept_sections=len(alternatives), accept_groups=len(seen))


def report():
    cat = frozen_catalogue()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]}
    middle = keywords.report()["entries"]
    sites = _sites(cat, read(NPC), middle)
    first = _starts(starts.load_report(), blocks, sites)
    last, alternate = _ends(messages.load_report(), blocks, sites)
    other = _competing(blocks, sites, offers.report()["entries"])
    return dict(schema="stoneage.quest.request-keyword-endpoints.r1", carrier=CARRIER,
                sources=[starts.BLOB, keywords.BLOB, messages.BLOB, offers.BLOB],
                starts=first, ends=last, sites=sites, with17_redirect=alternate,
                summary=dict(creates=len(FAMILIES), sites=len(sites), middle=len(middle),
                             starts=len(first), ends=len(last), **other),
                limits=dict(continuous_route=False, travel=False, earned_flags=False, service_result=False,
                            terminal_debit=False, confirmed_reward=False, player_write=False))


if __name__ == "__main__":
    print(serialize(report()))
