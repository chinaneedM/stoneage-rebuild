"""Keep all twelve CREATE records in place while generating one room pair.

The ten unrelated counters are filled through the local counter function.
A staged release changes only a counter. It is not a removal, and none of
the synthetic full counters stands for a character in the map list.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_room_creation as creation
from tools import stoneage_quest_request_room_occupants as occupants
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest
from tools.stoneage_quest_request_relay import serialize

room = occupants.overlap
ROWS, ALL, SECOND = creation.ROWS, creation.INDICES, creation.SECOND
TIMES = (1, SECOND-1, SECOND, 2*SECOND)
FIELD = 39
CASES = creation.CASES
INPUTS = "2818bac38b4cdc90f577ed4c512e3b045b53f064e046b9fe84732f4cd9f99d0c"
OBS = "9115ffa9f2d2030ff5c4164ceb113406bfcd9cad97ae4f0af59ca90750d3785b"


def _release(indices, case):
    free = creation._schedule(indices, case)[0][2]
    return free, [i for i in indices if i not in free]


def _expected():
    rows = []
    for pair in occupants._expected():
        indices, labels = pair["indices"], pair["labels"]
        for case in CASES:
            free, held = _release(indices, case)
            schedule = [(1, TIMES[0], free, True), (0, TIMES[1], held, True),
                        (0, TIMES[2], held, True), (0, TIMES[3], (), True)]
            first, later = creation._reference(0, schedule)
            chain, attempts, phases = [], [], []
            for event in [first, *later]:
                _, t, available, _, _, cursor, checks, updates, _, last = event
                for i in updates:
                    attempts.append([i, [item[2] for item in chain]])
                    chain.append([len(chain), len(chain)+1, labels[indices.index(i)], i])
                counts = [int(i not in available or i in updates) for i in ALL]
                phases.append([t, cursor, checks, updates, counts, chain.copy(), last])
            rows.append(dict(floor=pair["floor"], indices=indices, labels=labels, case=case,
                             initially_free=list(free), released=held, attempts=attempts, phases=phases))
    return rows


class _Full(occupants._Room):
    def load(self, files, order, rows):
        records = super().load(files, order, rows)
        require(self.get(room.COUNT) == ROWS, "missing source records")
        self.original = bytes(self.cpu.mem_read(room.RECORDS, ROWS*room.STRIDE))
        for i in ALL:
            offset = i*room.STRIDE
            require(struct.unpack_from("<3I", self.original, offset+44) == (0, 1, 1)
                    and not any(self.original[offset+0x8c:offset+0x9c]), "row limit or initial state")
        return records

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if getattr(self, "tracing", False) and name in self.events:
            i = self.get(cpu.reg_read(self.sp)+4)
            require(i == self.get(room.CURSOR) and i in ALL, "different record under cursor")
            self.events[name].append(i)
        return super().visit(cpu, pc, size, user)

    def counts(self):
        return [self.get(room.RECORDS+i*room.STRIDE+0x8c) for i in ALL]

    def phase(self, t):
        self.put(room.CLOCK, t//SECOND)
        self.put(room.CLOCK+4, t % SECOND)
        self.events = {n: [] for n in (room.GATE, creation.INIT, room.INC)}
        before = self.counts()
        self.tracing = True
        self.call(room.LOOP, int(t == TIMES[0]))
        self.tracing = False
        added = self.events[room.INC]
        require(added == self.events[creation.INIT] and self.get(room.COUNT) == ROWS
                and self.get(creation.LIMIT) == 1, "different refresh or capacity")
        counts = self.counts()
        expected = bytearray(self.original)
        for i in ALL:
            require(counts[i] == before[i]+added.count(i) <= 1, "incorrect record count")
            if i in added:
                self.stamps[i] = t
            struct.pack_into("<3I", expected, i*room.STRIDE+0x8c, counts[i], *divmod(self.stamps[i], SECOND))
        require(self.cpu.mem_read(room.RECORDS, len(expected)) == expected, "record relocation or drift")
        floor, x, y = self.site
        require(self.call(room.HEAD, 0, 0, floor, x, y) == self.get(occupants.HEADS+4*(30*y+x)),
                "unexpected map head")
        chain = []
        for obj, actor, label in occupants._chain(self):
            index = self.call("_CHAR_getInt", actor, FIELD)
            require(index == self.by_label[label] and counts[index] == 1, "actor record mismatch")
            chain.append([obj, actor, label, index])
        require([row[3] for row in chain] == [a[0] for a in self.attempts]
                and sorted(r[1] for r in chain) == [i for i in range(3) if self.get(occupants.A+i*occupants.STRIDE)]
                and sorted(r[0] for r in chain) == [i for i in range(5) if self.get(occupants.O+i*296)],
                "unlinked or reordered registration")
        last = self.get(creation.LAST)*SECOND + self.get(creation.LAST+4)
        return [t, self.get(room.CURSOR), self.events[room.GATE], added, counts, chain, last]

    def run(self, source, rows, pair, case):
        indices, labels = self.prepare(source.files, source.order, rows, pair, source.site, source.script_by_token)
        # prepare supplies the room plane, registry and object pools. Restore
        # the complete reader output before the first counter or scheduler call.
        self.write(room.RECORDS, self.original)
        self.put(room.COUNT, ROWS)
        self.put(room.CURSOR, 0)
        self.by_label = dict(zip(labels, indices, strict=True))
        self.stamps = [0]*ROWS
        free, held = _release(indices, case)
        for i in ALL:
            if i not in free:
                self.call(room.INC, i)
        require(self.counts() == [int(i not in free) for i in ALL] and not occupants._chain(self),
                "initial counters or map")
        self.calls.clear()
        phases = [self.phase(TIMES[0])]
        for i in held:
            self.call(creation.DEC, i)
        phases.extend(self.phase(t) for t in TIMES[1:])
        require(self.calls[creation.DEC] == len(held) and self.calls[occupants.DELETE] == 0
                and all(self.calls[n] == 2 for n in (room.WALK, occupants.DEFAULT, occupants.ACTIVATE,
                        occupants.listener.SLOTS[0], occupants.INIT, room.APPEND, room.INC))
                and self.hooks[occupants.LOAD] == self.nodes == 2 and not self.hooks[occupants.NOTIFY],
                "not exactly two registrations")
        return dict(floor=self.site[0], indices=indices, labels=labels, case=case, initially_free=list(free),
                    released=held, attempts=self.attempts, phases=phases)


def _measure(root):
    rows, _, pairs, _, _ = room._sources()
    results = []

    def inspect(source, floor, labels, raw, functions, stage):
        if stage != "initial":
            return
        # Reuse only the verified source streams and plane specification.
        # Every new trial has a separate CPU, registry, actors and cell list.
        if not results:
            creation._verify(functions)
        for case in CASES:
            result = _Full(raw, functions).run(source, rows, pairs[floor], case)
            require(result["labels"] == labels, "different pair order")
            results.append(result)

    occupants._check(occupants._measure(Path(root).resolve(), inspect))
    return results


def _check(rows):
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "changed full-table observations")
    return rows


def _inputs():
    return digest([EXE_EXPECTED_SHA, occupants.INPUTS, occupants.OBS, creation.INPUT, creation.OBS,
                   ROWS, TIMES, CASES, FIELD])


def report(root=None):
    baseline, scheduler = occupants.report(), creation.report()
    require(baseline["observations_sha256"] == occupants.OBS and scheduler["observations_sha256"] == creation.OBS
            and baseline["source_rows"] == scheduler["record_count"] == ROWS and _inputs() == INPUTS,
            "changed source controls")
    rows = _check(_expected() if root is None else _measure(root))
    return dict(schema="stoneage.quest.request-room-indices.r1", inputs_sha256=INPUTS, observations_sha256=OBS,
                occupants_sha256=occupants.OBS, creation_sha256=creation.OBS, labels=baseline["labels"],
                record_count=ROWS, index_base=0, actor_int=FIELD, other_counters_at_cap=ROWS-2,
                trials=len(rows), registrations=sum(len(row["attempts"]) for row in rows),
                releases=sum(len(row["released"]) for row in rows), rows=rows, selected=None,
                phase_columns=["time_us", "cursor", "checks", "increments", "counts", "chain", "last_periodic_us"],
                chain_columns=["object", "actor", "label", "source_index"], attempt_columns=["index", "prior_labels"],
                limits=dict(directory_order=False, unrelated_actors=False, full_world=False, live_clock=False,
                            live_occupancy=False, speech=False, service=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
