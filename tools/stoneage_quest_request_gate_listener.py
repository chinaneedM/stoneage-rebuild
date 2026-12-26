"""Resolve two synthetic room listeners and stop at their first external requests.

Use the original registry on blank records. The two possible list orders give
independent first listeners. The dispatcher stops there. Only the captured
arguments and a read-only copy of the three synthetic records enter a second
isolated check. No session lookup, window selection, reply or movement.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_clock as clock
from tools import stoneage_quest_request_gate_order as order
from tools import stoneage_quest_request_gate_overlap as overlap
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import RAM, digest, symbols, EXE_EXPECTED_SHA
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_request_relay import serialize

ACTORS, OBJECTS, STRIDE = order.ACTORS, order.OBJECTS, 0x24a4
COPY, BUILD = "_NPC_copyFunctionSetToChar", "_CHAR_constructFunctable"
WINDOW, CONNECTION = "_NPC_WarpMan_selectWindow", "_getfdFromCharaIndex"
SLOTS = {0: "_NPC_WarpManInit", 5: "_NPC_WarpManWatch", 6: "_NPC_WarpManLoop",
         8: overlap.TALK, 15: "_NPC_WarpManWindowTalked"}
CASES = (("area", False), ("facing", False), ("area", True), ("facing", True))
PREVIOUS = "b64583fa245cbbff38c5be6427fe94826261082ad577117b54dc8b757b508278"
INPUTS = "5367e9d0ae564587997adca85d406a4a85d9c9d807e2e84486a0c94eb40fdd9e"
OBS = "2474ed18303cd01a443d2121ef703b58c56c39fc9ea737b3b92083132c4ab21a"


class _Bound(order._Dispatch):
    native_functions = order._Dispatch.native_functions | {
        "_initFunctionTable", "_checkStringsUnique", "_hashpjw", "_getFunctionPointerFromName",
        "_NPC_searchFunctionSet", COPY, BUILD}

    def prepare(self, role):
        self.reset(b"", {})
        clock._pages(self, 0x55e000, 0x55f000, 0x560000, 0x569000)
        require(role == b"WarpMan" and self.call("_initFunctionTable") == 1, "role registry")
        self.write(RAM+1024, role+b"\0")
        self.role = self.call("_NPC_searchFunctionSet", RAM+1024)
        require(self.role == 26, "template function set")

    def visit(self, cpu, pc, size, user):
        if not self.calls[order.TALK] and self.names.get(pc) in ("_strcasecmp", "_strcmp", "_memset", order.GET):
            return overlap._Create.visit(self, cpu, pc, size, user)
        if pc == self.callback:
            ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(self.sp), 24))
            require(self.origins.get(ret) == self.mode and a in (1, 2) and b == d == 0
                    and self.string(c) == order.MODES[self.mode] and e == 0xffffffff, "talk arguments")
            self.snapshot = (bytes(cpu.mem_read(ACTORS, 3*STRIDE)), a, b, self.string(c), d, e)
            self.boundary = "first_listener"
            cpu.emu_stop()
            return
        return super().visit(cpu, pc, size, user)

    def first(self, row, mode, away, bindings):
        self.reset(b"", {})
        self.events, self.cells, self.mode, self.snapshot = [], [], mode, None
        self.results[order.CHECK] = []
        site, labels = row["site"], row["labels"]
        require(self.objects(site, labels) == [[1, 1, 0], labels], "room list")
        self.put(0x6c63f0, ACTORS)
        self.put(0x5ab500, 3)
        self.put(0x5ab250, OBJECTS)
        u, v, look = row["stand"]
        for i in (0, 1, 2):
            base = ACTORS+i*STRIDE
            self.put(base, 1)
            self.put(base+4+4*54, 28 if i else 1)
            pose = (*site, 4 if site[0] == 3014 else 7) if i else (site[0], u, v, (look+4*away) % 8)
            for j, n in enumerate(pose, 4):
                self.put(base+4+4*j, n)
            for j in (98, 99, 100):
                self.put(base+0x1f74+4*j, 0xffffffff)
            if not i:
                continue
            self.put(OBJECTS+296*i, 1)
            self.put(OBJECTS+296*i+0x114, i)
            self.write(base+0x27c, bindings[i][0]+b"\0")
            if i == 2:
                self.put(base+0x1f74+4*86, 1)  # Independent initializer result.
            require(self.call(COPY, self.role, base) == 1, "template copy")
            self.call(BUILD, i)
            slots = [self.call(order.GET, i, j) for j in range(19)]
            require({j: self.names.get(pc) for j, pc in enumerate(slots) if pc} == SLOTS
                    and slots[8] == self.callback, "different callback table")
        self.write(RAM+512, b"P:"+order.MODES[mode]+b"\0")
        self.calls.clear()
        self.call(order.TALK, 0, 0, RAM+512, 0, 0)
        if self.snapshot is None:
            require(self.boundary == "return" and self.events == [["slot", 0]]
                    and not self.results[order.CHECK], "unexpected silent scan")
        else:
            first = labels[0]
            require(self.boundary == "first_listener" and self.snapshot[1] == first and self.cells[-1] == tuple(site)
                    and self.results[order.CHECK] == [1] and self.events ==
                    [["slot", 0], ["object", first], ["check", first], ["slot", first]], "first listener")
        return len(self.cells), self.snapshot


class _Listener(overlap._Create):
    native_functions = frozenset((overlap.TALK, overlap.MESSAGE, "_NPC_Util_isFaceToFace",
        "_NPC_Util_isFaceToChara", "_CHAR_getCoordinationDir", "_CHAR_getInt", "__CHAR_getWorkInt",
        "_NPC_Util_GetStrFromStrWithDelim", "_getStringFromIndexWithDelim_body", "_strcpysafe"))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed or name in ("_memset", "___chkstk", "_strstr", "_strcmp", "_strlen", "_strcpy", "_strchr"):
            return super().visit(cpu, pc, size, user)
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        require(ret in self.allowed, "outside listener")
        self.hooks[name] += 1
        if name == "__CHAR_setWorkInt":
            # Observe only requests to reset already-zero fields. No writes.
            require(c == 0 and d in (96, 87, 89) and e == self.get(ACTORS+0x1f74+4*d) == 0, "nonzero change")
            self.requests.append(d)
            value = 0
        elif name == "_NPC_Util_GetArgStr":
            require(a == self.listener and c == 12288 and self.string(ACTORS+STRIDE*a+0x27c) == self.token,
                    "mismatched argument")
            self.write(b, self.script+b"\0")
            value = b
        elif name in (WINDOW, CONNECTION):
            if name == WINDOW:
                require(cpu.reg_read(self.ax) == self.listener == 1 and a == 0 and b == 0xffffffff, "window request")
                self.boundary = "before_window_selection"
            else:
                require(self.listener == 2 and a == 0, "connection request")
                self.boundary = "before_connection_lookup"
            cpu.emu_stop()
            return
        else:
            raise ValueError("unexpected listener dependency " + str(name))
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def inspect(self, snapshot, bindings):
        from unicorn import UC_PROT_READ
        records, a, b, text, d, e = snapshot
        self.token, script = bindings[a]
        self.reset(script, {})
        self.listener, self.requests = a, []
        self.results[overlap.MESSAGE] = []
        self.put(0x6c63f0, ACTORS)
        self.put(0x5ab500, 3)
        self.write(ACTORS, records)
        self.cpu.mem_protect(ACTORS, 0x7000, UC_PROT_READ)
        self.write(RAM+512, text+b"\0")
        self.call(overlap.TALK, a, b, RAM+512, d, e)
        require(self.cpu.mem_read(ACTORS, 3*STRIDE) == records and self.calls["_NPC_Util_isFaceToFace"] == 1,
                "changed listener or absent facing check")
        return [a, self.hooks["_NPC_Util_GetArgStr"], self.results[overlap.MESSAGE], self.requests, self.boundary]


def _measure(root, prior):
    rows, _, pairs, pins, _ = overlap._sources()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    route, listener = _Bound(raw, functions), _Listener(raw, functions)
    checked(root, "data/npc/"+overlap.TEMPLATE, pins[overlap.TEMPLATE])
    template = list(overlap.timed.iter_blocks(root / "data/npc" / overlap.TEMPLATE))[11]
    route.prepare(dict(template)[b"functionset"])
    bindings = {}
    for floor, keys in pairs.items():
        bindings[floor] = {}
        for label, key in enumerate(keys, 1):
            name, _, pin = rows[key][15][0]
            checked(root, "data/npc/"+name, pins[name])
            script = overlap.timed.merge_file(root / "data/npc" / name)
            token = b"file:"+name.encode()
            require(pin == pins[name][1] and len(token) < 64 and 0 < len(script) < 12288
                    and b"\0" not in script, "argument extent")
            bindings[floor][label] = token, script
    result = []
    for row in prior["rows"]:
        fields = bindings[row["site"][0]]
        trials = []
        for mode, away in CASES:
            cells, snapshot = route.first(row, mode, away, fields)
            outcome = listener.inspect(snapshot, fields) if snapshot else [None, 0, [], [], "return"]
            trials.append([cells, *outcome])
        result.append([row["site"][0], row["stand"], row["labels"], trials])
    return result


def _expected(prior):
    result = []
    for row in prior["rows"]:
        floor, x, y = row["site"]
        u, v, _ = row["stand"]
        n = row["labels"][0]
        area = (x-u+3)*7+(y-v+3)+1
        stop = ([1, 1, [0], [96, 87, 89], "before_window_selection"] if n == 1 else
                [2, 1, [], [96], "before_connection_lookup"])
        miss = [2, None, 0, [], [], "return"]
        trials = [[area, *stop], [2, *stop] if row["distance"] == 1 else miss,
                  [area, n, 0, [], [96], "return"], miss]
        result.append([floor, row["stand"], row["labels"], trials])
    return result


def _check(rows, prior):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected(prior)), "listener trace changed")
    return rows


def report(root=None):
    prior = order.report(root)
    require(digest(prior) == PREVIOUS and digest([PREVIOUS, EXE_EXPECTED_SHA, list(SLOTS.items()), CASES]) == INPUTS,
            "different order evidence or role")
    rows = _check(_expected(prior) if root is None else _measure(Path(root).resolve(), prior), prior)
    return dict(schema="stoneage.quest.request-gate-listener.r1", inputs_sha256=INPUTS, observations_sha256=OBS,
                order_sha256=PREVIOUS, exe_sha256=EXE_EXPECTED_SHA, role=26, slots=19, bound=list(SLOTS),
                labels=prior["labels"], stand_columns=prior["stand_columns"],
                talk_slot=8, reply_slot=15, cases=CASES, case_columns=["mode", "turned_away"],
                row_columns=["floor", "stand", "list", "trials"], trials=len(rows)*len(CASES), rows=rows,
                trial_columns=["cells_examined", "first_listener", "argument_reads", "message_checks",
                               "zero_requests", "stop"], selected=None,
                limits=dict(live_presence=False, second_listener_run=False, session_lookup=False,
                            window_selected=False, message_sent=False, character_changed=False, movement=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
