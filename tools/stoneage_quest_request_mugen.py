"""Static NPCEnemy references on floors 41 and 42.

The destination is the literal parameter triple. A short move on the same
floor and a reference to another floor are both unverified at runtime.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_gate as gate
from tools.stoneage_character_npc_world_census import CARRIER, PINS, indexed, read, require

CREATE = "400/sb_mugen.create"
TEMPLATE = "400/sb_mugen.template"
ARGUMENTS = ("400/sb_muge1.arg", "400/sb_muge2.arg")
PINS_LOCAL = {
    CREATE: (793, "cb3a40849078065a563a8d93c4a7a838846c1354ad5c4bbfd8700cb3053a7e25"),
    TEMPLATE: (300, "0272a496b6739db53628494877c3b1a2762f1bfdd1f1ee03a51a9c7804c74ea6"),
    ARGUMENTS[0]: (253, "f5c2c25eb48eda2ac33f77bd054e39fa903c9a0f2a03193a24e56dc1c7ad9f17"),
    ARGUMENTS[1]: (253, "d4294d9144e1d1b3997cd84282ca5b6961109c23c394ea96253b442699c0559a"),
}
FIELDS = (b"entype", b"askbattlemsg1", b"askbattlemsg2", b"askbattlemsg3", b"start msg", b"dieact",
          b"warpfl", b"warpx", b"warpy", b"end msg", b"enemyno", b"deniedmsg")


def _reference(x):
    # No argument-level time or onebattle operand. Never inherit a zero from
    # another NPC or copy a CREATE time into the argument.
    return dict(entype=2, dieact=1, warpfl=41, warpx=x, warpy=39, time=None, onebattle=None,
                enemyno_count=10, distinct_numbers=4,
                enemyno_sha256="fd273c037cfdf463d0143091f5a49c148364910cce3cc3bd0a2110061309677f")


def _parameters(raw):
    lines = raw.splitlines()
    require(len(lines) == len(FIELDS) + 1 and lines[-1] == b"", "unexpected argument boundaries")
    fields = gate._fields(lines[:-1], b":", FIELDS)
    require(not fields[b"start msg"] and not fields[b"end msg"]
            and all(fields[k] for k in (*FIELDS[1:4], b"deniedmsg")), "argument field layout")
    numbers = list(map(gate._number, fields[b"enemyno"].split(b",")))
    require(len(numbers) == 10 and all(numbers), "argument list extent")
    values = {k.decode(): gate._number(fields[k]) for k in (b"entype", b"dieact", b"warpfl", b"warpx", b"warpy")}
    return dict(values, time=None, onebattle=None, enemyno_count=len(numbers), distinct_numbers=len(set(numbers)),
                enemyno_sha256=sha256(fields[b"enemyno"]).hexdigest())


def _scope(npc, graphic):
    require(npc["original_rar_sha256"] == graphic["original_private_RAR_sha256"] == CARRIER,
            "mugen carrier")
    pins = {p: (size, sha) for p, size, sha, *_ in npc["source_files"] if p in PINS_LOCAL}
    require(pins == PINS_LOCAL, "mugen file pins")
    rows, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    visuals = indexed(graphic["create_source_rows"])
    owners = {key for key, row in rows.items() if key[0] == CREATE
              or any(r[0] in ARGUMENTS for r in row[15]) or any(t[0] == TEMPLATE for t in row[13])}
    require(owners == {(CREATE, i) for i in range(4)} and
            {i for path, i in templates if path == TEMPLATE} == {0, 1}, "mugen owner extent")
    profiles, args, sites = [], [], []
    for i, path in enumerate(ARGUMENTS):
        t = templates[TEMPLATE, i]
        require(t[3:5] == [f"sb_muge{i + 1}", "NPCEnemy"], "mugen template")
        profiles.append(dict(key=[TEMPLATE, i], block_sha256=t[2], function=t[4], type=(100343, 100346)[i],
                             makeatnobody=1, makeatnosee=1))
        args.append(dict(path=path, size=pins[path][0], sha256=pins[path][1], fields=len(FIELDS),
                         parameters=_reference(34 - i)))
    for i in range(4):
        key = CREATE, i
        row, j = rows[key], i % 2
        arg, t = args[j], profiles[j]
        floor, center = 41 + i // 2, [34 - j, 41, 1, 1]
        require(row[5:11] == [floor, t["type"], None, center, 1, 4]
                and row[11:14] == [templates[TEMPLATE, j][3], "SAME_DIRECTORY_EXACT_TOKEN", [t["key"]]]
                and row[15] == [[arg["path"], "EXACT_SAME_NPC_SUBTREE_PATH", arg["sha256"]]]
                and visuals[key][2:] == ["NPCEnemy", t["type"], [313 + 3 * j]], "mugen position or binding")
        dest = [arg["parameters"][k] for k in ("warpfl", "warpx", "warpy")]
        sites.append(dict(key=list(key), source=[floor, *center[:2]], destination=dest, cross_floor=dest[0] != floor,
                          borncenter=center, movecenter=[20, 20, 100, 100], time=60000, population_cap=row[9],
                          direction=row[10], graphic=row[6], template_index=j, argument_index=j, block_sha256=row[4]))
    cross = sum(r["cross_floor"] for r in sites)
    return dict(schema="stoneage.quest.request-mugen.r1", carrier_sha256=CARRIER, sites=sites,
                templates=profiles, arguments=args, create_sha256=pins[CREATE][1], template_sha256=pins[TEMPLATE][1],
                evidence=dict(index_blob=PINS[gate.NPC], graphic_blob=PINS[gate.GRAPHICS], static_candidate=True),
                summary=dict(sites=len(sites), arguments=len(args), same_floor=len(sites) - cross, cross_floor=cross,
                             changed_argument_fields=["warpx"], destination_floors=sorted({s["destination"][0]
                                                                                         for s in sites})),
                limits=dict(presence=False, trigger_verified=False, battle_run=False, landing_verified=False,
                            time_unit_verified=False, travel_verified=False, edge_added=False, player_write=False))


def source_scope():
    return _scope(read(gate.NPC), read(gate.GRAPHICS))


def private_check(root):
    """Compare four pinned inputs to the public numeric projection without executing anything."""
    root = Path(root).resolve()
    npc = read(gate.NPC)
    expected = _scope(npc, read(gate.GRAPHICS))
    raw = {}
    for path, pin in PINS_LOCAL.items():
        file = (root / "data/npc" / path).resolve()
        require(file.is_relative_to(root) and file.is_file(), "missing or external mugen input")
        raw[path] = file.read_bytes()
        require((len(raw[path]), sha256(raw[path]).hexdigest()) == pin, "mugen file identity")
    rows = indexed(npc["create_rows"])
    creates = gate._blocks(raw[CREATE], {i: r["block_sha256"] for i, r in enumerate(expected["sites"])},
                           gate.CREATE_FIELDS)
    profiles = gate._blocks(raw[TEMPLATE], {i: t["block_sha256"] for i, t in enumerate(expected["templates"])},
                            gate.TEMPLATE_FIELDS)
    args = [dict(arg, parameters=_parameters(raw[arg["path"]])) for arg in expected["arguments"]]
    left, right = (raw[p].splitlines() for p in ARGUMENTS)
    require([i for i, (a, b) in enumerate(zip(left, right, strict=True)) if a != b] == [FIELDS.index(b"warpx")],
            "mugen argument difference")
    templates, sites = [], []
    for template, fields in zip(expected["templates"], profiles, strict=True):
        require(fields[b"functionset"] == b"NPCEnemy", "mugen function")
        numeric = {k.decode(): gate._number(v) for k, v in fields.items() if k not in (b"templatename", b"functionset")}
        templates.append(dict(template, **{k: numeric[k] for k in ("type", "makeatnobody", "makeatnosee")}))
    for site, fields in zip(expected["sites"], creates, strict=True):
        row = rows[tuple(site["key"])]
        start, end = row[2:4]
        template, arg = profiles[site["template_index"]], args[site["argument_index"]]
        require(sha256(raw[CREATE][start:end]).hexdigest() == row[4]
                and sha256(fields[b"name"].decode("cp950").encode()).hexdigest() == row[14]
                and template[b"templatename"] == row[11].encode()
                and fields[b"enemy"] == template[b"templatename"] + b"|file:" + arg["path"].encode(),
                "mugen original binding")
        center, move = (list(map(gate._number, fields[k].split(b","))) for k in (b"borncenter", b"movecenter"))
        source = [gate._number(fields[b"floorid"]), *center[:2]]
        dest = [arg["parameters"][k] for k in ("warpfl", "warpx", "warpy")]
        sites.append(dict(site, source=source, destination=dest, cross_floor=source[0] != dest[0],
                          borncenter=center, movecenter=move, time=gate._number(fields[b"time"]),
                          population_cap=gate._number(fields[b"createnum"]), direction=gate._number(fields[b"dir"]),
                          graphic=gate._number(fields[b"graphicname"])))
    observed = dict(expected, sites=sites, templates=templates, arguments=args)
    require(gate.digest(observed) == gate.digest(expected), "mugen parameter or position drift")
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    local = parser.parse_args().root
    print(json.dumps(private_check(local) if local else source_scope(), sort_keys=True, indent=1))
