"""Follow the first dependency in a local copy of each quest room.

Use the generated list and its actual actor slots. Place the independently
generated issuer and optional shop in spare slots. Also compare the same
poses with and without a detached speaker object in the cell list. There
are no other listeners. Never enter a connection or window routine.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_issue_order as issue
from tools import stoneage_quest_request_room_approach as approach
from tools import stoneage_quest_request_room_indices as indices
from tools import stoneage_quest_request_room_issuer as issuer
from tools import stoneage_quest_request_room_occupants as occupants
from tools import stoneage_quest_request_room_shop as counter
from tools import stoneage_quest_request_room_speaker as speaker
from tools.stoneage_quest_exchange_probe import RAM, STACK, Probe, digest, EXE_EXPECTED_SHA
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

listener, overlap = issue.listener, issue.overlap
order, shop = listener.order, approach.shop
A, O, LENGTH = occupants.A, occupants.O, occupants.STRIDE
SET, INT, WORK = "__CHAR_setWorkInt", "__CHAR_setInt", 0x1f74
START = overlap.TABLE
BODY = "402aacd689420294ebd4fc31c1368e100d82b1d01d9b0e66b2a57cd84b5c2aef"
CHECK = "cd4195453cd0a5f8dfdaf0c205a47c28085ffb0f67fd9869ab918ce07a2d0862"
CASES = (("facing", False), ("area", False), ("facing", True), ("area", True))
GIVE = {3014: (14, 17, 0), 4014: (16, 19, 2)}
ANCHOR = {3014: (16, 17, 0), 4014: (18, 16, 2)}
DISTANCE = "b8f9db575f4a5dd9c3a3b9d1b4281a30108ee54b5a46a6c7571a74406e735a17"
THREE = "2fd2cbebfe349dda185fe83e054e8913f33142e1c5d6b90cbaf1b6af6fa2c66b"
FULL = "4f9910a04696cd5056e80ec7178ca7b37a58ea07cab4d694010b03418c980372"
INPUT = "ad39761e330a367c9379585a24ed49984ca781d6607c7540365c33413fdddf2f"
OBS = "38b90867df74bfae0323d1d14dc787af70eb1d8ffc39f3b4cff6584b2c36d586"


class _Speech(order._Dispatch):
    native_functions = order._Dispatch.native_functions | listener._Listener.native_functions | {
        SET, INT, "__CHAR_CHECKINDEX", shop.TALK, shop.DIST}

    def __init__(self, raw, functions):
        from unicorn import UC_HOOK_CODE
        from unicorn.x86_const import UC_X86_REG_EDX
        # Use the dispatcher's trace hooks but execute the generated callback.
        overlap._Create.__init__(self, raw, functions)
        self.dx = UC_X86_REG_EDX
        self.callback = self.entry[overlap.TALK]
        fn = {f["symbol"]: f["instructions"] for f in functions if f["symbol"] in self.native_functions}
        body = fn[order.TALK]
        require(digest(body) == BODY and digest(fn[order.CHECK]) == CHECK, "changed speech code")
        require(digest(fn[shop.TALK]) == shop.PINS[shop.TALK] and digest(fn[shop.DIST]) == DISTANCE,
                "changed counter callback")
        self.origins = {body[653][0]: "area", body[980][0]: "facing"}
        self.lookup = issue._flow(functions)
        self.select, call = fn[overlap.TALK][425]
        require(call.startswith("call") and call.endswith("<"+listener.WINDOW+">")
                and {listener.WINDOW, listener.CONNECTION}.isdisjoint(self.entry), "changed speech boundary")
        for pc in (self.lookup, self.select):
            self.cpu.hook_add(UC_HOOK_CODE, self.stop, begin=pc, end=pc)

    def stop(self, cpu, pc, size, user):
        sp = cpu.reg_read(self.sp)
        require(self.boundary is None and self.get(sp) == 0 and self.reads == [self.reached[-1]],
                "unexpected speaker or argument read")
        if pc == self.lookup:
            require(self.reads[0] in (2, 3), "wrong connection owner")
            self.boundary = "before_connection"
        else:
            require(pc == self.select and self.reads == [1] and self.get(sp+4) == 0xffffffff
                    and self.ids[cpu.reg_read(self.ax)] == 1, "wrong selection owner")
            self.boundary = "before_window"
        cpu.emu_stop()

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name in (SET, INT, overlap.TALK, shop.TALK, occupants.LOAD):
            sp = cpu.reg_read(self.sp)
            ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
            require(ret in self.allowed, "outside room speech")
            if name == SET:
                require(c == 0 and d in (96, 87, 89) and e == 0, "unexpected working field")
                self.resets.append(d)
            elif name == INT:
                require((c, d, e) == (0, 42, 1), "unexpected numeric field")
                self.writes.append(d)
            elif name in (overlap.TALK, shop.TALK):
                require(self.origins.get(ret) == self.mode and b == d == 0 and a in self.ids
                        and (self.ids[a] == 4) == (name == shop.TALK)
                        and self.string(c) == self.message_text and e == 0xffffffff, "unexpected callback")
                self.reached.append(self.ids[a])
            else:
                token, script = self.bindings[self.ids[a]]
                require(self.reached[-1] == self.ids[a] and c == 12288 and sp < b <= STACK-c and
                        self.string(A+LENGTH*a+0x27c) == token, "wrong role argument")
                self.reads.append(self.ids[a])
                self.write(b, script+b"\0")
                cpu.reg_write(self.ax, b)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
        if name in ("_strcmp", "_memset", "___chkstk"):
            return Probe.visit(self, cpu, pc, size, user)
        super().visit(cpu, pc, size, user)

    def bind(self, probe, chain, bindings, room, extra):
        self.ids = {actor: role for _, actor, role in chain}
        self.bindings = bindings
        for addr in (0x6c63f0, 0x5ab500, 0x5ab510, 0x5ab520, 0x5ab240, 0x5ab250,
                     0x5ab260, 0x616628, 0x616638, 0x6165f8):
            self.put(addr, probe.get(addr))
        self.write(START, bytes(probe.cpu.mem_read(START, A+3*LENGTH-START)))
        self.floor = room["floor"]
        require(self.get(0x5ab500) == 3 and self.get(0x5ab260) == 5, "room capacity")
        self.capacity = 3+len(extra)
        self.put(0x5ab500, self.capacity)
        self.put(0x5ab260, self.capacity+1)
        for role, record in enumerate(extra, 3):
            x, y, look = _sites(room)[role]
            # Reserve object 4 for actor 3 and object 5 for actor 4.
            base, obj = A+role*LENGTH, O+296*(role+1)
            node, head = occupants.NODES+0x100+8*role, occupants.HEADS+4*(30*y+x)
            require(len(record) == LENGTH and not (self.get(head) or self.get(obj) or self.get(node)),
                    "occupied spare slot")
            self.write(base, record)
            require(self.get(base) == 1 and self.get(base+4+54*4) == (28 if role == 3 else 25)
                    and self.get(base+0x2458+4*8) == (self.callback if role == 3 else self.entry[shop.TALK])
                    and self.string(base+0x27c) == bindings[role][0]
                    and [self.get(base+20+4*j) for j in range(4)] == [self.floor, x, y, look],
                    "wrong detached listener")
            self.ids[role] = role
            self.put(base+WORK+4*70, role+1)
            self.put(obj, 1)
            self.write(obj+0x114, struct.pack("<4I", role, x, y, self.floor))
            self.write(node, struct.pack("<2I", role+1, 0))
            self.put(head, node)
        self.snapshot = bytes(self.cpu.mem_read(START, A+self.capacity*LENGTH-START))

    def _place_speaker(self, pose):
        # A list entry in the test copy only. Actor zero is already present.
        x, y, _ = pose
        node, obj = occupants.NODES+0x400, O+6*296
        head = occupants.HEADS+4*(30*y+x)
        require(self.capacity == 5 and self.get(0x5ab260) == 6 and self.get(A) == 1
                and not (self.get(head) or self.get(obj) or self.get(node)), "speaker placement")
        self.put(0x5ab260, 7)
        self.put(A+WORK+70*4, 6)
        self.put(obj, 1)
        self.write(obj+0x114, struct.pack("<4I", 0, x, y, self.floor))
        self.write(node, struct.pack("<2I", 6, 0))
        self.put(head, node)

    def scan(self, pose, mode, data, mask=None, listed=False, text=None, volume=0):
        self.reset(b"", {})
        self.write(START, self.snapshot)
        self.cells, self.events, self.reached, self.reads = [], [], [], []
        self.resets, self.writes, self.mode = [], [], mode
        self.results[order.CHECK], self.results[overlap.MESSAGE] = [], []
        self.write(A, data)
        self.write(A+20, struct.pack("<4I", self.floor, *pose))
        self.put(0x5ab260, self.capacity+1)
        if listed:
            self._place_speaker(pose)
        plane = bytes(self.cpu.mem_read(START, A-START))
        if mask is not None:
            require(not any(self.cpu.mem_read(A+WORK+4*98, 12)), "expected blank control fields")
            for j in range(3):
                if mask & (1 << j):
                    self.put(A+WORK+4*(98+j), 0xffffffff)
        self.message_text = order.MODES[mode] if text is None else text
        require(0 < len(self.message_text) <= 24 and b"\0" not in self.message_text, "different text extent")
        self.write(RAM+512, b"P:"+self.message_text+b"\0")
        require(type(volume) is int and 0 <= volume <= 5, "unexpected volume input")
        self.call(order.TALK, 0, 0, RAM+512, 0, volume)
        require(self.calls[order.TALK] == 1 and self.calls[order.CHECK] == self.calls["_NPC_Util_isFaceToFace"] == len(self.reached)
                and self.calls[shop.TALK] == self.calls[shop.DIST] == self.reached.count(4)
                and not (self.hooks[listener.CONNECTION] or self.hooks[listener.WINDOW])
                and self.cpu.mem_read(START, A-START) == plane
                and self.cpu.mem_read(A+LENGTH, (self.capacity-1)*LENGTH) == self.snapshot[A+LENGTH-START:],
                "changed room or incomplete speech")
        return [len(self.cells), self.reached, self.reads, self.resets, self.results[overlap.MESSAGE],
                self.writes, self.boundary]


def _sites(room):
    # Keep the two locations independent. Actor and object indices are
    # different namespaces and neither is a source role.
    loc = {label: (x, y, face) for (x, y), _, label, face in room["objects"] if label in (1, 2, 3, 4)}
    require(loc[1] == loc[2] and len({loc[i][:2] for i in (1, 3, 4)}) == 3, "different role placements")
    return loc


def _trial(room, chain, with_shop, pose, mode, fields=True, probe=None, data=None, mask=None, listed=False,
           text=None, radius=3, volume=0):
    floor = room["floor"]
    x, y, look = pose
    dx, dy = approach.directions[look]
    loc = _sites(room)
    occupants_at = {loc[1][:2]: chain, loc[3][:2]: [[4, 3, 3]]}
    if with_shop:
        occupants_at[loc[4][:2]] = [[5, 4, 4]]
    cells = ([(x, y), (x+dx, y+dy)] if mode == "facing" else
             [(i, j) for i in range(x-radius, x+radius+1) for j in range(y-radius, y+radius+1)] if fields else [])
    events, roles, reads, resets, checks, visited = [["slot", 0]], [], [], [], [], []
    stop = "return"
    for i, j in cells:
        visited.append((floor, i, j))
        if listed and (i, j) == (x, y):
            events.append(["object", 6])
        for obj, actor, role in occupants_at.get((i, j), []):
            events.extend([["object", obj], ["check", actor], ["slot", actor]])
            roles.append(role)
            if role == 4:
                require(max(abs(i-x), abs(j-y)) > 1, "shop within one step")
                continue
            resets.append(96)
            if (i-x, j-y) not in ((dx, dy), (2*dx, 2*dy)):
                continue
            reads.append(role)
            if role == 1:
                checks.append(0)
                resets.extend([87, 89])
                stop = "before_window"
            else:
                stop = "before_connection"
            break
        if reads:
            break
    writes = [] if cells else [42]
    expected = [len(visited), roles, reads, resets, checks, writes, stop]
    if probe is None:
        return expected
    result = probe.scan(pose, mode, data, mask, listed, text, volume)
    own = int(["object", 6] in events)
    require(probe.calls[order.INDEX] == probe.calls["_OBJECT_getType"] == len(roles)+own,
            "unexpected self visit")
    require(probe.cells == visited and probe.events == events and probe.results[order.CHECK] == [1]*len(roles)
            and result == expected, "different scan, slot, argument or dependency")
    return result


def _row(room, stage, chain, with_shop, probe=None, states=(None, None, None)):
    floor = room["floor"]
    draft, staged, ready = states
    controls, scans = [], []
    if stage == "initial":
        # Change only the chosen work fields in independent array copies.
        pose = ANCHOR[floor]
        controls.append(_trial(room, chain, with_shop, pose, "area", False, probe, draft))
        controls.append(_trial(room, chain, with_shop, pose, "facing", False, probe, staged))
        for mask in range(8):
            controls.append(_trial(room, chain, with_shop, pose, "area", bool(mask & 3), probe, staged, mask))
    for p in room["poses"]:
        group = []
        for mode, opposite in CASES:
            pose = (*p["xy"], (p["look"]+4*opposite) % 8)
            group.append(_trial(room, chain, with_shop, pose, mode, True, probe, ready))
        scans.append(group)
    return dict(floor=floor, stage=stage, chain=chain, controls=controls, scans=scans)


def _expected(rooms, with_shop):
    return [_row(rooms[row["floor"]], stage, state[2], with_shop)
            for row in occupants._check(occupants._expected())
            for stage, state in zip(occupants.STAGES[:5], row["states"][:5], strict=True)]


def _bindings(root, keys, rows, pins):
    result = {}
    for label, key in enumerate(keys, 1):
        name, _, pin = rows[key][15][0]
        checked(root, "data/npc/"+name, pins[name])
        token = b"file:"+name.encode()
        script = overlap.timed.merge_file(root/"data/npc"/name)
        require(pin == pins[name][1] and len(token) < 64 and 0 < len(script) < 12288 and b"\0" not in script,
                "changed room parameter")
        result[label] = token, script
    return result


def _recheck(room, row, probe=None, data=None):
    # Keep the original record numbers in this independent set of four
    # speech checks per final chain. No movement between the two poses.
    f = room["floor"]
    chain = row["phases"][-1][5]
    links = [r[:3] for r in chain]
    scans, self_visits = [], []
    for pose in (GIVE[f], ANCHOR[f]):
        require(any((*p["xy"], p["look"]) == pose and p["moves"] and p["distance"] == 1
                    for p in room["poses"]), "no directed adjacent walk")
        pair, visits = [], []
        for mode in ("facing", "area"):
            alone = _trial(room, links, True, pose, mode, True, probe, data)
            listed = _trial(room, links, True, pose, mode, True, probe, data, listed=True)
            require(alone == listed, "speaker changed first dependency")
            pair.append(alone)
            visits.append(int(["object", 6] in probe.events) if probe else int(mode == "facing" or alone[0] >= 25))
        scans.append(pair)
        self_visits.append(visits)
    return dict(floor=f, indices=row["indices"], case=row["case"], chain=chain, scans=scans,
                listed_speaker_visits=self_visits)


def _full(rooms):
    return [_recheck(rooms[r["floor"]], r) for r in indices._check(indices._expected())]


def _participants(root, rooms):
    records, issuers, counters = {}, {}, {}
    rows, pins, keys, footprint, *_ = approach.stands._sources()
    bindings = {}
    for f, k in keys.items():
        pos = (f, *_sites(rooms[f])[4][:2])
        (key, _), = dict(footprint)[pos]
        require(rows[key][13] == [[overlap.TEMPLATE, 9]], "wrong counter template")
        bindings[f] = _bindings(root, (*k, key), rows, pins)

    def collect(i, draft, staged, fields):
        require(i not in records and draft == staged and len(fields) == len(draft) == LENGTH and
                struct.unpack_from("<3i", fields, WORK+4*98) == (-1, -1, -1), "unexpected speaker state")
        records[i] = (draft, staged, fields)

    speaker._check(speaker._measure(root, collect))
    issuer._check(issuer._measure(root, issuers.__setitem__))
    counter._check(counter._measure(root, counters.__setitem__))
    require(sorted(records) == list(range(4)) and set(issuers) == set(counters) == set(rooms), "missing speaker or issuer")
    return records, issuers, counters, bindings, rows, keys


def _measure(root, rooms):
    records, issuers, counters, bindings, rows, keys = _participants(root, rooms)
    actual = [[], []]
    speech = None
    full, source_rows = [], []

    def inspect(probe, floor, labels, raw, functions, stage):
        nonlocal speech
        room = rooms[floor]
        if speech is None:
            speech = _Speech(raw, functions)
        chain = [list(row) for row in occupants._chain(probe)]
        require([r[2] for r in chain] == labels, "different room snapshot")
        for i, extra in enumerate(((issuers[floor],), (issuers[floor], counters[floor]))):
            speech.bind(probe, chain, bindings[floor], room, extra)
            actual[i].append(_row(room, stage, chain, bool(i), speech, records[floor//1000-1]))

        if stage == "initial":
            if not full:
                indices.creation._verify(functions)
            for case in indices.CASES:
                source = indices._Full(raw, functions)
                row = source.run(probe, rows, keys[floor][:2], case)
                source_rows.append(row)
                links = [list(r) for r in occupants._chain(source)]
                require(links == [r[:3] for r in row["phases"][-1][5]], "wrong full-table chain")
                speech.bind(source, links, bindings[floor], room, (issuers[floor], counters[floor]))
                full.append(_recheck(room, row, speech, records[floor//1000-1][2]))

    occupants._check(occupants._measure(root, inspect))
    indices._check(source_rows)
    return actual, full


def _trials(rows):
    return [scan for row in rows for scan in row["controls"]+[v for group in row["scans"] for v in group]]


def _check(variants, rooms):
    for i, (rows, pin) in enumerate(zip(variants, (THREE, OBS), strict=True)):
        require(digest(rows) == pin and serialize(rows) == serialize(_expected(rooms, bool(i))),
                "changed generated speech observation")
    baseline, expanded = map(_trials, variants)
    for a, b in zip(baseline, expanded, strict=True):
        require(a == [b[0], [v for v in b[1] if v != 4], *b[2:]], "shop changed the dependency")
    return expanded


def _identity(rooms):
    return digest([EXE_EXPECTED_SHA, BODY, CHECK, issue.CALLER, shop.PINS[shop.TALK], DISTANCE,
                   [[k, v.hex()] for k, v in order.MODES.items()], order.OBS, listener.SLOTS,
                   occupants.OBS, issuer.OBS, counter.OBS, speaker.OBS, approach.OBS, rooms, CASES, ANCHOR,
                   indices.OBS, GIVE])


def report(root=None):
    path = Path(root).resolve() if root is not None else None
    prior = approach.report(path)
    rooms = {r["floor"]: r for r in prior["rooms"]}
    require(set(rooms) == set(ANCHOR) and counter.SLOTS == shop.SLOTS and _identity(rooms) == INPUT,
            "changed speaker, listener, room or placement")
    if path is None:
        variants, full = [_expected(rooms, v) for v in (False, True)], _full(rooms)
    else:
        variants, full = _measure(path, rooms)
    require(digest(full) == FULL and serialize(full) == serialize(_full(rooms)), "changed full-table dispatch")
    trials = _check(variants, rooms)
    poses = {f: [[p["role"], *p["xy"], p["look"], p["distance"], p["moves"]] for p in r["poses"]]
             for f, r in rooms.items()}
    return dict(schema="stoneage.quest.request-room-dispatch.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                three_roles_sha256=THREE, exe_sha256=EXE_EXPECTED_SHA, approach_sha256=approach.OBS,
                occupants_sha256=occupants.OBS, issuer_sha256=issuer.OBS, shop_sha256=counter.OBS,
                speaker_sha256=speaker.OBS, labels=prior["labels"], labels_start=1, slot=8, selected=None,
                pose_columns=["role", "x", "y", "direction", "distance", "moves_arriving_aligned"], poses=poses,
                chain_columns=["object", "actor", "role"], case_columns=["mode", "opposite"], cases=CASES,
                control_pose=ANCHOR, control_order=["draft_area", "array_facing", "array_area_masks_0_to_7"],
                work_mask_bits_low_to_high=[98, 99, 100], work_mask_value=-1,
                trial_columns=["cells", "callbacks", "read_by", "work_resets", "message_results",
                               "integer_writes", "stop"], rows=variants[1], trials_per_variant=len(trials),
                full_table=full, indices_sha256=indices.OBS, full_table_sha256=FULL,
                full_chain_columns=["object", "actor", "role", "source_index"],
                full_poses=[GIVE, ANCHOR], full_modes=["facing", "area"], full_trials=4*len(full),
                listed_speaker_trials=4*len(full),
                variants=["three_roles", "with_shop"], callbacks=sum(len(t[1]) for t in trials),
                shop_callbacks=sum(4 in t[1] for t in trials),
                stops_by_role=[sum(t[2] == [i] for t in trials) for i in range(1, 5)],
                natural_returns=sum(t[-1] == "return" for t in trials),
                limits=dict(live_order=False, full_room=False, simultaneous_creation_all_roles=False,
                            live_speaker=False, message_sent=False, connected=False, login=False,
                            window_selected=False, grant=False, movement=False, player_write=False,
                            second_after_dependency=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
