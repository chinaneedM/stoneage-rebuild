"""Measure short synthetic messages on an empty 30 by 30 room plane.

The harness records the original scan branch, processed body and every cell
lookup. The only character is an unbound speaker. No listeners, commands,
accounts, message delivery, connection table or game process participate.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_gate_order as order
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import RAM, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize

room = order.overlap
FLOORS = (3014, 4014)
CENTER = 15
DIRECTIONS = room.timed.home.walk.DIRECTIONS
BODY = RAM+512
AREA = {
    "latin": "a", "english": "hello", "chinese": "你好",
    "digits": "123", "repeated_digits": "111", "zeros": "000", "decimal": "1.23",
    "one_dot": ".", "two_dots": "..", "spaced_dots": ". . .", "split_dots": ".. .",
    "space": " ", "wide_space": "　", "dots_space": "... ", "dots_wide_space": "...　",
    "dots_latin": "...a", "dots_chinese": "...你好", "dots_digits": "...123",
    "internal_dots": "a...b", "wide_dot": "．", "wide_dots": "．．．", "ideographic_stop": "。",
    "ideographic_stops": "。。。", "ellipsis": "…", "double_ellipsis": "……",
    "wide_last": "..．", "wide_first": "．..", "wide_middle": ".．.",
    "dots_ellipsis": "...…", "questions": "???", "wide_bang": "你好！",
    "bang_space": "a! ", "bang_inside": "a!b", "bang_latin": "!a",
}
FACING = {
    "dots": "...", "four_dots": "....", "five_dots": ".....",
    "latin_dots": "a...", "chinese_dots": "你好...", "digits_dots": "123...",
    "space_dots": " ...", "wide_space_dots": "　...", "ellipsis_dots": "…...",
    "bang_dots": "a!...",
}
EXPANDED = {
    "bang": ("!", 4), "two_bangs": ("!!", 5), "three_bangs": ("!!!", 6),
    "dots_bang": ("...!", 4), "chinese_bang": ("你好!", 4),
    **{"latin_bang_"+str(i): ("a"+"!"*i, 3+i) for i in range(1, 5)},
}
# Each tuple contains just the synthetic message body, branch and square
# radius. The directional branch visits two cells and has no square radius.
SAMPLES = {
    **{k: (s.encode("cp950"), "area", 3) for k, s in AREA.items()},
    **{k: (s.encode("cp950"), "facing", None) for k, s in FACING.items()},
    **{k: (s.encode("cp950"), "area", r) for k, (s, r) in EXPANDED.items()},
}
TALK_SHA = "402aacd689420294ebd4fc31c1368e100d82b1d01d9b0e66b2a57cd84b5c2aef"
INPUTS = "10141a7f1742060752c7f35935faa14c8a0276a73cd56e15b755bfb8cc78f1c5"
OBS = "d51373560df786256229bdcdda265570196ab6f861afd90f8032b65cf76164bc"


def _inputs():
    return digest([EXE_EXPECTED_SHA, TALK_SHA, order.INPUTS, order.OBS, FLOORS, CENTER, DIRECTIONS,
                   [[k, body.hex(), mode, r] for k, (body, mode, r) in SAMPLES.items()]])


def _scan(mode, radius, look):
    require(type(look) is int and 0 <= look < 8, "unknown direction")
    if mode == "facing":
        require(radius is None, "square radius for directional scan")
        return [(0, 0), DIRECTIONS[look]]
    require(mode == "area" and type(radius) is int and 3 <= radius <= 7, "unknown area scan")
    offsets = range(-radius, radius+1)
    return [(x, y) for x in offsets for y in offsets]


def _expected():
    rows = []
    for label, (body, mode, radius) in SAMPLES.items():
        cells = _scan(mode, radius, 0)
        rows.append([label, len(body), mode, radius, len(cells), list(cells[0])])
    return rows


class _Text(order._Dispatch):
    native_functions = order._Dispatch.native_functions - {
        order.CHECK, order.INDEX, room.APPEND, "_OBJECT_getType"}

    def __init__(self, raw, functions):
        super().__init__(raw, functions)
        code, = [f["instructions"] for f in functions if f["symbol"] == order.TALK]
        require(digest(code) == TALK_SHA and code[269][1].endswith("<_strlen>")
                and all(code[i][1].endswith("<"+room.HEAD+">") for i in (534, 942))
                and all(code[i][1].startswith("cmp") and code[i][1].endswith(
                    f"[ebp+eax*1-{hex(n)}],0x2e") for i, n in ((277, 0x259), (1026, 0x25a), (1030, 0x25b))),
                "changed message length, suffix comparison or scan sites")
        self.measured = code[270][0]
        self.sites = {code[535][0]: "area", code[943][0]: "facing"}

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc not in self.allowed:
            require(name in ("_strlen", "_strcpy", "_strchr", "_strstr", "_memcpy", "_sprintf"),
                    "unexpected speech dependency")
        if name in ("_strlen", room.HEAD):
            sp = cpu.reg_read(self.sp)
            ret = self.get(sp)
            if name == "_strlen" and ret == self.measured:
                require(self.pointer is None, "repeated suffix check")
                self.pointer = self.get(sp+4)
                require(self.string(self.pointer) == self.body, "body changed before length check")
            elif name == room.HEAD:
                require(ret in self.sites and self.pointer is not None and self.string(self.pointer) == self.body
                        and self.string(BODY) == b"P:"+self.body, "different body or map call")
                self.branches.add(self.sites[ret])
        return super().visit(cpu, pc, size, user)

    def run(self, label, floor, look):
        self.reset(b"", {})
        self.cells, self.events, self.pointer, self.branches = [], [], None, set()
        self.body, expected_mode, radius = SAMPLES[label]
        expected = _scan(expected_mode, radius, look)
        actor, desc, index, plane = order.ACTORS, RAM+0x8000, RAM+0x9000, RAM+0x10000
        # reset cleared the plane. Every map lookup returns an empty head.
        for p, v in ((0x616638, floor), (0x616628, index), (0x6165f8, desc), (index+floor*4, 0),
                     (desc+4, 30), (desc+8, 30), (desc+0x54, plane),
                     (0x6c63f0, actor), (0x5ab500, 1), (actor, 1), (actor+4+54*4, 1)):
            self.put(p, v)
        for n, v in enumerate((floor, CENTER, CENTER, look), 4):
            self.put(actor+4+4*n, v)
        for n in (80, 98, 99, 100):
            self.put(actor+0x1f74+4*n, 0xffffffff)
        self.write(BODY, b"P:"+self.body+b"\0")
        self.call(order.TALK, 0, 0, BODY, 0, 0)
        offsets = [(x-CENTER, y-CENTER) for _, x, y in self.cells]
        require(self.boundary == "return" and self.calls[order.TALK] == 1 and self.events == [["slot", 0]]
                and self.branches == {expected_mode} and offsets == expected
                and all(f == floor for f, _, _ in self.cells), "different branch or cell sequence")
        mode, = self.branches
        observed_radius = -offsets[0][0] if mode == "area" else None
        return [label, len(self.body), mode, observed_radius, len(offsets), list(offsets[0])]


def _measure(root):
    raw = checked(Path(root).resolve(), "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Text(raw, symbols(raw))
    rows = []
    for label in SAMPLES:
        scans = [probe.run(label, f, look) for f in FLOORS for look in range(8)]
        require(len(set(map(serialize, scans))) == 1, "room or orientation changes scan class")
        rows.append(scans[0])
    return rows


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed text scans")
    return rows


def report(root=None):
    require(_inputs() == INPUTS and SAMPLES["latin"][0] == order.MODES["area"]
            and SAMPLES["dots"][0] == order.MODES["facing"], "changed sample or baseline")
    rows = _check(_expected() if root is None else _measure(root))
    per_message = len(FLOORS)*len(DIRECTIONS)
    return dict(schema="stoneage.quest.request-room-text.r1", inputs_sha256=INPUTS, observations_sha256=OBS,
                exe_sha256=EXE_EXPECTED_SHA, order_sha256=order.OBS, floors=FLOORS, directions=len(DIRECTIONS),
                encoding="cp950", samples=len(rows), trials=per_message*len(rows),
                cell_lookups=per_message*sum(r[4] for r in rows), body_preserved_during_scan=True,
                columns=["sample", "body_bytes", "mode", "area_radius", "cells", "first_offset"], rows=rows,
                limits=dict(listener=False, delivery=False, live_room=False, service=False, session=False,
                            account=False, player_write=False, command=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
