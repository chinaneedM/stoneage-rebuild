"""First-window checks on non-roster, parsed, unnumbered PC ACCEPTs.

A test vector targets one group. The callback's physical scan, rather than
the vector's label or window type, identifies the actual selection.
No replies, keyword text, game process, persistent inventory or saves.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_minus_roster as roster
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import RequestProbe, Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MINUS-OPENINGS-20261226.json"
BLOB = "41ab00734d550a1c8f7afe4e7b42748e0769d9c3"
DISPLAY = {("quiz/uketuke", 1): 2000, ("quiz/uketuke", 2): 600, ("quiz/uketuke2", 0): 2800}
WORDS = {("giiru/event/sink/sink03", n) for n in range(1, 4)} | {("sainasu/event/nevent02_4", 0)}
PRECEDING = ("jaruga/event/event20_2", 4, 1)
WITH_ITEM = ("jaruga/event/hekisei01", 2, 2)


def _targets(root=None):
    _, table = index.collect(root)
    blocks, _ = index._sources(frozen_catalogue())
    result = {}
    for row in table:
        k = row["script"], row["ordinal"]
        if row["group"] == "minus_one" and row["syntax"] == "parsed" and "PET" not in blocks[k]["condition_keywords"]:
            require(k not in result and row["number"] == -1, "unexpected unnumbered section")
            result[k] = row
    require(len(result) == 287 and len({p for p, i in result}) == 113, "section scope")
    return result


def _keys(targets):
    return [(p, i, j) for (p, i), r in sorted(targets.items()) for j in range(1, len(r["group_sizes"])+1)]


def _vector(terms):
    flags = {"ENDEV": [], "NOWEV": []}
    ids, level = [], 1
    for field, op, value, interval, n in terms:
        require(interval is None and (n is None or field == "ITEM" and op == "=" and 1 <= n <= 15),
                "unexpected quantity or interval")
        if field == "LV":
            require(op in (">", "<"), "unsupported level")
            if op == ">":
                level = max(level, value+1)
        else:
            require(op in ("=", "!=") and field in (*flags, "ITEM"), "unsupported condition")
            if op == "=":
                if field == "ITEM":
                    ids.extend([value]*(n or 1))
                else:
                    flags[field].append(value)
    for field, op, value, _, n in terms:
        if field == "LV":
            require(level < value if op == "<" else level > value, "level bounds")
        else:
            values = ids if field == "ITEM" else flags[field]
            require((values.count(value) >= (n or 1)) == (op == "="), "contradictory terms")
    return [ids, sorted(flags["NOWEV"]), sorted(flags["ENDEV"]), level]


def _read(scripts, targets):
    # Verify both the order and the complete condition digest at each ordinal.
    blocks = {index._key(b): b for b in frozen_catalogue()["source_event_blocks"] if b["script_path"] in scripts}
    inputs, words, seen = {}, {}, set()
    for path, script in scripts.items():
        parts = script.split(b"EventEnd")
        for a, part in enumerate(parts):
            fields = part.split(b"|")
            kinds = [x[5:] for x in fields if x.startswith(b"TYPE:")]
            events = [x[6:] for x in fields if x.startswith(b"EVENT:")]
            if (path, a) == roster.GAP or a == len(parts)-1:
                require(not kinds and not events, "non-section data changed")
                continue
            i = roster._logical(path, [a, 1])[0]
            key = path, i
            ref = blocks[key]
            require(key not in seen and kinds == [ref["raw_type"].encode("ascii")] and len(events) == 1 and
                    sha256(events[0]).hexdigest() == ref["condition_expression_decoded_cp950_UTF8_sha256"],
                    "condition identity")
            seen.add(key)
            if key not in targets:
                continue
            groups = _terms(events[0].decode("ascii"))
            require([len(g) for g in groups] == targets[key]["group_sizes"], "condition order")
            for j, group in enumerate(groups, 1):
                inputs[path, i, j] = _vector(group)
            tokens = [s[8:] for s in fields if s.startswith(b"KeyWord:")]
            if tokens:
                require(len(tokens) == 1 and 0 < len(tokens[0]) < 64 and b"\0" not in tokens[0], "word binding")
                words[key] = tokens[0]
    require(seen == set(blocks) and sorted(inputs) == _keys(targets) and set(words) == WORDS, "source coverage")
    return [inputs[k] for k in sorted(inputs)], words


class OpeningProbe(RequestProbe):
    """Observe three additional fixed display integers; no text or wallet writes."""

    def visit(self, cpu, pc, size, user):
        if self.display and self.names.get(pc) == "_sprintf":
            sp = cpu.reg_read(self.sp)
            ret, dest, fmt, value = struct.unpack("<4I", cpu.mem_read(sp, 16))
            if value == self.display:
                require(ret in self.allowed and re.findall(rb"%[0-9]*[A-Za-z]", self.string(fmt)) == [b"%8d"],
                        "unexpected numeric display")
                self.prices.append(value)
                self.write(dest, b"\0")
                cpu.reg_write(self.ax, 0)
                cpu.reg_write(self.sp, sp+4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)


def _cases(keys, inputs):
    require(len(keys) == len(inputs) == 411, "group count")
    for k, (ids, now, end, level) in zip(keys, inputs, strict=True):
        require(len(ids) <= 15 and all(type(n) is int and n > 0 for n in [*ids, *now, *end, level])
                and now == sorted(set(now)) and end == sorted(set(end)) and not set(now) & set(end),
                "invalid input")
        state = Start(tuple(ids), tuple(now), tuple(end), level)
        # The preceding MESSAGE tests completion of 160. Observe both values.
        if k == PRECEDING:
            require(state.end == (20, 21) and state.now == (161,), "prior flag state")
            yield k, "standard", replace(state, end=(*state.end, 160)), False
            yield k, "without160", state, False
        else:
            yield k, "standard", state, k[:2] in WORDS
            if k[:2] in WORDS:
                yield k, "no_word", state, False
            if k == WITH_ITEM:
                require(not state.ids, "item contrast")
                yield k, "with2769", replace(state, ids=(2769,)), False


def _measure(root, targets):
    raw, scripts = sources(root, (p for p, _ in targets))
    inputs, words = _read(scripts, targets)
    probe = OpeningProbe(raw, symbols(raw))
    flags = {n for _, now, end, _ in inputs for n in now+end}
    probe.allowed_flags = frozenset(flags | {9, 12, 18, 37, 38, 105, 123, 160, 173, 177, 180})
    scans, reads = [], []
    for (p, i, j), tag, state, use_word in _cases(_keys(targets), inputs):
        probe.word = words[p, i] if use_word else b""
        probe.display = DISPLAY.get((p, i))
        row, post, _ = probe.step(scripts[p], *probe.start(state), None, None, None)
        require(row["stop"] == "return" and not any((probe.ops, row["writes"], row["requested"],
                row["cleared"], row["inserted"])) and probe.state(post) == _post(state)
                and probe.gold == probe.fixture_gold, "unexpected stop or mutation")
        physical = _selected(row)
        checks, results = row["checks"], row["returns"]["ExChangeManEventCheck"]
        n = len(checks)//2
        require(n and checks == checks[:n]*2 and results == ([-1]*(n-1)+[physical[1]])*2,
                "nonrepeatable selection")
        scans.append([checks[:n], physical[1], row["header"], row["prices"]])
        reads.append(probe.flag_reads)
    return inputs, scans, digest(reads)


def _entries(targets, inputs, scans):
    require(len(scans) == 417, "missing opening or contrast")
    for (k, tag, state, word), (checks, group, header, display) in zip(
            _cases(_keys(targets), inputs), scans, strict=True):
        p, i, j = k
        require(checks and all(type(x) is int and x >= 0 for x in checks)
                and checks == sorted(set(checks)) and type(group) is int and 1 <= group <= 10, "physical scan")
        selected = roster._logical(p, [checks[-1], group])
        if tag == "standard":
            ref = targets[p, selected[0]]
            require(1 <= group <= len(ref["group_sizes"])
                    and header in ([0, 12, 235], [0, 32, 235], [0, 1, 231]), "unrecognized opening")
            if (p, i) in DISPLAY:
                require(display == [DISPLAY[p, i]], "display identity")
            else:
                require(display in ([], [33]), "display value")
        else:
            if tag == "no_word":
                expected = ([4, 1] if p.startswith("giiru/") else [2, 1], [0, 4, 231])
            elif tag == "without160":
                expected = [2, 1], None
            else:
                expected = [0, 1], [0, 12, 235]
            require((selected, header) == expected and not display, "contrast drift")
        yield dict(script=p, ordinal=i, group=j, section=targets[p, i]["section"], case=tag,
                   selected=selected, physical_selected=[checks[-1], group], header=header,
                   status="selected" if selected == [i, j] else "redirected", keyword=word)


def _package(targets, inputs, scans, reads_sha256):
    rows = list(_entries(targets, inputs, scans))
    ordinary = [r for r in rows if r["case"] == "standard"]
    hits = [r for r in ordinary if r["status"] == "selected"]
    missed = [[r["script"], r["ordinal"], r["group"], *r["selected"]] for r in ordinary if r["status"] != "selected"]
    headers = Counter(r["header"][1] for r in hits)
    summary = dict(scripts=113, sections=len(targets), groups=len(ordinary), selected=len(hits),
                   selected_sections=len({(r["script"], r["ordinal"]) for r in hits}),
                   redirected=len(missed), contrasts=len(rows)-len(ordinary),
                   remapped=sum(r["selected"] != r["physical_selected"] for r in ordinary),
                   keywords=sum(r["keyword"] for r in ordinary),
                   offers=headers[12], alternatives=headers[32], notices=headers[1])
    require(len(missed) == 16 and summary["remapped"] == 6 and summary["keywords"] == 4, "opening coverage")
    require(re.fullmatch("[0-9a-f]{64}", reads_sha256), "read digest")
    return dict(schema="stoneage.quest.request-minus-openings.r1", carrier=CARRIER, index_blob=index.BLOB,
                keys_sha256=digest(_keys(targets)), inputs=inputs, scans=scans, flag_reads_sha256=reads_sha256,
                entries_sha256=digest(rows), redirects=missed, summary=summary,
                limits=dict(all_groups=False, all_offers=False, natural_route=False, keyword_text=False,
                            confirmation=False, reward=False, player_write=False, runtime_enabled=False))


def collect(root=None):
    targets = _targets(root)
    if root is None:
        doc = _load(NAME, BLOB)
        result = _package(targets, doc["inputs"], doc["scans"], doc["flag_reads_sha256"])
        require(serialize(result) == serialize(doc), "opening receipt drift")
    else:
        result = _package(targets, *_measure(Path(root).resolve(), targets))
    require(git_blob((serialize(result)+"\n").encode()) == BLOB, "opening digest")
    return result


def report():
    doc = collect()
    return dict(summary=doc["summary"], entries=list(_entries(_targets(), doc["inputs"], doc["scans"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = collect(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
