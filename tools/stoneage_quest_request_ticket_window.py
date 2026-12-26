"""Trace isolated first contact and separate local ItemShop callbacks.

Use original initialization, role registration, direct talk and numeric
callback branches. Stop before any status, window, or order operation.
Later branches are static image witnesses only. No connected character,
session stand-in, transaction, inventory, protocol, or player progress.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_counter as counter
from tools import stoneage_quest_request_gate_listener as listener
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC as FILES, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import RAM, EXE_EXPECTED_SHA, digest, symbols
from tools.stoneage_quest_request_relay import serialize

TEMPLATE = "genout/npcgen.template"
ROLE = b"ItemShop"
service = counter.service


INIT, TALK, SELECT, MENU, BUY, REPLY = ("_NPC_ItemShop"+k for k in (
    "Init", "Talked", "_selectWindow", "_Menu", "_BuyMain", "WindowTalked"))
DIST, FACE = "_NPC_Util_CharDistance", "_NPC_Util_isFaceToFace"
GET, WORK, SET = "_CHAR_getInt", "__CHAR_getWorkInt", "__CHAR_setWorkInt"
ARG, KEY = "_NPC_Util_GetArgStr", "_NPC_Util_GetStrFromStrWithDelim"
LOOKUP, COPY, BUILD = listener.order.GET, listener.COPY, listener.BUILD
STRIDE = 0x24a4
ACTORS, TEXT = RAM+0x2000, RAM+512
SHOP, GUEST = 1, 0
SLOTS = {0: INIT, 8: TALK, 15: REPLY}
STOP = ((SELECT, 33, "before_menu_status"), (SELECT, 68, "before_buy_status"),
        (SELECT, 86, "before_sell_status"), (REPLY, 28, "before_distance_status"),
        (REPLY, 83, "before_order"))
PINS = {
    INIT: "6336d2b7b7bca269f0da8d9f391eab7fcc4b25cd950683095bf73b39fcb4a158",
    TALK: "52c9598b7b0178a4955583989318faf53a6c9591e6e1b845f415a22c36a08eba",
    SELECT: "460e3138a9178f574f1e61ded78ba9b20ef4421f01a47a46b255dad5e43f88ff",
    MENU: "e9b297a1ae0693d01a9b42125e7920a65c424a7b30f58c08247a3b5991acc660",
    BUY: "0b48b69a498ba4510807e8fd053c18080ba7211ff4f72a46b87b28d390122b92",
    REPLY: "e37f62c7b3525c26328e0c71ee1a305f5468f5fb9657a05e5ba7b646ac2f523f",
}
INPUT = "06ebe8086afb55183851b053638248d1fc0a882d9360d83e84937ff3041fce6a"
OBS = "7115a720ef0dc34f9e2c83c9dc8c248078c91914d04784f1fde67568407ec3e7"


def _bindings():
    rows = counter._bindings()
    docs = read(FILES)
    template, = [t for t in docs["template_rows"] if t[:2] == [TEMPLATE, 8]]
    pin, = [r[1:3] for r in docs["source_files"] if r[0] == TEMPLATE]
    require(template[3:5] == ["npcgen_shop", ROLE.decode()] and all(
        row[10] == 6 and row[13] == [template[:2]] for row, *_ in rows), "wrong shop role")
    return rows, template, tuple(pin)


def _sources(root, bindings):
    rows, template, pin = bindings
    directory = root/"data/npc"
    checked(directory, TEMPLATE, pin)
    fields = dict(list(iter_blocks(directory/TEMPLATE))[template[1]])
    require(fields[b"templatename"] == template[3].encode() and fields[b"functionset"] == ROLE, "role assignment")
    sites = []
    for row, create_pin, name, arg_pin in rows:
        data = checked(directory, row[0], create_pin)
        source = dict(list(iter_blocks(directory/row[0]))[row[1]])
        args = checked(directory, name, arg_pin)
        script = service.merge_file(directory/name)
        token = b"file:"+name.encode()
        require(sha256(data[row[2]:row[3]]).hexdigest() == row[4] and source[b"enemy"] == b"npcgen_shop|"+token
                and int(source[b"floorid"]) == row[5] and int(source[b"dir"]) == row[10]
                and len(token) < 64 and len(script) < 4096 and b"\0" not in script,
                "different shop placement")
        service.crossing._reject_offer(row[5], args)
        sites.append((row[5], *row[7][:2], row[10], token, script))
    return sites


def _flow(fn, cpu):
    # These are static continuations only. Each dynamic observation stops
    # before the first status call, or before the order routine itself.
    require({name: digest(fn[name]) for name in PINS} == PINS, "different shop routines")
    status, text, window = "_CHAR_send_P_StatusString", "__CHAR_sendStatusString", "_lssproto_WN_send"
    calls = {
        SELECT: {33: status, 40: WORK, 49: WORK, 59: MENU, 68: text, 72: BUY, 86: text},
        MENU: {11: listener.CONNECTION, 17: ARG, 43: KEY, 66: WORK, 76: window},
        BUY: {11: listener.CONNECTION, 17: ARG, 31: WORK, 42: window, 51: WORK, 61: window,
              171: "_NPC_GetItemList"},
        REPLY: {17: DIST, 28: status, 71: SELECT, 83: counter.SELECT, 116: SELECT},
    }
    for name, sites in calls.items():
        for index, target in sites.items():
            op = fn[name][index][1]
            require(op.split()[0] in ("jmp", "call") and op.endswith("<"+target+">"), "shop call order")
    for name, edges in ((SELECT, ((42, 97), (51, 17))), (BUY, ((21, 68), (177, 43))),
                        (REPLY, ((19, 30), (39, 111), (85, 102), (88, 64), (103, 100), (101, 64)))):
        for i, end in edges:
            require(fn[name][i][1].split()[1] == format(fn[name][end][0], "x"), "shop branch")
    # The two IDs below are operands of the menu and listing functions.
    # Their dispatch destinations come from the same image's jump table.
    table = struct.unpack("<7I", cpu.mem_read(0x59d2bc, 28))
    require(table[0] == fn[REPLY][36][0] and table[2] == fn[REPLY][78][0]
            and fn[REPLY][32][1].endswith("[esi-0xf0]") and fn[REPLY][35][1].endswith("[eax*4+0x59d2bc]"),
            "window destinations")
    for name, pairs in ((MENU, ((48, 240), (61, 70), (68, 6))),
                        (BUY, ((20, 0xffffffff), (26, 242), (36, 7), (45, 70), (47, 242), (48, 7))),
                        (REPLY, ((18, 3), (86, 0xffffffff), (87, 0), (100, 1), (102, 0)))):
        require(all(fn[name][i][1].endswith(","+hex(n)) for i, n in pairs), "window operands")


class _Window(listener.overlap._Create):
    native_functions = frozenset((INIT, TALK, SELECT, REPLY, DIST, FACE, GET, WORK, SET, KEY,
        "_initFunctionTable", "_checkStringsUnique", "_hashpjw", "_getFunctionPointerFromName",
        "_NPC_searchFunctionSet", COPY, BUILD, LOOKUP, "__CHAR_setInt", "_CHAR_getCoordinationDir",
        "_getStringFromIndexWithDelim_body", "_strcpysafe", "_makeStringFromEscaped"))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc not in self.allowed:
            require(name in ("_memset", "_strstr", "_strchr", "_strlen", "_strcpy", "___chkstk",
                             "_strcmp", "_strcasecmp", ARG, "_atoi"), "unexpected helper "+str(name))
        if name in (SELECT, KEY, WORK, SET, ARG):
            sp = cpu.reg_read(self.sp)
            ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
            if name == SELECT:
                require(cpu.reg_read(self.ax) == SHOP and cpu.reg_read(self.dx) == GUEST, "selector role")
                self.modes.append([a, -1 if b == 0xffffffff else b])
            elif name == KEY:
                require(self.string(a) == self.script, "wrong argument")
                self.keys.append(b)
            elif name == WORK:
                require(c == SHOP, "wrong work actor")
                self.work_reads.append(d)
            elif name == SET:
                require(c == SHOP, "wrong work actor")
                self.writes.append([d, e])
            else:
                # Only the file accessor is replaced with the already merged
                # original fields. Verify its owner and source argument first.
                require(ret in self.allowed and a == SHOP and c == 32768
                        and self.string(ACTORS+STRIDE+0x27c) == self.token, "argument source")
                self.write(b, self.script+b"\0")
                self.hooks[name] += 1
                cpu.reg_write(self.ax, b)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)

    def prepare(self, fn):
        from unicorn import UC_HOOK_CODE
        from unicorn.x86_const import UC_X86_REG_EDX
        self.dx = UC_X86_REG_EDX
        self.reset(b"", {})
        listener.clock._pages(self, 0x55e000, 0x55f000, 0x560000, 0x569000)
        require(self.call("_initFunctionTable") == 1, "registry")
        self.write(RAM+1024, ROLE+b"\0")
        self.role = self.call("_NPC_searchFunctionSet", RAM+1024)
        self.put(0x6c63f0, ACTORS)
        self.put(0x5ab500, 2)
        self.put(0x5ab510, 1)
        require(self.role == 20, "unexpected role")
        _flow(fn, self.cpu)
        self.queries = [int(fn[TALK][i][1].split(",")[1], 16) for i in (47, 59, 135, 186, 223)]
        self.delimiter = self.string(int(fn[TALK][76][1].split(",")[1], 16))
        for symbol, index, label in STOP:
            addr = fn[symbol][index][0]
            self.cpu.hook_add(UC_HOOK_CODE, self.stop, begin=addr, end=addr, user_data=label)

    def stop(self, cpu, pc, size, label):
        sp = cpu.reg_read(self.sp)
        a, b, c = struct.unpack("<3I", cpu.mem_read(sp, 12))
        if label == "before_order":
            require((a, b, c) == (SHOP, GUEST, TEXT) and not self.string(c), "unexpected order arguments")
        elif label == "before_distance_status":
            # Tail jump after frame teardown.
            require((b, c) == (GUEST, 0x200000), "distance status")
        else:
            require(a == GUEST and (label != "before_menu_status" or b == 0x200000), "status subject")
        self.boundary = label
        cpu.emu_stop()

    def site(self, site):
        floor, x, y, face, self.token, script = site
        self.reset(script, {})
        self.writes, self.work_reads, self.keys = [], [], []
        npc = ACTORS+STRIDE
        self.put(npc, 1)
        self.put(ACTORS, 1)
        self.put(npc+4*55, 2)
        self.write(npc+20, struct.pack("<4I", floor, x, y, face))
        self.write(npc+0x27c, self.token+b"\0")
        require(self.call(COPY, self.role, npc) == 1, "template copy")
        self.call(BUILD, SHOP)
        slots = [self.call(LOOKUP, SHOP, i) for i in range(19)]
        require({i: self.names.get(pc) for i, pc in enumerate(slots) if pc} == SLOTS
                and self.call(INIT, SHOP) == 1 and self.hooks[ARG] == 1 and self.get(npc+4*55) == 25
                and self.writes == [[83, 0], [84, 0], [85, 0]]
                and [self.call(WORK, 0, 0, SHOP, k) for k in (83, 84, 85)] == [0, 0, 0], "different initializer")
        self.source = floor, x, y
        # Query the two original fields, retaining only anonymous ordinals.
        src, dst = RAM+0x10000, RAM+0x13000
        self.write(src, script+b"\0")
        words = []
        for address in self.queries[1:3]:
            require(self.call(KEY, src, address, dst, 1024) == dst, "missing keyword field")
            words.append(self.string(dst).split(self.delimiter))
        require(list(map(len, words)) == [8, 4] and all(0 < len(w) < 64 for row in words for w in row),
                "keyword extent")
        return words

    def observe(self, callback, message, distance, direction, actor=1):
        self.results = {k: [] for k in (FACE, DIST, WORK)}
        self.hooks.clear()
        self.calls.clear()
        self.keys, self.modes, self.work_reads = [], [], []
        floor, x, y = self.source
        self.put(ACTORS+4*55, actor)
        self.write(ACTORS+20, struct.pack("<4I", floor, x-distance, y, direction))
        self.write(TEXT, message+b"\0")
        before = self.cpu.mem_read(ACTORS, 2*STRIDE)
        if callback is None:
            self.call(TALK, SHOP, GUEST, TEXT, 0, 0xffffffff)
        else:
            self.call(REPLY, SHOP, GUEST, callback, 0, TEXT)
        require(before == self.cpu.mem_read(ACTORS, 2*STRIDE) and len(self.modes) <= 1
                and self.keys == self.queries[:len(self.keys)] and self.results[WORK] == [0]*len(self.work_reads)
                and all(second == -1 for _, second in self.modes), "different contact path")
        choice = self.modes[0][0] if self.modes else None
        return [self.results[FACE], self.results[DIST], self.hooks[ARG], len(self.keys), self.work_reads,
                choice, self.boundary]


def _ordinary():
    for label in ("area", "facing"):
        for distance in (1, 2, 3):
            for direction in (2, 6):
                yield label, distance, direction, 1
    yield "facing", 1, 2, 2


def _callbacks():
    for number, choice in ((240, 1), (240, 2), (242, None)):
        for distance in (1, 2, 3, 4):
            yield number, choice, distance


def _measure(root, bindings):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    probe = _Window(raw, functions)
    probe.prepare({v["symbol"]: v["instructions"] for v in functions})
    openings, keywords, replies = [], [], []
    for site in _sources(root, bindings):
        floor = site[0]
        words = probe.site(site)
        for label, distance, direction, kind in _ordinary():
            result = probe.observe(None, listener.order.MODES[label], distance, direction, kind)
            openings.append([floor, label, distance, direction, kind, *result])
        for group, items in enumerate(words, 1):
            for ordinal, word in enumerate(items, 1):
                keywords.append([floor, group, ordinal, *probe.observe(None, word, 1, 2)])
        # Fresh numeric callback controls only. Use an empty buffer for
        # the listing destination and stop before any order parser runs.
        for number, choice, distance in _callbacks():
            message = b"" if choice is None else str(choice).encode()
            replies.append([floor, number, choice, distance, *probe.observe(number, message, distance, 6)])
    return openings, keywords, replies


def _identity(bindings):
    modes = [sha256(listener.order.MODES[k]).hexdigest() for k in ("area", "facing")]
    return digest([bindings, modes, counter.SITES, list(_ordinary()), list(_callbacks()), STOP,
                   SLOTS, PINS, service.OBS, service.TICKET, EXE_EXPECTED_SHA])


def _reference():
    openings, keywords, replies = [], [], []
    for floor, keys in ((4000, 5), (1100, 4)):
        for label, distance, direction, kind in _ordinary():
            if kind == 2:
                row = [[], [], 0, 0, [], None, "return"]
            elif (distance, direction) in ((1, 2), (2, 2)):
                row = [[1], [], 1, keys, [83, 84, 85], 0, "before_menu_status"]
            elif distance == 1:
                row = [[0], [1], 1, keys, [83, 84, 85], 0, "before_menu_status"]
            else:
                row = [[0], [distance], 0, 0, [], None, "return"]
            openings.append([floor, label, distance, direction, kind, *row])
        for ordinal in range(1, 9):
            keywords.append([floor, 1, ordinal, [1], [], 1, 2, [84, 83], 1, "before_buy_status"])
        for ordinal in range(1, 5):
            keywords.append([floor, 2, ordinal, [1], [], 1, 3, [], 2, "before_sell_status"])
        for number, choice, distance in _callbacks():
            mode, boundary = {1: (1, "before_buy_status"), 2: (2, "before_sell_status"),
                              None: (None, "before_order")}[choice]
            if distance == 4:
                mode, boundary = None, "before_distance_status"
            replies.append([floor, number, choice, distance, [], [distance], 0, 0, [], mode, boundary])
    return openings, keywords, replies


def _collect(bindings, actual):
    require(_identity(bindings) == INPUT, "different counter bindings")
    require(digest(actual) == OBS and serialize(actual) == serialize(_reference()), "different window observations")
    openings, keywords, replies = actual
    outcome = ["face_results", "distance_results", "argument_reads", "field_queries",
               "work_reads", "selector_mode", "stop"]
    return dict(schema="stoneage.quest.request-ticket-window.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, item=service.TICKET, service_sha256=service.OBS,
                sites=[[r[5], *r[7][:2], r[10]] for r, *_ in bindings[0]], template=8, function_set=20,
                callback_slots=list(SLOTS), role_type=25, initial_work=[[83, 0], [84, 0], [85, 0]],
                opening_columns=["floor", "utterance", "distance", "direction", "field54", *outcome],
                keyword_columns=["floor", "group", "ordinal", *outcome],
                reply_columns=["floor", "window", "local_choice", "distance", *outcome],
                openings=openings, keywords=keywords, replies=replies, selector_argument=-1,
                menu_status_stops=sum(r[-1] == "before_menu_status" for r in openings),
                order_stops=sum(r[-1] == "before_order" for r in replies),
                static_only=dict(menu_window=240, menu_type=6, buy_window=242, buy_type=7, object_work=70,
                                 menu_checks_after_status=[85, 83], connection_before_arguments=True,
                                 first_listing_selector=[1, -1], order_return_one_selector=[1, 0],
                                 other_order_return_selector=[0, -1]),
                limits=dict(speech_dispatch=False, accessible_stands_verified=False, status_sent=False,
                            connected=False, live_choice=False, window_opened=False, order_called=False,
                            tax_called=False, debit=False, inventory_change=False, player_write=False))


def report(root=None):
    bindings = _bindings()
    actual = _reference() if root is None else _measure(Path(root).resolve(), bindings)
    return _collect(bindings, actual)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
