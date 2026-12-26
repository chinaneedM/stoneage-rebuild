"""Identify the two same-cell arguments and an independent courier issuer.

Compare numbered requests and ticket controls with isolated original
condition calls. Each call reads a fresh copy of a creation draft and
synthetic slots. A passing predicate does not select an object or section.
No session, window, action, travel, grant or save operation is performed.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_courier_conditions as courier
from tools import stoneage_quest_courier_grant as grant
from tools import stoneage_quest_courier_reference as reference
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_gate_listener as listener
from tools import stoneage_quest_request_gate_recheck as ticket
from tools import stoneage_quest_request_two_approaches as approaches
from tools import stoneage_quest_request_two_inputs as inputs
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, RAM, SIZE, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize

birth, overlap = inputs.birth, listener.overlap
timed = overlap.timed
PASS = "_NPC_ActionPassCheck"
INPUT = "ff67bb2d141b41f50cecca2e957dfcbb3bfa11f5405c764641b37c2c169636ad"
TRACE = "5037e16aed522cceec5b850f8602d0c522e344569f5d8b980d3808bc3d22cf98"
OBS = "64eb4039250d44186f080ab0c9ff16e30e0080bf83b3be6bf696cd4590d85e9f"
CASES = ("empty", "six", "task1_item", "task1_reward", "ticket_stop",
         "task2_issue", "task2_return", "courier_2624", "courier_2625")


def _bags(b):
    issued, returned = (inputs.win.hand.ITEM[n] for n in inputs.win.branch.ORDERS[1 << (b-1)])
    six = inputs.PRESENT
    return ((), six, (2401,), (2427,), tuple(n for _, n in ticket.HELD),
            (*six, issued), (*six, returned), (*six, 2624), (*six, 2625))


def _sources():
    rows, _, pairs, pins, _ = overlap._sources()
    ready, held = reference.contract(courier.ROOT/reference.INDEX)
    other, issuers = grant.source_contract()
    scripts = courier.contract()
    sections = timed.home._load(timed.home.access.WARP, timed.home.access.WARP_PIN)["source_control_segments"]
    keys, rooms, evidence = {}, [], []
    prior = listener.report()
    require(prior["selected"] is None and not any(prior["limits"].values()), "unbounded listener")
    for floor, (warp, receiver) in pairs.items():
        give, = [k for k, v in issuers.items() if v["floor"] == floor]
        keys[floor] = (warp, receiver, give)
        source, dest, sender = (rows[k] for k in keys[floor])
        name, _, pin = dest[15][0]
        stages = scripts[name]["stages"]
        counterpart, = [v for v in ready.values() if v["script"] == name]
        sender_pair, = [v for v in other.values() if v["script"] == issuers[give]["script"]]
        require(held[receiver] == floor and counterpart["floor"] == sender_pair["floor"] == floor-3
                and scripts[name]["sha256"] == pin and source[5:12] == dest[5:12]
                and stages[2]["source_required_PET_literal"] == "1-292" and not stages[2]["source_DelPet_command_present"]
                and all(r[13] == [[overlap.TEMPLATE, 11]] for r in (source, dest, sender))
                and sender_pair["item"] == issuers[give]["item"]
                and sender[7][:2] != list(overlap.crossing.ROOMS[floor]), "different courier placement")
        stops = set()
        for f, _, _, trials in prior["rows"]:
            if f == floor:
                stops.update((v[1], v[-1]) for v in trials if v[-1] != "return")
        require(stops == {(1, "before_window_selection"), (2, "before_connection_lookup")}, "listener stops")
        for key in keys[floor]:
            row = rows[key]
            path, _, checksum = row[15][0]
            group = [v for v in sections if v["script_path"] == path]
            require(group and all(s["original_file_sha256"] == checksum for s in group), "different source")
            evidence.append([row, group])
        rooms.append(dict(floor=floor, site=[floor, *overlap.crossing.ROOMS[floor]], graphic=source[6],
                          direction=source[10], create_ordinals=[source[1], dest[1]], listener_stops=sorted(stops),
                          issuer=[floor, *sender[7][:2]], issue_item=issuers[give]["item"],
                          delivery_items=[v["source_required_ITEM"] for v in stages[:2]],
                          held_overlap=True, separate_reference_floor=counterpart["floor"],
                          argument_sha256=[rows[k][15][0][2] for k in keys[floor]]))
    require([r["issue_item"] for r in rooms] == [2624, 2625]
            and [r["delivery_items"] for r in rooms] == [[2625, 4212], [2624, 12874]], "different courier items")
    return rows, pins, keys, rooms, scripts, evidence


def _links(rows):
    q1 = first.load_report()
    route = q1["observations"]["route"]
    require([r["requested"] for r in route] == [[], [2401], [2427]]
            and route[-1]["post"][1:3] == [[], [1]], "first handoff")
    pickup, delivery = [r[1:4] for r in q1["sources"]["sites"]][::-1]
    cases = inputs.report()["cases"]
    ticket_rows = ticket.report()["gates"]
    paths = timed.report()["detached_walks"]
    drafts = birth.report()["drafts"]
    links = []
    for b in (3, 4):
        draft = drafts[b-1]
        value = draft["field30"]
        a, z = inputs.win.branch.ORDERS[value]
        case, = [v for v in cases if v["birth"] == b and v["bag"] == "six"]
        require((case["origin"], case["target"]) == (a, z) and draft["level"] == 1
                and value == 1 << (b-1) and ticket.HELD == tuple(enumerate((*inputs.PRESENT, 2427, 2422), 5)),
                "different draft or ticket fixture")
        issued, returned = case["pair"]
        for trace, bag in zip(case["pair"], _bags(b)[5:7], strict=True):
            require(trace["post"][0] == [list(v) for v in enumerate(bag, 5)] and trace["stop"] == "return",
                    "task two inventory")
        require(issued["post"][1:3] == [[2], []] and returned["post"][1:3] == [[], [2]]
                and returned["cleared"] == [11], "task two completion")
        path, = [v for v in paths if v["site"] == a]
        require(path["start"] == list(timed.LANDING) and path["stand"] == list(approaches.STANDS[a][0]),
                "independent approach")
        stops = []
        for gate in ticket_rows:
            control, = [v for v in gate["rows"] if v["birth"] == b]
            require(control["pass_check"] == 1 and control["requested_target"] == gate["target"]
                    and control["status"] == "consistent_control", "different ticket stop")
            stops.append(gate["target"])
        stations = []
        for n in (a, z):
            v = rows[approaches.EVENT, n-21]
            require(v[11] == "changeevent" and v[15][0][0] == inputs.win.PATHS[n], "different task owner")
            stations.append([v[5], *v[7][:2]])
        links.append(dict(birth=b, field30=value, task2_sites=[a, z], contacts=stations,
                          issued=issued["requested"][0], returned=returned["requested"][0],
                          request_headers=issued["headers"], delivery_headers=returned["headers"],
                          detached_start=path["start"], detached_stand=path["stand"], ticket_requests=stops))
    return dict(task1=dict(pickup=pickup, delivery=delivery, item=2401, reward=2427), drafts=links)


def _identity(sources, links):
    return digest([sources[3:], links, listener.OBS, ticket.OBS, birth.OBS, inputs.OBS, first.BLOB,
                   timed.INPUT_HASH, EXE_EXPECTED_SHA, inputs.EXPECTED["data/itemset.txt"],
                   CASES, _bags(3), _bags(4)])


class _Conditions(Probe):
    native_functions = frozenset((PASS, birth.GET, "_NPC_ActionBigSmallCheck", "_NPC_ActionFreeIfCheck",
                                  "_getStringFromIndexWithDelim_body", "_strcpysafe"))

    def __init__(self, raw, functions):
        from unicorn import UC_PROT_READ
        super().__init__(raw, functions)
        self.actor = RAM + SIZE
        self.cpu.mem_map(self.actor, 0x48000, UC_PROT_READ)
        self.cpu.mem_write(0x6c63f0, birth._words([self.actor]))

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc not in self.allowed:
            require(name in {"___chkstk", "_memset", "_strlen", "_strcpy", "_strstr", "_strchr", "_strcmp",
                             "_atoi", "__CHAR_setWorkInt", "_CHAR_getCharPet", "__CHAR_getItemIndex",
                             "__ITEM_CHECKINDEX", "__ITEM_getInt"}, "unexpected condition dependency")
        if name in (birth.GET, "__CHAR_setWorkInt", "__CHAR_getItemIndex", "_CHAR_getCharPet"):
            _, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(self.sp), 24))
            if name == birth.GET:
                require(a == PERSON and b in (8, 79), "unreviewed draft field")
                self.fields.append(b)
            elif name == "__CHAR_setWorkInt":
                require((c, d) == (PERSON, 96) and e in (0, 1), "unreviewed condition output")
            elif name == "__CHAR_getItemIndex":
                require(5 <= d < 20, "non-bag read")
                self.visited.append(d)
            else:
                self.pets.append(b)
        super().visit(cpu, pc, size, user)

    def inspect(self, draft, condition, bag):
        self.reset(b"", {slot: (item, 0) for slot, item in enumerate(bag, 5)})
        self.fields, self.pets, self.visited = [], [], []
        self.results[birth.GET] = []
        address = self.actor+PERSON*len(draft)
        self.cpu.mem_write(address, draft)
        self.write(RAM+1024, condition+b"\0")
        self.invoke(PASS, NPC, PERSON, RAM+1024)
        result = self.cpu.reg_read(self.ax)
        require(self.boundary == "return" and self.work == {(PERSON, 96): result}
                and self.hooks["__CHAR_setWorkInt"] == 1 and self.cpu.mem_read(address, len(draft)) == draft
                and self.results[birth.GET] == [int(n == 8) for n in self.fields]
                and not self.removed and not self.added, "different condition receipt")
        return [result, self.fields, self.pets, self.visited, self.calls["_NPC_ActionFreeIfCheck"]]


def _arguments(root, sources):
    rows, pins, keys, _, scripts, evidence = sources
    paths = {k[0] for group in keys.values() for k in group} | {first.CREATE, approaches.EVENT, overlap.TEMPLATE}
    files = {n: checked(root, "data/npc/"+n, pins[n]) for n in paths}
    for path in (*first.PATHS.values(), *inputs.win.PATHS.values()):
        checked(root, "data/npc/"+path, pins[path])
    raw = checked(root, "data/itemset.txt", inputs.EXPECTED["data/itemset.txt"])
    defined = inputs.parse_items(raw)[0]
    require(all(n in defined for b in (3, 4) for bag in _bags(b) for n in bag)
            and all(n in defined for n in (4212, 12874)), "missing item definition")
    out = {}
    for floor, group in keys.items():
        out[floor] = []
        for i, k in enumerate(group):
            row = rows[k]
            arg, _, pin = row[15][0]
            config = checked(root, "data/npc/"+arg, pins[arg])
            body = files[k[0]][row[2]:row[3]]
            entry = dict(list(timed.iter_blocks(root/"data/npc"/k[0]))[k[1]])
            points = entry[b"borncorner" if i == 2 else b"borncenter"]
            require(sha256(body).hexdigest() == row[4] and pin == pins[arg][1] and int(entry[b"floorid"]) == floor
                    and entry[b"enemy"] == b"npcgen_warpman|file:"+arg.encode()
                    and list(map(int, points.split(b","))) == (row[7] or list(overlap.crossing.ROOMS[floor])),
                    "argument owner or location")
            records, = [v for owner, v in evidence if owner == row]
            tests = [line[5:] for line in config.splitlines() if line.startswith(b"FREE:")]
            merged = timed.merge_file(root/"data/npc"/arg)
            require(len(records) == len(tests) == (1, 7, 8)[i] and
                    [v[5:] for v in merged.split(b"|") if v.startswith(b"FREE:")] == tests
                    and all(s["original_FREE_line_count"] == 1 and sha256(t).hexdigest()
                            == s["original_FREE_decoded_cp950_utf8_sha256"] for s, t in zip(records, tests, strict=True)),
                    "different condition text or order")
            if i == 0:
                require(tests == [b"LV>0"] and records[0]["source_warp_coordinate_triples"] ==
                        [list(timed.LANDING)], "changed transfer condition")
            elif i == 1:
                fields = courier.parse_sections(config)
                for stage in scripts[arg]["stages"]:
                    courier.prove_stage(fields[stage["talkevent"]]["fields"], stage)
            else:
                require(records[1]["source_item_numbers_by_operation"]["AddItem"] == [2624+(floor == 4014)]
                        and (b"ITEM!=" in tests[4]) == (floor == 4014), "different issuer conditions")
            out[floor].append(tests)
    return out


def _measure(root, sources):
    arguments = _arguments(root, sources)
    drafts = {}
    birth._check(birth._measure(root, lambda i, data: drafts.update({i+1: data})))
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    probe = _Conditions(raw, symbols(raw))
    traces, matrix = [], []
    for b in (3, 4):
        draft = drafts[b]
        require(len(draft) == 0x24a4 and struct.unpack_from("<I", draft, 124)[0] == 1 << (b-1), "draft binding")
        for floor, groups in arguments.items():
            for name, bag in zip(CASES, _bags(b), strict=True):
                matches = []
                for role, tests in enumerate(groups):
                    receipts = [probe.inspect(draft, test, bag) for test in tests]
                    traces.append(receipts)
                    matches.append([n+int(role == 0) for n, v in enumerate(receipts) if v[0]])
                matrix.append([b, floor, name, *matches])
    return digest(traces), matrix


def _expected():
    rows = []
    for b in (3, 4):
        for f in (3014, 4014):
            for name in CASES:
                receive, issue = [1], ([1] if f == 3014 else [1, 4])
                if name == "courier_2624":
                    receive, issue = ([2] if f == 3014 else [4]), [4]
                elif name == "courier_2625":
                    receive, issue = ([4] if f == 3014 else []), []
                rows.append([b, f, name, [1], receive, issue])
    return rows


def _check(trace, rows):
    require(trace == TRACE and digest(rows) == OBS and serialize(rows) == serialize(_expected()),
            "different condition receipts")
    return rows


def report(root=None):
    sources = _sources()
    links = _links(sources[0])
    require(_identity(sources, links) == INPUT, "changed handoff inputs")
    trace, rows = (TRACE, _expected()) if root is None else _measure(Path(root).resolve(), sources)
    _check(trace, rows)
    return dict(schema="stoneage.quest.request-gate-handoff.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, predicate_trace_sha256=TRACE, listener_sha256=listener.OBS,
                ticket_sha256=ticket.OBS, task2_sha256=inputs.OBS, task1_blob=first.BLOB,
                rooms=sources[3], **links, ticket_slots=[list(v) for v in ticket.HELD],
                label_order=["transfer", "courier_receiver"], separate_role="courier_issuer",
                transfer_target=list(timed.LANDING), courier_item_levels=[[1, 9], [10, 19]],
                courier_pet_levels=[20, 29], pet_operand_numbers=[1, 292], pet_delete_literal=False,
                fields_read=[8, 79], field_values=[1, 0], empty_pet_fixture=True,
                condition_columns=["birth", "room", "fixture", "transfer", "courier_receiver", "courier_issuer"],
                condition_sections=[1, 7, 8], conditions_tested=len(rows)*16,
                matches=rows, selected=None,
                limits=dict(actual_order=False, live_presence=False, room_window=False, session=False,
                            selected_section=False, action=False, issued=False, rewarded=False,
                            delivered=False, ticket_consumed=False, connected_trip=False,
                            movement=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
