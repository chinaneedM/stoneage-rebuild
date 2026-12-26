"""Link one conditional transfer to one local walk in the same numeric draft.

Check both sides independently on approach. At no time does a test character
walk through a blocked tile. The matched event trials explicitly assume a
starting position at the source. They do not establish access to that cell.
No encounter lookup, real notification, client, service or save is executed.
"""
import argparse
from collections import Counter
import gc
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_departure as step
from tools import stoneage_quest_request_gate_retrigger as contact
from tools import stoneage_quest_request_gate_transit as transit
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

A, SELF, DRAFT = transit.A, transit.SELF, transit.DRAFT
DIRECTIONS = step.terrain.home.walk.DIRECTIONS
ENCOUNTER = "_ENCOUNT_getEncountPercentMin"
ANNOUNCE, WATCH = "_CHAR_sendCharaAtWalk", "_CHAR_sendWatchEvent"
INBOUND = {3000: (3, 5, 6), 200: (1, 2, 3, 4)}
INPUT = "2e57927ffd62adcfdb47ecc65cc85c56ce7a2dce42605e991aa330f4569e10a9"
OBS = "4d407d76386288c35619a72c51c6f9fb1a2f08fa98e777e6b91196117628e145"


def _point(start, d, sign=1):
    f, x, y = start
    dx, dy = DIRECTIONS[d]
    return f, x+sign*dx, y+sign*dy


class _Walk(transit._Scene):
    native_functions = transit._Scene.native_functions | contact._Contacts.native_functions

    def visit(self, cpu, pc, size, user):
        if not getattr(self, "walking", False):
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        if name:
            self.track[name] += 1
            require(name not in (transit.event.ENTRY, transit.handler.HANDLER, transit.land.WARP),
                    "unrequested event")
            sp = cpu.reg_read(self.sp)
            ret, *v = struct.unpack("<10I", cpu.mem_read(sp, 40))
            if name == contact.MOVE:
                require(v[2:] == [SELF, *self.at, *self.next_cell], "wrong list move")
            elif name == contact.ABLE:
                require(v[0] == A, "wrong walking slot")
                self.points.append(v[1:4])
            elif name == contact.SAME:
                require(v[1] == 128, "different query limit")
                self.scans.append(v[2:5])
            if pc not in self.allowed:
                require(ret in self.allowed, "unexpected step caller")
                if name == ENCOUNTER:
                    require(v[:4] == [A, *self.at] and self.track[contact.MOVE] == 1,
                            "unreviewed encounter boundary")
                    self.boundary = "before_encounter"
                    cpu.emu_stop()
                    return
                if name == ANNOUNCE:
                    require(v[:4] == [*self.at[1:], *(n & 0xffffffff for n in DIRECTIONS[self.heading])],
                            "unexpected step delta")
                elif name == WATCH:
                    require(v[0] == SELF and v[1] in (1, 31), "different observation")
                else:
                    require(name in ("_strlen", "_strcpy"), "unreviewed walk helper")
                    return super().visit(cpu, pc, size, user)
                cpu.reg_write(self.ax, 0)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)

    def position_control(self, near):
        # Use a fresh empty test fixture, never move an existing marker here.
        require(not self.chain(near), "occupied starting point")
        self.write(DRAFT+20, _words(near))
        self.write(self.OBJECTS+296*SELF+0x118, _words([*near[1:], near[0]]))
        require(self.get(transit.APPEND, *near, SELF) == 1, "failed to place control")

    def walk(self, start, heading):
        self.at, self.heading, self.next_cell = start, heading, _point(start, heading)
        require(self.coordinates() == list(start) and self.chain(start) == [SELF], "wrong starting point")
        target_before = self.chain(self.next_cell)
        before = bytes(self.cpu.mem_read(DRAFT, 0x24a4))
        self.results = {name: [] for name in (contact.MOVE, contact.ABLE, contact.SAME)}
        self.track, self.points, self.scans = Counter(), [], []
        self.boundary, self.walking = None, True
        try:
            self.invoke(step.WALK, A, heading, 0)
        finally:
            self.walking = False
        stop = self.boundary
        landed = stop == "before_encounter"
        rc = None if landed else self.cpu.reg_read(self.ax)
        require(landed or (stop == "return" and rc == 6), "unreviewed step result")
        now = self.next_cell if landed else start
        left, right = self.chain(start), self.chain(self.next_cell)
        require(self.coordinates() == list(now) and left == ([] if landed else [SELF])
                and right == target_before+([SELF] if landed else []), "position or membership drift")
        expected = bytearray(before)
        expected[20:36] = _words([*now, heading])
        if landed:
            expected[168:172] = _words([1])
            expected[8368:8372] = b"\xff"*4
        require(bytes(self.cpu.mem_read(DRAFT, len(expected))) == expected, "unexpected walk mutation")
        require(self.track[step.WALK] == 1 and self.track[contact.MOVE] == self.track[ANNOUNCE] == int(landed)
                and self.results[contact.MOVE] == ([1] if landed else [])
                and self.scans == ([list(self.next_cell), list(start)] if landed else [])
                and self.results[contact.SAME] == ([len(target_before), 0] if landed else [])
                and self.points[0] == list(self.next_cell) and list(start) not in self.points,
                "unverified step trace")
        return [heading, self.results[contact.ABLE], rc, list(now), left, right, stop]


def _expected(edges):
    outward, inward = [], []
    for e in edges:
        for d, flags in enumerate(step.RESULTS[e.ref]):
            if all(flags):
                result = [d, list(flags), None, list(_point(e.destination, d)), [], [SELF], "before_encounter"]
            else:
                result = [d, list(flags), 6, list(e.destination), [SELF], [], "return"]
            outward.append([e.ref, result])
    last = edges[-1]
    for p in (last.source, last.destination):
        for d in INBOUND[p[0]]:
            inward.append([p[0], [d, [0], 6, list(_point(p, d, -1)), [SELF], [0] if p == last.source else [], "return"]])
    return [outward, inward]


def _measure(root, edges, receipts):
    raw, functions, drafts, lines = transit._inputs(root)
    sites = transit.chart._sources()
    records = transit._bind(root, lines, sites, transit.handler._return_sites(sites))
    layers = transit._surfaces(root)
    outward, inward = [], []
    for e in edges:
        row = records[e.ref]
        for d in range(8):
            scene = _Walk(raw, functions)
            scene.start([row], drafts[3], lines, "normal")
            scene.surfaces(layers)
            require(scene.cross(row, 0, "normal") == receipts[e.ref], "unexpected initial crossing")
            outward.append([e.ref, scene.walk(e.destination, d)])
            del scene
            gc.collect()
    last = edges[-1]
    home = step.terrain.home
    grids = transit.handler._grids(root)
    grids[3000] = home.path._Grid(root, 3000, grids[200].images, {},
                                  spec=transit.chart.prior.crossing.MAPS[3000])
    actors = transit.chart.prior.crossing._sources()[1]
    for p in (last.source, last.destination):
        f, x, y = p
        valid = []
        for d in range(8):
            at = _point(p, d, -1)
            if not grids[f].point(at[1:]) or actors.get(at):
                continue
            valid.append(d)
            scene = _Walk(raw, functions)
            scene.start([records[last.ref]], drafts[3], lines, "no_actor")
            scene.surfaces(layers)
            scene.position_control(at)
            inward.append([f, scene.walk(at, d)])
            del scene
            gc.collect()
        require(tuple(valid) == INBOUND[f], "changed neighbor set")
    return [outward, inward]


def _inputs():
    earlier, departure = transit.report(), step.report()
    edges = step.terrain._targets()[-2:]
    receipts = {r["ref"]: r["forward"] for r in earlier["rows"] if r["ref"] in step.RESULTS and r["mode"] == "normal"}
    require(not any(earlier["limits"].values()) and not any(departure["limits"].values())
            and all(receipts[e.ref][3] == list(e.destination) for e in edges), "changed walk evidence")
    return edges, receipts, digest([earlier["observations_sha256"], departure["observations_sha256"],
                                    contact.OBS, edges, receipts, INBOUND, DIRECTIONS])


def report(root=None):
    edges, receipts, pin = _inputs()
    require(pin == INPUT, "different approach binding")
    reference = _expected(edges)
    rows = reference if root is None else _measure(Path(root).resolve(), edges, receipts)
    require(digest(rows) == OBS and serialize(rows) == serialize(reference), "walk trace drift")
    return dict(schema="stoneage.quest.request-gate-exit.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                transit_sha256=transit.OBS, step_sha256=step.OBS, outward_by_ref=rows[0], inward_by_floor=rows[1],
                columns=["heading", "terrain_results", "walk_return", "role_and_object", "old_list", "new_list", "stop"],
                limits=dict(full_successful_step=False, encounter=False, real_notifications=False,
                            service=False, access_proven=False, client=False, saved_progress=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
