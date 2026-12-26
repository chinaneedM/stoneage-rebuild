"""Offline consistency checks around the two 10202 dialogue windows.

Each draft owns its own dialogue. Only offered choices are used, once.
Changed snapshots end at or before the action result, with no destination.
Only unchanged controls reach the existing pre-movement observation point.
Positions and slots are private test fixtures, not a journey or a game save.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_service as service
from tools import stoneage_quest_request_ticket_inventory as inventory
from tools import stoneage_quest_request_two_birth as birth
from tools.stoneage_quest_exchange_audit import NPC as FILES, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, RAM, SIZE, digest, symbols
from tools.stoneage_quest_request_relay import serialize

TALK = "_NPC_WarpManTalked"
FACE = "_NPC_Util_isFaceToFace"
LOOK = "_NPC_Util_isFaceToChara"
DISTANCE = "_NPC_Util_CharDistance"
PREDICATE = "_NPC_ActionPassCheck"
ACTION = "_Action_RunDoEventAction"
ACTORS = RAM + SIZE
LENGTH = 0x24a4
HELD = tuple(enumerate(inventory.IDS, 5))
PRIOR = HELD[:-1]
INPUT = "28ef25b998aaec7f27c7a1db5916f853e642482205aef5e2aaf8ee95e3e1dd89"
OBS = "2cabe7434a9a100990ce61018f69875b5276cb00eff1cdc278b250c431a8aecf"


def _stands(source):
    floor, x, y = source
    require(floor == 10202 and x == 22 and y in (28, 32), "wrong gate")
    dy = -1 if y == 28 else 1
    return [(floor, x-i, y, 2) for i in (1, 2, 3)] + [
        (floor, x-i, y+dy*i, 2-dy) for i in (1, 2, 3)] + [(floor, x-1, y, 6)]


class _Recheck(service._Reply):
    native_functions = (service._Reply.native_functions - {
        "_NPC_GetItemList", "_NPC_ItemStrStr", "_NPC_GetLimtItemList", "_NPC_GetSellItemList",
        "_NPC_SellItemstrsStr", "_NPC_SetNewItem", "_NPC_AddItemBuy",
    }) | {birth.GET, TALK, FACE, LOOK, DISTANCE, "_CHAR_getCoordinationDir", "_CheckWarpMsg"}

    def __init__(self, raw, functions, draft, origin):
        from unicorn import UC_PROT_READ
        super().__init__(raw, functions)
        require(origin in (3, 4) and len(draft) == LENGTH and
                [struct.unpack_from("<I", draft, 4+4*i)[0] for i in (30, 54, 59)] ==
                [1 << (origin-1), 1, origin-1], "wrong role draft")
        self.origin = origin
        self.cpu.mem_map(ACTORS, 0x48000, UC_PROT_READ)
        self.cpu.mem_write(0x6c63f0, birth._words([ACTORS]))
        self.cpu.mem_write(ACTORS + PERSON*LENGTH, draft)
        self.opened = None

    def visit(self, cpu, pc, size, user):
        # Observe the actual return values before the caller updates work
        # fields. A changed snapshot cannot reach a movement proposal.
        if pc in self.pending:
            label = self.pending.pop(pc)
            self.trace.append((label, cpu.reg_read(self.ax)))
            if label == ACTION and self.changed:
                self.boundary = "changed_snapshot"
                cpu.emu_stop()
                return
        name = self.names.get(pc)
        if name in (DISTANCE, ACTION, PREDICATE, birth.GET):
            ret, who, key = struct.unpack("<3I", cpu.mem_read(cpu.reg_read(self.sp), 12))
            require(ret in self.allowed and ret not in self.pending, "unbound call")
            if name == birth.GET:
                require(who in (PERSON, NPC) and key in (4, 5, 6, 7, 54), "unreviewed actor field")
                self.fields.append((who, key))
            else:
                self.pending[ret] = name
        if self.changed:
            require(name not in ("_NPC_WarpMsg", "_GetRand_WarpPoint", "_MAP_IsValidCoordinate",
                                 "__CHAR_warpToSpecificPoint"), "changed control reached travel")
        return super().visit(cpu, pc, size, user)

    def _start(self, script, position, held, work):
        self.reset(script, {s: (n, 0) for s, n in held})
        self.work = work.copy()
        self.keys, self.visited, self.flags, self.fields, self.trace = [], [], [], [], []
        self.balance = self.amount = self.coordinate = self.buttons = None
        self.changed, self.draw = False, 0
        self.cpu.mem_write(ACTORS + PERSON*LENGTH + 20, birth._words(position))

    def talk(self, gate, script, position, held, *, reopen=False):
        require(self.opened is None and position in _stands(gate["source"]), "invalid approach")
        previous = self.work if reopen else {}
        if reopen:
            require(previous[PERSON, 87] == 0xffffffff, "not a closed dialogue")
        self._start(script, position, held, previous)
        self.cpu.mem_write(ACTORS + NPC*LENGTH + 20, birth._words([*gate["source"], 6]))
        self.invoke(TALK, NPC, PERSON, RAM+64, 0)
        require(self.fields[0] == (PERSON, 54) and self.calls[FACE] == 1
                and (PERSON, 7) in self.fields, "opening lacks role or facing")
        if self.boundary == "return":
            require(not self.trace and not self.visited and not self.keys and self.calls[LOOK] == 1,
                    "unexpected dialog rejection")
            return None
        passed = int(held == HELD)
        require(self.boundary == "before_window" and self.trace == [(PREDICATE, passed)]
                and self.buttons == (12 if passed else 1) and self.flags == [passed]*2
                and self.work[PERSON, 96] == passed and self.work[PERSON, 87] == 1+passed
                and self.keys == [b"warp_msg", b"FREE", *([b"FreeMsg"] if passed else [b"PayMsg", b"MONEY"])],
                "different window selection")
        self.opened = (position, held, self.buttons, tuple(gate["source"]))
        self.expected = gate["target"]
        return self.buttons

    def reply(self, position, held, button):
        require(self.opened is not None, "no fresh dialogue")
        start, initial, choices, source = self.opened
        self.opened = None
        require(type(button) is int and button in (1, 4, 8) and choices & button == button, "unoffered choice")
        require(position in _stands(source), "outside measured stands")
        self._start(self.script, position, held, self.work)
        self.changed = (position, held) != (start, initial)
        self.invoke("_NPC_WarpManWindowTalked", NPC, PERSON, 271, button, 0)
        require(self.trace and self.trace[0][0] == DISTANCE and
                Counter(self.fields) == Counter({(a, k): n for a in (NPC, PERSON) for k, n in
                                                ((4, 1), (5, 2), (6, 2))}), "reply position reads")
        distance = self.trace[0][1]
        require(distance == max(abs(source[j]-position[j]) for j in (1, 2)), "unexpected actor distance")
        require(not self.removed and not self.ended and not self.added and self.amount is None,
                "unexpected inventory or wallet operation")
        if self.boundary == "return":
            require(len(self.trace) == 1 and not self.visited and not self.keys, "unexpected predicate")
            return "distance_stop" if distance > 2 else "closed"
        require([op for op, _ in self.trace] == [DISTANCE, PREDICATE, ACTION] and self.trace[2][1] == 1,
                "different action path")
        hit = next((i for i, n in held if n == service.TICKET), None)
        passed = self.trace[1][1]
        require(passed == int(hit is not None) and self.visited == list(range(5, (hit or 19)+1)),
                "inventory not re-read")
        if self.changed:
            require(self.boundary == "changed_snapshot" and self.coordinate is None, "stale dialogue")
            return "predicate_conflict" if not passed else "snapshot_changed"
        require(self.boundary == "before_move" and self.coordinate == self.expected and passed == 1
                and distance == 1 and held == HELD and button == 4, "unexpected control")
        return dict(birth=self.origin, case="unchanged", button=button, position=list(start[:3]), facing=start[3],
                    distance=distance, pass_check=passed, slot_reads=len(self.visited),
                    requested_target=self.coordinate, status="consistent_control")


def _run(probes, gate, script):
    stands = _stands(gate["source"])
    base = stands[0]
    controls, counts, openings = [], Counter(), []
    for probe in probes:
        # A new conversation at each static stand. No callback is tried
        # for a refused opening. Closing a real choice consumes that window.
        windows = []
        for p in stands:
            buttons = probe.talk(gate, script, p, HELD)
            windows.append(buttons)
            if buttons is not None:
                require(probe.reply(p, HELD, 8) == "closed", "failed closure")
        openings.append(windows)
        probe.talk(gate, script, base, HELD)
        controls.append(probe.reply(base, HELD, 4))
        # These consistency controls are isolated snapshots. No claim that
        # a real client allows editing its inventory during an open window.
        for bag in (PRIOR, PRIOR+((12, 2423),), PRIOR+((19, service.TICKET),)):
            probe.talk(gate, script, base, HELD)
            counts[probe.reply(base, bag, 4)] += 1
        for position in stands[1:]:
            probe.talk(gate, script, base, HELD)
            counts[probe.reply(position, HELD, 4)] += 1
    # Two independent drafts alternate between held and missing. Each
    # reopens using its own last closed work state. No window is replayed.
    rounds = []
    for i in range(3):
        bags = (HELD, PRIOR) if i % 2 == 0 else (PRIOR, HELD)
        windows = [p.talk(gate, script, base, bag, reopen=i > 0)
                   for p, bag in zip(probes, bags, strict=True)]
        for p, bag in zip(probes, bags, strict=True):
            require(p.reply(base, bag, 8 if bag == HELD else 1) == "closed", "dialogue closure")
        rounds.append(windows)
    return dict(source=gate["source"], target=gate["target"], rows=controls, openings=openings,
                changed=counts, independent_windows=rounds)


def _measure(root):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    drafts = {}

    def keep(i, draft):
        if i >= 2:
            drafts[i+1] = draft

    birth._check(birth._measure(root, keep))
    probes = [_Recheck(raw, functions, drafts[i], i) for i in (3, 4)]
    rows, actors, edges, facts = service.crossing._sources()
    home = service.crossing.home
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grid = home.path._Grid(root, 10202, profile.images, actors, spec=service.crossing.MAPS[10202])
    samples = service.crossing._regions(grid, edges)
    require(digest(samples) == digest(service.crossing.SAMPLES["regions"]), "changed region")
    files = {r[0]: tuple(r[1:3]) for r in read(FILES)["source_files"]}
    results = []
    for i, gate in enumerate(facts["gates"]):
        stands = _stands(gate["source"])
        region = home._fill(grid, stands[0][1:3])
        require(all(p[1:3] in region for p in stands), "stand outside opening region")
        row = rows["genout/10200npc.create", i]
        (path, _, pin), = row[15]
        require(row[10] == 6 and files[path][1] == pin == gate["sha256"], "wrong gate identity")
        checked(root, "data/npc/" + path, files[path])
        script = service.merge_file(root / "data/npc" / path)
        require(len(script) < 4096 and b"\0" not in script, "gate argument extent")
        results.append(_run(probes, gate, script))
    return results


def _reference():
    gates = []
    for y, other in ((28, 33), (32, 27)):
        target = [10202, 21, other]
        rows = [dict(birth=i, case="unchanged", button=4, position=[10202, 21, y], facing=2,
                     distance=1, pass_check=1, slot_reads=8, requested_target=target,
                     status="consistent_control") for i in (3, 4)]
        gates.append(dict(source=[10202, 22, y], target=target, rows=rows,
                          openings=[[12, 12, None, 12, None, None, None] for _ in rows],
                          changed=dict(predicate_conflict=4, snapshot_changed=10, distance_stop=4),
                          independent_windows=[[12, 1], [1, 12], [12, 1]]))
    return gates


def _inputs(prior):
    return [prior["inputs_sha256"], prior["observations_sha256"], birth.OBS, inventory.OBS,
            HELD, [_stands(p) for p in prior["gate_sources"]], service.crossing.SAMPLES["regions"]]


def report(root=None):
    prior = service.report()
    require(digest(_inputs(prior)) == INPUT and not any(prior["limits"].values()), "changed dialogue scope")
    controls = _reference()
    gates = controls if root is None else _measure(Path(root).resolve())
    require(digest(gates) == digest(controls) == OBS, "different gate consistency observations")
    return dict(schema="stoneage.quest.request-gate-recheck.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, carrier_sha256=EXE_EXPECTED_SHA, gates=gates,
                stand_order=["straight_1", "straight_2", "straight_3", "diagonal_1",
                             "diagonal_2", "diagonal_3", "facing_away"],
                births=[3, 4], changed_controls=sum(sum(g["changed"].values()) for g in gates),
                limits=dict(changed_snapshot_accepted=False, dialogue_reused=False, real_client=False,
                            live_identity=False, window_sent=False, movement=False, admission=False,
                            service_return=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
