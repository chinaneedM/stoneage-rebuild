"""Two measured 2414 sources and their handoff to the isolated 7/8 callbacks.

Only the numeric state is carried. Locations are source anchors, with no
movement, live registration, official deployment or player save assertion.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_transfer as transfer
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, REPORTS, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import (
    Check, RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_sites import paired_sites


PATHS = {23: "giiru/event/garunaev2", 24: "giiru/event/garunaev5"}
ENTRY = Start(level=31)
LIMITS = dict(supplied_2414_on_entry=False, completes_origin=False, native_movement=False,
              native_flags=False, native_item_insertion=False, production_write=False,
              official_deployment_verified=False, field17_meaning=False)


class OriginProbe(RequestProbe):
    allowed_flags = transfer.TransferProbe.allowed_flags | {23, 24, 25, 26}


def source_scope():
    q, dest = _report("11"), _report("13")
    src_item, = [r for r in q["source_item_evidence"] if r["item_id"] == 2414]
    dest_item, = [r for r in dest["item_source_evidence"] if r["item_id"] == 2414]
    src, = [r for r in src_item["source_row_reconstructions"] if r["table"] == "itemset.txt"]
    target, = [r for r in dest_item["original_rows"] if r["source_table"] == "itemset.txt"]
    require(src["sha256"] == target["original_line_without_newline_sha256"]
            and not dest["source_literal_crossfamily_item_2414"]["official_same_deployment_identity_verified"],
            "2414 configured item row")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]
              if b["script_path"] in PATHS.values()}
    sites, sections = [], []
    for n, path in PATHS.items():
        req, _ = paired_sites(n)
        script, = [s for s in q["source_event_scripts"] if s["path"] == path]
        ref, = [r for r in q["source_creates"] if [r["file"], r["ordinal"]] == req["key"]]
        floor, = [r for r in q["source_map_observations"] if r["floor"] == req["floor"]]
        point, = [p for p in floor["source_points"] if p["source_create_ordinal_or_target"] == ref["ordinal"]]
        require(script["sha256"] == req["script_sha256"] and req["path"] == path
                and ref["block_sha256"] == req["block_sha256"] and req["floor"] == ref["floor"]
                and req["birth_rect"] == ref["borncorner_raw"] == point["xy"] * 2
                and ref["parameter_references"] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", script["sha256"]]]
                and len(script["events"]) == 6, "2414 source owner")
        sites.append([n, path, req["key"], req["floor"], *point["xy"], req["block_sha256"]])
        for i, e in enumerate(script["events"]):
            block = blocks.pop((path, i))
            require(i == e["ordinal"] and (e["event_number"], e["type"]) ==
                    (block["event_number"], block["raw_type"]) and block["source_End_found"]
                    and block["source_file_sha"] == script["sha256"] and sha256(e["event"].encode()).hexdigest()
                    == block["condition_expression_decoded_cp950_UTF8_sha256"], "2414 section order")
            amount = 1 if n == 23 and i == 3 else None
            if i in (0, 3, 4):
                cmd, = e["commands"]
                require(cmd["name"] == "GetItem" and cmd["operands"] ==
                        [dict(item_id=2414, explicit_quantity=amount)]
                        and block["item_numeric_refs"]["GetItem"] == [2414], "2414 quantity form")
            else:
                require(not e["commands"], "unexpected message operation")
            sections.append([n, i, e["type"], e["event_number"], _terms(e["event"]),
                             2414 if e["commands"] else None, amount])
    require(not blocks, "incomplete 2414 section coverage")
    return dict(source_blob=REPORTS["11"], destination_blob=REPORTS["13"],
                transfer_sha256=digest(transfer.source_scope()), item_sha256=src["sha256"],
                sites=sites, sections=sections)


def _check_create(root):
    q = _report("11")
    name = "giiru/event/garunaev1.create"
    ref, = [r for r in q["source_files"] if r["path"] == name]
    raw = checked(root, "data/npc/" + name, (ref["bytes"], ref["sha256"]))
    blocks = list(iter_blocks(root / "data/npc" / name))
    for n, path in PATHS.items():
        site, _ = paired_sites(n)
        ordinal = site["key"][1]
        r, = [r for r in q["source_creates"] if r["ordinal"] == ordinal]
        entries = blocks[ordinal]
        fields = dict(entries)
        require(site["key"][0] == name and len(fields) == len(entries)
                and sha256(raw[r["start_byte"]:r["end_byte"]]).hexdigest() == site["block_sha256"]
                and int(fields[b"time"]) == 0 and int(fields[b"createnum"]) == 1
                and fields[b"enemy"] == b"changeevent|file:" + path.encode(), "2414 CREATE binding")


def checks(n):
    path = PATHS[n]
    for lv in (0, 30, 32):
        yield Check(f"level-{lv}", path, Start(level=lv))
    yield Check("other-active", path, Start(now=(47-n,), level=31))
    yield Check("other-done", path, Start(end=(47-n,), level=31))
    yield Check("self-done", path, Start(end=(n,), level=31))
    yield Check("full", path, Start((2479,) * 15, level=31))
    yield Check("last", path, Start((2479,) * 14, level=31))
    yield Check("fills", path, ENTRY, drift=(1, (2479,) * 15))
    yield Check("already", path, Start((2414,), level=31))
    yield Check("arrives", path, ENTRY, drift=(1, (2414,)))
    yield Check("lost", path, Start(now=(n,), level=31))
    yield Check("double", path, Start((2414, 2414), (n,), level=31))
    yield Check("low-held", path, Start((2414,), (n,), level=30))
    for flag in (25, 26):
        yield Check(f"absent-{flag}", path, Start(end=(flag,), level=31))
        yield Check(f"held-{flag}", path, Start((2414,), end=(flag,), level=31))


def _message(probe, script, n):
    # The low-level, already-active MESSAGE grants an item before acknowledgement.
    # Isolate its opening instead of permitting early writes on other callbacks.
    bag, work = probe.start(Start(now=(n,), level=30))
    row, bag, work = probe.step(script, bag, work, None, None, None)
    require(_selected(row) == [4, 1] and row["header"] == [0, 4, 231] and row["stop"] == "return"
            and not row["writes"] and not row["prices"] and probe.gold == 99, "numbered message opening")
    row.update(ops=probe.ops, state=probe.state(bag))
    ack, bag, work = probe.stage(script, bag, work, row["header"], 4)
    require(ack["header"] is None, "numbered message acknowledgement")
    follow, _, _ = talk(probe, script, bag, work)
    return [compact(dict(phases=[row, ack], cancel=None)), compact(follow)]


def _observe(probe, scripts, n):
    script, other = scripts[PATHS[n]], scripts[PATHS[47-n]]
    bag, work = probe.start(ENTRY)
    route = []
    for current in [script] + [scripts[transfer.PATHS[i]] for i in transfer.ORDER]:
        trace, bag, work = talk(probe, current, bag, work, decline=True)
        route.append(compact(trace))
    # Keep the post-8 slots and flags, including a potential hole at slot 5.
    reopen = []
    for current, option in ((other, 4), (script, 8), (script, 4), (script, 4)):
        trace, bag, work = talk(probe, current, bag, work, option=option)
        reopen.append(compact(trace))
    failures = {}
    for fault in ("factory", "insert"):
        bad, bag, work = talk(probe, script, *probe.start(ENTRY), fault=fault)
        retry, _, _ = talk(probe, script, bag, work)
        failures[fault] = [compact(bad), compact(retry)]
    variants = {}
    for check in checks(n):
        trace, _, _ = talk(probe, script, *probe.start(check.start), drift=check.drift)
        variants[check.tag] = compact(trace)
    return dict(route=route, reopen=reopen, failures=failures, controls=variants,
                message=_message(probe, script, n))


def _package(results):
    return dict(schema="stoneage.quest.request-origin.r1", carrier_sha256=CARRIER,
                source_sha256=digest(source_scope()), limits=LIMITS.copy(),
                inputs_sha256=digest([asdict(c) for n in PATHS for c in checks(n)]), results=results)


def private_check(root):
    root = Path(root).resolve()
    raw, scripts = sources(root, [*PATHS.values(), *transfer.PATHS.values()])
    _check_create(root)
    transfer._originals(root)
    probe = OriginProbe(raw, symbols(raw))
    return _package({str(n): _observe(probe, scripts, n) for n in PATHS})


def _expected(n, state, *, option=4, fault=None, drift=None, decline=False, slots=None):
    """Reconstruct just the tested transitions from flags and physical slot numbers."""
    ids = drift[1] if drift else state.ids
    bag = dict(enumerate(ids, 5)) if slots is None else dict(slots)
    now, end = set(state.now), set(state.end)
    field = state.field17
    cleared, requested, inserted, changes = [], [], [], []
    ops = []
    stop = "return"
    headers, replies = [[4, 231]], [4]
    if end & {25, 26}:
        branch = 1 if 25 in end else 2
        if 2414 in ids:
            selected = [[1, branch], None]
        else:
            # Reaching an unnumbered REQUEST did not imply issuing its GetItem.
            selected = [[0, branch], None, [0, branch], None]
            headers, replies = [[32, 234], [12, 234], [1, 231]], [32, 4, 1]
    elif 47-n in now:
        selected = [[2, 1], None]
    elif not end & {23, 24} and state.level > 30:
        active = n in now
        selected = [[3, 1], [3, 1]]
        headers, replies = [[12, 232 if active else 234]], [option]
        if active:
            if option == 4:
                # The explicit quantity form on 23 did not remove the item.
                if n == 24:
                    for slot in sorted(i for i, v in bag.items() if v == 2414):
                        cleared.append(slot)
                        ops.append(["remove"])
                        del bag[slot]
                now.remove(n)
                field -= 1
                ops.extend([["clear", n], ["field17", field]])
        elif len(bag) < 15:
            requested.append(2414)
            ops.append(["create"])
            if fault != "factory":
                ops.append(["insert"])
            if not fault:
                slot = next(i for i in range(5, 20) if i not in bag)
                inserted.append(slot)
                bag[slot] = 2414
                ops.append(["take", n])
                now.add(n)
        if ops:
            changes.append([1, ops])
        if not fault:
            selected.append(None)
            headers.append([1, 231])
            replies.append(1)
    elif n in now and 2414 not in ids:
        selected = [[4, 1], None]
        requested, inserted = [2414], [5]
        bag[5] = 2414
        changes = [[0, [["create"], ["insert"], ["take", n]]]]
    elif end & {23, 24}:
        selected = [[5, 1 if n in end else 2], None]
    else:
        selected, headers, replies, stop = [[-1, -1]], [], [], "_rand"
    return dict(selected=selected, headers=headers, replies=replies, decline=decline, stop=stop,
                changes=changes, cleared=cleared, requested=requested, inserted=inserted,
                post=[[[k, bag[k]] for k in sorted(bag)], sorted(now), sorted(end), state.level, field])


def _state(post):
    bag, now, end, level, field = post
    return Start(tuple(v for _, v in bag), tuple(now), tuple(end), level, field)


def _scenario(n):
    route = [_expected(n, ENTRY, decline=True)]
    for i, before in zip(transfer.ORDER, transfer.STATES[:-1], strict=True):
        state = _state(route[-1]["post"])
        require(state == Start(before.ids, tuple(sorted((*before.now, n))), before.end, 31, 20),
                "2414 transfer continuity")
        case = Check("origin", transfer.PATHS[i], state)
        route.append(transfer._expected(case, True))
    post = route[-1]["post"]
    require(post == [[[5, 2414], [6, 1206]], [n], [7, 8], 31, 20], "2414 final state")
    reopen = []
    for current, option in ((47-n, 4), (n, 8), (n, 4), (n, 4)):
        row = _expected(current, _state(post), slots=post[0], option=option)
        reopen.append(row)
        post = row["post"]
    failures = {}
    for fault in ("factory", "insert"):
        failed = _expected(n, ENTRY, fault=fault)
        failures[fault] = [failed, _expected(n, _state(failed["post"]))]
    early = _expected(n, Start(now=(n,), level=30))
    variants = {c.tag: _expected(n, c.start, drift=c.drift) for c in checks(n)}
    return dict(route=route, reopen=reopen, failures=failures, controls=variants,
                message=[early, _expected(n, _state(early["post"]))])


def verify_private(data):
    expected = _package({str(n): _scenario(n) for n in PATHS})
    require(digest(data) == digest(expected), "2414 origin observation drift")
    results = list(expected["results"].values())
    return dict(chains=len(results), steps=sum(len(r["route"]) for r in results),
                declines=sum(step["decline"] for r in results for step in r["route"]),
                controls=sum(len(r["controls"]) for r in results),
                reopens=sum(len(r["reopen"]) for r in results),
                failure_retry_pairs=sum(len(r["failures"]) for r in results),
                immediate_message_grants=sum(r["message"][0]["inserted"] == [5] for r in results),
                message_reopens=len(results),
                retained_after_cancel=[n for n in PATHS if not expected["results"][str(n)]["reopen"][2]["cleared"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        report = private_check(args.root)
        verify_private(report)
        print(json.dumps(report, sort_keys=True))
    else:
        print(json.dumps(source_scope(), sort_keys=True))
