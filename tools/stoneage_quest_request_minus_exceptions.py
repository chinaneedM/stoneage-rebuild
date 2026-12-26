"""Public evidence for the fifteen unparsed -1 ACCEPT sections.

Private verification stops before the time conversion callback. No clock
value is supplied. Five earlier ticket openings remain part of the exchange
ledger and one irregular condition is checked for identity only.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_exchange_ticket as ticket
from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_prior_exchange as prior
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_probe import digest, symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import RequestProbe, Start, sources
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MINUS-EXCEPTIONS-20261226.json"
BLOB = "5d9f126142cc6c23c8dfe1d02bf41349cf8c523b"
TIME_PATH = "sainasu/event/nevent01_2"
STOP = "_RealTimeToLSTime"
CHECK = "_NPC_ExChangeManEventCheck"
LIMITS = dict(clock_called=False, clock_supplied=False, time_selected=False, dr_interpreted=False,
              expression_repaired=False, malformed_executed=False, new_opening=False,
              new_confirmation=False, new_replay=False, player_write=False, natural_route=False)


def _scope(table):
    part = [r for r in table if r["syntax"] != "parsed"]
    rows = {(r["script"], r["ordinal"]): r for r in part}
    expected = {**dict.fromkeys(index.DR_KEYS, "dr"), index.DAMAGED: "malformed",
                **{(TIME_PATH, n): "time" for n in range(9)}}
    require(len(part) == len(rows) == 15 and {k: v["syntax"] for k, v in rows.items()} == expected
            and all(type(r["ordinal"]) is int and r["group"] == "minus_one"
                    and r["number"] == -1 and r["group_sizes"] == [] for r in part)
            and rows[index.DAMAGED]["condition"] == index.DAMAGED_SHA256, "exception source")
    return rows


class _StoppedBeforeClock(Exception):
    pass


class _Probe(RequestProbe):
    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) == STOP:
            # Stop on entry without stepping into the helper or emulating a return.
            cpu.emu_stop()
            caller = int.from_bytes(cpu.mem_read(cpu.reg_read(self.sp), 4), "little")
            require(pc not in self.allowed and caller in self.allowed
                    and list(self.pending.values()) == [CHECK], "unexpected clock caller")
            raise _StoppedBeforeClock()
        return super().visit(cpu, pc, size, user)


def _observe(probe, script, initial):
    bag, work = probe.start(initial)
    before = probe.state(bag)
    try:
        probe.step(script, bag, work, None, None, None)
    except _StoppedBeforeClock:
        after = {s: probe.items[h] for s, h in probe.slots.items()}
        require(probe.state(after) == before and probe.gold == probe.fixture_gold
                and probe.boundary is None and probe.fields == {8}
                and not any((probe.windows, probe.ops, probe.prices, probe.writes,
                             probe.requested, probe.added, probe.removed, probe.ended))
                and not any(v for k, v in probe.results.items() if k != CHECK), "effect before clock")
        return dict(input_sha256=digest(asdict(initial)), checks=probe.checked, returns=probe.results[CHECK],
                    reads=probe.flag_reads, stop=STOP, headers=probe.windows, changes=probe.ops)
    raise ValueError("clock boundary not reached")


def _private(root, rows):
    raw, scripts = sources(root, {path for path, _ in rows})
    starts = {}
    for key, row in rows.items():
        path, n = key
        lines = [s for s in scripts[path].split(b"|") if s.strip().startswith((b"TYPE:", b"EVENT:"))]
        kind, event = lines[2*n:2*n+2]
        require(kind == b"TYPE:ACCEPT" and event.startswith(b"EVENT:")
                and sha256(event[6:]).hexdigest() == row["condition"], "private exception identity")
        expr = event[6:].decode("ascii")
        require(index._shape(key, expr) == [row["syntax"], []], "exception syntax")
        if row["syntax"] == "time":
            # Derive only the prefix inputs. Leave the entire original script intact.
            terms, = index._terms(expr.rsplit("&TIME!=", 1)[0])
            level, first, second = terms
            require(first[4] == second[4] == 1, "unexpected item counts")
            starts[n] = Start(ids=(first[2], second[2]), level=level[2] + 1)
    functions = symbols(raw)
    return [_observe(_Probe(raw, functions), scripts[TIME_PATH], starts[i]) for i in range(9)]


def _dr(rows, previous):
    retained = [e for e in previous["entries"] if e["status"] == "unresolved_dr"]
    old = {(e["script"], e["ordinal"]): e for e in retained}
    data = ticket.load_report()
    paid = ticket.verify(data)
    windows = {(w["path"], 0): w["conditions"] for w in data["windows"] if w["conditions"]}
    require(len(retained) == 5 and old.keys() == windows.keys() == index.DR_KEYS
            and Counter(p["path"] for p in paid)
            == {p: 9 for p, _ in old if p != ticket.CONTROL}, "ticket coverage")
    examples = {}
    for key, entry in old.items():
        require(entry["section"] == rows[key]["section"] and entry["condition"] == rows[key]["condition"]
                and entry["opened"] is True and not entry["opened_groups"]
                and not any(entry[k] for k in ("replay_inputs", "site_replays", "paid_lab_inputs")),
                "prior DR identity or eligibility")
        # Only unmodified observations. At 11 and 12 the offer belongs to
        # a different section, including at the non-admitted control office.
        outcomes = [windows[key]["original-" + str(n)][1:3] for n in (10, 11, 12)]
        require(digest(outcomes) == digest([[1, [0, 1]], [-1, [2, 1]], [-1, [2, 1]]]),
                "ticket selection changed")
        examples[key] = dict(levels=[10, 11, 12], checks_and_choices=outcomes, paid_lab_inputs=0)
    return examples


def _build(doc, rows, clocks):
    previous = prior.report()
    require(previous["sources"]["table_sha256"] == doc["table_sha256"]
            and previous["carrier_sha256"] == doc["carrier_sha256"] == CARRIER, "catalogue mismatch")
    tickets = _dr(rows, previous)
    require(len(clocks) == 9 and len({c["input_sha256"] for c in clocks}) == 9, "clock inputs")
    entries = []
    for (path, n), row in sorted(rows.items()):
        entry = dict(script=path, ordinal=n, section=row["section"], condition=row["condition"])
        if row["syntax"] == "time":
            clock = clocks[n]
            expected = dict(input_sha256=clock["input_sha256"], checks=list(range(n+1)), returns=[-1]*n,
                            reads=[["end", -1, 0]]*(n+1), stop=STOP, headers=[], changes=[])
            require(re.fullmatch("[0-9a-f]{64}", clock["input_sha256"])
                    and digest(clock) == digest(expected), "clock stop or scan changed")
            entry.update(status="time_stop", clock=clock)
        elif row["syntax"] == "dr":
            entry.update(status="prior_dr", ticket=tickets[path, n])
        else:
            require((path, n) == index.DAMAGED, "unverified exception")
            entry.update(status="malformed")
        entries.append(entry)
    summary = dict(sections=len(entries), scripts=len({e["script"] for e in entries}),
                   counts=dict(Counter(e["status"] for e in entries)),
                   checks=sum(len(c["checks"]) for c in clocks), earlier_misses=sum(len(c["returns"]) for c in clocks),
                   prior_openings=len(tickets), new_openings=0, new_replays=0)
    return dict(schema="stoneage.quest.request-minus-exceptions.r1", carrier_sha256=CARRIER,
                sources=dict(index=index.BLOB, table_sha256=doc["table_sha256"], ticket=ticket.BLOB,
                             prior_entries_sha256=previous["entries_sha256"]),
                summary=summary, entries=entries, entries_sha256=digest(entries), limits=LIMITS.copy())


def report(root=None):
    doc, table = index.collect()
    rows = _scope(table)
    if root is None:
        receipt = _load(NAME, BLOB)
        clocks = [e["clock"] for e in receipt["entries"] if e["status"] == "time_stop"]
    else:
        clocks = _private(Path(root).resolve(), rows)
    result = _build(doc, rows, clocks)
    require((root is not None or serialize(receipt) == serialize(result))
            and git_blob((serialize(result) + "\n").encode()) == BLOB, "exception receipt changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
