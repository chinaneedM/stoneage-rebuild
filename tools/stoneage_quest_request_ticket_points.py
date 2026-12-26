"""Read-only field provenance for the two ticket counters in the supplied PC sample.

The service binary is inspected statically only. The local counter runs with
isolated table projections, anonymous unused fields, a fixed work value and
no actor or session. Stop before any connection lookup. No response is supplied.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

from tools import stoneage_quest_request_gate_counter as counter
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, NPC, PERSON, STACK, Probe, digest, symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections

TAX, PART, WORK, RECORD = counter.TAX, counter.PART, counter.WORK, counter.RECORD
CONFIG = "STONEAGE-STAGE-A-GMSV-SAAC-ORIGINAL-CONFIG-PRECONDITIONS-R1.json"
PIN = "1397e9860cd83c842ab7843a3dd8b114bca708d7"
SERVICE = (178353, "299910efe3d04ccf83a224a6f670c9fabe379440df36d6e0bf6514d76c834615")
POINTS = (248, "1842c2614d1033cff50886e1a6c60cf678b07e3aed806409e978b7e5a45a2cc0")
STATIC = {
    "_readFMPoint": "bf0762a0d260c447f06774f62509c5f68e131d835e00bdf3832a56ea0d3a7137",
    "_writeFMPoint": "3a8ecbc7ab4613cc441acc82a0342b58cee05f0e33af32e0fca0556438d1131e",
    "_ACFMPointList": "b1f383ba422e1ed9df61488eb08bb470a43308490b7619147994c387f6516399",
    "_ACShowPointList": "adf07e52cf69ef577b9580f68165d6bcfaeeba57a99a84c1ecf8d37d0b60b4c8",
    TAX: "6aa58ec4f596f5ab7adec798c1994970f067616650d4b9a999422bd73650f838",
}
FORMATS = (
    (0x42423d, 8, "ae2afe3434b99c02281f88d570cb4935152b9fcf800abe4a34e75a74586d3560"),
    (0x4246fd, 9, "4546fb196d350c940ec5f9f8c13410eb4896aa9629bbbab32a40c4460bba4f37"),
)
CASES = ("empty", "raw_eight", "projected", "first_three", "collapse_empty",
         "last_to_first", "last_to_second", "last_to_third")
INPUT = "c6aeddc179d737fb9dc5dbab78232a98be63a6f4b5e071f57fee5ed14c613d45"
OBS = "e3b01940175ec30413dc02bd0842c7b91a36df827534a293471e3ee8571d3fb6"


def _sources():
    prior = _load(CONFIG, PIN)
    conf, = [v for v in prior["extracted_member_receipts"] if v["relative_path"] == "saac/acserv.cf"]
    require(not prior["server_to_account_handshake_verified"], "scope changed")
    sites = [(v[0][5], v[0][7]) for v in counter._bindings()]
    controls = sorted({(row["floor"], row["tax_input"], row["field9_reads"]) for row in counter._expected()})
    require(controls == [(1100, 80, 0), (1100, 160, 0), (4000, 80, 4), (4000, 160, 4)]
            and [v[0] for v in sites] == [4000, 1100], "different counter controls")
    identity = digest([PIN, prior["source_archive_sha256"], SERVICE, POINTS, STATIC, FORMATS,
                       EXE_EXPECTED_SHA, counter.OBS, sites, controls, CASES])
    return identity, (conf["source_bytes"], conf["sha256"]), controls


def _routines(source, local):
    # Both images contain a symbol called _ACFMPointList. Only the source
    # image builds the list whose column layout we inspect here.
    code = {}
    for image, names in ((source, ("_readFMPoint", "_writeFMPoint", "_ACFMPointList")),
                         (local, ("_ACShowPointList", TAX))):
        for name in names:
            matches = [f["instructions"] for f in image if f["symbol"] == name]
            require(len(matches) == 1 and digest(matches[0]) == STATIC[name], "different field routine")
            code[name] = matches[0]
    return code


def _verify(service, local):
    # Pin the complete routines and separately check the exact column
    # relationships used below. No server process or account lookup.
    code = _routines(symbols(service), local)
    base, spans = sections(service)
    for address, width, pin in FORMATS:
        pos, = [offset+address-base-rva for _, rva, size, offset, _ in spans
                if base+rva <= address < base+rva+size]
        fmt = service[pos:pos+64].split(b"\0")[0]
        require(sha256(fmt).hexdigest() == pin and fmt.count(b"|")+1 == fmt.count(b"%") == width,
                "different column count")
    def ops(key):
        return [line for _, line in code[key]]
    load, emit, displayed = map(ops, ("_readFMPoint", "_ACFMPointList", "_ACShowPointList"))
    # The fifth input token is written to the member used by the ninth
    # substitution. Token seven is a string and may occupy an empty column.
    require(load[152].endswith("edx,0x5") and load[160].endswith("<_easyGetTokenFromBuf>")
            and load[163].endswith("[ebx+0x1672a10],eax") and load[202].endswith("ebx,0x3c")
            and emit[13].endswith("edx,DWORD PTR [ebx+0x1672a10]") and emit[17].endswith("[esp+0x28],edx")
            and emit[28].endswith("ebx,0x3c") and emit[30].endswith("ecx,0x4246fd")
            and emit[39].endswith("esi,0x3") and emit[40].startswith("jle"), "point numbering")
    require(emit[18].endswith("[ebx+0x1672a14]") and emit[26].endswith("[esp+0x18],edx")
            and emit[21].endswith("eax,[edx-0x1]") and emit[22].endswith("[esp+0x24],eax")
            and emit[23].endswith("[ebx+0x1672a18]") and emit[24].endswith("[esp+0x1c],eax"),
            "dependent fields")
    require(displayed[11].endswith(hex(RECORD)) and displayed[31].endswith("esi,0x400")
            and displayed[34].endswith("ebx,0x3") and ops(TAX)[42].endswith(hex(RECORD)),
            "different local table")


def _projections(data):
    lines = data.splitlines()
    fields = [line.split(b"|") for line in lines]
    require(len(fields) == 10 and all(len(row) == 8 and row[6] == b""
            and all(v.isdigit() for i, v in enumerate(row) if i != 6) for row in fields),
            "unexpected source columns")
    require([int(row[4]) for row in fields] == list(range(1, 11)), "different point order")
    # A controlled projection of only the columns inspected by the counter.
    # Preserve the empty sixth entry. Other fields are anonymous placeholders.
    rows = [b"|".join([b"0"]*4 + [r[5], r[6], b"0", str(int(r[5])-1).encode(), r[4]])
            for r in fields[:4]]
    # Test whether the fourth record is chosen for its position or key.
    reordered = [rows[:i]+rows[3:]+rows[i:3] for i in range(3)]
    return [[b""]*4, lines[:4], rows, rows[:3]+[b""], [r.replace(b"||", b"|") for r in rows], *reordered]


class _Counter(Probe):
    native_functions = frozenset({TAX, PART})

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if name is None and pc in self.allowed:
            return
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, d, e = struct.unpack("<6I", cpu.mem_read(sp, 24))
        if pc in self.allowed:
            if name == PART:
                i, offset = divmod(a-RECORD, 1024)
                require(0 <= i < 4 and offset == 0 and self.string(b) == b"|" and e == 256, "counter record")
                self.reads_local.append([i+1, c])
            return super().visit(cpu, pc, size, user)
        require(ret in self.allowed, "unexpected caller")
        if name == "_CONNECT_getFdid":
            self.boundary = "before_connection_lookup"
            cpu.emu_stop()
            return
        if name == "_CHAR_getInt":
            require((a, b) == (NPC, 4), "unexpected floor")
            reply = self.floor
        elif name == WORK:
            require((c, d) == (PERSON, 80), "different work field")
            reply = 0
        elif name == "_sprintf":
            require(self.string(b) == b"%d" and self.amount == c and sp < a <= STACK-4, "amount format")
            self.write(a, str(c).encode()+b"\0")
            reply = len(str(c))
        else:
            require(name in ("_atoi", "_strcpy", "_strlen", "_memset"), "unreviewed call "+str(name))
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, reply)
        cpu.reg_write(self.sp, sp+4)
        cpu.reg_write(self.ip, ret)

    def inspect(self, floor, amount, rows):
        self.reset(b"", {})
        self.floor, self.amount, self.reads_local = floor, amount, []
        table = b"".join(r.ljust(1024, b"\0") for r in rows)
        require(len(rows) == 4 and all(len(r) < 1024 for r in rows) and len(table) == 4096, "wrong extent")
        self.cpu.mem_write(RECORD, table)
        self.invoke(TAX, NPC, PERSON, amount)
        require(self.cpu.mem_read(RECORD, 4096) == table, "table changed")
        return [floor, amount, self.reads_local, self.boundary, self.cpu.reg_read(self.ax) if self.boundary=="return" else None]


def _measure(gmsv, source, conf, controls):
    config = checked(source, "acserv.cf", conf)
    dirs = [line.split()[1:] for line in config.splitlines() if line.split()[:1] == [b"fmpointdir"]]
    require(dirs == [[b"data/fmpointdir"]], "different configured directory")
    inputs = _projections(checked(source, "data/fmpointdir/db_fmpoint", POINTS))
    game = checked(gmsv, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    functions = symbols(game)
    _verify(checked(source, "saac.exe", SERVICE), functions)
    probe = _Counter(game, functions)
    return [[case, *probe.inspect(floor, amount, rows)] for floor, amount, _ in controls
            for case, rows in zip(CASES, inputs, strict=True)]


def _reference(controls):
    rows = []
    for floor, amount, reads in controls:
        for case in CASES:
            match = {"projected": 4, "last_to_first": 1, "last_to_second": 2, "last_to_third": 3}.get(case)
            stop = floor == 4000 and match is not None
            seen = [[i+1, 9] for i in range(match if stop else reads)]
            if stop:
                seen += [[match, 5], [match, 6], [match, 8]]
            rows.append([case, floor, amount, seen, "before_connection_lookup" if stop else "return",
                         None if stop else 0])
    return rows


def report(root=None, source=None):
    require((root is None) == (source is None), "both source directories required")
    identity, conf, controls = _sources()
    require(identity == INPUT, "changed point evidence")
    rows = _reference(controls) if root is None else _measure(Path(root).resolve(), Path(source).resolve(),
                                                              conf, controls)
    require(digest(rows) == OBS and serialize(rows) == serialize(_reference(controls)), "changed local result")
    return dict(schema="stoneage.quest.ticket-points.r1", inputs_sha256=identity, observations_sha256=OBS,
                file_rows=10, file_columns=8, projected_records=4, list_columns=9,
                lookup_source_column=5, lookup_local_column=9, preserved_empty_column=6,
                row_columns=["case", "floor", "amount_argument", "record_field_reads_1_based", "stop", "return"],
                rows=rows, connection_stops=sum(row[-1] is None for row in rows),
                limits=dict(service_executed=False, actual_table_observed=False, directory_order_verified=False,
                            connection=False, tax_charged=False, purchase=False, payment=False, inventory=False,
                            travel=False, account_data_published=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--points", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.points)))
