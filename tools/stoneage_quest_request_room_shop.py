"""Isolate the shop characters on two room approaches.

Run template loading, generation and initial registration. Observe the talk
and reply pointers without entering either routine. No trade or connection.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_gate_overlap as overlap
from tools import stoneage_quest_request_room_issuer as issuer
from tools import stoneage_quest_request_room_occupants as room
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_request_relay import serialize

SITES = ((3014, 18, 18), (4014, 13, 16))
SLOTS = {0: "_NPC_ItemShopInit", 8: "_NPC_ItemShopTalked", 15: "_NPC_ItemShopWindowTalked"}
INPUTS = "aad21d400ae0cd842aed513596f47f532eb4b0f8926521e03de1e11e0e0088f8"
OBS = "16c501c49e113bd112c247edeadbfb3b5d6053b9c420eeb840bf6358e19761d6"


def _sources():
    rows, actors, _, pins, _ = overlap._sources()
    template, = [r for r in overlap.read(overlap.FILES)["template_rows"]
                 if r[0] == overlap.TEMPLATE and r[1] == 9]
    require(template[4] == "ItemShop", "shop function set")
    keys = []
    for site in SITES:
        key, = actors[site]
        record = rows[key]
        require(record[5] == site[0] and record[7] == list(site[1:])*2 and record[9] == 1 and
                record[11] == template[3] and record[13] == [[overlap.TEMPLATE, 9]], "shop binding")
        keys.append(key)
    basis = [room.INPUTS, room.OBS, SLOTS, SITES, template, [rows[k] for k in keys],
             [pins[k[0]] for k in keys], [pins[rows[k][15][0][0]] for k in keys],
             [rows[k[0], 0][2] for k in keys]]
    require(digest(basis) == INPUTS, "different shop evidence")
    return rows, actors, keys, pins, template[2]


class _Shop(issuer._Issuer):
    native_functions = (room._Room.native_functions - {room.listener.SLOTS[0]}) | {SLOTS[0]}
    template_lines = slice(91, 99)
    argument_capacity = 32768
    function_set = 20
    actor_type = 25
    role_slots = SLOTS
    work86 = 0


def _measure(root, observe=None):
    return issuer._generate(root, observe, _sources(), SITES, _Shop)


def _expected():
    return [dict(index=i, pose=pose, planes=[tile, 0], object=0, actor=1,
                 work=[0, 0, 0, 0, 0, 0, 0], bound=[0, 8, 15])
            for i, pose, tile in ((16, [3014, 18, 18, 6], 5019), (23, [4014, 13, 16, 4], 5015))]


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed shop result")
    return rows


def report(root=None):
    if root is None:
        _sources()
    rows = _check(_expected() if root is None else _measure(root))
    return dict(schema="stoneage.quest.request-room-shop.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, exe_sha256=EXE_EXPECTED_SHA, index_base=0, rows=rows,
                pose_columns=["floor", "x", "y", "face"], work_indices=[0, 70, 86, 88, 98, 99, 100],
                source_rows_per_trial=1, initial_us=1, draw=0, registrations=len(rows),
                role=_Shop.function_set, actor_type=_Shop.actor_type, template=9,
                limits=dict(full_room=False, merged_arrays=False, speech=False, connection=False,
                            window_sent=False, trade=False, movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
