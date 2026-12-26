"""Check the NPC references adjacent to the supplied active 71 state.

Locations, argument operands and catalogue references only. No condition is
evaluated and no travel, battle, flag transition or service is performed.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_flag_71 as flags
from tools import stoneage_quest_request_flag_materials as materials
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

PREFIX = "king/event69_"
CREATE = PREFIX+"alpha.create"
NUMBER = materials._pattern((71,))
NUMBER_DIGEST = "396604d76201fb501c1018a4c36c79717b696ca12f3542cc16555f6d283b93dd"
# Count lines separately from decimal-token occurrences, including unrelated fields.
FIELDS = {"#line": (11, 11), "EVENT": (32, 54), "EndSetFlg": (1, 1), "FREE": (10, 12),
          "GetRandItem": (2, 3), "WARP": (2, 2), "borncenter": (1, 1), "borncorner": (26, 52),
          "enemy": (22, 22), "gym": (2, 2), "name": (2, 2), "startmsg": (2, 2), "warpy": (3, 3)}
GROUP = materials._pattern(materials.GROUPS)
VARIANT = materials._pattern(materials.VARIANTS)
COLLISIONS = "6282ea52472cd6429f81109972d6fc184b26f4ed8f58dfe3a3741f673fc33a3e"
ROLES = {"floorid": 36, "npcgen_warp": 24, "npcgen_warpman": 6, "npcgen_quiz": 4,
         "npcgen_janken": 2, "WARP": 25, "WARPMAN": 13, "comment": 1, "ItemList": 9,
         "Warp": 8, "Floor": 6, "WinWarp": 2, "LoseWarp": 2}
GENERATED = {"npcgen_warp": "Warp", "npcgen_warpman": "WarpMan",
             "npcgen_quiz": "Quiz", "npcgen_janken": "Janken"}
# File suffix, physical line, active-flag reads, completed-flag reads.
FREE = (("9", 11, 2, 0), ("9", 18, 0, 2), ("10", 11, 1, 0), ("10", 16, 0, 1),
        ("10", 21, 0, 1), ("10", 26, 1, 0), ("13.arg", 23, 1, 0), ("13.arg", 29, 1, 0),
        ("25", 4, 0, 1), ("26", 11, 0, 1))
# Line of FREE, equality of the EQUIT operand, line of WARP, floor operand.
PAIRS = ((23, True, 24, 30691), (29, False, 30, 30619))


def _owners(npc):
    rows, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    pins = {p: digest for p, _, digest, *_ in npc["source_files"]}
    require(len(pins) == len(npc["source_files"]) == 2205, "NPC universe")
    owners = []
    for n, floor in ((13, 30619), (15, 30691)):
        row = rows[CREATE, n-3]
        name = PREFIX+str(n)
        arg, key = name+".arg", (name+".template", 0)
        template = templates[key]
        require(row[5] == floor and row[13] == [list(key)] and template[3:5] == [row[11], "NPCEnemy"]
                and row[15] == [[arg, "EXACT_SAME_NPC_SUBTREE_PATH", pins[arg]]], "NPCEnemy owner")
        owners.append(dict(ordinal=row[1], floor=floor, block_sha256=row[4], template=list(key),
                           template_block_sha256=template[2], argument=arg, argument_sha256=pins[arg]))
    # The same numbers in the three generated creation files are floor IDs.
    generated = [row for row in rows.values() if row[5] in materials.GROUPS]
    require(Counter(row[11] for row in generated) == {k: ROLES[k] for k in GENERATED}
            and all(len(r[13]) == 1 and templates[tuple(r[13][0])][3:5] == [r[11], GENERATED[r[11]]]
                    for r in generated),
            "floor template collision")
    return owners


def _catalogue(blocks):
    require(len(blocks) == 1349 and not any(71 in b["event_number_literals"] or b["event_number"] == 71
                                           for b in blocks), "active 71 declaration")
    require([(i, b["script_path"], b["script_block_ordinal"]) for i, b in enumerate(blocks)
             if 71 in b["end_set_flags"]] == [(818, flags.C, 3)], "71 completion")
    require(blocks[807]["script_path"] == flags.A and blocks[807]["item_numeric_refs"]["GetItem"] == [1292],
            "1292 reference")


def _arguments(first, second):
    for lines, line, count in ((first, 16, 9), (second, 13, 10)):
        key, _, values = lines[line-1].partition(b":")
        require(key == b"enemyno" and len(values.split(b",")) == count and
                all(v.isdigit() and int(v) not in materials.VARIANTS + materials.GROUPS
                    for v in values.split(b",")), "enemy operands")
    require(first[14] == b"item:1292" and second[8] == b"warpfl:30696", "argument positions")
    for line, equal, warp, floor in PAIRS:
        tokens = first[line-1].split(b":", 1)[-1].split(b"&")
        operand = b"EQUIT=1292" if equal else b"EQUIT!=1292"
        require(first[line-1].startswith(b"FREE:") and b"NOWEV=71" in tokens and operand in tokens
                and first[warp-1].split(b",")[0] == b"WARP:"+str(floor).encode(), "71 gate operands")


def _originals(root, files):
    hits, reads, roles, arguments = [], [], Counter(), {}
    numbers, counts, occurrences = [], Counter(), Counter()
    for path, size, digest, *_ in files:
        raw = checked(root, "data/npc/"+path, (size, digest))
        require(not VARIANT.search(raw), "NPC variant token")
        lines = raw.splitlines()
        if path in (PREFIX+"13.arg", PREFIX+"15.arg"):
            arguments[path] = lines
        for i, line in enumerate(lines, 1):
            if n := len(NUMBER.findall(line)):
                field = re.match(rb"[A-Za-z0-9_#]+", line.strip())
                require(field is not None, "unclassified number")
                key = field[0].decode("ascii")
                numbers.append([path, i, key, n])
                counts[key] += 1
                occurrences[key] += n
            if values := GROUP.findall(line):
                hits.append([path, i, list(map(int, values))])
                key = re.split(rb"[: =,\t]", line)[0]
                if key == b"enemy":
                    key = line.partition(b"=")[2].partition(b"|")[0]
                roles["comment" if key.startswith(b"#") else key.decode("ascii")] += len(values)
            if line.startswith(b"FREE:") and re.search(rb"(?<![0-9])71(?![0-9])", line):
                reads.append((path, i, *(len(re.findall(k+rb"=71(?![0-9])", line))
                                         for k in (b"NOWEV", b"ENDEV"))))
    require(roles == ROLES and sha256(serialize(sorted(hits)).encode()).hexdigest() == COLLISIONS,
            "NPC group collision")
    require(sorted(reads) == sorted((PREFIX+n, i, a, b) for n, i, a, b in FREE), "71 FREE reads")
    require({k: (v, occurrences[k]) for k, v in counts.items()} == FIELDS
            and len({r[0] for r in numbers}) == 56
            and sha256(serialize(sorted(numbers)).encode()).hexdigest() == NUMBER_DIGEST,
            "71 token role or source position")
    _arguments(arguments[PREFIX+"13.arg"], arguments[PREFIX+"15.arg"])


def report(root=None):
    npc = read(NPC)
    owners = _owners(npc)
    positions = _load(flags.NAME, flags.BLOB)["flag_positions"]
    flags._check_owners(positions)
    catalogue = frozen_catalogue()
    _catalogue(catalogue["source_event_blocks"])
    if root is not None:
        root = Path(root).resolve()
        _originals(root, npc["source_files"])
        require(flags._inventory(root, catalogue) == positions, "raw flag positions")
    return dict(schema="stoneage.quest.request-flag-gate.r1", flag_blob=flags.BLOB,
                create=CREATE, owners=owners, npc_files=2205,
                number_71=dict(files=56, sha256=NUMBER_DIGEST, columns=["lines", "tokens"],
                               fields={key: list(pair) for key, pair in FIELDS.items()}),
                catalogue=dict(blocks=1349, active_declarations=0, active_reads=26, completed_reads=28,
                               completion_reference=818, item_reference=807),
                free_columns=["suffix", "line", "active_reads", "completed_reads"],
                free_reads=[list(row) for row in FREE], item=1292, item_line=15,
                pair_columns=["free_line", "equit_equal", "warp_line", "floor"],
                pairs=[list(row) for row in PAIRS], enemy_operand_counts=[9, 10], second_floor_operand=30696,
                group_collisions=dict(files=22, lines=115, tokens=sum(ROLES.values()),
                                      roles=dict(ROLES), sha256=COLLISIONS), variant_tokens=0,
                limits=dict(activation_verified=False, equipment_verified=False, gate_selected=False,
                            travel_verified=False, group_selected=False, battle_executed=False,
                            service_executed=False, player_write=False))


def source_scope():
    return report()


def private_check(root):
    return report(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
