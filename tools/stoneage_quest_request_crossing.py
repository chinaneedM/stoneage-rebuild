"""Static NPCEnemy evidence at floor 100's candidate crossing.

Hash-prefixed coordinate keys are kept separate from plain parameters.
No battle, movement, clearance or interpretation of the timer is attempted.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_gate as gate
from tools.stoneage_quest_exchange_inputs import checked

CREATE = ("100/sb_ganzo.create", 0)
TEMPLATE = ("100/sb_ganzo.template", 0)
ARG = "100/sb_ganzo.arg"
CREATE_FIELDS = tuple(k for k in gate.CREATE_FIELDS if k != b"time")
COORDS = (b"warpfl", b"warpx", b"warpy")
ARG_FIELDS = gate.ARG_FIELDS[:4] + tuple(b"#" + k for k in COORDS) + gate.ARG_FIELDS[7:10]


def _parameters(raw):
    lines = raw.splitlines()
    gate.require(len(lines) == 12 and not lines[-1], "crossing argument extent")
    fields = gate._fields(lines[:-2], b":", ARG_FIELDS)
    timer = gate._fields(lines[-2:-1], b"=", (b"time",))
    gate.require(not fields[b"end msg"] and all(fields[k] for k in (b"askbattlemsg1", b"startmsg", b"deniedmsg")),
                 "crossing field layout")
    numbers = [gate._number(token) for token in fields[b"enemyno"].split(b",")]
    return dict(entype=gate._number(fields[b"entype"]), dieact=gate._number(fields[b"dieact"]),
                hash_prefixed_coordinates=[gate._number(fields[b"#" + k]) for k in COORDS],
                plain_warp_fields=sum(k in fields for k in COORDS), equals_time=gate._number(timer[b"time"]),
                enemyno_count=len(numbers), distinct_numbers=len(set(numbers)),
                enemyno_sha256=sha256(fields[b"enemyno"]).hexdigest())


def source_scope():
    npc, graphic = gate.read(gate.NPC), gate.read(gate.GRAPHICS)
    rows = gate.indexed(npc["create_rows"])
    row, template = rows[CREATE], gate.indexed(npc["template_rows"])[TEMPLATE]
    files = {r[0]: r for r in npc["source_files"]}
    owners = [k for k, r in rows.items() if any(ref[0] == ARG for ref in r[15])]
    shared = sorted(k for k, r in rows.items() if list(TEMPLATE) in r[13])
    colocated = [k for k, r in rows.items() if r[5] == 100 and (r[7] or r[8] or [])[:2] == [472, 297]]
    gate.require(npc["original_rar_sha256"] == graphic["original_private_RAR_sha256"] == gate.CARRIER
                 and owners == colocated == [CREATE] and shared == [CREATE, ("poru/boss.create", 23)]
                 and row[5:11] == [100, 100401, None, [472, 297, 1, 1], 1, 4]
                 and row[11:14] == ["sb_ganzo", "SAME_DIRECTORY_EXACT_TOKEN", [list(TEMPLATE)]]
                 and row[15] == [[ARG, "EXACT_SAME_NPC_SUBTREE_PATH", files[ARG][2]]]
                 and template[3:5] == [row[11], "NPCEnemy"]
                 and gate.indexed(graphic["create_source_rows"])[CREATE][2:] == ["NPCEnemy", 100401, [364]],
                 "crossing owner or function")
    return dict(schema="stoneage.quest.request-crossing.r1", source=[row[5], *row[8][:2]],
                create=dict(key=list(CREATE), sha256=files[CREATE[0]][2], block_sha256=row[4], borncenter=row[8],
                            movecenter=[20, 20, 100, 100], time=None, population_cap=row[9], direction=row[10],
                            graphic=row[6]),
                template=dict(key=list(TEMPLATE), sha256=files[TEMPLATE[0]][2], block_sha256=template[2],
                              function=template[4], type=row[6], makeatnobody=1, makeatnosee=1),
                argument=dict(path=ARG, sha256=files[ARG][2], size=files[ARG][1]),
                parameters=dict(entype=2, dieact=0, hash_prefixed_coordinates=[100, 472, 293],
                                plain_warp_fields=0, equals_time=60, enemyno_count=2, distinct_numbers=2,
                                enemyno_sha256="5588bc779840f3260e4a61b28631cb42fe2bbeda1327bd4e13df4d40939e3c74"),
                destination=None, evidence=dict(index_blob=gate.PINS[gate.NPC], graphic_blob=gate.PINS[gate.GRAPHICS],
                    template_owners=len(shared), argument_owners=len(owners), static_battle_candidate=True),
                limits=dict(presence=False, battle_lock_verified=False, battle_run=False, clearance_verified=False,
                            warp_verified=False, time_unit_verified=False, travel_verified=False, edge_added=False))


def private_check(root):
    root = Path(root).resolve()
    npc = gate.read(gate.NPC)
    pins = {r[0]: (r[1], r[2]) for r in npc["source_files"]}
    raw = {p: checked(root, "data/npc/" + p, pins[p]) for p in (CREATE[0], TEMPLATE[0], ARG)}
    scope = source_scope()
    row = gate.indexed(npc["create_rows"])[CREATE]
    create, = gate._blocks(raw[CREATE[0]], {0: row[4]}, CREATE_FIELDS)
    template, = gate._blocks(raw[TEMPLATE[0]], {0: scope["template"]["block_sha256"]}, gate.TEMPLATE_FIELDS)
    gate.require(sha256(raw[CREATE[0]][row[2]:row[3]]).hexdigest() == row[4]
                 and sha256(create[b"name"].decode("cp950").encode()).hexdigest() == row[14]
                 and template[b"templatename"] == row[11].encode() and template[b"functionset"] == b"NPCEnemy"
                 and create[b"enemy"] == row[11].encode() + b"|file:" + ARG.encode(), "crossing file binding")
    center, move = (list(map(gate._number, create[k].split(b","))) for k in (b"borncenter", b"movecenter"))
    observed = dict(scope, source=[gate._number(create[b"floorid"]), *center[:2]], parameters=_parameters(raw[ARG]))
    observed["create"] = dict(scope["create"], borncenter=center, movecenter=move,
                              population_cap=gate._number(create[b"createnum"]), direction=gate._number(create[b"dir"]),
                              graphic=gate._number(create[b"graphicname"]))
    observed["template"] = dict(scope["template"], **{k.decode(): gate._number(template[k])
                                                      for k in (b"type", b"makeatnobody", b"makeatnosee")})
    gate.require(gate.digest(observed) == gate.digest(scope), "crossing numeric evidence")
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
