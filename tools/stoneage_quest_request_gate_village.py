"""Eight independent room exits and the first local step on the village side.

Assume the exit cell and a separately supplied ordinary event. Check one
conservative step in a fresh draft, stopping before encounter lookup. No
walk into the room, service, real player, client, or immediate return is
inferred. Route samples are independent static evidence.
"""
import argparse
from collections import Counter
import gc
from pathlib import Path

from tools import stoneage_quest_request_gate_exit as walker
from tools import stoneage_quest_request_gate_reverse as rooms
from tools import stoneage_quest_request_timed_crossing as timed
from tools import stoneage_quest_request_two_crossing as paths
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

t = walker.transit
A, SELF, DRAFT = t.A, t.SELF, t.DRAFT
EXITS = {4257: (4,), 4258: (4,), 4271: (2, 3, 4), 4272: (2, 3, 4),
         4303: (0, 6), 4305: (4, 6), 4310: (2, 3, 4), 4311: (2, 3, 4)}
BINDINGS = ((4257, 1071, 4), (4303, 1089, 0), (4257, 1071, 4), (4303, None, 0),
            (4257, 4270, 4), (4303, 4309, 6), (4271, 4256, 4), (4272, 4256, 4),
            (4310, 4302, 2), (4311, 4302, 2))
INPUT = "c4642d99c7df47c67b0317925a98b699009abf59b6198868b6e087514e7a6c80"
OBS = "1905c08d61494c5c8b1f77a0cfd19a2ba8709f77f0f96e42fdf1e738ef1ebc68"


class _Village(walker._Walk):
    def reset(self, *args):
        rooms._Room.reset(self, *args)
        f = self.village
        require(self.floor in rooms.ROOMS and f in t.chart.CLIENT and f < self.floor, "map pair")
        self.write(self.INDEX+4*f, _words([1]))
        self.write(self.MAP+96, _words([f, 150, 150]))
        self.write(self.MAP+96+0x4c, _words([t.TILE, t.PART, t.TARGET]))

    def position(self, lines, pair, draft, planes):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.cpu.mem_map(t.TILE, 0x800000, UC_PROT_READ | UC_PROT_WRITE)
        room, village = (row[2] for row in pair)
        self.floor, self.village = room.source[0], room.destination[0]
        self.dest_dim = (self.village, 150, 150)
        require(room.destination == village.source and room.condition is None and pair[0][1] == "NULL"
                and village.destination[0] == self.floor and len(draft) == 0x24a4, "unmatched pair")
        self.load([lines[r[0]-1] for r in pair], pair)
        self.surfaces(planes)
        self.cpu.mem_write(0x6c63f0, _words([DRAFT-len(draft)]))
        self.cpu.mem_write(0x5ab500, _words([A+1]))
        self.write(DRAFT, draft)
        self.write(DRAFT+20, _words(room.source))
        self.write(DRAFT+0x1f74+70*4, _words([SELF]))
        obj = self.OBJECTS+296*SELF
        self.write(obj, _words([1]))
        self.write(obj+0x110, _words([0, A, *room.source[1:], self.floor]))
        require(self.count == 2 and self.get(t.APPEND, *room.source, SELF) == 1
                and self.get(t.event.INDEX, SELF) == A and self.coordinates() == list(room.source)
                and self.chain(room.source) == [0, SELF] and self.chain(room.destination) == [1],
                "wrong room or village occupancy")
        result = self.cross(pair[0], 0, "normal")
        require(result == [1, 1, 1, list(room.destination), [0], [1, SELF], 1], "different village arrival")
        return room.destination

    def first_step(self, start, heading):
        self.at, self.heading = start, heading
        self.next_cell = walker._point(start, heading)
        require(self.chain(start) == [1, SELF] and not self.chain(self.next_cell), "occupied first step")
        self.track, self.points, self.scans = Counter(), [], []
        self.results = {name: [] for name in (walker.contact.MOVE, walker.contact.ABLE,
                                               walker.contact.SAME, t.event.KIND)}
        self.boundary, self.walking = None, True
        try:
            self.invoke(walker.step.WALK, A, heading, 0)
        finally:
            self.walking = False
        return [heading, self.boundary, self.coordinates(), self.chain(start), self.chain(self.next_cell),
                self.results, self.track[t.event.CODE], self.scans]


def _routes(root, tab):
    source = paths._sources()
    _, actors, edges, _ = source
    model = paths.home.path
    images = model.parse_mapset_collision_profile(
        t.checked(root, "data/map/mapset.txt", (898336, paths.home.walk.MAPSET))).images
    grids = {f: model._Grid(root, f, images, actors, spec=paths.MAPS[f]) for f in t.chart.CLIENT}
    for ref, headings in EXITS.items():
        start = tab[ref][2].destination
        grid = grids[start[0]]
        free = {i for i in range(8) if grid.free(walker._point(start, i)[1:])}
        valid = tuple(i for i in range(8) if i in free and
                      (i % 2 == 0 or {i-1, (i+1) % 8}.issubset(free)))
        require(valid == headings, "changed conservative village steps")
    forward = paths._plans(actors, edges)
    returns = timed._plans(source, timed.local._sources())
    plans = [forward[k, i] for k in ("gate", "shop", "timed") for i in (3, 4)]
    plans += [returns[k] for k in ((3, 4271), (3, 4272), (4, 4310), (4, 4311))]
    bindings = []
    for plan in plans:
        ref = plan[0][2]
        start, end, goal, _ = plan[1]
        require(start == plan[0][3] == tab[ref][2].destination and start[0] == end[0],
                "different village leg")
        grid = grids[start[0]]
        if goal is None:
            require(grid.free(end[1:]), "stand no longer free")
            grid.blocked.add(end[1:])
        else:
            require(end == tab[goal][2].source, "wrong destination marker")
        first = []
        for diagonal in (True, False):
            moves = model._find(grid, start[1:], end[1:], diagonal)
            model._replay(grid, start[1:], end[1:], moves, diagonal)
            first.append(moves[0])
        if goal is None:
            grid.blocked.remove(end[1:])
        require(first[0] == first[1] and first[0] in EXITS[ref], "changed first step")
        bindings.append((ref, goal, first[0]))
    require(tuple(bindings) == BINDINGS, "unmatched route")
    return bindings


def _expected(tab):
    rows = []
    for ref, headings in EXITS.items():
        start = tab[ref][2].destination
        link, = [edge.ref for _, _, edge, *_ in tab.values() if edge.source == start]
        for d in headings:
            dest = list(walker._point(start, d))
            trace = {walker.contact.MOVE: [1], walker.contact.ABLE: [1]*(3 if d % 2 else 1),
                     walker.contact.SAME: [0, 1], t.event.KIND: [4, 4]}
            rows.append([ref, link, list(start),
                         [d, "before_encounter", dest, [1], [2], trace, 0, [dest, list(start)]]])
    return rows, list(BINDINGS)


def _measure(root, sites):
    raw, fn, drafts, lines = t._inputs(root)
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    src = {tuple(map(int, v[2].split(b","))): n for n, v in enumerate(fields, 1)}
    tab = {e.ref: (src[e.source], tag, e, k, p) for e, tag, k, p in sites}
    t.handler._check_returns(root, fields, [(None, e, k, p) for e, _, k, p in sites if e.source[0] in rooms.ROOMS])
    t.chart.prior._rows(fields, list(tab.values()))
    bindings = _routes(root, tab)
    planes = t._surfaces(root)
    rows = []
    for ref, headings in EXITS.items():
        r = tab[ref]
        linked, = [v for v in tab.values() if v[2].source == r[2].destination]
        for d in headings:
            m = _Village(raw, fn)
            point = m.position(lines, [r, linked], drafts[r[2].destination[0]//1000], planes)
            rows.append([ref, linked[2].ref, list(point), m.first_step(point, d)])
            del m
        gc.collect()
    return rows, bindings


def _identity(sites):
    return digest([sites, rooms.OBS, t.OBS, walker.OBS, paths.INPUT_HASH, paths.SAMPLE_HASH,
                   timed.INPUT_HASH, timed.SAMPLE_HASH, EXITS, BINDINGS])


def report(root=None):
    sites = rooms._sources()
    require(_identity(sites) == INPUT, "changed village dependencies")
    tab = {e.ref: (None, tag, e, k, p) for e, tag, k, p in sites}
    reference = _expected(tab)
    data = reference if root is None else _measure(Path(root).resolve(), sites)
    require(digest(data) == OBS and serialize(data) == serialize(reference), "different village steps")
    return dict(schema="stoneage.quest.request-gate-village.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                rows=data[0], bindings=data[1], binding_columns=["exit", "goal_marker_or_null_stand", "heading"],
                columns=["room_marker", "village_marker", "arrival", "step"],
                step_columns=["heading", "boundary", "role_and_object", "old_list", "new_list",
                              "results", "event_code_reads", "scans"],
                limits=dict(live_character=False, full_route=False, admission=False, client_event_source=False,
                            elapsed_time=False, automatic_return=False, service=False, battle=False,
                            actual_save=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
