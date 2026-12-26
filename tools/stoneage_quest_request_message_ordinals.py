"""Bind the read of an EventEnd block to its actual subsequent check.

Limited to two pinned offline fixtures. Repeated bytes alone cannot identify
a section. Keep the prior content-only observations, including their holds.
"""
import argparse
from collections import Counter
from pathlib import Path
import struct

from tools import stoneage_quest_request_message_openings as old
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-ORDINALS-20261226.json"
BLOB = "a66eb2d07430b866e803bcf4cf23be5ca903ed6d"
PATHS = (old.EXTRA[0], old.DUPLICATE)


class _ByPosition(old.roster._ReadOnlyProbe):
    def reset(self, *args):
        super().reset(*args)
        self.extract = self.binding = None
        self.history = []

    def visit(self, cpu, pc, size, user):
        if self.extract and pc == self.extract[0]:
            _, index, out = self.extract
            require(cpu.reg_read(self.ax) == 1 and self.string(out) == self.blocks[index],
                    "section extraction failed")
            self.extract = None
            self.binding = index, out
        if self.names.get(pc) == "_getStringFromIndexWithDelim_body":
            ret, src, delim, pos, out, limit = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(self.sp), 24))
            if self.string(delim) == b"EventEnd":
                require(self.extract is self.binding is None and self.string(src) == self.script
                        and 1 <= pos < len(self.blocks) and limit == 2048, "unverified source position")
                self.extract = ret, pos - 1, out
        return super().visit(cpu, pc, size, user)

    def _section_index(self, address):
        require(self.binding is not None and self.extract is None, "missing extraction")
        index, out = self.binding
        require(out == address and self.string(address) == self.blocks[index], "different checked buffer")
        self.binding = None
        self.history.append(index + 1)
        return index


def _cases():
    targets, base = old._targets(), old.collect()
    vectors = old._vectors(old._keys(targets), base["inputs"])
    rows = old.long._expand(base)
    cases = [(key, state, row) for (key, state), row in zip(vectors, rows, strict=True) if key[0] in PATHS]
    require([k for k, _, _ in cases] == [(p, i, 1) for p in PATHS for i in range(5)], "ordinal scope")
    return {k:v for k,v in targets.items() if k[0] in PATHS}, cases


def _measure(root, targets, cases):
    raw, scripts = sources(Path(root).resolve(), PATHS)
    expected = [[list(s.ids), list(s.now), list(s.end), s.level] for _, s, _ in cases]
    require(expected == list(old._inputs(scripts, targets)),
            "source input changed")
    probe = _ByPosition(raw, symbols(raw))
    rows = []
    for (p,_,_), state, _ in cases:
        probe.allowed_flags, probe.roster = old.FLAGS, ()
        row, post, _ = probe.step(scripts[p], *probe.start(state), None, None, None)
        require(not any((probe.ops, probe.added, probe.removed, probe.requested, probe.ended, probe.writes,
                         probe.prices, probe.binding, probe.extract)) and probe.gold == probe.fixture_gold
                and probe.state(post) == old._post(state), "incomplete trace or changed actor")
        rows.append([probe.history, row["checks"], row["returns"]["ExChangeManEventCheck"],
                     row["header"], row["stop"], None])
    return rows


def _package(targets, cases, rows):
    entries = []
    for (key, state, prior), (positions, *scan) in zip(cases, rows, strict=True):
        p, i, _ = key
        previous = old._entry(targets, key, state, prior)
        result = old._entry(targets, key, state, scan)
        held = p == old.DUPLICATE and i in (2,3,4)
        physical = {old.DUPLICATE: (0,1,2,2,4), old.EXTRA[0]: (0,1,2,4,5)}[p][i]
        checks = list(range(physical+1))*2
        expected = [[x+1 for x in checks], checks, ([-1]*physical+[1])*2, [0,4,231], "return", None]
        require(serialize([positions,*scan]) == serialize(expected), "position, scan or result changed")
        require(previous["status"] == "held" if held else serialize(prior) == serialize(scan),
                "baseline changed")
        require(result["physical_selected"] == [physical,1] and result["effect"] is None,
                "wrong position")
        entries.append(dict(result, prior=previous["status"], input_sha256=digest(old._post(state))))
    changes = Counter(r["status"] for r in entries if r["prior"] == "held")
    require(changes == dict(selected=2, redirected=1) and len(entries) == 10
            and entries[2]["selected"] is None and entries[7]["section"] == entries[8]["section"]
            and entries[7]["input_sha256"] == entries[8]["input_sha256"], "duplicate coverage")
    doc = dict(schema="stoneage.quest.request-message-ordinals.r1", carrier=CARRIER,
               prior_blob=old.BLOB, traces=rows, entries_sha256=digest(entries),
               summary=dict(inputs=len(entries), unchanged=7, resolved=dict(changes),
                            matched_reads=sum(len(row[0]) for row in rows)),
               limits=dict(extra_block_counted=False, content_tiebreak=False, replies=False,
                           player_write=False, native_travel=False, gameplay_enabled=False))
    return doc, entries


def collect(root=None):
    targets, cases = _cases()
    doc = _load(NAME, BLOB)
    traces = doc["traces"] if root is None else _measure(root, targets, cases)
    rebuilt, entries = _package(targets, cases, traces)
    require(serialize(rebuilt) == serialize(doc) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "ordinal receipt changed")
    return doc, entries


def report(root=None):
    doc, entries = collect(root)
    return dict(summary=doc["summary"], entries=entries, limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    receipt, _ = collect(args.root)
    print(serialize(receipt if args.details or args.root else receipt["summary"]))
