"""Directed floor references and distinct item sources for Q31.

The external FREE expression is compared literally. It does not establish
admission, a walk, an available actor, or any transaction.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_item05_shop_stock as stock
from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_conditions as conditions
from tools import stoneage_quest_request_funding as funding
from tools import stoneage_quest_request_quartet as event
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_jaruga_sources import ITEM_TABLES, STOCK

FLOORS = range(11101, 11108)
CREATE = "genout/11101d.create"
ITEMS = (1052, 1357, 2419, 2420, 2421, 2736)
DIRECT = [(1052, 11, 0), (1052, 11, 1), (1357, 9, 0), (2419, 12, 0), (2420, 12, 0),
          (2421, 10, 0), (2421, 10, 1), (2736, 12, 2), (2736, 12, 3)]
RANDOM = [(1052, "giiru/event/sink/sink06", 6),
          *((1357, "extra/event/marju" + suffix, 0) for suffix in ("03", "03a", "06", "06a")),
          (1357, "jaruga/event/ruri05", 0), (1357, "jaruga/event/ruri06", 0)]


def _gate(gate, q, observations):
    require(gate["source"] == [100, 443, 127] and gate["target"] == [11101, 33, 29]
            and all(type(n) is int for n in gate["source"] + gate["target"])
            and gate["free_sha256"] == sha256(b"LV>0").hexdigest()
            and type(gate["level_gt"]) is int and gate["level_gt"] == 0
            and gate["end_event"] is gate["money"] is gate["del_item"] is None
            and gate["condition_items"] == [], "unexpected external condition")
    scripts = {r["path"]: r["events"] for r in q["source_scripts"]}
    for task, ordinal, literal in ((9, 1, "LV>29&ENDEV=4"),
                                   (12, 0, "NOWEV=9&NOWEV=10&NOWEV=11&ITEM!=2419&ITEM!=2420")):
        row = scripts[event.PATHS[task]][ordinal]
        require(row["event_no"] == task and row["condition_literal"] == literal
                and row["condition_sha256"] == sha256(literal.encode()).hexdigest(), "Q31 condition")
    retained = observations["controls"]["retained_4"]
    require(retained["post"] == event._post(event.Start((2417,) * 15, (4,)))
            and retained["selected"] == [[-1, -1]] and retained["stop"] == "_rand"
            and all(not retained[k] for k in ("changes", "requested", "inserted", "cleared")),
            "retained event four")
    return dict(source=gate["source"], target=gate["target"], free_sha256=gate["free_sha256"],
                money=None, del_item=None, comparisons=[
                    dict(level=n, end4=done, free=n > gate["level_gt"], request9=n > 29 and done)
                    for n in (0, 1, 29, 30, 31) for done in (False, True)])


def _touching(edges):
    return [e for e in edges if e.source[0] in FLOORS or e.destination[0] in FLOORS]


def _graph(ordinary, timed, services, gate, rows):
    selected = sorted(_touching(ordinary), key=lambda e: e.ref)
    only = access.Edge((gate["path"], 0, *gate["key"]), (100,), tuple(gate["target"]), None)
    require((len(ordinary), len(timed), len(services)) == (2814, 14, 209) and not _touching(timed)
            and _touching(services) == [only] and [e.ref for e in selected] == list(range(1003, 1017)),
            "unexpected ingress")
    receiver = rows[event.CREATE, 3]
    require(receiver[5] == 11107 and receiver[7] == [24, 6] * 2 and receiver[11] == "changeevent"
            and receiver[15][0][0] == event.PATHS[12], "different destination actor")
    for i, edge in enumerate(selected):
        row = rows[CREATE, i]
        require(edge.condition is None and edge.source[0] in FLOORS and row[5] == edge.source[0]
                and row[7:10] == [list(edge.source[1:]) * 2, None, 1] and row[11] == "npcgen_warp"
                and type(edge.ref) is int and all(type(n) is int for n in edge.source + edge.destination),
                "internal Warp owner")
    exits = [selected[0], selected[-1]]
    require(exits == [access.Edge(1003, (11101, 33, 28), (100, 442, 127), None),
                      access.Edge(1016, (11107, 32, 7), (100, 466, 128), None)], "exit direction")
    pairs = []
    for floor, a, b in zip(range(11101, 11107), selected[1:-1:2], selected[2:-1:2], strict=True):
        require(a.source[0] == floor and a.destination[0] == floor + 1
                and a.source == b.destination and a.destination == b.source, "internal pair")
        pairs.append([floor, floor + 1, a.ref, b.ref])
    return dict(ordinary=len(ordinary), timed=len(timed), services=len(services),
                ordinary_ingress=0, timed_ingress=0, service_ingress=1, internal_pairs=pairs,
                event12_site=[receiver[5], *receiver[7][:2]],
                exits=[[e.ref, list(e.source), list(e.destination)] for e in exits])


def _items(blocks, q):
    definitions = []
    require([r["item_ID"] for r in q["source_items"]] == list(ITEMS) and q["source_item_rows"] == 12,
            "Q31 definitions")
    for item in q["source_items"]:
        rows = item["source_two_rows"]
        require([r["table"] for r in rows] == list(ITEM_TABLES)
                and rows[0]["source_row_sha256"] == rows[1]["source_row_sha256"], "item table identity")
        definitions.append([item["item_ID"], *(r["source_row_1based"] for r in rows)])
    grants, random, unknown = [], [], []
    for b in blocks:
        name, i = b["script_path"], b["script_block_ordinal"]
        for op, dest in (("GetItem", grants), ("GetRandItem", random)):
            if op in b["has_noninteger_operation_arguments"]:
                unknown.append([name, i, op])
            for item in b["item_numeric_refs"].get(op, []):
                require(type(item) is int, "noninteger item")
                if item in ITEMS:
                    dest.append((item, name, i))
    require(len(blocks) == 1349 and sorted(grants) == [(item, event.PATHS[n], i) for item, n, i in DIRECT]
            and sorted(random) == RANDOM and unknown == [["quiz/equiz_03", 0, "GetRandItem"]],
            "material source coverage")
    local = {b["script_block_ordinal"]: b for b in blocks if b["script_path"] == event.PATHS[12]}
    require([local[i]["event_number"] for i in (0, 2, 3)] == [12, -1, 41]
            and local[0]["item_numeric_refs"]["GetItem"] == [2419, 2420], "mixed same-script grants")
    return dict(definition_rows=definitions, sections=len(blocks), issue=[2419, 2420],
                direct=[[item, n, i] for item, n, i in DIRECT if item != 2736],
                separate=[[2736, i, local[i]["event_number"]] for i in (2, 3)],
                random_candidates=[list(row) for row in sorted(random)], unresolved=unknown)


def _stock(doc, rows):
    entries = doc["ordered_argument_tokens"]
    require(doc["source_archive_sha256"] == CARRIER and len(entries) == 224, "shop scope")
    count, hits = 0, []
    for path, row in entries.items():
        for _, item, kind in stock.occurrences(row["tokens"]):
            require(type(item) is int, "stock item type")
            count += 1
            if item not in ITEMS:
                continue
            placement, = [r for r in doc["creations"] if r["argument_path"] == path]
            owner, = [r for r in rows.values() if any(v[0] == path for v in r[15])]
            require(kind == "literal" and owner[11] == "npcgen_shop" and owner[0] == placement["create_path"]
                    and owner[15][0][2] == placement["argument_sha256"] and owner[5] == placement["source_floorid_raw"]
                    and owner[7] == owner[7][:2] * 2, "item stock owner")
            hits.append([item, owner[5], *owner[7][:2]])
    require(count == 2385 and sorted(hits) == [[1052, 10007, 39, 35], [1357, 1302, 18, 13],
                                              [1357, 3309, 20, 12]], "stock candidate drift")
    return dict(lists=len(entries), occurrences=count, candidates=sorted(hits))


def source_scope():
    gate = conditions.source_scope()["gates"][2]
    ordinary, timed = access._classic()
    services = funding._services(_load(access.WARP, access.WARP_PIN))
    rows, q = indexed(read(NPC)["create_rows"]), _report("31")
    return dict(schema="stoneage.quest.request-quartet-gate.r1", quest_blob=REPORTS["31"],
                event_blob=event.BLOB, stock_blob=STOCK, warp_blob=access.WARP_PIN,
                gate=_gate(gate, q, event.load_report()["observations"]),
                graph=_graph(ordinary + access._extension(), timed, services, gate, rows),
                items=_items(frozen_catalogue()["source_event_blocks"], q),
                stock=_stock(_load(stock.REPORT.name, STOCK), rows),
                limits=dict(admission=False, service_used=False, price_known=False, live_presence=False,
                            walk_verified=False, topology_changed=False, level_earned=False, end4_earned=False,
                            exhaustive_supply=False, stock_purchase=False, item_granted=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    report = source_scope()
    npc = read(NPC)
    pins = {name: (size, pin) for name, size, pin, *_ in npc["source_files"]}
    rows = indexed(npc["create_rows"])

    def raw(name):
        return checked(root, "data/npc/" + name, pins[name])

    gate = conditions.source_scope()["gates"][2]
    raw(gate["key"][0])
    conditions._verify_script(raw(gate["path"]), gate)
    event._scope(root)
    content = raw(CREATE)
    edges = sorted(_touching(access._classic()[0]), key=lambda e: e.ref)
    for i, (fields, edge) in enumerate(zip(iter_blocks(root / "data/npc" / CREATE), edges, strict=True)):
        lo, hi, pin = rows[CREATE, i][2:5]
        f = dict(fields)
        require(sha256(content[lo:hi]).hexdigest() == pin and len(f) == len(fields)
                and int(f[b"floorid"]) == edge.source[0] and int(f[b"time"]) == 0 and int(f[b"createnum"]) == 1
                and tuple(map(int, f[b"borncorner"].split(b","))) == edge.source[1:] * 2
                and f[b"enemy"] == ("npcgen_warp|" + "|".join(map(str, edge.destination))).encode(),
                "original internal edge")
    q = _report("31")
    for script in q["source_scripts"]:
        tests = [line[6:] for line in raw(script["path"]).splitlines() if line.startswith(b"EVENT:")]
        require(tests == [r["condition_literal"].encode() for r in script["events"]], "event fields")
    for path in {r[1] for r in RANDOM}:
        raw(path)
    for name, pin in ITEM_TABLES.items():
        lines = checked(root, "data/" + name, pin).splitlines()
        for item in q["source_items"]:
            row, = [r for r in item["source_two_rows"] if r["table"] == name]
            line = lines[row["source_row_1based"] - 1]
            require(sha256(line).hexdigest() == row["source_row_sha256"]
                    and int(line.split(b",")[16]) == item["item_ID"], "definition row")
    for name, record in _load(stock.REPORT.name, STOCK)["ordered_argument_tokens"].items():
        require(stock.parse_argument(raw(name)) == record, "original stock")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
