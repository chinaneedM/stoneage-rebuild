"""Event 15/16 request and offer selection with read-only roster fixtures.

Never confirm a hand-in, remove a unit, select a reward, or infer recruitment.
The second request gets a separate completed-15 input.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_pending_probe import PendingProbe
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import RequestProbe, Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-ROSTER-20261226.json"
BLOB = '58ac02ac80f93ad3a10e7dd29aa428c0b192fd6a'
CREATE = "sainasu/event/event15.create"
MAIN, AUX = ("sainasu/event/event15_" + suffix for suffix in ("1", "2"))
EXPRESSIONS = ("NOWEV=15&PET>14-74", "ENDEV=15&NOWEV=16&PET>29-191", "LV>9", "LV>15&ENDEV=15",
               "ENDEV=15&PET>0-74", "ENDEV=15&NOWEV=16&PET>29-191", "ENDEV=15&ENDEV=16", "NOWEV=15")
# Event, player level, independent completed flags, unit number, strict lower bound
CASES = ((15, 10, (), 74, 14), (16, 16, (15,), 191, 29))


class _ReadOnlyProbe(PendingProbe, RequestProbe):
    allowed_flags = frozenset((15, 16))
    stage = RequestProbe.stage


def _scope(root=None):
    owners = []
    npc = read(NPC)
    rows = indexed(npc["create_rows"])
    configs = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    for event in (15, 16):
        a, b = paired_sites(event)
        require(a == b and a["path"] == MAIN and a["key"] == [CREATE, 0], "wrong shared station")
    for i, path in enumerate((MAIN, AUX)):
        r = rows[CREATE, i]
        require(r[5] == 11006 and r[7] == [11, 11-4*i]*2 and r[11] == "changeevent"
                and r[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", configs[path][1]]], "station identity")
        owners.append([i, r[5], *r[7][:2], r[4], configs[path][1]])
        if root is not None:
            raw = checked(root, "data/npc/" + CREATE, configs[CREATE])
            require(sha256(raw[r[2]:r[3]]).hexdigest() == r[4], "station byte range")
    terms = []
    for i, expr in enumerate(EXPRESSIONS):
        path, ordinal = (MAIN, i) if i < 7 else (AUX, 0)
        b = blocks[path, ordinal]
        require(b["source_file_sha"] == configs[path][1] and b["source_End_found"]
                and b["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(expr.encode()).hexdigest()
                and b["event_number"] == (15,16,15,16,-1,-1,-1,-1)[i]
                and b["raw_type"] == ("ACCEPT", "ACCEPT", "REQUEST", "REQUEST", *("MESSAGE",)*4)[i],
                "source predicate")
        terms.append(_terms(expr))
    require(blocks[MAIN, 0]["source_operations"]["GetRandItem"] == 1
            and blocks[MAIN, 1]["source_operations"]["GetPet"] == 1
            and all(blocks[MAIN, i]["source_operations"]["DelPet"] == 1 for i in (0, 1)), "handoff scope")
    return dict(owners=owners, predicates=terms)


def _rosters(code, bound):
    good = (code, 0, bound+1)
    wrong = (code+1, 0, bound+1)
    return dict(empty=(), wrong=(wrong,), equal=((code,0,bound),), above=(good,),
                other_field=((code,1,bound+1),), fifth=(wrong,)*4 + (good,), full_wrong=(wrong,)*5)


def _observe(root):
    raw, scripts = sources(root, (MAIN, AUX))
    probe = _ReadOnlyProbe(raw, symbols(raw))
    result = {}
    for n, level, end, code, bound in CASES:
        probe.roster = ()
        state = Start(end=end, level=level)
        trace, bag, work = talk(probe, scripts[MAIN], *probe.start(state), decline=True)
        low = compact(talk(probe, scripts[MAIN], *probe.start(Start(end=end, level=level-1)))[0])
        active = Start(now=(n,), end=end, level=level)
        auxiliary = compact(talk(probe, scripts[AUX], *probe.start(active))[0])
        offers = {}
        for tag, roster in _rosters(code, bound).items():
            probe.roster = tuple({53: c, 67: f, 8: lv} for c, f, lv in roster)
            first, bag, work = probe.stage(scripts[MAIN], *probe.start(active))
            reads = probe.reads_pet
            require(not first["ops"] and first["state"] == _post(active), "offer mutation")
            decline, _, _ = probe.stage(scripts[MAIN], bag, work, first["header"], 8)
            require(not decline["ops"] and decline["state"] == _post(active), "decline mutation")
            offers[tag] = dict(section=_selected(first), header=first["header"], fields=reads,
                               declined_header=decline["header"], post=decline["state"])
        result[str(n)] = dict(request=compact(trace), low=low, auxiliary=auxiliary, offers=offers)
    return result


def private_check(root):
    root = Path(root).resolve()
    return _package(_observe(root), _scope(root))


def _expected(i, n, level, end, code, bound):
    active = Start(now=(n,), end=end, level=level)
    before = Start(end=end, level=level-1)
    low = dict(selected=[[-1,-1]], headers=[], replies=[], decline=False, stop="_rand",
               changes=[], cleared=[], requested=[], inserted=[], post=_post(before))
    section = [i+2, 1]
    request = dict(low, selected=[section, section, None], headers=[[12,234],[1,231]], replies=[4,1],
                   decline=True, stop="return", changes=[[1,[["take", n]]]], post=_post(active))
    aux = dict(low, post=_post(active))
    if n == 15:
        aux.update(selected=[[0,1]], stop="return")
    offers = {}
    for tag, roster in _rosters(code, bound).items():
        fields = []
        for slot, (number, opaque, _) in enumerate(roster):
            fields.append([slot, 53])
            if number == code:
                fields.append([slot, 67])
                if not opaque:
                    fields.append([slot, 8])
        eligible = tag in ("above", "fifth")
        offers[tag] = dict(section=[i,1] if eligible else section, header=[0,12,235 if eligible else 232],
                           fields=fields*2, declined_header=None if eligible else [0,1,231], post=_post(active))
    return dict(request=request, low=low, auxiliary=aux, offers=offers)


def _package(data, scope):
    expected = {str(row[0]): _expected(i, *row) for i, row in enumerate(CASES)}
    require(serialize(expected) == serialize(data), "offer or field changed")
    return dict(schema="stoneage.quest.request-roster.r1", carrier=CARRIER, sources=scope, observations=data,
                limits=dict(native_roster=False, field67_meaning=False, pet_identity=False, roster_write=False,
                            random_reward=False, transfer=False, earned_end15=False, player_write=False))


def verify(report):
    rebuilt = _package(report["observations"], _scope())
    require(serialize(rebuilt) == serialize(report)
            and git_blob((serialize(report)+"\n").encode()) == BLOB, "roster controls")
    return report


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
