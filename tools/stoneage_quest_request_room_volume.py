"""Vary only the fifth input to the local speech scan on empty room planes.

Zero is the baseline used by room_text. The measured parameter is local to
the scanner. No client control, transport, listener or delivery is inferred.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_room_text as text
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize

VALUES = (0, 1, 2, 3, 4, 5)
LABELS = ("latin", "chinese", "digits", "wide_dots", "double_ellipsis", "dots_space",
          "latin_bang_1", "latin_bang_2", "dots", "latin_dots")
TALK = text.order.TALK
INPUTS = "afd7f5595335077d4721b4a7b651161334175d046b4148f617d88bef357cc779"
OBS = "f43658f9c1fae3f376c83dc36ec055d1c54139ddf0a3e04c6a6f17a89fd7f121"


def _scan(label, value, look):
    require(label in LABELS and type(value) is int and value in VALUES
            and type(look) is int and 0 <= look < 8, "unmeasured speech control")
    body, mode, _ = text.SAMPLES[label]
    if mode == "facing":
        return text._scan(mode, None, look)
    radius = (value or 3) + len(body)-len(body.rstrip(b"!"))
    axis = range(-radius, radius+1)
    return [(x, y) for x in axis for y in axis]


def _row(label, value, mode, offsets):
    return [label, value, mode, -offsets[0][0] if mode == "area" else None, len(offsets), list(offsets[0])]


def _expected():
    return [_row(label, value, text.SAMPLES[label][1], _scan(label, value, 0))
            for label in LABELS for value in VALUES]


class _Volume(text._Text):
    def __init__(self, raw, functions):
        super().__init__(raw, functions)
        code, = [f["instructions"] for f in functions if f["symbol"] == TALK]
        require(code[288][1].endswith("[ebp+0x18]") and code[289][1].endswith("eax,eax")
                and code[290][1].split()[:2] == ["jne", format(code[292][0], "x")]
                and code[291][1].endswith("[ebp+0x18],0x3") and code[295][1].endswith("[ebp+0x18]"),
                "different fifth-argument default")

    def sweep(self, label, floor, look):
        # Start every set with room_text's original zero-input call. Keep the
        # same blank plane, unbound actor, body and direction for all values.
        baseline = self.run(label, floor, look)
        actor = bytes(self.cpu.mem_read(text.order.ACTORS, 0x24a4))
        results = []
        for value in VALUES:
            if value:
                self.cells, self.events, self.pointer, self.branches = [], [], None, set()
                self.calls.clear()
                self.call(TALK, 0, 0, text.BODY, 0, value)
            offsets = [(x-text.CENTER, y-text.CENTER) for _, x, y in self.cells]
            require(self.boundary == "return" and self.calls[TALK] == 1 and self.events == [["slot", 0]]
                    and self.branches == {baseline[2]} and all(f == floor for f, _, _ in self.cells)
                    and offsets == _scan(label, value, look)
                    and self.cpu.mem_read(text.order.ACTORS, len(actor)) == actor, "changed scan or speaker")
            mode, = self.branches
            results.append(_row(label, value, mode, offsets))
        return results


def _measure(root):
    raw = checked(Path(root).resolve(), "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Volume(raw, symbols(raw))
    rows = []
    for label in LABELS:
        trials = [probe.sweep(label, floor, look) for floor in text.FLOORS for look in range(8)]
        require(len(set(map(serialize, trials))) == 1, "different volume response across rooms or directions")
        rows.extend(trials[0])
    return rows


def _inputs():
    return digest([EXE_EXPECTED_SHA, text.INPUTS, text.OBS, LABELS, VALUES])


def report(root=None):
    baseline = text.report()
    require(baseline["observations_sha256"] == text.OBS and not any(baseline["limits"].values())
            and _inputs() == INPUTS, "changed volume input")
    rows = _expected() if root is None else _measure(root)
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed volume observations")
    original = {r[0]: r[2:] for r in baseline["rows"]}
    require(all(r[2:] == original[r[0]] for r in rows if r[1] == 0), "changed zero-input control")
    n = len(text.DIRECTIONS)*len(text.FLOORS)
    return dict(schema="stoneage.quest.request-room-volume.r1", inputs_sha256=INPUTS,
                observations_sha256=OBS, text_sha256=text.OBS, argument=5, zero_default=3,
                values=VALUES, floors=text.FLOORS, directions=len(text.DIRECTIONS), trials=n*len(rows),
                cell_lookups=n*sum(r[4] for r in rows), rows=rows,
                columns=["sample", "value", "mode", "area_radius", "cells", "first_offset"],
                limits=dict(client_binding=False, listener=False, delivery=False, session=False,
                            service=False, transport=False, player_write=False, live_room=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
