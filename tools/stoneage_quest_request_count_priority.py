"""Read-only opening controls for nine quantity redirects in three PC files.

Keep the original condition order. Compare separate occupied slots, a
single controlled item field, unrelated filler and two separated items.
The synthetic fields establish no natural inventory or delivery behavior.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_redirects as earlier
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-COUNT-PRIORITY-20261226.json"
BLOB = "70001779c1cabe8a40f84f8cbcacb9a5f13c19de"
PATHS = {f"sainasu/event/nevent03_{i}":2468+i for i in (1,2,3)}
THRESHOLDS = ((14,), (11,12,13), (9,8,10), (7,6,5), (4,3,2,1))
MISS = ((1,2),(1,3),(2,3))
FILLER = 2479


def _sections():
    blocks = {_key(r):r for r in frozen_catalogue()["source_event_blocks"] if r["script_path"] in PATHS}
    require(len(blocks) == 15, "changed count catalogue")
    bound = {}
    for path, item in PATHS.items():
        for i, group in enumerate(THRESHOLDS):
            expr = ",".join(f"ITEM={item}*{n}" for n in group)
            row = blocks[path,i]
            require(row["source_End_found"] and row["raw_type"] == ("MESSAGE" if i == 4 else "ACCEPT")
                    and sha256(expr.encode("ascii")).hexdigest() ==
                    row["condition_expression_decoded_cp950_UTF8_sha256"], "changed quantity order")
            bound[path,i] = row["source_section_decoded_cp950_normalized_UTF8_sha256"]
    return bound


def _inputs(item):
    for n in range(16):
        yield "unit", n, {5+j:(item,1) for j in range(n)}
        yield "single", n, {19:(item,n)}
        if n < 15:
            yield "filled", n, {i:((FILLER if i < 20-n else item),1) for i in range(5,20)}
        if n >= 8:
            yield "split_left", n, {5:(item,n-1),19:(item,1)}
            yield "split_right", n, {5:(item,1),19:(item,n-1)}


def _measure(root):
    raw, scripts = sources(Path(root),PATHS)
    probe = earlier.offers.OpeningProbe(raw,symbols(raw))
    probe.allowed_flags, probe.display = frozenset(), None
    rows = []
    for path,item in PATHS.items():
        for _,_,bag in _inputs(item):
            probe.start(Start())
            row,post,_ = probe.step(scripts[path],bag,{},None,None,None)
            require(post == bag and not any((probe.ops,probe.writes,probe.added,probe.removed,probe.ended,
                    probe.requested,probe.prices,probe.now,probe.end))
                    and probe.flag_reads == [["end",-1,0]]*len(row["checks"])
                    and probe.gold == probe.fixture_gold and (probe.level,probe.field17) == (1,20),
                    "unexpected count opening change")
            read_slots = [sorted(h-1000 for h in probe.reads[k]) for k in (0,8)]
            rows.append([row["checks"],row["returns"]["ExChangeManEventCheck"],row["header"],
                         row["stop"],*read_slots])
    return rows


# Frozen observations, indexed by the input count of separate unit slots.
# A tuple is the selected section and one-based group. No confirmation runs.
UNIT_SELECTIONS = (None,(4,4),(4,3),(4,2),(4,1),(3,3),(3,2),(3,1),
                   (2,2),(2,1),(2,1),(1,1),(1,1),(1,1),(0,1),(0,1))


def _verify(item, tag, n, bag, observed):
    # The field-zero control still contains a physical item.
    selected = UNIT_SELECTIONS[1 if (tag,n) == ("single",0) else n]
    if selected is None:
        expected = [list(range(5)),[-1]*5,None,"_rand"]
    else:
        i,j = selected
        require((i,j) not in MISS, "new priority observation")
        header = [0,4,231] if i == 4 else [0,12,235]
        expected = [list(range(i+1))*2,([-1]*i+[j])*2,header,"return"]
    inspected = sorted(bag)
    if n == 15 and tag in ("unit","split_left"):
        inspected.remove(19)
    matching = [slot for slot in inspected if bag[slot][0] == item]
    require(serialize(observed) == serialize([*expected,inspected,matching]),
            "changed physical read set, header or group")
    return dict(layout=tag, parameter=n, slots=[[i,*pair] for i,pair in sorted(bag.items())],
                selected=list(selected) if selected else None, header=observed[2], stop=observed[3],
                read_id=observed[4], read_field8=observed[5])


def _targets(sections):
    from tools import stoneage_quest_request_priority_review as priority
    keys = sorted(priority.outputs())
    expected = [(p,i,j,sections[p,i]) for p in PATHS for i,j in MISS]
    require(keys == expected, "unbound quantity gaps")
    return keys


def _join(sections,keys,observations):
    cases = [(p,item,tag,n,bag) for p,item in PATHS.items() for tag,n,bag in _inputs(item)]
    records = []
    for (p,item,tag,n,bag),obs in zip(cases,observations,strict=True):
        row = _verify(item,tag,n,bag,obs)
        records.append(dict(script=p,**row))
    require(len({serialize([r["script"],r["slots"]]) for r in records}) == len(records) == 189,
            "duplicate count controls")
    require(keys == [(p,i,j,sections[p,i]) for p in PATHS for i,j in MISS],
            "changed redirect target")
    counts = Counter(r["layout"] for r in records)
    headers = Counter(r["header"][2] if r["header"] else 0 for r in records)
    require(headers == {235:144,231:39,0:6}, "unexpected window totals")
    metadata = [[p,i,section] for (p,i),section in sorted(sections.items())]
    return dict(schema="stoneage.quest.request-count-priority.r1", carrier=CARRIER,
                catalogue_blob=CATALOGUE_BLOB, opening_blob=earlier.offers.BLOB,
                sections_sha256=digest(metadata), targets=keys, inputs_sha256=digest(cases),
                entries_sha256=digest(records), observations=observations,
                columns=["checks","groups","header","stop","read_id","read_field8"],
                summary=dict(scripts=len(PATHS), sections=len(sections), targets=len(keys),
                    controls=len(records), layouts=dict(counts), offers=headers[235],
                    messages=headers[231], random_stops=headers[0], new_selections=0),
                limits=dict(native_stacking=False, normal_zero_field=False, reply=False, transfer=False,
                            universal_priority=False, player_write=False, gameplay_enabled=False)),records


def collect(root=None):
    doc = _load(NAME,BLOB)
    sections = _sections()
    observed = doc["observations"] if root is None else _measure(root)
    result, rows = _join(sections,_targets(sections),observed)
    require(serialize(result) == serialize(doc) and git_blob((serialize(result)+"\n").encode()) == BLOB,
            "changed count receipt")
    return result,rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc,rows = collect(args.root)
    print(serialize(doc if args.root else rows if args.details else doc["summary"]))
