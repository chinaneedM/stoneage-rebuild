"""Measure supplied village event classes at both sides of phase boundaries.

One isolated two-floor draft per entrance and clock sample. The eight
mismatches may write only their scratch stack. Only the matching request
can reach the local movement fixture. No reverse event, service, actual
client input, encounter execution, notification delivery or save.
"""
import argparse
from collections import Counter
import gc
from pathlib import Path

from tools import stoneage_quest_request_gate_return_chain as chain
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import RAM, SIZE, digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_two_birth import _words

t = chain.t
chart, event = t.chart, t.event
ORDINARY = (4256, 4302)
REFS = tuple(sorted((*event.REFS, *ORDINARY)))
CLOCK = 0x6bf390
INPUT = "a9f30f76807be795006fc6532753ace8ce6aded720fbdafa831b8eee16ffa2df"
OBS = "1be2a7c2fadd52bfdbe8ad261b2c30d386ef45851346ad750adcb2aa338f998c"


def _inputs():
    dispatch, paired, original = event.report(), chain.report(), t.report()
    sites, exits, _ = chain.scope._sources()
    table, plans = chain._plans(sites, exits)
    selected = {r["ref"]: r for r in paired["rows"] if r["ref"] in REFS}
    earlier = {r["ref"]: r for r in original["rows"] if r["ref"] in REFS and r["mode"] == "normal"}
    labels = {c["ref"]: c for c in dispatch["cells"]}
    require(tuple(selected) == REFS and tuple(labels) == event.REFS and dispatch["clock_sha256"] == chart.OBS
            and dispatch["observations_sha256"] == event.OBS and paired["observations_sha256"] == chain.OBS
            and original["observations_sha256"] == t.OBS and not any(dispatch["limits"].values())
            and not any(paired["limits"].values()) and not any(original["limits"].values()), "changed gates")
    profile = []
    for ref in REFS:
        tag, edge, *_ = table[ref]
        pair, before = selected[ref], earlier[ref]
        code = chart.prior.CODES[tag]
        label = -1 if ref in ORDINARY else labels[ref]["helper_code"]
        require((ref in ORDINARY and code == 3 and tag == "NULL") or
                (ref in labels and code == labels[ref]["map_class"] == labels[ref]["first_call_class"]
                 and label == chart.clock.LABELS.index(tag)), "wrong map class")
        require((ref, (ref, ref+1), 0) in plans and pair["markers"] == [ref, ref+1] and pair["exact"]
                and pair["start"] == before["start"] == list(edge.source)
                and pair["forward"][:5] == before["forward"][:5]
                and before["target"] == list(edge.destination) and before["birth"] == edge.source[0]//1000
                and pair["forward"] == [1, 1, 1, before["target"], [0], [1, 2], 1], "changed landing")
        profile.append([ref, code, label, pair["start"], pair["forward"]])
    identity = digest([chart.OBS, event.OBS, t.OBS, chain.OBS, chain.scope.OBS, profile, dispatch["offsets"],
                       dispatch["phases"], dispatch["classes"], chart.clock.START, CLOCK])
    return table, profile, dispatch, identity


def _expected(profile, dispatch):
    rows = []
    for ref, code, label, start, landing in profile:
        for offset, phase in zip(dispatch["offsets"], dispatch["phases"], strict=True):
            attempts = [landing if k == code else [0, None, None, start, [0, 2], [1], 1]
                        for k in dispatch["classes"]]
            rows.append([ref, offset, phase, label, code, 1, 0, attempts])
    return rows


def _watch(probe):
    from unicorn import UC_HOOK_MEM_READ
    reads = []

    def observe(cpu, access, address, size, value, user):
        require(address == CLOCK and size == 4, "different clock read")
        reads.append(int.from_bytes(cpu.mem_read(address, size), "little"))

    probe.cpu.hook_add(UC_HOOK_MEM_READ, observe, begin=CLOCK, end=CLOCK+7)
    return reads


class _Scene(t._Scene):
    def arm(self, offset):
        from unicorn import UC_HOOK_MEM_WRITE
        require(offset in chart.OFFSETS, "unreviewed time")
        self.sample = _words([chart.clock.START+offset, 0])
        self.cpu.mem_write(CLOCK, self.sample)
        self.clock_reads = _watch(self)
        self.read_only = True

        def protect(cpu, access, addr, size, value, user):
            if self.read_only:
                require(RAM+0x34000 <= addr and addr+size <= RAM+SIZE, "mismatch wrote outside scratch stack")

        self.cpu.hook_add(UC_HOOK_MEM_WRITE, protect)

    def mismatch(self, category):
        require(self.read_only and category != self.map_class and category in event.CLASSES, "wrong control")
        self.code, self.index = category, 0
        self.follow = self.moved = self.warp_return = self.warp_rc = None
        self.tally, self.moving = Counter(), True
        try:
            rc = self.get(event.ENTRY, t.A, category, *self.start_cell[1:])
        finally:
            self.moving = False
        require(rc == 0 and self.tally == {event.ENTRY: 1, event.GET: 2, event.TOP: 1, event.KIND: 3,
                event.CHECK: 1, event.CODE: 1, event.INDEX: 2, "__CHAR_CHECKINDEX": 1},
                "unexpected mismatched event path")
        return [rc, self.warp_rc, self.moved, self.coordinates(), self.chain(self.start_cell),
                self.chain(self.goal), self.tally[event.ENTRY]]

    def compare(self, record, offset):
        self.arm(offset)
        self.map_class = self.get(event.CODE, 0)
        require(self.map_class == chart.prior.CODES[record[1]] and self.get(event.CODE, 1) == 3
                and self.get(t.land.FLAG, 0, 0, t.A, 12) == 0, "wrong initial fixture")
        outcomes = [None]*len(event.CLASSES)
        for category in event.CLASSES:
            if category != self.map_class:
                outcomes[category] = self.mismatch(category)
        self.read_only = False
        outcomes[self.map_class] = self.cross(record, 0, "normal")
        require(not self.clock_reads and self.cpu.mem_read(CLOCK, 8) == self.sample
                and not any(self.tally[name] for name in chart._Clock.native_functions),
                "unexpected event clock dependency")
        return self.map_class, len(self.clock_reads), outcomes


def _private(root, table):
    chain.scope.report(root)
    raw, fn, drafts, lines = t._inputs(root)
    chart._screen(fn)
    layers = t._surfaces(root)
    fields = [s.rstrip(b"\r\n").split(b":") for s in lines]
    indices = {tuple(map(int, v[2].split(b","))): n for n, v in enumerate(fields, 1)}
    bound = {ref: (indices[r[1].source], *r) for ref, r in table.items()}
    chart.prior._rows(fields, list(bound.values()))
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    rows = []
    for ref in REFS:
        records = [bound[ref], bound[ref+1]]
        line, tag, edge, (name, ordinal), _ = records[0]
        require(line < records[1][0], "different marker order")
        checked(root, "data/npc/"+name, pins[name])
        entry = dict(list(iter_blocks(root/"data/npc"/name))[ordinal])
        suffix = b"|".join(str(i).encode() for i in edge.destination)
        if tag != "NULL":
            suffix += b"|"+tag.encode()
        require(entry[b"enemy"] == b"npcgen_warp|"+suffix, "different marker")
        # An independent positive control must read every injected second.
        helper = chart._Clock(raw, fn)
        reads = _watch(helper)
        phases = helper.measure(suffix)
        require(reads == [chart.clock.START+off for off in chart.OFFSETS], "clock monitor control")
        for off, (phase, label), second in zip(chart.OFFSETS, phases, reads, strict=True):
            scene = _Scene(raw, fn)
            scene.start(records, drafts[edge.source[0]//1000], lines, "normal")
            scene.surfaces(layers)
            code, count, outcomes = scene.compare(records[0], off)
            require(scene.sample == _words([second, 0]), "unpaired phase")
            rows.append([ref, off, phase, label, code, 1, count, outcomes])
            del scene
            if len(rows) % 4 == 0:
                gc.collect()
    return rows


def _collect(rows, profile, dispatch):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected(profile, dispatch)),
            "changed phase transit evidence")
    cells = []
    for ref, code, label, start, landing in profile:
        group = [r for r in rows if r[0] == ref]
        counts = Counter(r[2] for r in group if r[-1][code] == landing)
        cells.append(dict(ref=ref, start=start, marker_class=code, helper_code=label,
                          target=landing[3], arrival_lists=landing[4:6], by_phase=[counts[i] for i in range(4)]))
    matched = sum(r[-1][r[4]][0] for r in rows)
    return dict(schema="stoneage.quest.request-gate-phase-transit.r1", inputs_sha256=INPUT,
                observations_sha256=OBS, cells=cells, classes=dispatch["classes"], offsets=dispatch["offsets"],
                phases=dispatch["phases"], timed_refs=list(event.REFS), ordinary_refs=list(ORDINARY),
                drafts=len(rows), cases=sum(len(r[-1]) for r in rows), matched_landings=matched,
                mismatched_zero=sum(v[0] == 0 for r in rows for v in r[-1]),
                helper_clock_reads=sum(r[5] for r in rows), event_clock_reads=sum(r[6] for r in rows),
                limits=dict(client_input=False, live_admission=False, clock_rule_inferred=False,
                            reverse_event=False, battle=False, service=False, notification_delivery=False,
                            real_occupancy=False, player_write=False))


def report(root=None):
    table, profile, dispatch, identity = _inputs()
    require(identity == INPUT, "different time or transit controls")
    rows = _expected(profile, dispatch) if root is None else _private(Path(root).resolve(), table)
    return _collect(rows, profile, dispatch)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
