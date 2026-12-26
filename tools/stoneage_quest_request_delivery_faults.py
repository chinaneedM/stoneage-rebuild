"""Compare 46 injected item failures from six pinned, offline request receipts.

Only returned callbacks have a post-state. A warp boundary can expose slot
removals and flag calls without establishing the actor's final state. No
observation authorizes writing a player file.
"""
from collections import Counter
from dataclasses import asdict, dataclass, field
import json

from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_collections as collections
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_sink as sink
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, checks, digest
from tools.stoneage_quest_request_ruri import SERVICE

SOURCES = dict(chain=chain.BLOB, first=first.BLOB, sink=sink.BLOB,
               collections=collections.BLOB, jaruga=jaruga.BLOB, garuna=garuna.BLOB)
CASES_SHA256 = "ae354e96613ec45fe7c855ca457d13a035171f6e1ec0cfe0c9dbf640d4382724"
Slots = tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class Case:
    key: str
    script: str
    before: Start
    slots: Slots
    fault: str
    target: int  # One-based attempt, including the failed request.
    stop: str
    cleared: tuple[int, ...]
    requested: tuple[int, ...]
    inserted: tuple[int, ...]
    calls: tuple[tuple, ...]
    post: Start | None
    post_slots: Slots | None
    trace_sha256: str
    write_allowed: bool = field(default=False, init=False)

    @property
    def debits(self) -> Slots:
        items = dict(self.slots)
        return tuple((slot, items[slot]) for slot in self.cleared)

    @property
    def credits(self) -> Slots:
        # In this set the first failed attempt terminates the reward loop.
        return tuple(zip(self.inserted, self.requested[:-1], strict=True))

    @property
    def finished(self) -> tuple[int, ...] | None:
        if self.post is None:
            return None
        return tuple(n for n in self.post.end if n not in self.before.end)

    @property
    def cleared_now(self) -> tuple[int, ...] | None:
        if self.post is None:
            return None
        return tuple(n for n in self.before.now if n not in self.post.now)

    @property
    def outcome(self) -> str:
        if self.post is None:
            return "service_stop"
        if self.cleared:
            return "cleared_and_finished" if self.finished else "cleared_only"
        return "finished_without_debit" if self.finished else "unchanged"


def _controls():
    # Each provider validates its own evidence and control specifications.
    # Chain's loader checks its blob only, so run its matrix verifier too.
    doc = chain.load_report()
    chain.verify(doc)
    for c in checks():
        if c.fault:
            yield "chain/" + c.tag, c.path, c.start, c.fault, 1, doc["observation"]["controls"][c.tag]

    for name, module in (("first", first), ("sink", sink)):
        obs = module.load_report()["observations"]
        for tag, site, start, options in module.controls():
            if "fault" in options:
                yield (f"{name}/{tag}", module.PATHS[site], start, options["fault"], 1,
                       obs["controls"][tag])
        if module is sink:
            for tag, start, fault in sink.service_controls():
                if fault:
                    yield (f"sink/service/{tag}", sink.PATHS[1], start, fault, 1,
                           obs["service_controls"][tag])

    obs = collections.load_report()["observations"]
    for n, path in collections.PATHS.items():
        for tag, start, fault in collections.controls(n):
            if fault:
                yield f"collections/{n}/{tag}", path, start, fault, 1, obs[str(n)]["controls"][tag]

    obs = jaruga.load_report()["observations"]
    for tag, site, start, fault, target in jaruga.controls():
        if fault:
            yield f"jaruga/{tag}", jaruga.PATHS[site], start, fault, target, obs["controls"][tag]

    obs = garuna.load_report()["observations"]
    # Only the two diagonal routes have injected failures.
    for a, b in ((23, 25), (24, 26)):
        for tag, site, start, fault in garuna._controls(a, b):
            if fault:
                yield (f"garuna/{b}/{tag}", garuna.PATHS[site], start, fault, 1,
                       obs["controls"][str(b)][tag])


def _project(key, path, before, fault, target, row):
    slots = tuple(enumerate(before.ids, 5))
    bag = dict(slots)
    cleared, inserted, requested = (tuple(row[k]) for k in ("cleared", "inserted", "requested"))
    require(fault in ("factory", "insert") and type(target) is int and target in (1, 2)
            and len(requested) == target == len(inserted) + 1
            and all(type(n) is int and n > 0 for n in requested), "wrong failed attempt")
    for slot in cleared:
        require(type(slot) is int and slot in bag, "duplicate or absent removal")
        del bag[slot]
    for slot, item in zip(inserted, requested[:-1], strict=True):
        require(type(slot) is int and 5 <= slot <= 19 and slot not in bag, "invalid insertion")
        bag[slot] = item

    stop = row["stop"]
    if stop == "return":
        require("calls" not in row and len(row["changes"]) == 1
                and row["changes"][0][0] == len(row["replies"]) and "post" in row,
                "missing returned state or changed effect phase")
        calls = row["changes"][0][1]
    else:
        require(stop == SERVICE and "post" not in row and "changes" not in row
                and row["replies"] == [4, 1], "unverified service result")
        calls = row["calls"]

    # An insert call on the failed attempt is not a successful insertion.
    prefix = [["remove"]] * len(cleared) + [["create"], ["insert"]] * (target - 1)
    prefix += [["create"]] if fault == "factory" else [["create"], ["insert"]]
    require(calls[:len(prefix)] == prefix, "changed failure sequence")
    tail = calls[len(prefix):]
    post = post_slots = None
    if stop == SERVICE:
        require(tail == ([["clear", 45], ["finish", 45]] if cleared else []),
                "unknown pre-warp effects")
    else:
        # Reconcile all five fields, including pre-existing flags and exact
        # physical slots. The returned images in these six sets have no gaps.
        post_slots = tuple(sorted(bag.items()))
        now, end, value = before.now, before.end, before.field17
        if tail:
            require(len(tail[0]) == 2 and tail[0][0] == "clear", "unexpected trailing operation")
            n = tail[0][1]
            expected = [["clear", n], ["finish", n]]
            if n == 40:
                value = 21
                expected.append(["field17", value])
            require(type(n) is int and n in now and n not in end and tail == expected,
                    "unexpected flag change")
            now = tuple(i for i in now if i != n)
            end = tuple(sorted((*end, n)))
        post = Start(tuple(item for _, item in post_slots), now, end, before.level, value)
        require(post_slots == tuple(enumerate(post.ids, 5))
                and digest(row["post"]) == digest(garuna._post(post)), "unreconciled actor or slots")
    return Case(key, path, before, slots, fault, target, stop, cleared, requested, inserted,
                tuple(map(tuple, calls)), post, post_slots, digest(row))


def _verify(rows):
    require(len(rows) == len({r.key for r in rows}) == 46 and
            digest([asdict(r) for r in rows]) == CASES_SHA256, "changed fault controls or projection")
    return rows


def cases() -> tuple[Case, ...]:
    return _verify(tuple(_project(*args) for args in _controls()))


def summary():
    rows = cases()
    returned = [r for r in rows if r.post is not None]
    return dict(cases=len(rows), faults=dict(Counter(r.fault for r in rows)),
                outcomes=dict(Counter(r.outcome for r in rows)), returned=len(returned),
                returned_cleared_slots=sum(len(r.cleared) for r in returned),
                stopped_cleared_slots=sum(len(r.cleared) for r in rows if r.post is None),
                inserted_before_failure=sum(len(r.inserted) for r in rows),
                finished=sum(bool(r.finished) for r in returned),
                cleared_now=sum(bool(r.cleared_now) for r in returned),
                writable=sum(r.write_allowed for r in rows))


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True))
