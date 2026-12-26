"""Private, isolated PC draft conversion and event-2 opening checks.

The sender and receiver have different item arrays. Only the in-memory output
of the matched writer crosses between them. No accounts, files, login, player
saves or original process. In particular a successful parser return does not
establish completeness. No draft bytes or game text leave this diagnostic.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_exchange_factory_probe as factory
from tools import stoneage_quest_request_birth_inventory as inv
from tools import stoneage_quest_request_two_birth as birth
from tools import stoneage_quest_request_two_inputs as task
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import RAM, STACK, Probe, digest
from tools.stoneage_quest_request_relay import serialize

ENC = "_CHAR_makeStringFromCharData"
DEC = "_CHAR_makeCharFromStringToArg"
PACK = "_ITEM_makeStringFromItemIndex"
UNPACK = "_ITEM_makeExistItemsFromStringToArg"
POINT = "_NPC_SavePointCheck"
OUT, ITEM_OUT = 0x5ab540, 0x61b660
TEXT, ACTOR = RAM + 0x29000, RAM + 0x2e000
MODES = ("original", "reverse_keys", "no_field30", "short_array", "no_last_item")
OBS = "ca278c24f7645975e2b646023ee245c4fe14697fd299d84ce68b495127839a2c"


def _signed(v):
    return v if v < 0x80000000 else v - 0x100000000


class _Codec(inv._Inventory):
    native_functions = inv._Inventory.native_functions | {
        ENC, DEC, birth.DEFAULT, birth.GET, POINT, PACK, "_ITEM_makeStringFromItemData",
        UNPACK, "_makeEscapeString", "_makeStringFromEscaped",
    }

    def prepare(self, address):
        from unicorn import UC_PROT_READ, UC_PROT_WRITE
        self.counts = Counter()
        self.address = address
        # Writable scratch pages for the two string buffers. No executable data.
        for page in (OUT & ~4095, ITEM_OUT & ~4095):
            require(not any(page <= pc < page+8192 for pc in self.allowed), "overlapping text")
            self.cpu.mem_protect(page, 8192, UC_PROT_READ | UC_PROT_WRITE)
        self.keys = [self.string(k) for k in struct.unpack("<126I", self.cpu.mem_read(0x569900, 504))]
        require(len(set(self.keys)) == 126 and self.keys[30] == b"hl" and self.keys[59] == b"lte",
                "character key inventory")
        indices = [int.from_bytes(self.cpu.mem_read(0x5883e8 + 12*i, 4), "little") for i in range(40)]
        require(indices == [*range(39), 60], "item integer key inventory")
        self.ready = True

    def _format(self, b, c, d, e, f, g):
        fmt = self.string(c)
        if fmt == b"%s=%d\n" and b == 256:
            return fmt % (self.string(d), _signed(e))
        if fmt == b"%s=%s\n" and b == 256:
            require(not self.string(e), "non-empty character text")
            return fmt % (self.string(d), b"")
        if fmt == b"flg%d=%d\n" and b == 128:
            return fmt % (d, _signed(e))
        if fmt == b"item%d=%s\n" and b == 2048:
            return fmt % (d, self.string(e))
        if fmt in (b"%s%c%d%c", b"%s%c%s%c") and b == 128:
            return fmt % (self.string(d), e, _signed(f) if b"%d" in fmt else self.string(f), g)
        if fmt == b"%s" and b == 1:
            return b""
        raise ValueError("unreviewed conversion format")

    def visit(self, cpu, pc, size, user):
        if not getattr(self, "ready", False):
            return super().visit(cpu, pc, size, user)
        name = self.names.get(pc)
        if name:
            self.counts[name] += 1
        if name == factory.REGISTER:
            self.before = None
            return factory.ItemProbe.visit(self, cpu, pc, size, user)
        if pc in self.allowed:
            return
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e, f, g = struct.unpack("<8I", cpu.mem_read(sp, 32))
        require(ret in self.allowed, "invalid caller")
        value = 0
        if name == "___chkstk":
            n = cpu.reg_read(self.ax)
            require(n in (0x56bc, 0x929c) and sp - n > self.address + 0x24a4, "stack bound")
            sp -= n
        elif name == "_memset" and a == OUT:
            require((b, c) == (0, 0x20000), "output buffer")
            cpu.mem_write(a, bytes(c))
            value = a
        elif name == "_ADDRESSBOOK_makeAddressbookString":
            require(self.address + 0x63c <= a < self.address + 0x1cbc
                    and not any(cpu.mem_read(a, 4)), "nonempty address entry")
            value = RAM + 512
            require(not self.string(value), "empty entry")
        elif name == "_fopen":
            # A diagnostic open is attempted when the marker is absent. Deny it.
            require((a, b) == (0x594814, 0x594825), "unexpected open")
        elif name == "_snprintf":
            data = self._format(b, c, d, e, f, g)
            require(len(data) < b, "truncated output")
            self.write(a, data + b"\0")
            value = len(data)
        elif name == "_strcpy" and (OUT <= a < OUT+8192 or ITEM_OUT <= a < ITEM_OUT+4096):
            line = self.string(b) + b"\0"
            require(a + len(line) <= (OUT+8192 if a < ITEM_OUT else ITEM_OUT+4096), "text bound")
            cpu.mem_write(a, line)
            value = a
        elif name in ("_strstr", "_strcmp", "_strlen", "_strcpy", "___getreent", "_fprintf", "_fwrite"):
            return Probe.visit(self, cpu, pc, size, user)
        elif name in ("_memset", "_atoi", "_getFunctionPointerFromName", "_memcpy"):
            return factory.ItemProbe.visit(self, cpu, pc, size, user)
        else:
            raise ValueError("unexpected conversion helper " + str(name))
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def encode(self, i, draft):
        case = (i, 0, 7, None)
        got = self.observe(draft, case)
        require(serialize(got) == serialize(inv._expected(case)), "different starter bag")
        self.prepare(inv.starter.OBJ)
        require(self.invoke(ENC, self.address) == OUT and self.counts[PACK] == 6
                and self.counts["_fopen"] == 1 and self.counts["_ADDRESSBOOK_makeAddressbookString"] == 80,
                "writer did not return at expected boundary")
        data = self.string(OUT)
        lines = data.splitlines(keepends=True)
        values = struct.unpack_from("<126i", draft, 4)
        require(b"DATAEND" not in data and len(lines) == 146 and lines[:126] == [
            b"%s=%d\n" % (key, v) for key, v in zip(self.keys, values)]
            and [s.partition(b"=")[0] for s in lines[-6:]] == [b"item%d" % i for i in range(5, 11)],
            "unrecognized draft shape")
        return lines, self.items_at_slots()

    def items_at_slots(self):
        bag = {}
        for j, h in enumerate(struct.unpack("<20i", self.cpu.mem_read(self.address + 0x4c0, 80))):
            if h != -1:
                require(h > 0 and h not in [x[0] for x in bag.values()], "duplicate handle")
                values = [self.invoke(factory.READBACK, 0, 0, h, k) for k in range(66)]
                bag[j] = (h, values)
        return bag

    def decode(self, lines, mode):
        require(mode in MODES, "unknown control")
        capacity = 6 if mode == "short_array" else 24
        require(self.invoke(factory.LOADER, RAM+100) == 1 and self.invoke(factory.ARRAY, capacity) == 1
                and self.next_alloc < TEXT, "receiver initialization")
        self.prepare(ACTOR)
        self.cpu.mem_write(0x6c63f0, birth._words([ACTOR]))
        # Input is always generated from an isolated creation draft. No file import.
        records = list(lines)
        if mode == "reverse_keys":
            records[:126] = records[125::-1]
        elif mode == "no_field30":
            del records[30]
        elif mode == "no_last_item":
            records.pop()
        data = b"".join(records)
        require(0 < len(data) < 8192 and b"\0" not in data, "input size")
        self.write(TEXT, data+b"\0")
        self.write(ACTOR, b"\x55"*0x24a4)
        rc = self.invoke(DEC, TEXT, ACTOR)
        require(rc == 1 and self.counts[birth.DEFAULT] == 1 and self.counts["_fopen"] == 0,
                "reader initialization or result")
        return bytes(self.cpu.mem_read(ACTOR, 0x24a4)), self.items_at_slots()


def _opening(actor, scripts, restored, ids, field17):
    """Independent dry openings, including controls which must not be resumed."""
    actor.bind(restored)
    hits = []
    for site, path in task.win.PATHS.items():
        bag, work = actor.start(task.Start(tuple(ids), field17=field17))
        row, post, _ = actor.stage(scripts[path], bag, work)
        selected = task.win._selected(row)
        require(row["fields"] == [8, 30] and post == bag and not row["ops"], "opening effects")
        if row["header"] is None:
            require(row["stop"] == "_rand" and selected == [-1, -1], "unexpected stop")
        else:
            require(row["stop"] == "return" and row["header"] == [0, 12, 234]
                    and selected[0] == 2, "unexpected window")
            hits.append([site, selected[1]])
    return hits


def _observe(i, mode, draft, lines, before, receiver, actor, scripts):
    data, bag = receiver.decode(lines, mode)
    require(data[:4] == draft[:4] and data[0x4bc:0x4bf] == draft[0x4bc:0x4bf], "activation or flags")
    old = struct.unpack_from("<126I", draft, 4)
    new = [receiver.invoke(birth.GET, 0, k) for k in range(126)]
    require(tuple(new) == struct.unpack_from("<126I", data, 4), "readback mismatch")
    changed = [k for k in range(126) if old[k] != new[k]]
    bits = [receiver.invoke(POINT, 0, 0, j, 0) for j in range(4)]
    items = []
    for slot, (handle, values) in bag.items():
        require(slot in before, "unknown item slot")
        original = before[slot][1]
        delta = [[j, a, b] for j, (a, b) in enumerate(zip(original, values)) if a != b]
        require(delta == [[59, 1, 0]], "different item integer change")
        items.append([slot, handle, values[0]])
    hits = _opening(actor, scripts, data, [r[2] for r in items], new[17])
    return dict(birth=i, mode=mode, changed=changed, fields=[new[k] for k in birth.FIELDS], bits=bits,
                unpack=receiver.counts[UNPACK], registrations=receiver.counts[factory.REGISTER],
                bag=items, openings=hits)


def _measure(root):
    raw, functions, rows, drafts = inv._sources(root)
    carrier, scripts = task.sources(root, task.win.PATHS.values())
    require(raw == carrier, "different character and event carriers")
    actor = task._Actor(raw, functions)
    result = []
    for i in range(1, 5):
        sender = _Codec(raw, functions, rows)
        lines, before = sender.encode(i, drafts[i])
        for mode in MODES:
            receiver = _Codec(raw, functions, rows)
            result.append(_observe(i, mode, drafts[i], lines, before, receiver, actor, scripts))
    return result


def _expected():
    cases = task.report()["cases"]
    result = []
    for d in birth.report()["drafts"]:
        i = d["birth"]
        route, = [r for r in cases if r["birth"] == i and r["bag"] == "six"]
        first = route["pair"][0]["selected"][0]
        for mode in MODES:
            missing = mode == "no_field30"
            short = mode == "short_array"
            truncated = mode == "no_last_item"
            count = 5 if truncated else 6
            handles = [2, 3, 4, 5, 1] if short else list(range(2, 2+count))
            result.append(dict(birth=i, mode=mode, changed=[30] if missing else [],
                fields=[*d["start"], d["level"], d["gold"], d["field17"],
                        0 if missing else d["field30"], d["elder"]],
                bits=[0]*4 if missing else d["bits"], unpack=count, registrations=count,
                bag=[[5+j, h, task.PRESENT[j]] for j, h in enumerate(handles)],
                openings=[] if missing else [[route["origin"], first[1]]]))
    return result


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed readback evidence")
    # This describes a limited event-input comparison. Item 59 differs even
    # in a full bag, so no row certifies an exact restore or a live save.
    ok = []
    for row in rows:
        if not row["changed"] and [(s, item) for s, _, item in row["bag"]] == list(enumerate(task.PRESENT, 5)):
            ok.append([row["birth"], row["mode"]])
    require(ok == [[i, m] for i in range(1, 5) for m in MODES[:2]], "unexpected projection")
    return ok


def report(root=None):
    prior = inv.report()
    rows = _expected() if root is None else _measure(Path(root).resolve())
    return dict(schema="stoneage.quest.request-birth-readback.r1", carrier_sha256=factory.EXE_EXPECTED_SHA,
                inventory_sha256=prior["observations_sha256"], event_sha256=task.OBS, observations_sha256=OBS,
                writer_array=7, reader_array=24, short_array=6, integer_fields=126, flag_bytes=3,
                getter_columns=birth.FIELDS, item_columns=["slot", "new_handle", "id"],
                item_integers=66, item_change=[59, 1, 0], item_integer_keys=[*range(39), 60],
                diagnostic_open_denied=True, end_marker_seen=False, reader_return=1,
                matching_character_and_bag_ids=_check(rows), rows=rows,
                limits=dict(complete_record=False, full_item_identity=False, item_callbacks=False,
                            unique_code=False, live_save=False, real_login=False, arrival=False,
                            movement=False, player_write=False, battle=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
