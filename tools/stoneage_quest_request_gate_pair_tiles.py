"""Compare ordinary terrain at two changed village tiles and paired exits.

Numeric data only. The client comparison uses an existing descendant model
on recovered DAT and ADRN fields. Missing attributes stay unresolved whenever
their footprints could reach the sample. No client or server code runs.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_reverse as reverse
from tools import stoneage_recovered25_client_collision_provider as client
from tools.stoneage_dat_probe import MAP_READ_FLAG, MAP_SEE_FLAG, parse_dat
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

chart = reverse.chart
home = chart.prior.home
PAIRS = {3216: (3217,), 4267: (4268, 4269), 4270: (4271, 4272),
         4306: (4307, 4308), 4309: (4310, 4311)}
DAT = {
    **chart.CLIENT,
    3011: ("map/3011.DAT", "1f15b92dd7e89110f000b4b23a5e20e3b046bcd37767e6bf5a2d0729859b2122"),
    3014: reverse.ROOMS[3014],
    4011: ("map/4011.DAT", "3b4694983a3fb7cd660e746f0bd27ea5d20d2d9b2e92ceab4063bfea7380fcc0"),
    4014: reverse.ROOMS[4014],
    4020: ("map/4020.DAT", "4b887e534ef9d9647a91bcd7ee38b29d39e16d22c835ac6c36ebe0dd6eff0def"),
}
INPUT = "546d4cfeed2785444d353df38576eb752de14a551f41186abc284379faad79c2"
OBS = "878a2aa5aa34719f7b4142e01571c7a99a38a0071aefa0d00bf8089e6beaba80"
PATCH = "3e34cdb95e2dae722f96202b7181bf4785b5d0da4d9f3910145c174b136bda0c"


def _spec(floor):
    if floor in chart.CLIENT:
        return reverse.MAPS[floor]
    name, w, h, pin = reverse.handler.MAPS[floor]
    return name, w, h, (0, 0, w-1, h-1), pin


def _sources():
    # Look beyond the four rooms of the earlier registration sample.
    ordinary, timed = home.access._classic()
    all_edges = ordinary + timed + home.access._extension()
    sites = {e.ref: (e, token) for e, token, *_ in chart._sources() if e.ref in PAIRS}
    for ref, refs in PAIRS.items():
        incoming = sites[ref][0]
        back = sorted((e for e in all_edges if e.source[0] == incoming.destination[0]
                       and e.destination == incoming.source), key=lambda e: e.ref)
        require(tuple(e.ref for e in back) == refs and back[0].source == incoming.destination
                and all(e.condition is None for e in back), "changed return placement")
        for e in back:
            require(sum(abs(a-b) for a, b in zip(e.source, incoming.destination, strict=True)) <= 1,
                    "non-adjacent return")
            sites[e.ref] = (e, "NULL")
    require(len(sites) == len({e.source for e, _ in sites.values()}) == 14
            and {e.source[0] for e, _ in sites.values()} == set(DAT), "changed sample")
    return [sites[n] for n in sorted(sites)]


def _inputs(sites):
    earlier = reverse.report()
    require([ref for p in earlier["profiles"] for ref in p["changed_exit_tiles"]] == [3216, 4309]
            and not any(p["changed_exit_parts"] for p in earlier["profiles"])
            and not client.EXACT_RECOVERED25_BINARY_PROOF, "different comparison scope")
    return digest([sites, PAIRS, DAT, [_spec(f) for f in sorted(DAT)], chart.prior.TABLE,
                   chart.prior.CODES, home.walk.MAPSET, earlier["observations_sha256"],
                   client.RECOVERED25_ADRN_SHA256, client.SEMANTIC_PROFILE, home.walk.DIRECTIONS])


def _window(p):
    x, y = p
    return {(x+i, y+j) for i in (-1, 0, 1) for j in (-1, 0, 1)}


def _approaches(p, allowed):
    # Count adjacent ordinary terrain, then require center and both sides
    # of each diagonal. No CREATE placement or actual step is simulated.
    x, y = p
    adjacent = joined = 0
    for i, j in home.walk.DIRECTIONS:
        near = allowed[x+i, y+j]
        adjacent += near
        joined += near and allowed[p] and (not i or not j or (allowed[x+i, y] and allowed[x, y+j]))
    return [adjacent, joined]


def _model(data, points, profile, multiplicity):
    w, h, tile, parts, events = data
    first = min(y for _, y in points)
    # This model stamps parts at y-k (k >= 0). Keeping the full width and
    # every row at or below the first sampled row preserves all contributors.
    missing = [(i % w, i // w, v) for i, v in enumerate(parts)
               if v > 99 and v not in profile.by_map_number]
    relevant = [p for p in missing if p[1] >= first]
    if relevant:
        return None, missing, relevant
    i = first*w
    used = {v for plane in (tile, parts) for v in plane[i:] if v > 99 or 60 <= v <= 79}
    require(all(multiplicity[v] == 1 for v in used), "ambiguous ADRN attributes")
    hit = client.build_client_hit_map(width=w, height=h-first, tile=tile[i:], parts=parts[i:],
                                      event=events[i:], profile=profile)
    return {p: not hit.blocked_at(p[0], p[1]-first) for p in points}, missing, relevant


def _measure(root, client_root, sites):
    lines = checked(root, "data/map/mapwarp.txt", chart.prior.TABLE).splitlines()
    fields = [s.split(b":") for s in lines]
    local = {e.source: (token, e) for e, token in sites}
    table = []
    for n, v in enumerate(fields, 1):
        p = tuple(map(int, v[2].split(b",")))
        if p in local:
            table.append((n, *local[p], None, None))
    require(len(table) == len(local), "missing or duplicate sample row")
    chart.prior._rows(fields, table)
    server = home.path.parse_mapset_collision_profile(checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    raw = checked(client_root, "adrn_15.bin", (client.RECOVERED25_ADRN_BYTES, client.RECOVERED25_ADRN_SHA256))
    multiplicity = Counter(n for n, in struct.iter_unpack("<76xI", raw))
    profile = client._profile_from_recovered25_adrn(client_root/"adrn_15.bin")
    patches, groups, rows = [], [], []
    for f in sorted(DAT):
        group = [e for e, _ in sites if e.source[0] == f]
        points = set().union(*(_window(e.source[1:]) for e in group))
        spec = _spec(f)
        grid = home.path._Grid(root, f, server.images, {}, spec=spec)
        w, h = spec[1:3]
        name, pin = DAT[f]
        checked(client_root, name, (8+6*w*h, pin))
        data = parse_dat(client_root/name)
        require(data[:2] == (w, h) and all(0 <= x < w and 0 <= y < h for x, y in points),
                "different dimensions")
        model, missing, relevant = _model(data, points, profile, multiplicity)
        _, _, tile, parts, events = data
        allowed, changed, centers = {}, set(), {}
        receipts = []
        for p in sorted(points):
            x, y = p
            i = y*w+x
            pos = home.path.LS2MAP_HEADER_SIZE + 2*i
            st, part = [struct.unpack_from(">H", grid.raw, pos+d)[0] for d in (0, grid.plane_bytes)]
            ct = tile[i]
            token = local.get((f, x, y))
            code = chart.prior.CODES[token[0]] if token else 0
            require(events[i] == (MAP_READ_FLAG | MAP_SEE_FLAG | code) and part == parts[i],
                    "different event or part")
            require(not {st, ct, part}.intersection(server.duplicate_image_ids)
                    and all(n == 0 or multiplicity[n] == 1 for n in (st, ct)), "ambiguous local field")
            flags = [server.images[n].walkable for n in (st, ct)]
            # Zero is a direct small code, not an ADRN map number.
            flags.extend(profile.resolve(n).hit_flag if n else None for n in (st, ct))
            if st != ct:
                require(flags == [1]*4, "changed tiles have different ordinary attributes")
                changed.add(p)
            allowed[p] = grid.point(p)
            if token:
                require(flags == [1]*4 and part == 0 and server.images[part].walkable == 1,
                        "different endpoint attributes")
                centers[p] = [st, ct, part, code]
            receipts.append([p, st, ct, part, flags, code, allowed[p], None if model is None else model[p]])
        require(model is None or model == allowed, "different local collision comparison")
        patches.append([f, receipts, missing])
        groups.append([f, len(points), len(changed), len(missing), len(relevant), len(model or {})])
        for e in group:
            p = e.source[1:]
            rows.append([e.ref, *centers[p], len(changed & _window(p)), allowed[p], _approaches(p, allowed),
                         None if model is None else [model[p], _approaches(p, model)]])
    return [digest(patches), groups, sorted(rows)]


def _expected(sites):
    groups = [[3000, 12, 0, 2, 2, 0], [3011, 12, 0, 0, 0, 12], [3014, 12, 0, 0, 0, 12],
              [4000, 21, 15, 4, 0, 21], [4011, 12, 0, 0, 0, 12], [4014, 12, 0, 0, 0, 12],
              [4020, 9, 0, 0, 0, 9]]
    tiles = (107, 4524, 2005, 5025, 5026, 2003, 5026, 5025, 172, 5025, 5026, 177, 5026, 5025)
    rows = []
    for (e, token), tile in zip(sites, tiles, strict=True):
        f = e.source[0]
        ct = {3216: 111, 4309: 166}.get(e.ref, tile)
        diff = {3216: 6, 4306: 8, 4309: 6}.get(e.ref, 0)
        if f in chart.CLIENT:
            counts = [5, 5]
        elif f == 4020:
            counts = [3, 1]
        else:
            counts = [3 if e.ref in (4269, 4271) else 4, 3]
        rows.append([e.ref, tile, ct, 0, chart.prior.CODES[token], diff, True, counts,
                     None if f == 3000 else [True, list(counts)]])
    return [PATCH, groups, rows]


def report(root=None, client_root=None):
    require((root is None) == (client_root is None), "supply both roots for paired readings")
    sites = _sources()
    require(_inputs(sites) == INPUT, "different tile comparison inputs")
    expected = _expected(sites)
    actual = expected if root is None else _measure(Path(root).resolve(), Path(client_root).resolve(), sites)
    require(digest(actual) == OBS and serialize(actual) == serialize(expected), "different gate tile observations")
    pin, groups, sample = actual
    profiles = [dict(floor=f, unique_cells=n, changed_tiles=diff, missing_part_anchors=missing,
                     missing_in_model_rows=unresolved, model_cells=known)
                for f, n, diff, missing, unresolved, known in groups]
    rows = []
    for (e, _), (ref, st, ct, part, code, diff, ok, counts, model) in zip(sites, sample, strict=True):
        require(ref == e.ref, "changed site order")
        rows.append(dict(ref=ref, source=list(e.source), target=list(e.destination), category=code,
                         server_tile=st, dat_tile=ct, part=part, changed_tiles_in_nine=diff,
                         server_ordinary=ok, server_counts=counts, model_ordinary=model[0] if model else None,
                         model_counts=model[1] if model else None))
    return dict(schema="stoneage.quest.request-gate-pair-tiles.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                patch_sha256=pin, mapset_sha256=home.walk.MAPSET, adrn_sha256=client.RECOVERED25_ADRN_SHA256,
                client_model=client.SEMANTIC_PROFILE, profiles=profiles, rows=rows,
                pairs=[dict(entry=ref, exact=back[0], adjacent=list(back[1:])) for ref, back in PAIRS.items()],
                count_columns=["ordinary_neighbors", "center_and_diagonal_sides_ordinary"],
                changed_tile_flags=dict(mapset_both=1, adrn_both=1), part_differences=0,
                unique_cells=sum(p["unique_cells"] for p in profiles),
                model_cells=sum(p["model_cells"] for p in profiles), model_differences=0,
                limits=dict(client_binary=False, admission=False, time_decision=False, event_dispatch=False,
                            movement=False, automatic_return=False, occupancy=False, service=False,
                            player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--client-root", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.client_root)))
