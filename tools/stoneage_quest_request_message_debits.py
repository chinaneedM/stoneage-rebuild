"""Audit MESSAGE openings with declared item removals on a fixed PC input.

Only the opening call is observed. Keep the entire check order, including
declared sections that were never checked. No reply, service or save.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_condition_coverage as conditions
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _terms
from tools.stoneage_quest_request_probe import RequestProbe, Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-DEBITS-20261226.json"
BLOB = "a28594d7546c1ead6a930aee79ba2b5fdba15d13"
STOP = "_NPC_EventAddPet"
MISSING = "giiru/event/ev28_end#3"
SINK = "giiru/event/sink/sink02#5"
TIGER = "sainasu/event/tiger_water.arg#1"
RETURN = "seimu/event/event01_1#3"
BAIT = "jaruga/event/bait_01#23"


def _catalogue():
    blocks = frozen_catalogue()["source_event_blocks"]
    selected = {}
    for b in blocks:
        if b["raw_type"] != "MESSAGE":
            continue
        debit = b["item_numeric_refs"].get("DelItem", [])
        require(b["source_operations"].get("DelItem",0) == int(bool(debit)), "unindexed debit")
        if not debit:
            continue
        key = b["script_path"]+"#"+str(b["script_block_ordinal"])
        require(b["source_End_found"] and key not in selected and len(set(debit)) == len(debit),
                "ambiguous debit")
        selected[key] = b
    require(len(selected) == len({b["script_path"] for b in selected.values()}) == 57, "message scope")
    return selected


def _read(root, blocks):
    pins = {s["path"]:(s["original_size"],s["original_sha256"])
            for s in frozen_catalogue()["source_scripts"]}
    groups = {}
    for key,b in blocks.items():
        path, i = b["script_path"], b["script_block_ordinal"]
        raw = checked(root, "data/npc/"+path, pins[path])
        lines = [v for v in raw.splitlines() if v.strip().startswith((b"TYPE:",b"EVENT:"))]
        kind, line = lines[2*i:2*i+2]
        require(kind == b"TYPE:MESSAGE" and line.startswith(b"EVENT:") and pins[path][1] == b["source_file_sha"],
                "wrong section")
        groups[key] = _terms(line[6:].decode("ascii"))
    return groups


def _verify_groups(blocks, groups):
    require(set(blocks) == set(groups), "missing opening")
    for key,b in blocks.items():
        words, counts = [], Counter()
        for group in groups[key]:
            tokens = []
            for field, op, v, interval, count in group:
                require(type(v) is int and interval is count is None and (
                        (field == "LV" and op == ">") or (field in ("NOWEV","ENDEV") and op == "=")
                        or (field == "ITEM" and op in ("=","!="))), "unknown term")
                tokens.append(field+op+str(v))
                counts[field] += 1
            words.append("&".join(tokens))
        require(counts == b["condition_keywords"] and sha256(",".join(words).encode("ascii")).hexdigest()
                == b["condition_expression_decoded_cp950_UTF8_sha256"], "wrong message condition")
    require(Counter(map(len,groups.values())) == {1:55,2:1,5:1}, "branch count")


def _cases(blocks, groups):
    for key in sorted(blocks):
        for j,terms in enumerate(groups[key],1):
            state,_ = conditions._input(terms)
            if key == MISSING:
                ids = tuple(n for n in (2507,2509,2511,2513,2515) if n != terms[1][2])
                state = Start(ids,(28,),level=31)
            if key == RETURN and j == 2:
                state = replace(state,level=0)
            require([k for k,g in enumerate(groups[key],1) if all(conditions._truth(g,state,0))] == [j],
                    "ambiguous controlled input")
            yield key, j, "primary", state
            if key.startswith("sainasu/event/oev_") and key.endswith("d#1"):
                yield key, j, "with17", replace(state,end=(17,))
            if key in (SINK,TIGER):
                credit, = blocks[key]["item_numeric_refs"]["GetItem"]
                yield key, j, "held", replace(state,ids=state.ids+(credit,))
                yield key, j, "full", replace(state,ids=state.ids+(2479,)*(15-len(state.ids)))
            if key == RETURN and j == 1:
                for n in range(2,16):
                    yield key, j, f"copies{n}", Start((2603,)*n)
                yield key, j, "split", Start((2479,2603,2479,2603))
                yield key, j, "both", Start((2603,),end=(4,32,33,34))


class _Opening(RequestProbe):
    allowed_flags = frozenset((2,4,17,28,31,32,33,34,39,40,165,177))


def _observe(root, blocks, groups):
    raw, scripts = sources(root, [b["script_path"] for b in blocks.values()])
    probe = _Opening(raw,symbols(raw))
    results = []
    for key,j,tag,s in _cases(blocks,groups):
        script = scripts[blocks[key]["script_path"]]
        try:
            row, bag, _ = probe.step(script,*probe.start(s),None,None,None)
        except ValueError as exc:
            if not str(exc).startswith("unsupported call "+STOP+" at "):
                raise
            require(not any((probe.ops,probe.writes,probe.prices,probe.requested))
                    and probe.gold == probe.fixture_gold, "effect before stop")
            results.append(dict(stop=STOP,checks=probe.checked,groups=probe.results["_NPC_ExChangeManEventCheck"]))
            continue
        require(not row["writes"] and not row["prices"] and probe.gold == probe.fixture_gold,
                "unexpected wallet action")
        results.append(dict(stop=row["stop"], checks=row["checks"], groups=row["returns"]["ExChangeManEventCheck"],
                            header=row["header"], ops=probe.ops, cleared=row["cleared"], credit=row["requested"],
                            inserted=row["inserted"], post=probe.state(bag)))
    return results


def _package(blocks,groups,rows):
    _verify_groups(blocks,groups)
    cases = list(_cases(blocks,groups))
    refs = [[k,blocks[k]["source_section_decoded_cp950_normalized_UTF8_sha256"]] for k in sorted(blocks)]
    cases_json = [[key,j,tag,_post(s)] for key,j,tag,s in cases]
    summary = _validate(blocks,cases,rows)
    return dict(schema="stoneage.quest.request-message-debits.r1", catalogue_blob=CATALOGUE_BLOB,
                carrier_sha256=CARRIER, section_sha256=digest(refs), inputs_sha256=digest(cases_json),
                conditions=groups, openings=rows, summary=summary,
                limits=dict(confirmation=False, actual_spawn=False, travel=False, source_quantity=False,
                            player_write=False, pet_transfer=False, service_result=False, enabled=False))


def private_check(root):
    root = Path(root).resolve()
    blocks = _catalogue()
    groups = _read(root,blocks)
    _verify_groups(blocks,groups)
    return _package(blocks,groups,_observe(root,blocks,groups))


def verify(doc):
    expected = _package(_catalogue(),doc["conditions"],doc["openings"])
    require(serialize(doc) == serialize(expected) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "message receipt")
    return doc


def load_report():
    return verify(_load(NAME,BLOB))


def _verify_opening(block, key, j, tag, state, row):
    checks, groups = row["checks"],row["groups"]
    size = len(checks)//2
    require(size > 0 and len(checks) == len(groups) == size*2 and checks[:size] == checks[size:]
            and groups[:size] == groups[size:] and groups[:size-1] == [-1]*(size-1)
            and groups[-1] > 0 and all(type(n) is int for n in checks+groups), "inconsistent recheck")
    target = block["script_block_ordinal"]
    selected = (checks[-1],groups[-1])
    if row["stop"] == STOP:
        require(tag == "primary" and "GetPet" in block["source_operations"]
                and selected == (target,j) and set(row) == {"stop","checks","groups"}, "pet stop")
        return "service"
    require(row["stop"] == "return" and row["header"] == [0,4,231], "unexpected response")
    before = _post(state)
    expected = dict(ops=[],cleared=[],credit=[],inserted=[],post=before)
    if tag == "with17":
        require(checks[-1] == 0 and target == 1, "wrong alternate")
        kind = "alternate"
    elif tag == "held":
        require(selected == ((7,13) if key == SINK else (0,1)), "replacement conflict")
        kind = "already_held"
    elif key == MISSING:
        require(selected == (target,j), "missing material group")
        expected["ops"] = [["take",28]]
        kind = "reasserted"
    elif key in (BAIT,RETURN):
        require(selected == (target,j), "wrong removal group")
        item, = block["item_numeric_refs"]["DelItem"]
        cleared = [slot for slot,n in before[0] if n == item]
        require(cleared and item == (2593 if key == BAIT else 2603), "wrong removal item")
        expected.update(cleared=cleared,ops=[["remove"] for _ in cleared],
                        post=[[kv for kv in before[0] if kv[1] != item], *before[1:]])
        kind = "removed"
    elif key in (TIGER,SINK):
        require(selected == (target,j) and Counter(block["item_numeric_refs"]["DelItem"])
                == Counter(n for n in state.ids if n != 2479), "credit input")
        item, = block["item_numeric_refs"]["GetItem"]
        expected.update(credit=[item],ops=[["create"],["insert"]])
        if tag == "full":
            require(len(state.ids) == 15, "expected full input")
            kind = "incomplete"
        else:
            expected.update(inserted=[5+len(state.ids)],post=_post(replace(state,ids=state.ids+(item,))))
            kind = "retained"
    else:
        require(tag == "primary" and target not in checks and "GetItem" in block["source_operations"],
                "target was checked")
        kind = "skipped"
    require(serialize({k:row[k] for k in expected}) == serialize(expected), "unexpected opening effect")
    return kind


def _validate(blocks,cases,rows):
    require(len(cases) == len(rows) == 95, "case count")
    primary, controls = Counter(), Counter()
    catalogue = {(r["script_path"],r["script_block_ordinal"]) for r in frozen_catalogue()["source_event_blocks"]}
    for (key,j,tag,state),row in zip(cases,rows,strict=True):
        block = blocks[key]
        require(all((block["script_path"],k) in catalogue for k in row["checks"]), "foreign ordinal")
        bucket = primary if tag == "primary" else controls
        bucket[_verify_opening(block,key,j,tag,state,row)] += 1
    require(primary == dict(skipped=48, reasserted=5, service=4, removed=3, retained=2)
            and controls == dict(removed=16,alternate=13,already_held=2,incomplete=2), "debit scope")
    require(digest(rows) == "e2a06c1ed1653c635951a021c20220848a047d364f17191daeae4175b816bd5b",
            "openings changed")
    return dict(primary=dict(primary),controls=dict(controls))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
