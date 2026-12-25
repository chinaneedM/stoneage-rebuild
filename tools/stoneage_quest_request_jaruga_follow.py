"""Q16 window ordering and capacity on the supplied, isolated PC callbacks.

The follow-up starts at pinned numeric endpoints. 2485 is tested only with
modified inputs. No route, player save, currency award or admission is implied.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_jaruga as origin
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import GarunaProbe, _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import checked, compact, digest, frozen_catalogue, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-JARUGA-FOLLOW-20261225.json"
BLOB = "3c70444d81c337d7d1d32ba23bc676aaea836d88"
PATHS = {1: origin.PATHS[1], 5: "jaruga/event/20501ev5"}
END = origin.STATES[-1]
MESSAGE = (1, 3)
TOKEN = (5, 16)
RETURN = (5, 15)
ALTERED = (1, 5)
WOOD = (5, 0)
SERIES = (TOKEN, RETURN, TOKEN)


class _FollowProbe(GarunaProbe):
    allowed_flags = frozenset((18, 19))


def _loaded(pad):
    return replace(END, ids=(2479,) * pad + END.ids)


def cases():
    yield "carried", END, (MESSAGE, *SERIES), 1
    yield "direct", END, SERIES, 1
    yield "zero", END, SERIES, 0
    yield "last_slot", _loaded(11), (MESSAGE, *SERIES), 1
    yield "full", _loaded(12), (MESSAGE, TOKEN, TOKEN), 1
    yield "wood_only", replace(END, ids=END.ids + (2468,)), (WOOD,), 1
    yield "without_2465", replace(END, ids=(2467, 2484)), (ALTERED, ALTERED), 1
    yield "same_slots", replace(END, ids=(2479, 2467, 2484)), (ALTERED,), 1
    yield "without_end19", replace(END, end=(18,)), (ALTERED,), 1
    yield "altered_capacity", replace(END, ids=(2479,) * 12 + (2467, 2484)), (ALTERED, ALTERED), 1


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = _FollowProbe(raw, symbols(raw))
    records = {}
    for name, start, order, sentinel in cases():
        probe.sentinel_result = sentinel
        bag, work = probe.start(start)
        rows = []
        for key in order:
            trace, bag, work = talk(probe, scripts[PATHS[key[0]]], bag, work, decline=key not in (MESSAGE, WOOD))
            require(probe.gold == probe.fixture_gold == 99 and not any(
                r["writes"] or r["prices"] for r in trace["phases"]), "unexpected currency effect")
            rows.append(compact(trace))
        records[name] = rows
    return records


def _scope(root=None):
    report = _report("16")
    base = origin.load_report()
    obs = base["observations"]
    require(base["source_sha256"] == digest(origin._scope(root)) and base["balance"] == 99
            and obs["route"][-1]["post"] == _post(END) and all(
                obs["loaded"][str(i)][-1]["post"] == _post(_loaded(i)) for i in (11, 12)), "Q16 endpoints")
    if root is not None:
        ref, = [r for r in report["source_files"] if r["path"] == origin.CREATE]
        raw = checked(root, "data/npc/" + origin.CREATE, (ref["bytes"], ref["sha256"]))
        blocks = list(iter_blocks(root / "data/npc" / origin.CREATE))
    catalogue = frozen_catalogue()["source_event_blocks"]
    sites = []
    for n, path in PATHS.items():
        source, = [s for s in report["source_event_blocks"] if s["path"] == path]
        create, = [c for c in report["source_creates"] if c["script_ref"] == path]
        require(create["ordinal"] == n - 1 and create["borncorner"][:2] * 2 == create["borncorner"],
                "Q16 follow-up reference")
        if root is not None:
            fields = dict(blocks[n - 1])
            lo, hi = create["source_offset_start"], create["source_offset_end_exclusive"]
            require(sha256(raw[lo:hi]).hexdigest() == create["original_block_sha256"]
                    and len(fields) == len(blocks[n - 1]) and int(fields[b"time"]) == 0
                    and int(fields[b"createnum"]) == 1 and fields[b"enemy"] == b"changeevent|file:" + path.encode(),
                    "Q16 follow-up CREATE")
        records = [r for r in catalogue if r["script_path"] == path]
        for ordinal, (s, b) in enumerate(zip(source["events"], records, strict=True)):
            require(s["ordinal"] == b["script_block_ordinal"] == ordinal and s["type"] == b["raw_type"]
                    and s["event_no"] == b["event_number"] and source["sha256"] == b["source_file_sha"]
                    and s["predicate_sha256"] == b["condition_expression_decoded_cp950_UTF8_sha256"]
                    and s["section_sha256"] == b["source_section_decoded_cp950_normalized_UTF8_sha256"]
                    and b["source_End_found"], "Q16 section order")
        sites.append([n, create["floor"], *create["borncorner"][:2], create["original_block_sha256"],
                      source["sha256"], digest(records)])
    return dict(base_blob=origin.BLOB, sites=sites)


def _expect(state, key):
    """Check this finite set of measured windows, including physical slots."""
    selection = [key[1], 1]
    if key in (MESSAGE, WOOD):
        selected = [selection, None]
        headers, replies = [[4, 231]], [4]
    elif key == RETURN:
        selected = [selection] * 3
        headers, replies = [[12, 235], [1, 430]], [4, 1]
    else:
        selected = [selection, selection, None]
        headers, replies = [[12, 234], [1, 231]], [4, 1]
    changes, cleared, requested, inserted = [], [], [], []
    if key == RETURN:
        require(state.ids[-1] == 2478, "token outside measured slot")
        cleared = [4 + len(state.ids)]
        state = replace(state, ids=state.ids[:-1])
        changes = [[2, [["remove"]]]]
    elif key in (TOKEN, ALTERED) and len(state.ids) < 15:
        item = 2478 if key == TOKEN else 2485
        requested, inserted = [item], [5 + len(state.ids)]
        changes = [[1, [["create"], ["insert"], ["take", -1]]]]
        state = replace(state, ids=(*state.ids, item))
    return state, dict(selected=selected, headers=headers, replies=replies, decline=key not in (MESSAGE, WOOD),
                       stop="return", changes=changes, cleared=cleared, requested=requested,
                       inserted=inserted, post=_post(state))


def _package(obs, source):
    expected, plans = {}, []
    for name, start, order, sentinel in cases():
        plans.append([name, asdict(start), order, sentinel])
        expected[name] = []
        state = start
        for key in order:
            state, row = _expect(state, key)
            expected[name].append(row)
    require(digest(obs) == digest(expected), "Q16 follow-up observations")
    return dict(schema="stoneage.quest.request-jaruga-follow.r1", carrier_sha256=CARRIER,
                sources=source, inputs=plans, balance=99, observations=obs,
                limits=dict(route=False, native_inventory=False, native_flags=False, movement=False,
                            actor_presence=False, player_write=False, wood_payment=False,
                            item_2485_from_normal_endpoint=False, sentinel_semantics=False))


def private_check(root):
    root = Path(root).resolve()
    source = _scope(root)
    return _package(_observe(root), source)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "Q16 follow-up receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
