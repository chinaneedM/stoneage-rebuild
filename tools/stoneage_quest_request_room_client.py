"""Pinned PC help pages, chat volume controls and local facing comparison.

Use separate UI fragments with controlled button flags and a centered view.
Stop at the facing comparison or before formatting a setting. No delivery,
text submission, game startup, external calls or actual input events.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_client_queue as queue
from tools import stoneage_quest_request_room_approach as approach
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

client = queue.client
# Help table, page windows, topic descriptors. Numbers are zero based.
TABLE, PAGES, TOPICS = 0x472bf0, 0x472c64, 0x472d38
HELP = ((3, 0, 5, "face_npc_enter_one_character_press_enter"),
        (3, 3, 5, "if_talk_fails_try_chat_volume_5"),
        (9, 0, 3, "left_click_or_hold_to_move"),
        (9, 3, 5, "right_button_to_turn"),
        (9, 5, 7, "right_button_also_used_for_nearby_pickup"),
        (10, 17, 19, "chat_settings_include_speaking_range"),
        (11, 22, 26, "party_chat_has_a_different_audience"))
HELP_SHA = "a36f4a9dae390867494d52edf06d0d06d9735c2152b339f98b27c0b653d5b834"
# Dispatch entries and local button-state updates, stopping before timers.
BUTTONS = ((0x439372, 0x439399), (0x4393ac, 0x4393e1), (0x4393e2, 0x439409),
           (0x43941c, 0x439443), (0x439456, 0x43948b), (0x43948c, 0x4394b3))
POINT, CURSOR, TARGET = queue.POINT, 0x2b00f28, 0x2abaf50
CENTER, PLAYER, RECORD = 0x2ad32ac, 0x2b25a5c, client.END+1024
VOLUME, FORMAT = 0x4681dc, 0x479ea4
SCALE, EDGE, HELD = 0x2ab12fc, 0x2b00f54, 0x2b00f50
BLOCKERS = ((PLAYER, 0), (0x2ad3114, 0x3f800000), (0x2ad3118, 0x3f800000),
            (0x4fb5a6, 1), (0x2ad3308, 1))
RANGES = ((0x410739, 0x410771), (0x426ef9, 0x426f1c), (0x426f49, 0x426fb9), *BUTTONS,
          (0x428dda, 0x428ddd), (0x428e2f, 0x428e4d), (0x428e6e, 0x428e70), (0x428eab, 0x428eb3),
          (0x439347, 0x439372), (0x428c9d, 0x428d18), (0x42cc3e, 0x42ccae),
          (0x42ccdf, 0x42ce1b), (0x457db8, 0x457ddf), (0x42a15e, 0x42a219),
          (0x42f529, 0x42f543), (0x42f574, 0x42f581), (0x42f5ae, 0x42f5bb), (0x42f5df, 0x42f5ec),
          (0x42f60c, 0x42f63a), (0x42f642, 0x42f677), (0x42f754, 0x42f76c))
INPUT = "41b9eeec6c3a1e3d98089acb7a0e9ff656be56c6163dfe061d2a6e0ad128067e"
OBS = "1b99817e77d6f691b0c125ad9fe28dee7fbb22287b6444bc84b8d5b8b82b15ec"


def _links(raw):
    def target(site):
        i = site-client.BASE
        require(raw[i] == 0xe8, "missing local UI call")
        return site+5+struct.unpack_from("<i", raw, i+1)[0]

    require([target(0x426fb4-19*i) for i in range(6)] == [lo for lo, _ in BUTTONS]
            and [target(k) for k in (0x426ebd, 0x4495e8, 0x449602, 0x428eb3)] ==
            [0x439347, 0x428c74, 0x428e6d, 0x42a15e], "different mouse or local turn links")
    require(tuple(struct.iter_unpack("<hh", raw[0x76334:0x76354])) == queue.VECTORS and
            struct.unpack_from("<II", raw, 0x7632c) == (320, 240), "different client directions")


def _help(raw, probe):
    records, starts, pages = {}, [], 0
    for topic in range(29):
        start = probe.get(TABLE+4*topic)[0]
        first, length = struct.unpack_from("<HB", raw, TOPICS-client.BASE+32*topic)
        require(first == pages and 1 <= length <= 4, "different topic span")
        starts.append(start)
        records[topic] = []
        for page in range(first, first+length):
            offset, count = struct.unpack_from("<HH", raw, PAGES-client.BASE+4*page)
            require(offset == len(records[topic]) and 1 <= count <= 11, "different page span")
            probe.put(0x53e63c, page)
            probe.put(0x53e658, topic)
            probe.run(0x410739, 0x410771)
            ptr = probe.cpu.reg_read(probe.reg.UC_X86_REG_ESI)
            require(ptr == start+66*offset, "wrong page pointer")
            for i in range(count):
                a = ptr+66*i-client.BASE
                row = raw[a:a+66]
                require(len(row) == 66 and b"\0" in row[5:], "bad help record")
                records[topic].append(row)
        pages += length
    for i, end in enumerate(starts[1:]+[TABLE]):
        require(0 <= end-starts[i]-66*len(records[i]) < 8, "unaccounted help rows")
    evidence = [b"".join(records[i][a:b]) for i, a, b, _ in HELP]
    require(sha256(b"".join(evidence)).hexdigest() == HELP_SHA, "different help sections")
    texts = [r[5:].split(b"\0", 1)[0] for group in records.values() for r in group]
    return [len(records), pages, len(texts), sum(t.count(b"...") for t in texts),
            sum(t.count(b"!!") for t in texts)]


class _UI(client._Local):
    def __init__(self, raw):
        from unicorn import UC_PROT_READ
        super().__init__(raw, RANGES, (POINT, CURSOR, TARGET, CENTER, PLAYER, 0x4fb5a6, VOLUME, SCALE))
        for a, b in ((0x4632e8, 0x463354), (0x47632c, 0x476354), (0x4771b8, 0x4773c0), (TABLE, TOPICS)):
            self.cpu.mem_map(a & ~4095, 4096, UC_PROT_READ)
            self.cpu.mem_write(a, raw[a-client.BASE:b-client.BASE])
        self.cpu.mem_write(0x42ce1b, raw[0x2ce1b:0x2ce3b])
        self.cpu.reg_write(self.reg.UC_X86_REG_FPCW, 0x37f)
        self.put(PLAYER, RECORD)
        self.initial = struct.unpack_from("<I", raw, VOLUME-client.BASE)[0]

    def run(self, start, *stops):
        self.stops = set(stops)
        self.cpu.reg_write(self.sp, client.STACK)
        self.cpu.reg_write(self.reg.UC_X86_REG_EBP, client.STACK+0x100)
        self.put(client.STACK, client.END, 0, 0, 0)
        self.cpu.emu_start(start, client.END, count=500)
        pc = self.cpu.reg_read(self.ip)
        require(pc in stops and not self.timer_reads, "incomplete UI fragment")
        return pc

    def buttons(self):
        results = []
        for i, (start, stop) in enumerate(BUTTONS):
            self.cpu.reg_write(self.reg.UC_X86_REG_ESI, 0x201+i)
            arm = self.run(0x426ef9, *(0x426fa8-19*j for j in range(6)))
            require(arm == 0x426fa8-19*i, "different mouse case")
            self.put(HELD, 0, 0, 0)
            self.put(0x2ad32fc, 0, 0)
            self.run(start, stop)
            self.run(0x428dda, 0x428ddd)
            self.run(0x428e2f, 0x428e4d)
            self.run(0x428e6e, 0x428e70)
            chosen = self.run(0x428eab, 0x428eb3, 0x428ebd) == 0x428eb3
            results.append([0x201+i, *self.get(HELD, 2), *self.get(0x2ad32fc, 2), chosen])
        return results

    def volume(self):
        # Supply distinct UI hit indices. No drawing or user preferences.
        out = []
        for ctrl in (3, 4):
            values = []
            for value in range(1, 6):
                self.put(0x2b00f20, ctrl)
                self.put(0x2b00d24, 0, 0, 0, 0, 0, 3, 4)
                self.put(0x2b00f58, 1)
                self.put(VOLUME, value)
                self.cpu.reg_write(self.reg.UC_X86_REG_EBX, 0)
                self.run(0x42f529, 0x42f63a if ctrl == 3 else 0x42f677)
                self.run(0x42f754, 0x42f76c)
                _, label, displayed = self.get(self.cpu.reg_read(self.sp), 3)
                require(label == FORMAT and self.get(VOLUME) == (displayed,), "wrong setting on display")
                values.append(displayed)
            out.append(values)
        return [self.initial, *out]

    def screen(self, xy, pixel):
        x, y = xy
        self.put(POINT, x, y)
        self.put(SCALE, 0)
        self.cpu.mem_write(CENTER, struct.pack("<ff", y*64, x*64))
        self.stops.clear()
        self.call(0x439347, *pixel)
        require(self.get(CURSOR, 2) == tuple(pixel), "different cursor position")
        self.run(0x428c9d, 0x428d18)
        return list(self.get(TARGET, 2))

    def compare(self, current):
        before = self.get(POINT, 2)
        self.put(RECORD+0x14c, current)
        stop = self.run(0x42a15e, 0x42a219, 0x42a265)
        proposed = self.cpu.reg_read(self.reg.UC_X86_REG_EDI)
        require(self.get(POINT, 2) == before and self.get(RECORD+0x14c) == (current,)
                and (stop == 0x42a265) == (proposed == current), "heading comparison mismatch")
        return proposed

    def blocked(self):
        results = []
        for field, value in BLOCKERS:
            old, = self.get(field)
            self.put(field, value)
            stop = self.run(0x42a15e, 0x42a265, 0x42a1b8)
            results.append(stop == 0x42a265)
            self.put(field, old)
        return results


def _poses():
    approach.stands._check(approach.stands.SAMPLES)
    require(digest(approach.SAMPLES) == approach.OBS, "changed room approaches")
    for f, (rows, _) in approach.SAMPLES.items():
        prior = [(k, *row[:3]) for k, group in enumerate(approach.stands.SAMPLES[f][:2]) for row in group]
        for i, ((k, xy, d, distance), row) in enumerate(zip(prior, rows, strict=True)):
            require(row[:3] == [k, xy, d], "wrong pose")
            yield f, i, xy, d, distance, bool(row[3])


def _aim(probe, xy, direction, distance):
    require(type(direction) is int and direction in range(8) and type(distance) is int and
            distance in (1, 2), "unknown direction or distance")
    dx, dy = approach.directions[direction]
    dx, dy = distance*dx, distance*dy
    pixel = [320+32*(dx+dy), 240+24*(dy-dx)]
    goal = [xy[0]+dx, xy[1]+dy]
    heading = queue.VECTORS.index(approach.directions[direction])
    if probe is not None:
        require(probe.screen(xy, pixel) == goal and [probe.compare(j) for j in range(8)] == [heading]*8,
                "different mouse projection or heading")
    return [pixel, goal, heading]


def _collect(raw=None):
    probe = None
    if raw is not None:
        _links(raw)
        probe = _UI(raw)
    controls = [[d, n, *_aim(probe, [16, 20], d, n)] for d in range(8) for n in (1, 2)]
    poses = [[f, i, xy, d, n, aligned, *_aim(probe, xy, d, n)] for f, i, xy, d, n, aligned in _poses()]
    buttons = [[0x201+i, held, edge, *([int(held == 2)]*2), held == 2]
               for i, (held, edge) in enumerate(((1, 1), (0, 4), (1, 17), (2, 2), (0, 8), (2, 34)))]
    return dict(help_counts=_help(raw, probe) if probe else [29, 52, 424, 0, 0],
                chat_volume=probe.volume() if probe else [3, [2, 3, 4, 5, 5], [1, 1, 2, 3, 4]],
                buttons=probe.buttons() if probe else buttons, controls=controls, poses=poses,
                guard_stops=probe.blocked() if probe else [True]*5)


def _identity():
    return digest([client.CLIENTS, client.TEXT, approach.OBS, approach.stands.OBS, queue.VECTORS,
                   approach.directions, TABLE, PAGES, TOPICS, HELP, HELP_SHA, RANGES, BLOCKERS, VOLUME, FORMAT])


def report(client_root=None):
    require(_identity() == INPUT, "different client UI inputs")
    data = _collect()
    require(digest(data) == OBS, "changed local comparison results")
    if client_root is not None:
        for name in client.CLIENTS:
            measured = _collect(client._image(Path(client_root).resolve(), name))
            require(serialize(measured) == serialize(data), "different private client UI")
    return dict(schema="stoneage.quest.request-room-client.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                clients=len(client.CLIENTS), help_sha256=HELP_SHA, help_sections=HELP, index_base=0,
                help_columns=["topic", "first_row", "end_exclusive", "summary"],
                count_columns=["topics", "pages", "rows", "three_ascii_periods", "two_ascii_exclamations"],
                chat_volume_columns=["image_value", "increase_from_1_to_5", "decrease_from_1_to_5"],
                button_columns=["message", "held", "edge", "turn_flag", "hold_flag", "turn_branch"],
                control_columns=["direction", "distance", "pixel", "goal", "client_heading"],
                pose_columns=["floor", "pose", "xy", "direction", "distance", "arrives_aligned",
                              "pixel", "goal", "client_heading"], origin=[320, 240], **data,
                comparison_trials_per_client=8*(len(data["controls"])+len(data["poses"])),
                limits=dict(live_click=False, applied_turn=False, speech_from_click=False,
                            punctuation_processing_checked=False, volume_forwarded=False, delivery=False, movement=False,
                            session=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--client-root", type=Path)
    print(serialize(report(cli.parse_args().client_root)))
