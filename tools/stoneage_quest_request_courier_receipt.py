"""Four courier receiver scripts at eight source placements.

Stop original direct talk at the connection call. Read sections and check
their predicates separately on numeric draft copies. A first true section
is conditional on reaching the scan. No session, selection or action runs.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_issue_order as order
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, RAM, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize

handoff = order.handoff
birth, courier, overlap = handoff.birth, handoff.courier, handoff.overlap
# Independent source numbers for talk sections 2, 3, 4 and 5, then the
# section 6 pet operand and the different issuer's low-level item.
NUMBERS = {
    1: (2622, 4224, 2623, 12879, 13, 2622),
    2: (2623, 12879, 2622, 4224, 13, 2623),
    3: (2624, 12874, 2625, 4212, 292, 2624),
    4: (2622, 4224, 2624, 12874, 292, 2625),
}
INPUT = "25c6b35c277fcd0312d50d6c39922f808f1120cd083b3322104968569525f4c6"
TRACE = "d3c7607c75d9d0fffbd807e8d3973dbb5c59021e82b2433cc6d29687763931c6"
OBS = "805bc0bd793e553f77cb11137db387f2df3b893747bc934bccc940bf6f19b230"


def _cases(village):
    a, b, low, mid, pet, local = NUMBERS[village]
    other = 292 if pet == 13 else 13
    right, late = (0, 1, pet), (4, 1, pet)
    wrong = (0, 2, pet)
    # These expected section sets are independent predicate observations,
    # not a table of executable dialogue actions.
    rows = []

    def case(label, level, hits, bag=(), pets=(), trans=0):
        rows.append([label, level, trans, list(bag), [list(v) for v in pets], list(hits)])

    case("empty", 1, [1])
    case("ticket_stop", 1, [1], tuple(n for _, n in handoff.ticket.HELD))
    case("local_issuer", 1, [] if village == 4 else [2], [local])
    case("section2", 1, [2], [a])
    case("low", 1, [4], [low])
    case("low_twice", 1, [4], [low, low])
    case("both_local_first", 1, [4] if village == 4 else [2, 4], [local, low])
    case("both_target_first", 1, [4] if village == 4 else [2, 4], [low, local])
    case("section2_first", 1, [2, 4], [a, low])
    case("section2_last", 1, [2, 4], [low, a])
    case("all_items_low", 1, [2, 3, 4], [a, b, low, mid])
    case("low_trans_one", 1, [], [low], trans=1)
    case("nine_low", 9, [4], [low])
    case("nine_mid", 9, [], [mid])
    case("ten_low", 10, [], [low])
    case("ten_mid", 10, [5], [mid])
    case("ten_twice", 10, [5], [mid, mid])
    case("ten_both_levels", 10, [5], [low, mid])
    case("ten_section3_first", 10, [3, 5], [b, mid])
    case("ten_section3_last", 10, [3, 5], [mid, b])
    case("all_items_mid", 10, [2, 3, 5], [mid, low, b, a])
    case("ten_trans_one", 10, [], [mid], trans=1)
    case("nineteen_mid", 19, [5], [mid])
    case("twenty_mid", 20, [], [mid])
    case("twenty_empty", 20, [1])
    case("pet_first", 20, [6], pets=[right])
    case("pet_last", 20, [6], pets=[late])
    case("pet_other", 20, [], pets=[(0, 1, other)])
    case("pet_other_then_target", 20, [6], pets=[(0, 1, other), late])
    case("pet_wrong_level", 20, [1], pets=[wrong])
    case("pet_wrong_level_first", 20, [1], pets=[wrong, late])
    case("pet_right_level_first", 20, [6], pets=[right, (4, 2, pet)])
    case("pet_and_hint", 20, [2, 6], [a], [right])
    case("pet_trans_one", 20, [], pets=[right], trans=1)
    case("twenty_nine", 29, [6], pets=[right])
    case("thirty", 30, [], pets=[right])
    case("thirty_one", 31, [], pets=[right])
    return rows


def _sources():
    rows, _, _, pins, _ = overlap._sources()
    single, held = handoff.reference.contract(courier.ROOT/handoff.reference.INDEX)
    grant, held_grant = handoff.grant.source_contract()
    contracts = courier.contract()
    groups = []
    for v, numbers in NUMBERS.items():
        a, b, low, mid, pet, issued = numbers
        f = 1000*v+11
        key, = [k for k, r in single.items() if r["floor"] == f]
        twin, = [k for k, floor in held.items() if floor == f+3]
        transfer = overlap.FILES_IN[0], v-1
        one, two, other = (rows[k] for k in (key, twin, transfer))
        name, _, pin = one[15][0]
        script = contracts[name]
        require(two[15] == one[15] and name == single[key]["script"] and pin == script["sha256"]
                and two[5:12] == other[5:12] and other[15] != two[15]
                and all(r[11] == "npcgen_warpman" and r[13] == [[overlap.TEMPLATE, 11]]
                        for r in (one, two, other)), "receiver identities")
        for table, floor in ((grant, f), (held_grant, f+3)):
            giver, = [r for r in table.values() if r["floor"] == floor]
            require(giver["item"] == issued and giver["script"] != name, "issuer is separate")
        sections, stages = script["sections"], script["stages"]
        require([r["source_item_numbers_by_operation"]["condition_ITEM"] for r in sections[2:4]] == [[a], [b]]
                and [r["source_required_ITEM"] for r in stages[:2]] == [low, mid]
                and stages[2]["source_required_PET_literal"] == "1-"+str(pet)
                and not stages[2]["source_DelPet_command_present"], "stage numbering")
        xy = [single[key]["x"], single[key]["y"]]
        groups.append((v, xy, name, script, [one, two, other]))
    return groups, pins


def _identity(groups):
    return digest([groups, NUMBERS, [_cases(v) for v in NUMBERS], order.CALLER, order.OBS, handoff.OBS,
                   birth.OBS, EXE_EXPECTED_SHA, handoff.inputs.EXPECTED["data/itemset.txt"]])


def _read_fields(reader, merged, raw, script):
    sections = courier.parse_sections(raw)
    for stage in script["stages"]:
        courier.prove_stage(sections[stage["talkevent"]]["fields"], stage)
    expected = [v["fields"]["FREE"].encode("ascii") for v in sections]
    require(all(sha256(value).hexdigest() == row["original_FREE_decoded_cp950_utf8_sha256"]
                for value, row in zip(expected, script["sections"], strict=True)), "condition identity")
    reader.reset(b"", {})
    src, block, out, key = (RAM+i for i in (0x1000, 0x5000, 0x9000, 0xa000))
    reader.write(src, merged+b"\0")
    reader.write(RAM+256, b"OVER\0")
    reader.write(RAM+512, order.listener.order.MODES["facing"]+b"\0")
    reader.write(key, b"NEWTIME\0")
    require(reader.call(order.FIELD, src, key, out, 0x400) == 0, "time-dependent receiver")
    reader.write(key, b"FREE\0")
    chunks = merged.split(b"OVER")
    require(len(chunks) == 8 and not chunks[-1], "receiver segment extent")
    tests = []
    for n in range(1, 10):
        found = reader.call(order.BLOCK, src, RAM+256, n, block, 0x3000, 0, 0)
        require(found == int(n <= 8), "different segment boundary")
        if not found:
            break
        value = reader.string(block)
        require(value == chunks[n-1] and (b"TALKEVENT" in value) == (2 <= n <= 7), "different event marker")
        if n == 8:
            continue
        if n > 1:
            require(b"TALKEVENT"+str(n-1).encode() in value and value.count(b"TALKEVENT") == 1
                    and reader.call(order.MESSAGE, NPC, PERSON, block, RAM+512) == 0, "message branch")
        else:
            require(b"NOFREE" in value, "missing separate default")
        require(reader.call(order.FIELD, block, key, out, 0x400) == out and reader.string(out) == expected[n-1]
                and b"ALLFREE" not in reader.string(out), "condition extraction")
        tests.append(reader.string(out))
    return tests


class _Receiver(handoff._Conditions):
    """Only the five local roster lookups use synthetic slot identities."""

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name in (birth.GET, "_CHAR_getCharPet"):
            sp = cpu.reg_read(self.sp)
            ret, who, field = struct.unpack("<3I", cpu.mem_read(sp, 12))
            require(ret in self.allowed, "unknown reader")
            if name == "_CHAR_getCharPet":
                require(who == PERSON and 0 <= field < 5, "pet slot")
                self.pets.append(field)
                cpu.reg_write(self.ax, 20+field if field in self.roster else 0xffffffff)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
            require((who, field) in self.values, "unreviewed actor or pet field")
            self.sequence.append((who, field))
            if who != PERSON:
                return Probe.visit(self, cpu, pc, size, user)
        return super().visit(cpu, pc, size, user)

    def check(self, draft, test, case):
        _, level, trans, ids, pets, _ = case
        self.reset(b"", {slot: (n, 0) for slot, n in enumerate(ids, 5)})
        self.sequence, self.fields, self.visited, self.pets = [], [], [], []
        self.results[birth.GET] = []
        self.values = {(PERSON, 8): level, (PERSON, 79): trans}
        record = bytearray(draft)
        require(len(record) == 0x24a4 and level in range(1, 32) and trans in (0, 1), "actor fixture")
        for (_, i), val in self.values.items():
            struct.pack_into("<I", record, 4+i*4, val)
        address = self.actor+PERSON*len(record)
        self.cpu.mem_write(address, bytes(record))
        self.roster = {slot for slot, _, _ in pets}
        require(len(self.roster) == len(pets) and self.roster <= set(range(5)), "different roster")
        for slot, lv, num in pets:
            require(lv in (1, 2) and num in (13, 292), "unbound numeric pet")
            pid = 20+slot
            pet = bytearray(len(draft))
            struct.pack_into("<I", pet, 0, 1)
            for k, v in ((8, lv), (53, num)):
                self.values[pid, k] = v
                struct.pack_into("<I", pet, 4+4*k, v)
            self.cpu.mem_write(self.actor+pid*len(pet), bytes(pet))
        self.write(RAM+1024, test+b"\0")
        self.invoke(handoff.PASS, NPC, PERSON, RAM+1024)
        result = self.cpu.reg_read(self.ax)
        require(self.boundary == "return" and self.work == {(PERSON, 96): result}
                and self.hooks["__CHAR_setWorkInt"] == 1 and self.cpu.mem_read(address, len(record)) == record
                and self.results[birth.GET] == [self.values[key] for key in self.sequence]
                and not self.removed and not self.added, "different predicate read or effect")
        return [result, self.sequence, self.visited, self.pets]


def _measure(root, groups, pins):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(raw)
    boundary = order._flow(functions)
    drafts = {}
    birth._check(birth._measure(root, lambda i, data: drafts.update({i+1: data})))
    reader, checker = order._Fields(raw, functions), _Receiver(raw, functions)
    files = {name: checked(root, "data/npc/"+name, pins[name]) for name in overlap.FILES_IN}
    blocks = {name: list(handoff.timed.iter_blocks(root/"data/npc"/name)) for name in files}
    table = checked(root, "data/itemset.txt", handoff.inputs.EXPECTED["data/itemset.txt"])
    items = handoff.inputs.parse_items(table)[0]
    traces, results = [], []
    for v, xy, name, script, owners in groups:
        config = checked(root, "data/npc/"+name, pins[name])
        merged = handoff.timed.merge_file(root/"data/npc"/name)
        tests = _read_fields(reader, merged, config, script)
        for idx, owner in enumerate(owners):
            file, n, lo, hi, pin, f = owner[:6]
            record = dict(blocks[file][n])
            arg = owner[15][0][0]
            require(sha256(files[file][lo:hi]).hexdigest() == pin and int(record[b"floorid"]) == f
                    and list(map(int, record[b"borncenter"].split(b","))) == xy
                    and int(record[b"dir"]) == owner[10] and record[b"enemy"] == b"npcgen_warpman|file:"+arg.encode(),
                    "changed site binding")
            if idx == 2:
                require(arg != name and owner[5] == owners[1][5], "unexpected overlapping role")
                checked(root, "data/npc/"+arg, pins[arg])
                continue
            require(arg == name, "different script owner")
            # Check each receiver alone. No ordering of co-located objects.
            traces.append(order._before_lookup(raw, functions, boundary, {5: f, 7: xy, 10: owner[10]}, name, merged))
            for case in _cases(v):
                require(all(n in items for n in case[3]), "missing material definition")
                checks = [checker.check(drafts[v], condition, case) for condition in tests]
                traces.append(checks)
                hits = [i for i in range(1, 7) if checks[i][0]]
                results.append([f, case[0], hits, hits[0] if hits else None, checks[0][0], checks[6][3]])
    return digest(traces), results


def _expected():
    rows = []
    for v in NUMBERS:
        for f in (v*1000+11, v*1000+14):
            for label, level, trans, _, pets, hits in _cases(v):
                slots = []
                if 20 <= level <= 29 and not trans:
                    # Stop at the first matching field 53, even if field 8
                    # then rejects that pet. A later match can remain unread.
                    end = next((i for i, _, num in pets if num == NUMBERS[v][4]), 4)
                    slots = list(range(end+1))
                rows.append([f, label, hits, hits[0] if hits else None, int(level > 30), slots])
    return rows


def _check(trace, rows):
    require(trace == TRACE and digest(rows) == OBS and serialize(rows) == serialize(_expected()),
            "changed receiver conditions or reader trace")


def report(root=None):
    groups, pins = _sources()
    require(_identity(groups) == INPUT, "different receiver inputs")
    trace, rows = (TRACE, _expected()) if root is None else _measure(Path(root).resolve(), groups, pins)
    _check(trace, rows)
    profiles = []
    for v, xy, _, script, (single, held, _) in groups:
        first = [r[1:] for r in rows if r[0] == single[5]]
        second = [r[1:] for r in rows if r[0] == held[5]]
        require(first == second and len(first) == len(_cases(v)), "different placements")
        cases = []
        for case, sample in zip(_cases(v), first, strict=True):
            require(case[0] == sample[0], "different fixture order")
            cases.append([*case[:5], *sample[1:]])
        a, b, low, mid, pet, issued = NUMBERS[v]
        profiles.append(dict(village=v, single=[single[5], *xy], overlapping=[held[5], *xy],
                             script_sha256=script["sha256"], section_2_3_items=[a, b],
                             section_4_5_items=[low, mid], section_6_field53=pet,
                             separate_issuer_item=issued, cases=cases))
    return dict(schema="stoneage.quest.request-courier-receipt.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, predicate_trace_sha256=TRACE, caller_sha256=order.CALLER,
                drafts_sha256=birth.OBS, profiles=profiles, comparison_order=list(range(1, 7)),
                case_columns=["fixture", "level", "field79", "bag", "pets", "true_sections",
                              "first_true_if_scanned", "separate_default_predicate", "section_6_pet_slots"],
                pet_columns=["slot", "field8", "field53"], direct_talk_stops=8,
                boundary="before_connection_call", caller_predicates=0, independent_message_checks=24,
                cases=len(rows), independent_predicates=len(rows)*7,
                multiple=sum(len(v[2]) > 1 for v in rows), unmatched=sum(not v[2] for v in rows),
                selected=None, limits=dict(connected=False, live_order=False, stage_selected=False,
                                           pet_factory_binding=False, reward=False, inventory_change=False,
                                           message_sent=False, actual_delivery=False, movement=False,
                                           player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
