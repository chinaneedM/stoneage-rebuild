"""Static NPCEnemy parameter evidence for floor 11215.

The public path checks retained source identities and numeric observations.
The optional local comparison reads only four pinned configuration files.
Neither path starts a battle, interprets a trigger or adds an edge to the map.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_character_npc_world_census import CARRIER, PINS, indexed, read, require
from tools.stoneage_quest32_module_audit import REC, ROOT, git_blob

NPC = "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
GRAPHICS = "STONEAGE-CHARACTER-NPC-MODULE-04-SAME-CARRIER-GRAPHIC-FUNCTION-JOIN-R1.json"
GEOMETRY = "STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt"
WARP_BLOB = "41d900714e2b302e4563ed7399fa7b20d7ad9a7b"
CREATE = ("100/sb_geno.create", 2)
TEMPLATE = ("100/sb_geno.template", 1)
ARG = "100/sb_kgi.arg"
ARG_SHA = "61c2aefca26c9d84db061f34c66c74b980006cac915fe732394f753daddbd586"
GUARD_ARG = "100/sb_kbu.arg"
GUARD_SHA = "433d17a58869147f91cacc57487795d7686b53415872f0694aba02dbc869502b"
ARG_FIELDS = (b"entype", b"askbattlemsg1", b"startmsg", b"dieact", b"warpfl", b"warpx", b"warpy",
              b"end msg", b"enemyno", b"deniedmsg", b"onebattle")
GUARD_FIELDS = ARG_FIELDS[:4] + ARG_FIELDS[7:] + (b"time",)
CREATE_FIELDS = (b"floorid", b"borncenter", b"movecenter", b"createnum", b"time", b"dir",
                 b"graphicname", b"name", b"enemy")
TEMPLATE_FIELDS = (b"templatename", b"makeatnobody", b"makeatnosee", b"type", b"functionset",
                   b"hp", b"mp", b"str", b"tough")


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _geometry():
    raw = (ROOT / REC / GEOMETRY).read_bytes()
    require(git_blob(raw) == WARP_BLOB, "ordinary warp geometry")
    exits = []
    for line in raw.decode().splitlines():
        if not line.startswith("MATERIALIZABLE_WARP|"):
            continue
        fields = dict(pair.split("=") for pair in line.split("|")[1:])
        source, dest = (list(map(int, fields[k].split(","))) for k in ("source", "destination"))
        require(dest[0] != 11215, "ordinary ingress present")
        if source[0] == 11215:
            require(fields["conditional_time"] == "0" and dest == [11214, 41, 41], "return geometry")
            exits.append([int(fields["placement"]), *source[1:]])
    require(sorted(exits) == [[2420, 9, 17], [2421, 10, 17], [2422, 8, 17]], "return placements")
    return dict(blob=WARP_BLOB, classic_inbound=0, exits=sorted(exits), return_point=[11214, 41, 41])


def _binding(npc, graphics):
    require(npc["original_rar_sha256"] == graphics["original_private_RAR_sha256"] == CARRIER,
            "gate source carrier")
    files = {row[0]: row for row in npc["source_files"]}
    rows = indexed(npc["create_rows"])
    row = rows[CREATE]
    templates = indexed(npc["template_rows"])
    graphics = indexed(graphics["create_source_rows"])
    template, graphic = templates[TEMPLATE], graphics[CREATE]
    owners = [key for key, value in rows.items() if any(r[0] == ARG for r in value[15])]
    require(owners == [CREATE] and row[11] == template[3] == "sb_kgi" and row[12] == "SAME_DIRECTORY_EXACT_TOKEN"
            and row[13] == [list(TEMPLATE)] and row[15] == [[ARG, "EXACT_SAME_NPC_SUBTREE_PATH", ARG_SHA]]
            and files[ARG][1:3] == [281, ARG_SHA], "gate owner or parameter")
    require(row[5:11] == [11214, 100343, None, [41, 36, 1, 1], 1, 4]
            and graphic[2:] == ["NPCEnemy", 100343, [313]] and template[4] == graphic[2],
            "gate function or location")
    guards = []
    shared = (TEMPLATE[0], 0)
    owners = [key for key, value in rows.items() if any(r[0] == GUARD_ARG for r in value[15])]
    require(sorted(owners) == [(CREATE[0], 0), (CREATE[0], 1)] and files[GUARD_ARG][1:3] == [258, GUARD_SHA]
            and templates[shared][3:5] == ["sb_kbu", "NPCEnemy"], "guard owner or template")
    for key, center in zip(sorted(owners), ([26, 40, 1, 1], [42, 38, 1, 1]), strict=True):
        other = rows[key]
        require(other[5:10] == [11208, 100394, None, center, 1]
                and other[11:14] == ["sb_kbu", "SAME_DIRECTORY_EXACT_TOKEN", [list(shared)]]
                and other[15] == [[GUARD_ARG, "EXACT_SAME_NPC_SUBTREE_PATH", GUARD_SHA]]
                and graphics[key][2:] == ["NPCEnemy", 100394, [360]], "guard function or location")
        guards.append(dict(key=list(key), source=[other[5], *center[:2]], borncenter=center,
                           block_sha256=other[4], time=60000))
    return dict(source=[row[5], *row[8][:2]],
                create=dict(key=list(CREATE), sha256=files[CREATE[0]][2], block_sha256=row[4],
                            borncenter=row[8], movecenter=[20, 20, 100, 100], time=60000,
                            population_cap=row[9], direction=row[10], graphic=row[6]),
                template=dict(key=list(TEMPLATE), sha256=files[TEMPLATE[0]][2], block_sha256=template[2],
                              function=template[4], type=row[6], makeatnobody=1, makeatnosee=1),
                argument=dict(path=ARG, sha256=ARG_SHA, size=files[ARG][1], fields=len(ARG_FIELDS)),
                guards=dict(sites=guards, template=dict(key=list(shared), block_sha256=templates[shared][2],
                                                       function=templates[shared][4]),
                            argument=dict(path=GUARD_ARG, sha256=GUARD_SHA, size=files[GUARD_ARG][1],
                                          fields=len(GUARD_FIELDS)),
                            parameters=dict(entype=2, dieact=0, onebattle=0, time=180), destination=None))


def source_scope():
    """Public reference. The raw numeric fields can be rechecked with private_check."""
    binding = _binding(read(NPC), read(GRAPHICS))
    return dict(schema="stoneage.quest.request-gate.r1", carrier_sha256=CARRIER, **binding,
                destination=[11215, 9, 16],
                parameters=dict(entype=2, dieact=1, warpfl=11215, warpx=9, warpy=16, onebattle=0,
                                enemyno_count=10, distinct_numbers=5,
                                enemyno_sha256="8d7c22a1b4c2e4cdbaf14539480398e04e83059f371f47976b1792094c8dcfc1"),
                geometry=_geometry(),
                evidence=dict(index_blob=PINS[NPC], graphic_blob=PINS[GRAPHICS],
                              unique_argument_owner=True, same_template_directory=True, static_candidate=True),
                limits=dict(presence=False, trigger_verified=False, battle_run=False, landing_verified=False,
                            travel_verified=False, edge_added=False, player_write=False, time_unit_verified=False,
                            clearance_verified=False))


def _fields(lines, separator, names):
    fields = {}
    for line in lines:
        key, sep, value = line.partition(separator)
        require(sep and key in names and key not in fields and b"\0" not in line, "gate field schema")
        fields[key] = value
    require(tuple(fields) == names, "gate field order or count")
    return fields


def _number(value):
    require(re.fullmatch(rb"0|[1-9][0-9]{0,8}", value), "gate unsigned integer")
    return int(value)


def _parameters(raw, *, guard=False):
    fields = _fields(raw.splitlines(), b":", GUARD_FIELDS if guard else ARG_FIELDS)
    # Keep the observed empty, space-bearing key distinct from a missing field.
    require(fields[b"end msg"] == b"" and all(fields[k] for k in (b"askbattlemsg1", b"startmsg", b"deniedmsg")),
            "gate nonnumeric field layout")
    numbers = [_number(token) for token in fields[b"enemyno"].split(b",")]
    require(len(numbers) == 10 and all(numbers), "gate list extent")
    if guard:
        return {k.decode(): _number(fields[k]) for k in (b"entype", b"dieact", b"onebattle", b"time")}
    result = {k.decode(): _number(fields[k]) for k in (b"entype", b"dieact", b"warpfl", b"warpx",
                                                       b"warpy", b"onebattle")}
    return dict(result, enemyno_count=len(numbers), distinct_numbers=len(set(numbers)),
                enemyno_sha256=sha256(fields[b"enemyno"]).hexdigest())


def _blocks(raw, hashes, fields):
    matches = list(re.finditer(rb"\{[^{}]*\}\n", raw))
    require(set(hashes) == set(range(len(matches))), "gate block count")
    result = []
    for i, match in enumerate(matches):
        require(sha256(match[0]).hexdigest() == hashes[i], "gate block identity")
        result.append(_fields(match[0].splitlines()[1:-1], b"=", fields))
    return result


def private_check(root):
    """Validate all files and block boundaries before retaining the numeric subset."""
    root = Path(root).resolve()
    npc = read(NPC)
    pins = {r[0]: (r[1], r[2]) for r in npc["source_files"]}
    raw = {}
    for p in (CREATE[0], TEMPLATE[0], ARG, GUARD_ARG):
        file = (root / "data/npc" / p).resolve()
        require(file.is_relative_to(root) and file.is_file(), "missing or external gate source")
        raw[p] = file.read_bytes()
        require((len(raw[p]), sha256(raw[p]).hexdigest()) == pins[p], "gate source identity")
    rows, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    hashes = {i: r[4] for (p, i), r in rows.items() if p == CREATE[0]}
    t_hashes = {i: r[2] for (p, i), r in templates.items() if p == TEMPLATE[0]}
    creates = _blocks(raw[CREATE[0]], hashes, CREATE_FIELDS)
    profiles = _blocks(raw[TEMPLATE[0]], t_hashes, TEMPLATE_FIELDS)
    numbers = [{k.decode(): _number(v) for k, v in t.items() if k not in (b"templatename", b"functionset")}
               for t in profiles]
    scope = source_scope()
    observed = dict(scope)
    guards = []
    for i, create in enumerate(creates):
        row = rows[CREATE[0], i]
        start, end = row[2:4]
        j = row[13][0][1]
        template = profiles[j]
        require(sha256(raw[CREATE[0]][start:end]).hexdigest() == hashes[i]
                and sha256(create[b"name"].decode("cp950").encode()).hexdigest() == row[14]
                and template[b"templatename"] == row[11].encode() and template[b"functionset"] == b"NPCEnemy"
                and create[b"enemy"] == template[b"templatename"] + b"|file:" + row[15][0][0].encode()
                and _number(create[b"graphicname"]) == numbers[j]["type"] == row[6]
                and _number(create[b"createnum"]) == row[9] and _number(create[b"dir"]) == row[10],
                "gate template or argument binding")
        center, move = (list(map(_number, create[k].split(b","))) for k in (b"borncenter", b"movecenter"))
        source, time = [_number(create[b"floorid"]), *center[:2]], _number(create[b"time"])
        if i == CREATE[1]:
            observed["source"] = source
            observed["create"] = dict(scope["create"], borncenter=center, movecenter=move, time=time)
            observed["template"] = dict(scope["template"], **{k: numbers[j][k] for k in
                                                              ("type", "makeatnobody", "makeatnosee")})
        else:
            guards.append(dict(scope["guards"]["sites"][i], source=source, borncenter=center, time=time))
    observed["guards"] = dict(scope["guards"], sites=guards, parameters=_parameters(raw[GUARD_ARG], guard=True))
    params = observed["parameters"] = _parameters(raw[ARG])
    observed["destination"] = [params[k] for k in ("warpfl", "warpx", "warpy")]
    require(digest(observed) == digest(scope), "gate numeric reference drift")
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    local = parser.parse_args().root
    print(json.dumps(private_check(local) if local else source_scope(), sort_keys=True, indent=1))
