"""Isolated 35/38 controls with unresolved CREATE placement or ownership.

The roster cases stop before transfer. The 37/38 flag overlap is recorded
as observed and never loaded as a new state. Random reward calls stop at
the unsupported callback, without an outcome.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_sites as sites
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, frozen_catalogue, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-UNCERTAIN-20261226.json"
BLOB = "15c1307d94b779da44b36ca1eca1cb803796cc8e"
PET, MAIL, HAND = "seimu/event/event02_1", "extra/event/marju", "extra/event/marju01"
RANDOM = "_NPC_RandItemGet"
REGION = ("seimu/event/event02_n.create", 0)
SHARED = ("extra/event/marju.create", 0)
FIXED = ("extra/event/marju.create", 1)
OTHER = ("genout/1300npc_m.create", 1)
LETTER = Start((2687,), (37,), level=50)
BOUNDARIES = {"completed_37": Start(end=(37,), level=50),
              "supplied_38": Start((2697,), (38,), (37,), 50)}


class _Probe(roster._ReadOnlyProbe):
    allowed_flags = frozenset((35, 37, 38))


def _rosters(n):
    a, b = (n, 0, 25), (n+1, 0, 25)
    return dict(empty=(), left=(a,), right=(b,), duplicate=(a, a), both=(a, b), reverse=(b, a),
                below=((n, 0, 24), b), above=((n, 0, 26), b), other_field=((n, 1, 25), b))


def _offers(probe, script, n):
    active = Start((2607,) if n == 221 else (), (35,))
    rows = {}
    for tag, entries in _rosters(n).items():
        probe.roster = tuple({53: code, 67: field, 8: level} for code, field, level in entries)
        first, bag, work = probe.stage(script, *probe.start(active))
        header = first["header"]
        require(first["state"] == _post(active) and not first["ops"], "roster lookup changed state")
        declined = header == [0, 12, 235]
        if declined:
            stop, _, _ = probe.stage(script, bag, work, header, 8)
            require(not stop["header"] and not stop["ops"] and stop["state"] == first["state"],
                    "roster decline")
        rows[tag] = dict(selected=_selected(first), header=header, declined=declined, post=first["state"])
    probe.roster = ()
    return rows


def _reward(probe, script, state):
    require(type(state) is Start and serialize(_post(state)) in {serialize(_post(s)) for s in BOUNDARIES.values()}
            and not set(state.now) & set(state.end), "independent input")
    first, bag, work = probe.stage(script, *probe.start(state))
    require(first["header"] == [0, 12, 235] and _selected(first) == [1, 1] and not first["ops"],
            "reward offer")
    decline, _, _ = probe.stage(script, bag, work, first["header"], 8)
    require(not decline["header"] and decline["state"] == _post(state) and not decline["ops"],
            "reward decline")
    confirm, bag, work = probe.stage(script, bag, work, first["header"], 4)
    require(confirm["header"] == [0, 1, 430] and _selected(confirm) == [1, 1] and not confirm["ops"]
            and first["state"] == confirm["state"] == _post(state), "reward confirmation")
    try:
        probe.stage(script, bag, work, confirm["header"], 1)
    except ValueError as exc:
        if not str(exc).startswith("unsupported call " + RANDOM + " at "):
            raise
    else:
        raise ValueError("reward boundary changed")
    require(not any((probe.ops, probe.writes, probe.prices, probe.added, probe.removed, probe.requested))
            and probe.gold == 99 and probe.state(bag) == _post(state), "mutation before reward")
    return dict(start=_post(state), selected=[_selected(first), _selected(confirm)],
                headers=[first["header"], confirm["header"]], decline=True, replies=[4, 1], stop=RANDOM)


def controls():
    yield "low_35", PET, Start(level=0), None
    yield "low_37", MAIL, Start(level=49), None
    yield "full_37", MAIL, Start((2479,)*15, level=50), None
    yield "completed", MAIL, Start((2697,), end=(37, 38), level=50), None
    yield "below_other", HAND, Start(level=39), None
    yield "other_issue", HAND, Start(level=40), None
    yield "low_38", HAND, replace(LETTER, level=49), None
    yield "no_letter", HAND, replace(LETTER, ids=()), None
    yield "already_held", HAND, replace(LETTER, ids=(2687, 2697)), None
    yield "duplicate", HAND, replace(LETTER, ids=(2687, 2687)), None
    yield "full_38", HAND, replace(LETTER, ids=(2479,)*14 + (2687,)), None
    for fault in ("factory", "insert"):
        yield fault, HAND, LETTER, fault


def _observe(root):
    raw, scripts = sources(root, (PET, MAIL, HAND))
    probe = _Probe(raw, symbols(raw))
    req, _, _ = talk(probe, scripts[PET], *probe.start(Start()), decline=True)
    offers = {str(n): _offers(probe, scripts[PET], n) for n in (223, 221)}
    first, bag, work = talk(probe, scripts[MAIL], *probe.start(Start(level=50)), decline=True)
    require(probe.state(bag) == _post(LETTER), "unexpected prefix")
    second, _, _ = talk(probe, scripts[HAND], bag, work, decline=True)
    # No subsequent stage may inherit this overlapping flag image.
    stops = {name: _reward(probe, scripts[MAIL], state) for name, state in BOUNDARIES.items()}
    variants = {key: compact(talk(probe, scripts[path], *probe.start(state), fault=fault)[0])
                for key, path, state, fault in controls()}
    return dict(request35=compact(req), offers35=offers, prefix=[compact(first), compact(second)],
                independent=stops, controls=variants)


def _owners(report, npc, q, root):
    pairs = {r["number"]: r for r in report["pairs"]}
    owners = {tuple(r["key"]): r for r in report["sites"]}
    for number, status, req, acc in ((35, "random_region", (REGION, 3), (REGION, 0)),
                                     (38, "shared_cell", (FIXED, 0), (SHARED, 1))):
        pair = pairs[number]
        require(pair["qualification"] == status and pair["same_script"] is (number == 35), "site status")
        for role, (key, ordinal) in (("request", req), ("accept", acc)):
            row = pair[role]
            require(row["keys"] == [list(key)] and row["ordinal"] == ordinal and row["closed"]
                    and row["path"] == owners[key]["path"], "wrong section owner")
    a, b, c = (owners[k] for k in (REGION, SHARED, FIXED))
    require(a["qualification"] == "random_region" and a["x"] is a["y"] is None
            and b["same_cell"] == [list(OTHER)] and b["qualification"] == "shared_cell"
            and c["qualification"] == "fixed_reference" and not c["same_cell"], "ambiguous position")
    records = indexed(npc["create_rows"])
    templates = indexed(npc["template_rows"])
    pins = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    refs = []
    for key, name, floor, rect, graphic, direction in (
            (REGION, PET, 100, [230, 180, 525, 200], 16033, 4),
            (SHARED, MAIL, 1300, [70, 51]*2, 16046, 6),
            (OTHER, "genout/msg_1300_70_51", 1300, [70, 51]*2, 16046, 6),
            (FIXED, HAND, 119, [97, 88]*2, 16000, 6)):
        row = records[key]
        template, = row[13]
        token, role = ("npcgen_man", "TownPeople") if key == OTHER else ("changeevent", "ExChangeMan")
        require(row[5:12] == [floor, graphic, rect, None, 1, direction, token]
                and templates[tuple(template)][3:5] == [token, role]
                and row[15] == [[name, "EXACT_SAME_NPC_SUBTREE_PATH", pins[name][1]]], "CREATE identity")
        if key != OTHER:
            site = owners[key]
            require(site["birth_rect"] == rect and site["path"] == name and site["block_sha256"] == row[4]
                    and site["floor"] == floor and site["script_sha256"] == pins[name][1], "site record")
        if key in (SHARED, FIXED):
            placement = q["npc_placements"][key[1]]
            require(placement == dict(ordinal=key[1], script=name, floor=floor, spawn_xy=rect[:2],
                                      graphic_alias=graphic), "Q19 placement")
        if root is not None:
            raw = checked(root, "data/npc/" + key[0], pins[key[0]])
            fields = list(iter_blocks(root / "data/npc" / key[0]))[key[1]]
            f = dict(fields)
            require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and len(f) == len(fields)
                    and f[b"enemy"] == (token + "|file:" + name).encode() and int(f[b"floorid"]) == floor
                    and list(map(int, f[b"borncorner"].split(b","))) == rect and b"borncenter" not in f
                    and int(f[b"createnum"]) == 1 and int(f[b"time"]) == 0
                    and int(f[b"graphicname"]) == graphic and int(f[b"dir"]) == direction, "original CREATE")
        refs.append(dict(key=list(key), role=role, floor=floor, birth_rect=rect, graphic=graphic,
                         direction=direction, block_sha256=row[4], argument_sha256=pins[name][1]))
    return refs


def _scope(root=None):
    report, q = sites.site_report(), _report("19")
    refs = _owners(report, read(NPC), q, root)
    blocks = {(r["script_path"], r["script_block_ordinal"]): r for r in frozen_catalogue()["source_event_blocks"]}
    expressions = [(PET, 0, 35, "ACCEPT", "LV>0&PET=25-221*1&PET=25-222*1&ITEM=2607&NOWEV=35"),
                   (PET, 1, -1, "MESSAGE", "LV>0&NOWEV=35&ITEM=2607"),
                   (PET, 2, -1, "ACCEPT", "LV>0&PET=25-223*1&PET=25-224*1&ITEM!=2607&NOWEV=35"),
                   (PET, 3, 35, "REQUEST", "LV>0&ENDEV!=35")]
    for label, i, kind in (("postal_request", 0, "REQUEST"), ("delivery", 0, "REQUEST"),
                           ("promised_reward", 1, "ACCEPT")):
        r = q["script_lifecycle_literal"][label]
        expressions.append((r["script"], i, r["EventNo"], kind, "&".join(r["predicates"])))
    terms = []
    for path, i, number, kind, expr in expressions:
        b = blocks[path, i]
        require(b["event_number"] == number and b["raw_type"] == kind and b["source_End_found"]
                and b["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(expr.encode()).hexdigest(),
                "source condition")
        terms.append([path, i, number, kind, _terms(expr)])
    pool = q["numeric_random_candidate_pools"]["MAIL"]["literal_list"]
    require(blocks[PET, 0]["item_numeric_refs"]["DelItem"] == [2607]
            and blocks[PET, 2]["item_numeric_refs"]["GetItem"] == [2607]
            and all(blocks[PET, i]["source_operations"]["DelPet"] == 1 for i in (0, 2))
            and blocks[PET, 0]["source_operations"]["GetPet"] == 1
            and blocks[MAIL, 0]["item_numeric_refs"]["GetItem"] == [2687]
            and blocks[HAND, 0]["item_numeric_refs"]["DelItem"] == [2687]
            and blocks[HAND, 0]["item_numeric_refs"]["GetItem"] == [2697]
            and blocks[HAND, 0]["end_set_flags"] == [37] and blocks[MAIL, 1]["end_set_flags"] == [38]
            and blocks[MAIL, 1]["item_numeric_refs"]["GetRandItem"] == pool == [2688, 2689, 2690],
            "section operands")
    return dict(blobs=report["blobs"], q19_blob=REPORTS["19"], owners=refs, predicates=terms,
                random_candidates=pool, status={"35": "random_region", "38": "shared_cell"})


def _expected_offers(n):
    carrying = n == 221
    before = _post(Start((2607,) if carrying else (), (35,)))
    result = {}
    for tag in _rosters(n):
        offer = tag in ("both", "reverse")
        if offer:
            ordinal, header = (0 if carrying else 2), [0, 12, 235]
        elif carrying:
            ordinal, header = 1, [0, 4, 231]
        else:
            ordinal, header = 3, [0, 12, 232]
        result[tag] = dict(selected=[ordinal, 1], header=header, declined=offer, post=before)
    return result


def _letter(slots, *, decline=False, fault=None):
    slot = slots[0]
    ops = [["remove"]] * len(slots) + [["create"]]
    if fault != "factory":
        ops.append(["insert"])
    if fault:
        post = _post(replace(LETTER, ids=()))
    else:
        ops.extend([["take", 38], ["clear", 38], ["finish", 37]])
        # This is a literal callback image, never an admissible Start.
        post = [[[i, 2479] for i in range(5, slot)] + [[slot, 2697]], [37], [37], 50, 20]
    return dict(selected=[[0, 1], [0, 1]] + ([] if fault else [None]),
                headers=[[12, 234]] + ([] if fault else [[1, 231]]), replies=[4] if fault else [4, 1],
                decline=decline, stop="return", changes=[[1, ops]], cleared=slots, requested=[2697],
                inserted=[] if fault else [slot], post=post)


def _expected():
    req = dict(selected=[[3, 1], None, [3, 1], None], headers=[[32, 234], [12, 234], [1, 231]],
               replies=[32, 4, 1], decline=True, stop="return", changes=[[2, [["take", 35]]]],
               cleared=[], requested=[], inserted=[], post=_post(Start(now=(35,))))
    first = dict(selected=[[0, 1], [0, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
                 decline=True, stop="return", changes=[[1, [["create"], ["insert"], ["take", 37]]]],
                 cleared=[], requested=[2687], inserted=[5], post=_post(LETTER))
    independent = {k: dict(start=_post(state), selected=[[1, 1], [1, 1]],
                           headers=[[0, 12, 235], [0, 1, 430]], decline=True, replies=[4, 1], stop=RANDOM)
                   for k, state in BOUNDARIES.items()}
    variants = {}
    for key, _, state, failure in controls():
        empty = dict(decline=False, changes=[], cleared=[], requested=[], inserted=[], post=_post(state))
        if key in ("low_35", "low_37"):
            row = dict(empty, selected=[[-1, -1]], stop="_rand", headers=[], replies=[])
        elif key == "full_37":
            row = {**first, **empty}
        elif key in ("completed", "below_other", "already_held"):
            row = dict(empty, selected=[[2 if key == "completed" else 3, 1], None], stop="return",
                       headers=[[4, 231]], replies=[4])
        elif key in ("low_38", "other_issue", "no_letter"):
            row = dict(selected=[[2, 1]]*3, headers=[[12, 235], [1, 430]], replies=[4, 1], decline=False,
                       stop="return", changes=[[2, [["create"], ["insert"]]]], requested=[2697],
                       cleared=[], inserted=[5 + len(state.ids)],
                       post=_post(replace(state, ids=(*state.ids, 2697))))
        elif key in ("duplicate", "full_38"):
            row = _letter([5, 6] if key == "duplicate" else [19])
        else:
            require(failure in ("factory", "insert"), "unexpected control")
            row = _letter([5], fault=failure)
        variants[key] = row
    return dict(request35=req, offers35={str(n): _expected_offers(n) for n in (223, 221)},
                prefix=[first, _letter([5], decline=True)], independent=independent, controls=variants)


def _package(observations, scope):
    require(serialize(observations) == serialize(_expected()), "unexpected selection, change or stop")
    specs = [[key, path, _post(state), fault] for key, path, state, fault in controls()]
    inputs = {str(n): {tag: [list(v) for v in entries] for tag, entries in _rosters(n).items()}
              for n in (223, 221)}
    return dict(schema="stoneage.quest.request-uncertain.r1", carrier_sha256=CARRIER,
                sources=scope, observations=observations, controls_sha256=digest(specs),
                roster_fields=[53, 67, 8], roster_inputs=inputs,
                summary=dict(roster_cases=18, declined_offers=4, controls=len(specs), overlap=[37],
                             independent_stops=len(BOUNDARIES)),
                limits=dict(placement35=False, owner_priority38=False, live_presence=False, travel=False,
                            pet_loaded=False, field67_meaning=False, pet_transfer=False, service=False,
                            repaired_flags=False, overlap_reloaded=False, reward_selected=False,
                            native_flags=False, native_inventory=False, completed=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "uncertain receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
