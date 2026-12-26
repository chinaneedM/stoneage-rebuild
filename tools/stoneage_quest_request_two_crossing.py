"""How far the two returned profiles can approach the other island.

Separate ordinary and timed triggers from services. A shop listing is not
a purchase, and coincident NPCs are not resolved by choosing a script.
Only numbers and digests are retained from the private walking samples.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_collection_sources as stock
from tools import stoneage_quest_request_first_approaches as prior
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

birth, home = prior.birth, prior.home
MAPS = {f: birth.MAPS[f] for f in (3006, 4006, 3000, 4000, 200)}
MAPS.update({
    10203: ("sainasu/dungeon/dan_1-02-03", 40, 60, (0, 0, 39, 59),
            "5d3e87017ceeb54665d322d50351110637b78945672a5fbb45579be32408c211"),
    10202: ("sainasu/dungeon/dan_1-02-02", 40, 60, (0, 0, 39, 59),
            "253253ee4ea75e5af4ef443bb41f1687356496aa1afcdd8735262123f38b0619"),
    3014: ("jyaruga/jaja/3014", 30, 30, (0, 0, 29, 29),
           "e416348608a98dd6103630a5300be9f56688dd2620721787b08564aa3f77f035"),
    4014: ("jyaruga/karutana/4014", 30, 30, (0, 0, 29, 29),
           "7ad3b67b22c38135cce8480fbc264a5e14bee6f7a98728d4f157067f33a02b73"),
})
ROOMS = {3014: (16, 16), 4014: (19, 16)}
SHOPS = {4000: ("genout/shop_m2.create", 88), 1100: ("genout/shop_m.create", 31)}
STORES = {4000: (99, 85), 1100: (86, 107)}
TICKET = 2422
GATE = (10202, 21, 32)
SHOP = (4000, 98, 85)
# Each independent trip ends before the service. The last two require a
# time-qualified trigger and have two competing rows at the same position.
TRIPS = {
    ("gate", 3): ((4257, 1071, 1648, 1645), GATE, 2),
    ("gate", 4): ((4303, 1089, 1648, 1645), GATE, 2),
    ("shop", 3): ((4257, 1071, 1087), SHOP, 2),
    ("shop", 4): ((4303,), SHOP, 2),
    ("timed", 3): ((4257, 4270), (3014, 16, 17), 0),
    ("timed", 4): ((4303, 4309), (4014, 18, 16), 2),
}
INPUT_HASH = "ce9ca70b0bb930052a236e07056e02aff26720fb6ef090b737a947404ce0c8b6"
SAMPLE_HASH = "1bd94b9ed2c09b998d1e2c9ded53d40f03f6b5b58c480f661b7f068d3fe59a56"
SAMPLES = {'regions': [{'placement': 1644,
              'cells': 248,
              'cells_sha256': '9e0163ccaac74616f1ff041fd53d20bf2a757c7d2d22f6e5608dd210aa92f4ba',
              'free_neighbors': [[32, 49], [33, 48], [33, 50]]},
             {'placement': 1643,
              'cells': 331,
              'cells_sha256': 'be9832fe1b2291e2963735856240635dd18185b611c61b4b41ff44becfb9cf27',
              'free_neighbors': [[8, 7], [10, 7], [9, 8]]}],
 'walks': [[(5, 'fae74f52d4a7ff1d83270d7d5590e977002e6c901fc05b7779f9e87e30cf612a'),
            (6, '01f5a146d4bfc7ce5285e6f3f1cd1e36fb56a3024848b9dab00818d98cb03846')],
           [(60, '2e158be8f485c1a015a4ecec7052ba44a61ce59c46e7298a96cb5c9f196b8976'),
            (91, '66041b27f657ebded5be00a6e890581bc101cd89efaf4438bf87e5e9b3dbfad1')],
           [(396, '515db0bf22e3f603158a19648fa8f9f1dc239d82f5da39616cf3d6a49cb33ab7'),
            (434, '8d76caf9022fa79ca6095e039734805038e9acd3769983028a0ac72764f89fcc')],
           [(40, '7a52b88a075b715d2544b0cf657b1a0206a263b54a095e17d692813edb348f12'),
            (63, '4a3f5c2d12746790977b5c42224a3ed6417e727fb1b6f7ec620dffa112a15cc6')],
           [(26, 'bfd6d947c45b328577e1ff6b34101c75ec6f5749ca7c6120fb7948f6652fdc2b'),
            (29, 'ee2516529bf19bd4870f9c0d6a3d44f9bf5720e998f215e6c2859a0b1050dd6f')],
           [(4, 'c4b1e94e0fc6e335099f96e58585e06c2eb68f15f6ece224d7ec741af45da8e5'),
            (4, '6fb9ff8c5342027713230b54cd1ef91906b85cc55d40dee2551f8a54844005bb')],
           [(73, '9a7ddced5f549be61bd7207a425e61ab54072abe44072f877ef565d726c64f26'),
            (89, '17c741fd8cb6c0a029e9e46d64c606ca754a9fd2ce6425b57a888230711ecc4b')],
           [(204, '5e9e957f2e69508cb943e7b392ab59df802a8db1301f5a85697977500b8391c5'),
            (327, 'c85ba2e0cc443d53a9ff39bd47e28e57a9149da39991215cfc3e1b9eeaaceeb1')],
           [(432, '15bae25eb502c3b8666eabd476f08e8f51ae01bdcfae38a703dc388d00e0ad32'),
            (526, 'a6d685db5e0bfa26f8ae47d9863fb07d4d5055e9c469e14eb06b4d073214cee7')],
           [(37, 'aacd75d2cfd76090a61438eb8017da0eebfeac0ebdab8857d70893af787b9c9c'),
            (41, 'c07d65e03cdb115e4b46caf9c2e25a9c3c9b91d8281b511442fade3983a524d8')],
           [(77, 'a16f7f330d26a248b70bfc814712ce8c640108b75492514dc6b2f8d488378031'),
            (99, '9c9d605563af76ecdf03699f4a9aca2fd89e4fe501df720ff0421149c3aff1e9')],
           [(18, 'aacf6c3b4d27bd3656abe9c17100c98c85e2daf132df4f9022b5c5312f40f2e9'),
            (24, 'cb88be5ac0459abcad0f73a0c28f60c686646fc06fe7de1d69495a8e0dc7550c')],
           [(4, 'b9d2e91a2cd37a5cacc584a0c8895bd9c614689c7e0b873a528468a9a5d04ddd'),
            (4, 'aee0a87d33e9fe435735ee8938a88b0b97ee8b121118ccd68a32229d6b541fea')],
           [(24, 'd5c2022fbff7d5fff2b5d89dc0b232c8ac8e980de978c4ca5a57b2102a23beb8'),
            (27, '0ace4a437971b6f11e268e9bc8a8d3e325c913573d41ec4f6292c8f311fba4d7')],
           [(5, '71f02a7a7a385b9391adc6bb321fcdbc8e412457b7b1bf1a85e5e550ff8c9881'),
            (7, '8db2cd0412c9711f5462f60c2122b7954af19fe8a162714105feb42a9f3615f2')]]}


def _bounds(edges):
    """With one outgoing edge withheld, enumerate *all* possible arrivals.

    If each possible arrival is on the other side, no first traversal of
    that edge is possible. Treat all clock entries elsewhere as available.
    """
    require(len(edges) == 2828 and sum(bool(e.condition) for e in edges) == 14, "edge coverage")
    uncut = home._reachable(edges, 200)
    require(len(uncut) == 242 and uncut == home._reachable(edges, 100), "floor graph")
    pairs = {e.ref: e for e in edges if e.source[0] == 10202 or e.destination[0] == 10202}
    require(set(pairs) == set(range(1642, 1648)) and
            all(pairs[r].destination == pairs[back].source and pairs[r].source == pairs[back].destination
                for r, back in ((1642, 1643), (1645, 1644)))
            and pairs[1646].destination == pairs[1647].destination == (10202, 31, 15),
            "changed cross-island landing")
    result = []
    for cut, origins, excluded, arrival in ((1643, (3006, 4006), {1000, 2000, 1100}, 1645),
                                            (1644, (1006, 2006), {3000, 4000, 200}, 1642)):
        remaining = [e for e in edges if e.ref != cut]
        a, b = (home._reachable(remaining, start) for start in origins)
        incoming = [e.ref for e in remaining if e.destination[0] == 10202 and e.source[0] in a]
        require(len(remaining) == len(edges)-1 and a == b and not a & excluded
                and incoming == [arrival], "possible alternative entrance")
        result.append(dict(withheld=cut, starts=list(origins), floors=len(a), arrivals=incoming,
                           floors_sha256=digest(sorted(a))))
    return dict(uncut=len(uncut), edges=len(edges), cuts=result)


def _stock(rows):
    inv = stock._load(stock.stock.REPORT.name, stock.STOCK)
    args = inv["ordered_argument_tokens"]
    names = [rows[k][15][0][0] for k in SHOPS.values()]
    listings = [(p, n) for p, data in args.items() for _, n, _ in stock.stock.occurrences(data["tokens"])]
    hits = [p for p, n in listings if n == TICKET]
    require(inv["source_archive_sha256"] == stock.CARRIER and len(args) == 224
            and len(listings) == 2385 and sorted(hits) == sorted(names), "shop inventory")
    for name, (f, key) in zip(names, SHOPS.items(), strict=True):
        r = rows[key]
        owner, = [c for c in inv["creations"] if c["argument_path"] == name]
        require(r[5] == f == owner["source_floorid_raw"] and r[7] == list(STORES[f])*2 and
                r[9:12] == [1, 6, "npcgen_shop"] and owner["create_path"] == key[0]
                and r[15] == [[name, "EXACT_SAME_NPC_SUBTREE_PATH", args[name]["source_sha256"]]]
                and owner["argument_sha256"] == r[15][0][2] and args[name]["tokens"] == [TICKET],
                "different shop argument")
    blocks = frozen_catalogue()["source_event_blocks"]
    require(len(blocks) == 1349 and all(TICKET not in b["item_numeric_refs"].get(op, ())
            for b in blocks for op in ("GetItem", "GetRandItem")), "additional numeric grant")
    shard = stock._load(stock.index.SHARD, stock.index.PINS[stock.index.SHARD])
    (pin, other), = [(a, b) for i, a, b, *_ in shard["rows"] if i == TICKET]
    require(pin == other, "different item definition")
    return dict(item=TICKET, row_sha256=pin, cost_field=200, limit_item_no=TICKET,
                shops=[[f, *xy] for f, xy in STORES.items()], numeric_task_grants=0)


def _services(rows):
    doc = home._load(home.access.WARP, home.access.WARP_PIN)
    require(doc["source"]["parent_RAR_sha256"] == stock.CARRIER, "gate version")
    by_path = defaultdict(list)
    for r in doc["source_control_segments"]:
        by_path[r["script_path"]].append(r)

    def binding(key, free, target, costs):
        (path, match, pin), = rows[key][15]
        row, = by_path[path]
        require(rows[key][11] == "npcgen_warpman" and match == "EXACT_SAME_NPC_SUBTREE_PATH"
                and row["original_file_sha256"] == pin and row["original_FREE_line_count"] == 1
                and row["original_FREE_decoded_cp950_utf8_sha256"] == sha256(free.encode()).hexdigest()
                and row["source_warp_coordinate_triples"] == [target]
                and row["source_misc_numeric_fields"] == costs, "wrong gate or destination")
        return pin

    services = []
    for i, (y, other) in enumerate(((28, 33), (32, 27))):
        key = "genout/10200npc.create", i
        target = [10202, 21, other]
        require(rows[key][5] == 10202 and rows[key][7] == [22, y]*2, "gate coordinates")
        pin = binding(key, "ITEM=2422", target, {"MONEY": -1})
        services.append(dict(source=[10202, 22, y], target=target, item=TICKET, money=-1, sha256=pin))
    other = "genout/event04n.create", 0
    require(rows[other][5] == 10202 and rows[other][7] == [31, 13]*2, "different far-side service")
    binding(other, "LV>29", [10204, 2, 6], {"MONEY": -1})
    conflicts = []
    for i, (floor, xy) in enumerate(ROOMS.items()):
        left, right = ("genout/newbie2.create", 2+i), ("sa60/newbie/newbie2.create", 4+2*i)
        pin = binding(left, "LV>0", [2000, 65, 58], {})
        (path, match, alt), = rows[right][15]
        require(rows[left][5:12] == rows[right][5:12] and rows[left][5] == floor
                and rows[left][7:9] == [None, None] and match == "EXACT_SAME_NPC_SUBTREE_PATH"
                and alt != pin and len(by_path[path]) == 7 and all(
                    not s["source_warp_coordinate_triples"] and s["original_file_sha256"] == alt
                    for s in by_path[path]), "different competing services")
        conflicts.append(dict(source=[floor, *xy], target=[2000, 65, 58], pins=[pin, alt],
                              competing_segments=7, competing_warp_triples=0))
    return services, conflicts


def _sources():
    rows, points, _ = birth._sources()
    actors = defaultdict(list, {p: v for p, v in points.items() if p[0] in MAPS})
    for key, r in rows.items():
        if r[5] not in MAPS or r[5] in birth.MAPS:
            continue
        box = r[7]
        short = r[5] in ROOMS and key[0] in ("genout/newbie2.create", "sa60/newbie/newbie2.create")
        require(r[9] == 1 and not r[8] and ((short and not box) or
                (not short and box and box[:2] == box[2:])), "unresolved footprint")
        actors[r[5], *(ROOMS[r[5]] if short else box[:2])].append(key)
    ordinary, timed = home.access._classic()
    all_edges = ordinary + home.access._extension() + timed
    local = [e for e in all_edges if e.source[0] in MAPS]
    edges = {e.ref: e for e in local}
    require(len(local) == len(edges) and {e.source for e in local} ==
            {p for p, keys in actors.items() if any(rows[k][11] == "npcgen_warp" for k in keys)}
            and actors.get((200, 479, 507)) == [prior.field.GUARD], "trigger or guard")
    services, conflicts = _services(rows)
    return rows, actors, edges, dict(bounds=_bounds(all_edges), gates=services,
                                     stock=_stock(rows), timed_conflicts=conflicts)


def _plans(actors, edges):
    for ref, back in ((1648, 1649), (1645, 1644), (4270, 4271), (4309, 4310)):
        require(edges[ref].destination == edges[back].source and edges[back].destination == edges[ref].source,
                "reverse landing")
    result = {}
    for (kind, n), (refs, stand, facing) in TRIPS.items():
        point, legs = home.STARTS[n-1], []
        for ref in refs:
            e = edges[ref]
            require(e.ref == ref and point[0] == e.source[0] and point != e.source
                    and len(actors.get(e.source, ())) == 1
                    and e.condition == ("clock" if kind == "timed" and ref == refs[-1] else None),
                    "broken or time-qualified path")
            legs.append((point, e.source, ref, e.destination))
            point = e.destination
        site = stand[0], *home.walk.front_cell(dict(xy=stand[1:], direction=facing), 1)
        keys = [("genout/10200npc.create", 1)] if kind == "gate" else [SHOPS[4000]] if kind == "shop" else [
            ("genout/newbie2.create", n-1), ("sa60/newbie/newbie2.create", 2*n-2)]
        require(point[0] == stand[0] and point != stand and stand not in actors
                and actors.get(site) == keys, "occupied stand or wrong service")
        result[kind, n] = [*legs, (point, stand, None, None)]
    return result


OFFERS = (
    (4000, 6, "non_ascii_key", "unknown_argument_grammar"),
    (1100, 7, "missing_separator", "unknown_argument_grammar"),
)


def _reject_offer(floor, raw):
    # The stock token scan is deliberately more permissive than ordinary
    # purchase. Test the frozen purchase adapter on the untouched parameter.
    from tools import stoneage_character_npc_purchase_runtime as purchase
    from tools.stoneage_preserved_item_shop_r44 import arg_fields

    rate, reason = purchase.qualify_buy(raw, [{"item_id": TICKET, "status": "DEFINED"}])
    require(rate is None and reason == "unknown_argument_grammar", "review changed shop eligibility")
    lines = raw.splitlines(keepends=True)
    for i in range(1, len(lines)+1):
        try:
            arg_fields(b"".join(lines[:i]))
        except ValueError:
            key, sep, _ = lines[i-1].strip().partition(b":")
            issue = "missing_separator" if not sep else "non_ascii_key" if not key.isascii() else "other"
            require((floor, i, issue, reason) in OFFERS, "different shop rejection")
            return
    raise ValueError("unlocated shop rejection")


def _private(root, rows, actors, edges, stock_data):
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}

    def npc(name):
        return checked(root, "data/npc/" + name, pins[name])

    raw = checked(root, "data/itemset.txt", stock.ITEM_TABLES["itemset.txt"])
    row, = [r for r in raw.splitlines() if sha256(r).hexdigest() == stock_data["row_sha256"]]
    require([int(row.split(b",")[stock.INDEX[k]]) for k in ("id", "cost")] == [TICKET, stock_data["cost_field"]],
            "item table")
    keys = set(SHOPS.values())
    for p, owners in actors.items():
        if p[0] in ROOMS or p[0] in (10202, 10203):
            keys.update(owners)
    keys.update(actors[edges[r].source][0] for r in (1648, 4270, 4309))
    for name in sorted({k[0] for k in keys}):
        data = npc(name)
        blocks = list(iter_blocks(root / "data/npc" / name))
        for k in sorted(k for k in keys if k[0] == name):
            r = rows[k]
            values = dict(blocks[k[1]])
            require(sha256(data[r[2]:r[3]]).hexdigest() == r[4] and int(values[b"floorid"]) == r[5]
                    and values[b"createnum"] == b"1", "CREATE source")
            if not r[7]:
                require(tuple(map(int, values[b"borncenter"].split(b","))) == ROOMS[r[5]]
                        and b"borncorner" not in values, "coincident centers")
            else:
                require(list(map(int, values[b"borncorner"].split(b","))) == r[7], "point source")
            if r[11] in ("npcgen_shop", "npcgen_warpman"):
                path = r[15][0][0]
                argument = npc(path)
                lines = argument.splitlines()
                require(values[b"enemy"] == (r[11]+"|file:"+path).encode(), "service binding")
                if k in SHOPS.values():
                    _reject_offer(r[5], argument)
                    require([s for s in lines if s.startswith((b"ItemList:", b"LimitItemNo:"))] ==
                            [b"ItemList:2422", b"LimitItemNo:2422"], "stock or limit")
                    ratios = [s for s in lines if s.startswith((b"buy_rate:", b"sell_rate:", b"special_rate:",
                                                                  b"special_item:", b"LimitItemType:"))]
                    require(sorted(ratios) == sorted((b"buy_rate:1.0", b"sell_rate:0.5", b"special_rate:1.5",
                                                    b"special_item:", b"LimitItemType:")), "different shop fields")
    birth._check_files(root, birth._sources())


def _regions(grid, edges):
    # A diagonal needs both side cells. The four-neighbor fill therefore
    # covers every ordinary step, including the first move off each trigger.
    regions = [home._fill(grid, p) for p in ((21, 33), (21, 27))]
    require(regions[0].isdisjoint(regions[1]) and (21, 32) in regions[0]
            and {(21, 28), (30, 13), (31, 15)} <= regions[1], "different service sides")
    result = []
    for ref, cells in zip((1644, 1643), regions, strict=True):
        p = edges[ref].source[1:]
        neighbors = [q for q in home._neighbors(p) if grid.free(q)]
        require(p in grid.blocked and grid.point(p) and neighbors and set(neighbors) <= cells,
                "trigger can reach another component")
        result.append(dict(placement=ref, cells=len(cells), cells_sha256=digest(sorted(cells)),
                           free_neighbors=[list(q) for q in neighbors]))
    return result


def _measure(root, sources, legs):
    rows, actors, edges, facts = sources
    _private(root, rows, actors, edges, facts["stock"])
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    return dict(regions=_regions(grids[10202], edges),
                walks=[prior.field.base._sample(grids[s[0][0]], s) for s in legs])


def report(root=None):
    sources = _sources()
    _, actors, edges, facts = sources
    plans = _plans(actors, edges)
    legs = list(dict.fromkeys(s for plan in plans.values() for s in plan))
    samples = SAMPLES if root is None else _measure(Path(root).resolve(), sources, legs)
    inputs = [MAPS, home.walk.MAPSET, sorted(actors.items()), sorted(edges.items()), facts, legs, list(TRIPS.items())]
    require(digest(inputs) == INPUT_HASH and digest(samples) == SAMPLE_HASH, "changed approaches or boundary")
    observed = dict(zip(legs, samples["walks"], strict=True))
    departures, returns = birth.source_scope(), prior.returned.source_scope()
    routes = []
    for (kind, n), plan in plans.items():
        original, = [r for r in departures["routes"] if r["birth"] == n]
        back, = [r for r in returns["routes"] if r["birth"] == n]
        i = original["segment_ids"][0]
        require(original["complete"] and back["complete"] and back["stand"] == list(plan[0][0])
                and prior._segment(plan[0]) == departures["segments"][i]
                and digest(observed[plan[0]]) == digest(departures["samples"]["walks"][i]), "origin mismatch")
        values = [observed[s] for s in plan]
        steps, axis = ([v[j][0] for v in values] for j in (0, 1))
        refs, stand, facing = TRIPS[kind, n]
        require(all(0 < a <= b for a, b in zip(steps, axis, strict=True)), "segment length")
        routes.append(dict(kind=kind, birth=n, start=list(plan[0][0]), placements=list(refs),
                           stand=list(stand), facing=facing, steps=sum(steps), cardinal_steps=sum(axis),
                           segment_steps=steps, segment_cardinal=axis, requires_clock=kind == "timed",
                           walk_sha256=digest([kind, n, plan, facing, values])))
    return dict(schema="stoneage.quest.request-two-crossing.r1", inputs_sha256=INPUT_HASH,
                samples_sha256=SAMPLE_HASH, mapset_sha256=home.walk.MAPSET, routes=routes,
                ordinary_buy=[dict(floor=f, line=n, issue=issue, reason=reason, quote=None)
                              for f, n, issue, reason in OFFERS],
                segments=[prior._segment(s) for s in legs], samples=samples, **facts,
                limits=dict(crossed=False, shop_purchase=False, price_verified=False, ticket_obtained=False,
                            clock_verified=False, duplicate_resolved=False, service_used=False,
                            dialogue=False, task_accepted=False, player_write=False, live_movement=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
