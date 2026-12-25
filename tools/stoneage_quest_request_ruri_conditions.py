"""Separate three controlled WarpMan source predicates from ordinary travel."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_fullbag as full
from tools import stoneage_quest_request_ruri as event
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import Start


ENTRIES = (("genout/genou.create", 55, (200,359,671)), ("genout/genou.create", 56, (200,358,671)),
           ("genout/ruri.create", 58, (21003,34,10)))
EXTERNAL = "LV>64&ENDEV=4"
INTERNAL = "LV>0&ITEM=2700,LV>0&NOWEV=39,LV>0&ENDEV=39"


def _rows(doc, q, npc, root):
    require(doc["source"]["parent_RAR_sha256"] == CARRIER and len(doc["source_control_segments"]) == 313,
            "WarpMan source set")
    targets = [s for s in doc["source_control_segments"] if any(21001 <= p[0] <= 21016
               for p in s["source_warp_coordinate_triples"])]
    require(len(targets) == 3 and not q["actual_admission_or_fee_verified"], "conditional segment scope")
    configs = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    actors = indexed(npc["create_rows"])
    found = []
    for name, ordinal, pos in ENTRIES:
        actor = actors[name, ordinal]
        path = f"genout/wpm_{pos[0]}_{pos[1]}_{pos[2]}"
        record, = [r for r in targets if r["script_path"] == path]
        outside = pos[0] == 200
        expression = EXTERNAL if outside else INTERNAL
        destination = [21001,4,3] if outside else [21003,34,7]
        values = {"WARP": ",".join(map(str, destination)), "FREE": expression, "MONEY": "-1"}
        require(actor[5] == pos[0] and actor[7] == list(pos[1:])*2 and actor[11] == "npcgen_warpman"
                and actor[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", configs[path][1]]]
                and record["original_file_sha256"] == configs[path][1] and record["source_header_marker"] == "PLAIN"
                and record["source_segment_ordinal"] == 0 and record["original_FREE_line_count"] == 1
                and record["original_FREE_decoded_cp950_utf8_sha256"] == sha256(expression.encode()).hexdigest()
                and record["source_warp_coordinate_triples"] == [destination]
                and record["source_misc_numeric_fields"] == {"MONEY": -1}, "conditional owner or terms")
        if not outside:
            require(q["path"] == path and q["sha256"] == configs[path][1] and q["source_values"] == values
                    and q["same_archive_CREATE_ordinal"] == ordinal, "Q21 local condition")
        if root is not None:
            create = checked(root, "data/npc/" + name, configs[name])
            arg = checked(root, "data/npc/" + path, configs[path])
            require(sha256(create[actor[2]:actor[3]]).hexdigest() == actor[4], "CREATE extent")
            for key, v in values.items():
                fields = [line for line in arg.splitlines() if line.startswith(key.encode()+b":")]
                require(fields == [(key+":"+v).encode()], "different private control")
        found.append(dict(key=[name,ordinal], point=list(pos), target=destination, file_sha256=configs[path][1],
                          roles=_terms(expression), money_literal=-1))
    return found


def _match(groups, state):
    """Identify literal matches only. No call, route selection, fee or admission."""
    require(type(state.level) is int and state.level >= 0 and
            all(type(items) is tuple and all(type(k) is int and k > 0 for k in items)
                for items in (state.ids, state.now, state.end))
            and not set(state.now) & set(state.end), "invalid comparison")
    require(type(groups) is list and groups and all(type(g) is list and g for g in groups), "empty condition")

    def term(row):
        require(type(row) is list and len(row) == 5, "condition width")
        key, op, value, interval, count = row
        require(type(key) is str and type(op) is str and type(value) is int and value >= 0
                and interval is count is None and (key, op) in
                {("LV", ">"), ("ITEM", "="), ("NOWEV", "="), ("ENDEV", "=")}, "unsupported expression")
        if key == "LV":
            return state.level > value
        return value in {"NOWEV": state.now, "ENDEV": state.end, "ITEM": state.ids}[key]

    # Validate every term even when an earlier one already ruled out the group.
    checks = [[term(row) for row in group] for group in groups]
    return [i for i, group in enumerate(checks, 1) if all(group)]


def _retained(observed):
    previous = full.load_report()
    require(not full.verify(previous)["safe_to_promote"], "revisit event 4 status")
    state = full.lab._windows()[-1].leg.before
    row = observed["controls"]["retained_4"]
    require(state == Start((2417,)*15, (4,)) and row["post"] == event._post(state)
            and not row["changes"] and row["selected"][0] == [3,1], "unproven completion")
    return state


def report(root=None):
    configs = _rows(_load(access.WARP, access.WARP_PIN), _report("21")["conditional_warp"], read(NPC),
                    Path(root).resolve() if root else None)
    obs = event.load_report()["observations"]
    states = dict(retained_4=_retained(obs), accepted_without_level=event.STATES[1],
                  level_64=Start(end=(4,), level=64), level_65=Start(end=(4,), level=65),
                  missing_four=Start(level=65), local_item=Start((2700,)), independent_finish=event.STATES[-1])
    grid = {k: [_match(c["roles"], s) for c in configs] for k,s in states.items()}
    require(grid == dict(retained_4=[[],[],[]], accepted_without_level=[[],[],[2]],
                         level_64=[[],[],[]], level_65=[[1],[1],[]], missing_four=[[],[],[]],
                         local_item=[[],[],[1]], independent_finish=[[],[],[3]]), "candidate comparison")
    return dict(schema="stoneage.quest.request-ruri-conditions.r1", warp_blob=access.WARP_PIN,
                event_blob=event.BLOB, fullbag_blob=full.BLOB, candidates=configs, literal_matches=grid,
                limits=dict(actual_access=False, fee_known=False, native_predicate=False, traversal=False,
                            new_edge=False, level_earned=False, inherits_end4=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))
