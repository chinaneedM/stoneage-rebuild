"""Audit positive REQUEST numbers without an ACCEPT bearing the same number.

Treat EndSetFlg as a reference. Keep conflicting flag observations terminal,
and decline every pet offer before confirmation. No travel or service call.
"""
import argparse
from collections import defaultdict
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_uncertain as previous
from tools.stoneage_quest32_module_audit import CATALOG_BLOB
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import RequestProbe, Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-UNPAIRED-20261226.json"
BLOB = "530a3dccc4970a3c6f0c461c8f03bb705c1e7f51"
G, K = "giiru/event/event30_", "king/event69_"
# Script, section, literal predicate and independently supplied input.
REQUESTS = {
    29: (G+"2", 2, "ENDEV=4&ENDEV=30&NOWEV=54&ITEM=2548", Start((2548,), (54,), (4, 30))),
    30: (G+"1", 7, "ENDEV=4&ENDEV!=30", Start(end=(4,))),
    37: (previous.MAIL, 0, "LV>49&ENDEV!=38", Start(level=50)),
    54: (G+"2", 4, "ENDEV=4&NOWEV=30", Start(now=(30,), end=(4,))),
    66: ("poru/team01", 8, "NOWEV=64&ENDEV=65", Start(now=(64,), end=(65,))),
    67: ("poru/team02", 6, "NOWEV=64&ENDEV=55", Start(now=(64,), end=(55,))),
    68: ("poru/team03", 6, "NOWEV=64&ENDEV=55", Start(now=(64,), end=(55,))),
    69: (K+"3", 10, "ENDEV=4", Start(end=(4,))),
    70: (K+"4", 2, "ENDEV=4&NOWEV=69&ITEM=19623", Start((19623,), (69,), (4,))),
    72: (K+"14", 4, "ENDEV=4&ENDEV=69&ENDEV=70&NOWEV=71", Start(now=(71,), end=(4, 69, 70))),
    173: ("seimu/event/event01_2", 0, "ENDEV=4&ENDEV=34&ENDEV=33&ENDEV=32&ENDEV=105&NOWEV=172&ITEM=19550",
          Start((19550,), (172,), (4, 32, 33, 34, 105))),
}
# Target flag, source section, script, actual EventNo and predicate.
WRITERS = {
    (29, 1): (G+"6", -1, "ENDEV=4&NOWEV=29&ENDEV=30&NOWEV=54"),
    (30, 6): (K+"1", -1, "ENDEV=4&NOWEV=30&NOWEV=54"),
    (37, 0): (previous.HAND, 38, "NOWEV=37&LV>49&ITEM=2687&ITEM!=2697"),
    (54, 2): (K+"1", -1, "ENDEV=4&ENDEV=29&ENDEV=30&NOWEV=54&ITEM=2547"),
    (54, 3): (K+"1", -1, "ENDEV=4&ENDEV=29&ENDEV=30&NOWEV=54&ITEM=2532"),
    (66, 4): ("poru/mary04", 55, "NOWEV=66"),
    (67, 4): ("poru/mary06", 56, "NOWEV=67"),
    (68, 4): ("poru/mary05", 57, "NOWEV=68"),
    (69, 1): (K+"4", -1, "ENDEV=4&NOWEV=69&NOWEV=70"),
    (70, 12): (K+"7", -1, "ENDEV=4&ENDEV=69&NOWEV=70"),
    (72, 1): (K+"24", -1, "ENDEV=4&ENDEV=69&ENDEV=70&ENDEV=71&NOWEV=72"),
}
PET = {(54, 2), (66, 4), (67, 4), (68, 4), (70, 12), (72, 1)}
INDEPENDENT = {(54, 2): Start((2547,), (54,), (4, 29, 30)), (54, 3): Start((2532,), (54,), (4, 29, 30)),
               (70, 12): Start(now=(70,), end=(4, 69)), (72, 1): Start(now=(72,), end=(4, 69, 70, 71))}
FOLLOW = {29: (29, 1), 30: (30, 6), 66: (66, 4), 67: (67, 4), 68: (68, 4), 70: (69, 1)}


class _Probe(RequestProbe):
    allowed_flags = frozenset((*REQUESTS, 4, 32, 33, 34, 55, 56, 57, 64, 65, 71, 105, 172, 180))


def _decline(probe, script, bag, work, i):
    before = probe.state(bag)
    header = reply = None
    headers = []
    for _ in range(8):
        row, bag, work = probe.stage(script, bag, work, header, reply)
        require(row["state"] == before and not row["ops"]
                and _selected(row) == ([i, 1] if header is None else None), "unexpected offer")
        header = row["header"]
        require(header in ([0, 32, 235], [0, 12, 235]), "no safe decline")
        headers.append(header)
        if header[1] == 12:
            end, _, _ = probe.stage(script, bag, work, header, 8)
            require(not end["header"] and not end["ops"] and end["state"] == before, "decline changed state")
            return dict(section=i, headers=headers, decline=True, post=before)
        reply = 32
    raise ValueError("offer did not end")


def _observe(root):
    names = {r[0] for n, r in REQUESTS.items() if n != 37}
    names.update(r[0] for (n, _), r in WRITERS.items() if n != 37)
    raw, scripts = sources(root, names)
    probe = _Probe(raw, symbols(raw))
    req, outcomes = {}, {}

    def writer(key, bag, work):
        n, i = key
        script = scripts[WRITERS[key][0]]
        row = (_decline(probe, script, bag, work, i) if key in PET else
               compact(talk(probe, script, bag, work, decline=True)[0]))
        outcomes[f"{n}/{i}"] = row

    for n, (path, _, _, start) in REQUESTS.items():
        if n == 37:
            req["37"], outcomes["37/0"] = previous.load_report()["observations"]["prefix"]
            continue
        trace, bag, work = talk(probe, scripts[path], *probe.start(start), decline=True)
        req[str(n)] = compact(trace)
        if n == 30:
            extra, bag, work = talk(probe, scripts[REQUESTS[54][0]], bag, work, decline=True)
            carried = compact(extra)
        if n in FOLLOW:
            writer(FOLLOW[n], bag, work)
    for key, start in INDEPENDENT.items():
        writer(key, *probe.start(start))
    return dict(requests=req, writers=outcomes, carried_54=carried)


# Ordered counts of NOWEV=, NOWEV!=, ENDEV=, ENDEV!= and distinct sections.
COUNTS = {29: [4, 0, 11, 0, 14], 30: [9, 0, 23, 1, 26], 37: [1, 1, 3, 1, 4],
          54: [17, 0, 1, 0, 15], 66: [2, 0, 0, 0, 2], 67: [2, 0, 0, 0, 2], 68: [2, 0, 0, 0, 2],
          69: [12, 0, 104, 0, 63], 70: [7, 0, 101, 0, 55], 72: [17, 0, 10, 0, 15], 173: [0]*5}
MULTI = {(K+"11", 1): [122, 123], ("sainasu/event/event10", 0): [10, 12],
         ("sainasu/event/event11", 0): [11, 12]}


def _check_flags(rows, fields):
    counts = {n: [0]*4 for n in REQUESTS}
    sections = defaultdict(set)
    malformed = []
    for key, block in rows.items():
        expr = fields[key]
        require(sha256(expr).hexdigest() == block["condition_expression_decoded_cp950_UTF8_sha256"],
                "condition digest")
        for token in re.split(rb"[&,]", expr):
            if b"ENDEV" not in token and b"NOWEV" not in token:
                continue
            m = re.fullmatch(rb"(NOWEV|ENDEV)(!=|=)([0-9]+)", token)
            if not m:
                malformed.append((key, token))
                continue
            n = int(m[3])
            if n in counts:
                counts[n][2 * (m[1] == b"ENDEV") + (m[2] == b"!=")] += 1
                sections[n].add(key)
    require(malformed == [((G+"1", 2), b"ENDEV=4ENDEV=29")]
            and {n: values + [len(sections[n])] for n, values in counts.items()} == COUNTS,
            "literal flag coverage")


def _private_fields(root, cat, rows):
    fields = {}
    for ref in cat["source_scripts"]:
        name = ref["path"]
        raw = checked(root, "data/npc/" + name, (ref["original_size"], ref["original_sha256"]))
        i = -1
        found = {}
        for line in raw.splitlines():
            if line.startswith(b"EVENT:"):
                i += 1
                fields[name, i] = line[6:]
            if line.startswith(b"EndSetFlg:"):
                require(i >= 0 and i not in found and re.fullmatch(rb"[0-9]+(?:,[0-9]+)*", line[10:]),
                        "unreviewed flag assignment")
                found[i] = list(map(int, line[10:].split(b",")))
        expected = {j: MULTI.get((path, j), b["end_set_flags"]) for (path, j), b in rows.items()
                    if path == name and "EndSetFlg" in b["source_operations"]}
        require(found == expected, "raw flag assignment")
    require(fields.keys() == rows.keys(), "condition coverage")
    _check_flags(rows, fields)


def _catalogue(cat, root=None):
    blocks = cat["source_event_blocks"]
    rows = {(r["script_path"], r["script_block_ordinal"]): r for r in blocks}
    requests = [r for r in blocks if r["raw_type"] == "REQUEST" and r["event_number"] > 0]
    ids = {r["event_number"] for r in requests}
    absent = ids - {r["event_number"] for r in blocks if r["raw_type"] == "ACCEPT"}
    require(len(rows) == len(blocks) == 1349 and len(cat["source_scripts"]) == 295
            and len(ids) == 52 and absent == set(REQUESTS) and
            sum(r["event_number"] in absent for r in requests) == 11, "unpaired set")
    setters = [(n, name, i) for (name, i), b in rows.items() for n in b["end_set_flags"] if n in REQUESTS]
    require(sorted(setters) == sorted((n, v[0], i) for (n, i), v in WRITERS.items())
            and {k for k, b in rows.items() if "EndSetFlg" in b["has_noninteger_operation_arguments"]} ==
            MULTI.keys() and set(REQUESTS).isdisjoint(sum(MULTI.values(), [])), "flag setters")
    if root is not None:
        _private_fields(root, cat, rows)

    def section(name, i, number, role, literal):
        block = rows[name, i]
        require(block["source_End_found"] and block["raw_type"] == role and block["event_number"] == number
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(literal.encode()).hexdigest()
                and "NpcWarp" not in block["source_operations"], "section identity")
        return dict(script=name, ordinal=i, event_no=number, role=role, conditions=_terms(literal))

    result = {}
    for n, (name, i, expr, start) in REQUESTS.items():
        request = section(name, i, n, "REQUEST", expr)
        linked = []
        for (target, j), (other, actual, condition) in WRITERS.items():
            if n != target:
                continue
            require(("GetPet" in rows[other, j]["source_operations"]) == ((n, j) in PET),
                    "reward boundary")
            linked.append(section(other, j, actual, "REQUEST" if n == 37 else "ACCEPT", condition))
        result[str(n)] = dict(request=request, start=_post(start), setters=linked,
                              private_condition_counts=COUNTS[n], missing_setter=not linked)
    return result


def _owners(npc, root=None):
    paths = {v[0] for v in REQUESTS.values()} | {v[0] for v in WRITERS.values()}
    files = {v[0]: tuple(v[1:3]) for v in npc["source_files"]}
    templates = indexed(npc["template_rows"])
    result = defaultdict(list)
    for row in npc["create_rows"]:
        for path, kind, pin in row[15]:
            if path not in paths:
                continue
            template, = row[13]
            require(row[11] == "changeevent" and templates[tuple(template)][3:5] == ["changeevent", "ExChangeMan"]
                    and kind == "EXACT_SAME_NPC_SUBTREE_PATH" and files[path][1] == pin, "CREATE role")
            if root is not None:
                raw = checked(root, "data/npc/" + row[0], files[row[0]])
                require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "CREATE block")
            result[path].append([row[0], row[1], row[5]])
    reused = REQUESTS[173][0]
    require(result.keys() == paths and len(paths) == 18 and len(sum(result.values(), [])) == 19
            and [r[2] for r in result[reused]] == [41, 42], "multiple placements")
    return dict(result)


def _services(doc):
    segments = doc["source_control_segments"]
    refs = []
    for row in segments:
        now, end = (row[f"source_{kind}_number_values"] for kind in ("NOWEV", "ENDEV"))
        require(all(type(i) is int for i in now + end), "service flag type")
        ids = sorted(set(REQUESTS).intersection(now + end))
        if ids:
            refs.append(dict(script=row["script_path"], ordinal=row["source_segment_ordinal"],
                             active=now, completed=end, targets=row["source_warp_coordinate_triples"]))
    require(doc["source"]["parent_RAR_sha256"] == CARRIER and len(segments) == 313 and len(refs) == 10
            and {r["script"] for r in refs} == {G+"7", *(K+k for k in ("2","9","10","25","26"))}
            and all(len(r["targets"]) == 1 for r in refs), "service evidence")
    return refs


def _scope(root=None):
    return dict(catalogue_blob=CATALOG_BLOB, warp_blob=access.WARP_PIN, previous_blob=previous.BLOB,
                events=_catalogue(frozen_catalogue(), root), owners=_owners(read(NPC), root),
                services=_services(_load(access.WARP, access.WARP_PIN)),
                private_count_order=["NOWEV=", "NOWEV!=", "ENDEV=", "ENDEV!=", "sections"],
                excluded_malformed_term=[G+"1", 2], multi_setters=[[p, i, ids] for (p, i), ids in MULTI.items()])


def _request(n, start):
    section = [REQUESTS[n][1], 1]
    index = {30: 3, 54: 2, 70: 2, 72: 3, 173: 2}.get(n, 1)
    more = [None] * (index - 1)
    ack = [[32, 238], [1, 238]] if n == 29 else [[1, 231]]
    headers = [[32, 234]] * len(more) + [[12, 234]] + ack
    commands = {30: [["create"], ["insert"]], 70: [["remove"]]}.get(n, [])
    ids = {30: (2549,), 70: ()}.get(n, start.ids)
    after = replace(start, now=tuple(sorted((*start.now, n))), ids=ids)
    return dict(selected=[section, *more, section] + [None]*len(ack), headers=headers,
                replies=[4 if b == 12 else b for b, _ in headers], decline=True, stop="return",
                changes=[[index, [*commands, ["take", n]]]], cleared=[5] if n == 70 else [],
                requested=[2549] if n == 30 else [], inserted=[5] if n == 30 else [], post=_post(after))


def _expected():
    prior = previous.load_report()["observations"]["prefix"]
    req = {str(n): _request(n, spec[3]) for n, spec in REQUESTS.items() if n != 37}
    req["37"] = prior[0]
    extra = _request(54, replace(REQUESTS[54][3], ids=(2549,)))
    writers = {"37/0": prior[1]}
    for n, i in PET:
        start = _post(INDEPENDENT[n, i]) if (n, i) in INDEPENDENT else req[str(n)]["post"]
        headers = ([[0, 32, 235]] if n == 72 else []) + [[0, 12, 235]]
        writers[f"{n}/{i}"] = dict(section=i, headers=headers, decline=True, post=start)
    # These four sections set the supplied target but do not clear it.
    for n, i, start, pages, item in ((29, 1, req["29"]["post"], 4, 2551), (30, 6, extra["post"], 0, 2547),
                                    (54, 3, _post(INDEPENDENT[54, 3]), 0, None),
                                    (69, 1, req["70"]["post"], 1, None)):
        headers = [[32, 235]]*pages + [[12, 235]] + ([[32, 430]] if n == 30 else []) + [[1, 430]]
        bag, active, done, level, field = start
        require(n in active and n not in done, "wrong input to setter")
        post = [[] if n == 54 else bag + ([[6, item]] if item else []), active, sorted(done+[n]), level, field]
        ops = [["create"], ["insert"]] if item else [["remove"]] if n == 54 else []
        writers[f"{n}/{i}"] = dict(selected=[[i, 1]] + [None]*pages + [[i, 1]]*(len(headers)-pages),
            headers=headers, replies=[4 if b == 12 else b for b, _ in headers], decline=True,
            stop="return", changes=[[len(headers), [*ops, ["finish", n]]]],
            cleared=[5] if n == 54 else [], requested=[item] if item else [], inserted=[6] if item else [],
            post=post)
    return dict(requests=req, writers=writers, carried_54=extra)


def _package(obs, source):
    require(serialize(obs) == serialize(_expected()), "unpaired callbacks")
    overlap = sorted(k for k, row in obs["writers"].items() if set(row["post"][1]) & set(row["post"][2]))
    require(overlap == ["29/1", "30/6", "37/0", "54/3", "69/1"], "terminal conflicts")
    return dict(schema="stoneage.quest.request-unpaired.r1", carrier_sha256=CARRIER,
                sources=source, observations=obs,
                independent_inputs={f"{n}/{i}": _post(state) for (n, i), state in INDEPENDENT.items()},
                writer_prefixes={f"{n}/{i}": ([30, 54] if start == 30 else [start])
                                 for start, (n, i) in FOLLOW.items()} | {"37/0": [37]},
                summary=dict(requests=len(REQUESTS), reused=[37], overlap=overlap, no_setter=[173],
                             declined_pet_offers=sorted(f"{n}/{i}" for n, i in PET)),
                limits=dict(earned_inputs=False, native_flags=False, live_presence=False, route=False,
                            service=False, pet_transfer=False, random_reward=False, battle=False,
                            repaired_flags=False, overlap_reloaded=False, completed=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(data):
    require(serialize(_package(data["observations"], _scope())) == serialize(data)
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "unpaired receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
