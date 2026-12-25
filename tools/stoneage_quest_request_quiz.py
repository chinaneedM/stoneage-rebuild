"""Event 44 has two pairs of adjacent owners. Stop at the receiver's offer.

The two same-floor pairs share the same script inputs. No unit award,
geographical pairing rule, purchase, random outcome or player data.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_sites as sites
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_probe import RequestProbe, Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-QUIZ-20261226.json"
BLOB = 'b48d21a9146b8cee5c5ff07ee13ec66c52428431'
ASK, GIVE = "quiz/equiz_01", "quiz/equiz_02"
CREATE = "quiz/quiz.create"
KEYS = ((810,1,2), (850,4,5))


class _Probe(RequestProbe):
    allowed_flags = frozenset((44,47))


def _scope(root=None):
    report = sites.site_report()
    pair, = [p for p in report["pairs"] if p["number"] == 44]
    require(pair["qualification"] == "multiple_fixed", "changed qualification")
    npc = read(NPC)
    manifest = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    rows = indexed(npc["create_rows"])
    actual = []
    blocks = frozen_catalogue()["source_event_blocks"]
    for i, (role, path, ordinal, condition) in enumerate((
            ("request", ASK, 3, "LV>0"), ("accept", GIVE, 4, "NOWEV=44&ITEM=2753"))):
        owners = pair[role]
        require(owners["keys"] == [[CREATE, k[1+i]] for k in KEYS] and owners["path"] == path
                and owners["ordinal"] == ordinal and owners["closed"], "ambiguous script")
        block, = [b for b in blocks if b["script_path"] == path and b["script_block_ordinal"] == ordinal]
        require(block["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(condition.encode()).hexdigest()
                and block["source_file_sha"] == manifest[path][1] and block["event_number"] == 44
                and block["item_numeric_refs"]["DelItem" if i else "GetItem"] == [2753]
                and (not i or block["source_operations"]["GetPet"] == 1), "event inputs")
        for key, group in zip(owners["keys"], KEYS, strict=True):
            row = rows[tuple(key)]
            require(row[5] == group[0] and row[7] == [29-i, 16]*2 and row[11] == "changeevent"
                    and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", manifest[path][1]]], "station owner")
            if root is not None:
                raw = checked(root, "data/npc/" + CREATE, manifest[CREATE])
                require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "placement bytes")
            actual.append([group[0], key[1], *row[7][:2], row[4], manifest[path][1]])
    return actual


def controls():
    yield "low", ASK, Start(level=0), {}
    yield "inactive", GIVE, Start((2753,)), {}
    yield "missing", GIVE, Start(now=(44,)), {}
    yield "no_inputs", GIVE, Start(), {}
    yield "full", ASK, Start((2479,)*15), {}
    yield "revisit", ASK, Start((2753,), (44,)), dict(option=8)
    yield "cancel", ASK, Start((2753,), (44,)), {}
    for site, path in enumerate((ASK, GIVE)):
        yield f"end{site}", path, Start(end=(44,)), {}
        yield f"priority{site}", path, Start(end=(44,47)), {}
        yield f"with47_{site}", path, Start((2759,), (47,), (44,)), {}
    for fault in ("factory","insert"):
        yield fault, ASK, Start(), dict(fault=fault)


def _observe(root):
    raw, scripts = sources(root, (ASK, GIVE))
    probe = _Probe(raw, symbols(raw))
    trials = {}
    for occupied in (0, 14):
        state = Start((2479,)*occupied)
        first, bag, work = talk(probe, scripts[ASK], *probe.start(state), decline=True)
        second, bag, work = talk(probe, scripts[GIVE], bag, work, option=8)
        again, _, _ = talk(probe, scripts[GIVE], bag, work, option=8)
        trials[str(occupied)] = [compact(r) for r in (first,second,again)]
    checks = {}
    for name, path, state, options in controls():
        row, _, _ = talk(probe, scripts[path], *probe.start(state), **options)
        checks[name] = compact(row)
    return dict(trials=trials, controls=checks)


def _package(data, points):
    require(set(data) == {"trials", "controls"} and set(data["trials"]) == {"0", "14"}
            and set(data["controls"]) == {k for k, *_ in controls()}, "event 44 controls")
    for occupied, rows in data["trials"].items():
        pad = int(occupied)
        post = _post(Start((2479,)*pad + (2753,), (44,)))
        request = dict(selected=[[3,1],[3,1],None], headers=[[12,234],[1,231]], replies=[4,1],
                       decline=True, stop="return", changes=[[1,[["create"],["insert"],["take",44]]]],
                       cleared=[], requested=[2753], inserted=[5+pad], post=post)
        decline = dict(selected=[[4,1],None], headers=[[12,235]], replies=[8], decline=False,
                       stop="return", changes=[], cleared=[], requested=[], inserted=[], post=post)
        require(serialize(rows) == serialize([request, decline, decline]), "receiver stop")
    for name, _, state, _ in controls():
        row = data["controls"][name]
        if name in ("low","inactive","missing","no_inputs"):
            require(row["stop"] == "_rand" and row["selected"] == [[-1,-1]], "unexpected fallback")
        elif name in ("factory", "insert"):
            require(row["requested"] == [2753] and not row["inserted"]
                    and row["changes"] == [[1, [["create"],["insert"]][:1+(name=="insert")]]], "award fault")
        elif name in ("revisit","cancel"):
            require(row["headers"][0] == [12,232] and row["replies"][0] == (8 if name=="revisit" else 4),
                    "cancellation branch")
            if name == "cancel":
                require(row["cleared"] == [5]
                        and row["changes"] == [[1,[["remove"],["clear",44],["field17",19]]]], "cancel delta")
                state = Start(field17=19)
        elif name == "full":
            require(not row["requested"] and row["selected"][0] == [3,1], "no space")
        else:
            section = 0 if name.startswith("priority") else 1 if name.startswith("with47") else 2+int(name[-1])
            require(row["selected"][0] == [section,1] and row["headers"] == [[4,231]], "message priority")
        require(row["post"] == _post(state) and (name in ("cancel","factory","insert") or not row["changes"]),
                "unexpected event 44 update")
    return dict(schema="stoneage.quest.request-quiz.r1", carrier=CARRIER, points=points, observations=data,
                limits=dict(reward_confirmed=False, live_pairing=False, travel=False, player_write=False,
                            random_outcome=False, pet_grant=False, native_inventory=False))


def private_check(root):
    root = Path(root).resolve()
    return _package(_observe(root), _scope(root))


def verify(data):
    expected = _package(data["observations"], _scope())
    require(serialize(expected) == serialize(data)
            and git_blob((serialize(data)+"\n").encode()) == BLOB, "event 44 receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
